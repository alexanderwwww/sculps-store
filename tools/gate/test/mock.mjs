// Fake Square API: payment link, its order, our orders (by idempotency key), payments (by idempotency key).
export function makeSquare(mode = {}) {
  const S = { calls: [], orders: {}, payKeys: {}, payments: {}, mode };
  const link = { id: "FZMMPUXQXXG465AG", version: 1, order_id: "LINKORDER", payment_note: "Partial payment", created_at: "2026-12-12T13:05:09Z" };
  const linkOrder = { id: "LINKORDER", location_id: "LHHPJDT56SA9Z", state: mode.linkPaid ? "COMPLETED" : "DRAFT", tenders: mode.linkPaid ? [{ id: "PAYLINK", payment_id: "PAYLINK" }] : undefined,
    total_money: { amount: 200000, currency: "USD" },
    line_items: [{ name: "Cocktail Ring 22K Gold", quantity: "1", catalog_object_id: "DM3J", note: "Partial payment", base_price_money: { amount: 200000, currency: "USD" } }] };
  S.payments.PAYLINK = { id: "PAYLINK", status: "COMPLETED", receipt_url: "https://squareup.com/receipt/preview/PAYLINK" };
  let payCalls = 0;
  S.fetch = async (url, init = {}) => {
    const u = new URL(url); const path = u.pathname.replace(/^\/v2/, ""); const method = init.method || "GET";
    const body = init.body ? JSON.parse(init.body) : null;
    S.calls.push(method + " " + path);
    const R = (status, j) => new Response(JSON.stringify(j), { status, headers: { "Content-Type": "application/json" } });
    if (init.headers.Authorization !== "Bearer TESTTOKEN") return R(401, { errors: [{ code: "UNAUTHORIZED" }] });
    if (path === "/online-checkout/payment-links/FZMMPUXQXXG465AG") return mode.linkGone ? R(404, { errors: [{ code: "NOT_FOUND" }] }) : R(200, { payment_link: link });
    if (path === "/orders/LINKORDER") return R(200, { order: linkOrder });
    if (path.startsWith("/catalog/object/")) return R(200, { object: {}, related_objects: [{ type: "IMAGE", image_data: { url: "https://example.com/ring.png" } }] });
    if (path === "/orders" && method === "POST") {
      const k = body.idempotency_key;
      if (!S.orders[k]) {
        const tot = body.order.line_items.reduce((a, li) => a + li.base_price_money.amount * Number(li.quantity), 0) + (mode.tamperTotal ? 1 : 0);
        S.orders[k] = { id: "ORD" + Object.keys(S.orders).length, state: "OPEN", total_money: { amount: tot, currency: "USD" }, line_items: body.order.line_items };
      }
      return R(200, { order: S.orders[k] });
    }
    if (path.startsWith("/payments/") && method === "GET") { const p = S.payments[path.split("/")[2]]; return p ? R(200, { payment: p }) : R(404, {}); }
    if (path === "/payments" && method === "POST") {
      payCalls++;
      S.lastPayBody = body;
      if (mode.throwFirst && payCalls === 1) throw new Error("network down");
      if (mode.fail500 && payCalls <= mode.fail500) {
        if (mode.createdBefore500 && payCalls === 1) { /* Square created it, then the answer was lost */ S.payKeys[body.idempotency_key] = makePay(body); }
        return R(500, { errors: [{ code: "INTERNAL_SERVER_ERROR", category: "API_ERROR" }] });
      }
      if (S.payKeys[body.idempotency_key]) return R(200, { payment: S.payKeys[body.idempotency_key] });
      if (mode.decline) return R(400, { errors: [{ code: mode.decline, category: "PAYMENT_METHOD_ERROR", detail: "Authorization error: '" + mode.decline + "'" }], payment: { id: "PF" + payCalls, status: "FAILED", card_details: { status: "FAILED", card: { card_brand: "VISA", last_4: "1234", bin: "411111", card_country: "KR" } } } });
      const p = makePay(body); S.payKeys[body.idempotency_key] = p; return R(200, { payment: p });
    }
    return R(404, { errors: [{ code: "NOT_FOUND", detail: path }] });
  };
  function makePay(body) {
    const id = "PAY" + Object.keys(S.payments).length;
    const p = { id, status: "COMPLETED", amount_money: body.amount_money, order_id: body.order_id, receipt_url: "https://squareup.com/receipt/preview/" + id, card_details: { status: "CAPTURED", card: { card_brand: "VISA", last_4: "1234" } } };
    S.payments[id] = p;
    const o = Object.values(S.orders).find((x) => x.id === body.order_id); if (o) { o.state = "COMPLETED"; o.tenders = [{ id, payment_id: id }]; }
    return p;
  }
  S.payCount = () => payCalls;
  return S;
}
