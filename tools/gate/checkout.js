// Our own Square checkout page for one piece (Alex, 12 Dec 2026: "create a custom checkout with Square and give him the
// checkout instead of a link"). Everything the buyer pays is read live from the Square payment link named in the PAY
// entry: item name, price, line note and payment note. The browser never sends an amount.
//
// Charging, in order: read the link and its order -> stop if that order is already paid -> create (or re-read, the key
// is fixed) our own order for the same lines -> stop if its total is not the link's total or it is already paid ->
// CreatePayment with the buyer's key. A Square error that is not a definite decline is retried once with the SAME key,
// so Square returns the first payment instead of charging twice. Anything still unclear answers "pending" and the page
// re-sends the same request, which is safe for the same reason.

const SQ_API = "https://connect.squareup.com/v2";
const SQ_VERSION = "2025-10-16";
const SDK = "https://web.squarecdn.com/v1/square.js";
const DECLINE_LIMIT = 6; // declined tries per visitor per hour, then that visitor is paused (card-testing guard)
const declines = new Map(); // ip -> [timestamps], per worker instance

async function sq(env, method, path, body) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 25000);
  try {
    const r = await fetch((env.SQUARE_API || SQ_API) + path, {
      method,
      headers: { Authorization: `Bearer ${env.SQUARE_TOKEN}`, "Square-Version": SQ_VERSION, "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
      signal: ctl.signal,
    });
    const json = await r.json().catch(() => ({}));
    return { status: r.status, json };
  } catch (e) {
    return { status: 0, json: {}, error: String(e && e.message ? e.message : e) };
  } finally {
    clearTimeout(timer);
  }
}

function money(cents, currency) {
  const v = (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return currency === "USD" ? `$${v}` : `${v} ${currency}`;
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function json(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
}

export function friendlyDecline(code, detail) {
  switch (code) {
    case "CARD_DECLINED":
    case "GENERIC_DECLINE":
    case "CARD_DECLINED_CALL_ISSUER":
    case "CARD_DECLINED_VERIFICATION_REQUIRED":
    case "TRANSACTION_LIMIT":
    case "VOICE_FAILURE":
      return "Your card was declined. Nothing has been charged. Please try another card, or ask your bank to allow this payment.";
    case "INSUFFICIENT_FUNDS":
      return "The card has insufficient funds. Nothing has been charged. Please use another card.";
    case "CVV_FAILURE":
    case "VERIFY_CVV_FAILURE":
      return "The security code did not match. Nothing has been charged. Please check it and try again.";
    case "ADDRESS_VERIFICATION_FAILURE":
    case "INVALID_POSTAL_CODE":
    case "VERIFY_AVS_FAILURE":
      return "The postal code did not match the card. Nothing has been charged. Please check it and try again.";
    case "CARD_EXPIRED":
    case "INVALID_EXPIRATION":
      return "That card has expired. Nothing has been charged. Please use another card.";
    case "PAN_FAILURE":
    case "INVALID_CARD":
    case "INVALID_CARD_DATA":
      return "That card number was not accepted. Nothing has been charged. Please check it and try again.";
    case "CARD_NOT_SUPPORTED":
    case "INVALID_ACCOUNT":
    case "PAYMENT_METHOD_ERROR":
      return "This card cannot be used for this payment. Nothing has been charged. Please use another card.";
    default:
      return detail ? `${String(detail).replace(/[.\s]*$/, "")}. Nothing has been charged.` : "The payment could not be completed. Nothing has been charged.";
  }
}

// The link, its order, and what the page shows. null when Square cannot be read.
async function readCheckout(env, cfg) {
  const l = await sq(env, "GET", `/online-checkout/payment-links/${encodeURIComponent(cfg.link)}`);
  if (l.status === 404) return { gone: true };
  const link = l.json.payment_link;
  if (l.status !== 200 || !link || !link.order_id) return null;
  const o = await sq(env, "GET", `/orders/${encodeURIComponent(link.order_id)}`);
  const order = o.json.order;
  if (o.status !== 200 || !order || !order.total_money) return null;
  const lines = (order.line_items || []).filter((li) => li.base_price_money);
  if (!lines.length) return null;
  return {
    link,
    order,
    lines,
    location: order.location_id,
    amount: Number(order.total_money.amount),
    currency: String(order.total_money.currency || "USD"),
    title: lines.map((li) => li.name).join(", "),
    lineNote: lines.map((li) => li.note).filter(Boolean).join(" · "),
    paymentNote: link.payment_note || lines.map((li) => li.note).filter(Boolean).join(" · ") || "",
  };
}

async function imageFor(env, co) {
  const id = co.lines[0].catalog_object_id;
  if (!id) return "";
  const r = await sq(env, "GET", `/catalog/object/${encodeURIComponent(id)}?include_related_objects=true`);
  const img = (r.json.related_objects || []).find((x) => x.type === "IMAGE");
  const url = img && img.image_data && img.image_data.url;
  return url && /^https:\/\//.test(url) ? url : "";
}

// A completed payment on this order, if any: { id, receipt }.
async function paidOn(env, order) {
  const tender = (order.tenders || []).find((t) => t.payment_id || t.id);
  if (order.state !== "COMPLETED" && !tender) return null;
  const pid = tender && (tender.payment_id || tender.id);
  if (!pid) return { id: "", receipt: "" };
  const p = await sq(env, "GET", `/payments/${encodeURIComponent(pid)}`);
  const pay = p.json.payment;
  if (pay && !["COMPLETED", "APPROVED", "PENDING"].includes(pay.status)) return null;
  return { id: pid, receipt: (pay && pay.receipt_url) || "" };
}

// Our order: same lines, same total. The key is fixed per link, version and price, so every try reuses one order and a
// paid order can never be paid again.
function ourOrder(env, cfg, co) {
  return sq(env, "POST", "/orders", {
    idempotency_key: `ma-ord-${cfg.link}-${co.link.version || 0}-${co.amount}`,
    order: {
      location_id: co.location,
      reference_id: `ma:${cfg.link}`.slice(0, 40),
      line_items: co.lines.map((li) => ({
        name: li.name,
        quantity: li.quantity || "1",
        base_price_money: { amount: Number(li.base_price_money.amount), currency: li.base_price_money.currency },
        ...(li.note ? { note: li.note } : {}),
      })),
    },
  });
}

function clientIp(request) {
  return request.headers.get("CF-Connecting-IP") || "local";
}

function paused(ip) {
  const now = Date.now();
  const list = (declines.get(ip) || []).filter((t) => now - t < 3600e3);
  declines.set(ip, list);
  return list.length >= DECLINE_LIMIT;
}

async function charge(request, env, cfg) {
  const len = Number(request.headers.get("Content-Length") || 0);
  if (len > 8192) return json({ state: "error", message: "Request too large." }, 413);
  const raw = await request.text();
  if (raw.length > 8192) return json({ state: "error", message: "Request too large." }, 413);
  let b;
  try { b = JSON.parse(raw); } catch { return json({ state: "error", message: "Please reload the page and try again." }, 400); }
  if (!b || typeof b !== "object") return json({ state: "error", message: "Please reload the page and try again." }, 400);

  if (b.action === "log") {
    console.log("pay-client", JSON.stringify({ link: cfg.link, ip: clientIp(request), at: String(b.stage || "").slice(0, 40), detail: String(b.detail || "").slice(0, 600) }));
    return json({ ok: true });
  }

  const token = typeof b.token === "string" ? b.token.trim() : "";
  const idem = typeof b.idem === "string" ? b.idem.trim() : "";
  const name = typeof b.name === "string" ? b.name.trim().replace(/\s+/g, " ") : "";
  const email = typeof b.email === "string" ? b.email.trim() : "";
  const country = typeof b.country === "string" ? b.country.trim().toUpperCase() : "";
  if (!token || token.length > 1024) return json({ state: "error", message: "Please enter your card details." }, 400);
  if (!/^[A-Za-z0-9-]{16,45}$/.test(idem)) return json({ state: "error", message: "Please reload the page and try again." }, 400);
  if (name.length < 2 || name.length > 120) return json({ state: "error", message: "Please enter your full name." }, 400);
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) return json({ state: "error", message: "Please enter a valid email." }, 400);
  if (!/^[A-Z]{2}$/.test(country)) return json({ state: "error", message: "Please choose your country." }, 400);

  const ip = clientIp(request);
  const co = await readCheckout(env, cfg);
  if (co && co.gone) return json({ state: "closed", message: "This checkout is closed." }, 410);
  if (!co) return json({ state: "pending", message: "Connecting to Square. Please try again in a moment." }, 503);

  const linkPaid = await paidOn(env, co.order);
  if (linkPaid) return json({ state: "paid", receipt: linkPaid.receipt, amount: money(co.amount, co.currency), title: co.title });

  const ord = await ourOrder(env, cfg, co);
  const order = ord.json.order;
  if (ord.status !== 200 || !order) {
    console.log("pay-order-error", JSON.stringify({ link: cfg.link, status: ord.status, errors: ord.json.errors, error: ord.error }));
    return json({ state: "pending", message: "Connecting to Square. Please try again in a moment." }, 503);
  }
  if (Number(order.total_money && order.total_money.amount) !== co.amount) {
    console.log("pay-total-mismatch", JSON.stringify({ link: cfg.link, want: co.amount, got: order.total_money }));
    return json({ state: "error", message: "This checkout is being updated. Please try again shortly." }, 409);
  }
  const ourPaid = await paidOn(env, order);
  if (ourPaid) return json({ state: "paid", receipt: ourPaid.receipt, amount: money(co.amount, co.currency), title: co.title });

  if (paused(ip)) return json({ state: "paused", message: "Too many attempts. Please wait an hour and try again." }, 429);

  const body = {
    source_id: token,
    idempotency_key: idem,
    amount_money: { amount: co.amount, currency: co.currency },
    order_id: order.id,
    location_id: co.location,
    reference_id: `ma:${cfg.link}`.slice(0, 40),
    buyer_email_address: email,
    ...(co.paymentNote ? { note: co.paymentNote.slice(0, 500) } : {}),
    autocomplete: true,
  };
  for (let attempt = 0; attempt < 2; attempt++) {
    const r = await sq(env, "POST", "/payments", body);
    const pay = r.json.payment;
    const err = (r.json.errors || [])[0];
    const log = {
      link: cfg.link, ip, country, attempt, status: r.status, error: r.error,
      codes: (r.json.errors || []).map((e) => e.code), pay: pay && pay.status,
      card: pay && pay.card_details && { brand: pay.card_details.card && pay.card_details.card.card_brand, last4: pay.card_details.card && pay.card_details.card.last_4, bin: pay.card_details.card && pay.card_details.card.bin, country: pay.card_details.card && pay.card_details.card.card_country, status: pay.card_details.status, avs: pay.card_details.avs_status, cvv: pay.card_details.cvv_status, errors: pay.card_details.errors },
    };
    console.log("pay-attempt", JSON.stringify(log));
    if (r.status === 200 && pay && ["COMPLETED", "APPROVED"].includes(pay.status)) {
      return json({ state: "paid", receipt: pay.receipt_url || "", amount: money(co.amount, co.currency), title: co.title });
    }
    const definite =
      (r.status >= 400 && r.status < 500 && r.status !== 429 && (!err || err.code !== "IDEMPOTENCY_KEY_REUSED") &&
        (!err || err.category === "PAYMENT_METHOD_ERROR" || err.category === "INVALID_REQUEST_ERROR" || r.status === 402)) ||
      (r.status === 200 && pay && pay.status === "FAILED");
    if (definite) {
      declines.set(ip, [...(declines.get(ip) || []), Date.now()]);
      return json({ state: "declined", message: friendlyDecline(err && err.code, err && err.detail), code: (err && err.code) || "FAILED" }, 402);
    }
  }
  return json({ state: "pending", message: "Your payment is being confirmed. Please don't pay again." }, 202);
}

const COUNTRIES = "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW";

function page(env, co, image, guessCountry) {
  const total = money(co.amount, co.currency);
  const cfgJson = JSON.stringify({
    appId: env.SQUARE_APP_ID, location: co.location, amount: (co.amount / 100).toFixed(2), currency: co.currency,
    total, countries: COUNTRIES.split(" "), country: guessCountry,
  }).replace(/</g, "\\u003c");
  return `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>${esc(co.title)} · Mysterious Archive</title>
<style>
  :root { color-scheme: light; --ink: #111; --mute: #6d6a64; --line: #e4e1da; --bg: #faf9f6; --err: #b3261e; }
  * { box-sizing: border-box; }
  html, body { margin: 0; background: var(--bg); color: var(--ink); }
  body { font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; -webkit-font-smoothing: antialiased; }
  main { max-width: 460px; margin: 0 auto; padding: 28px 16px 48px; }
  .logo { display: block; height: 46px; margin: 0 auto 26px; }
  .item { display: flex; gap: 16px; align-items: center; padding: 16px; background: #fff; border: 1px solid var(--line); border-radius: 14px; }
  .item img { width: 92px; height: 92px; object-fit: cover; border-radius: 10px; background: #f0eee9; flex: none; }
  .item h1 { font-size: 17px; font-weight: 500; margin: 0 0 6px; line-height: 1.3; }
  .price { font-size: 22px; font-weight: 600; letter-spacing: -0.01em; }
  .note { font-size: 13px; color: var(--mute); margin-top: 4px; }
  form { margin-top: 22px; }
  label { display: block; font-size: 12px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--mute); margin: 16px 0 7px; }
  input, select { width: 100%; height: 48px; padding: 0 14px; border: 1px solid var(--line); border-radius: 10px; background: #fff;
                  font-size: 16px; color: var(--ink); outline: none; -webkit-appearance: none; appearance: none; }
  select { background-image: linear-gradient(45deg, transparent 50%, #888 50%), linear-gradient(135deg, #888 50%, transparent 50%);
           background-position: calc(100% - 20px) 21px, calc(100% - 15px) 21px; background-size: 5px 5px; background-repeat: no-repeat; }
  input:focus, select:focus { border-color: #111; }
  #card { min-height: 92px; margin-top: 2px; }
  button { width: 100%; height: 54px; margin-top: 22px; border: 0; border-radius: 12px; background: #111; color: #fff;
           font-size: 16px; font-weight: 600; cursor: pointer; }
  button:disabled { opacity: 0.55; cursor: default; }
  .msg { font-size: 14px; margin-top: 14px; line-height: 1.45; min-height: 1px; }
  .msg.err { color: var(--err); }
  .secure { display: flex; gap: 7px; align-items: center; justify-content: center; font-size: 12px; color: var(--mute); margin-top: 18px; }
  .done { text-align: center; padding: 34px 16px; background: #fff; border: 1px solid var(--line); border-radius: 14px; margin-top: 22px; }
  .done h2 { font-size: 21px; font-weight: 600; margin: 12px 0 8px; }
  .done p { margin: 0 0 6px; color: var(--mute); font-size: 15px; }
  .done a { color: var(--ink); font-weight: 600; }
  .tick { width: 52px; height: 52px; border-radius: 50%; background: #111; color: #fff; display: inline-flex; align-items: center; justify-content: center; }
  .row { display: flex; gap: 10px; } .row > div { flex: 1; }
</style>
<script src="${SDK}"></script>
</head><body><main>
  <img class="logo" src="/archive-logo-script.png" alt="Mysterious Archive">
  <div class="item">
    ${image ? `<img src="${esc(image)}" alt="">` : ""}
    <div><h1>${esc(co.title)}</h1><div class="price">${esc(total)}</div>${co.lineNote ? `<div class="note">${esc(co.lineNote)}</div>` : ""}</div>
  </div>
  <form id="f" novalidate>
    <label for="name">Full name</label>
    <input id="name" autocomplete="name" required>
    <label for="email">Email for your receipt</label>
    <input id="email" type="email" autocomplete="email" inputmode="email" required>
    <label for="country">Country</label>
    <select id="country" autocomplete="country"></select>
    <label for="address">Address</label>
    <input id="address" autocomplete="street-address">
    <div class="row"><div><label for="city">City</label><input id="city" autocomplete="address-level2"></div>
    <div><label for="postal">Postal code</label><input id="postal" autocomplete="postal-code"></div></div>
    <label>Card</label>
    <div id="card"></div>
    <button id="pay" type="submit" disabled>Pay ${esc(total)}</button>
    <div id="msg" class="msg" role="status" aria-live="polite"></div>
    <div class="secure"><svg width="12" height="14" viewBox="0 0 12 14" aria-hidden="true"><path fill="currentColor" d="M6 0a3.5 3.5 0 0 0-3.5 3.5V6H2a2 2 0 0 0-2 2v4a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-.5V3.5A3.5 3.5 0 0 0 6 0Zm2 6H4V3.5a2 2 0 1 1 4 0V6Z"/></svg>Payments are processed securely by Square</div>
  </form>
  <div id="done" class="done" hidden>
    <div class="tick"><svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" d="M5 12.5l4.5 4.5L19 7.5"/></svg></div>
    <h2>Payment received</h2>
    <p id="doneline"></p>
    <p id="donemail"></p>
    <p id="donereceipt"></p>
  </div>
</main>
<script>
(function () {
  var C = ${cfgJson};
  var form = document.getElementById("f"), btn = document.getElementById("pay"), msg = document.getElementById("msg");
  var sel = document.getElementById("country"), names = null;
  try { names = new Intl.DisplayNames(["en"], { type: "region" }); } catch (e) {}
  C.countries.map(function (c) { return [c, names ? names.of(c) : c]; })
    .sort(function (a, b) { return a[1].localeCompare(b[1]); })
    .forEach(function (p) { var o = document.createElement("option"); o.value = p[0]; o.textContent = p[1]; sel.appendChild(o); });
  sel.value = C.countries.indexOf(C.country) >= 0 ? C.country : "US";

  function say(text, bad) { msg.textContent = text || ""; msg.className = "msg" + (bad ? " err" : ""); }
  function log(stage, detail) {
    try { fetch(location.pathname, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "log", stage: stage, detail: String(detail).slice(0, 600) }) }); } catch (e) {}
  }
  function uuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    var a = new Uint8Array(16); crypto.getRandomValues(a);
    return Array.prototype.map.call(a, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
  }
  function done(r) {
    form.hidden = true;
    document.getElementById("doneline").textContent = (r.title || "") + " · " + (r.amount || C.total);
    var em = document.getElementById("email").value.trim();
    document.getElementById("donemail").textContent = em ? "Your receipt is on its way to " + em + "." : "";
    if (r.receipt) {
      var a = document.createElement("a"); a.href = r.receipt; a.target = "_blank"; a.rel = "noopener"; a.textContent = "View receipt";
      document.getElementById("donereceipt").appendChild(a);
    }
    document.getElementById("done").hidden = false;
    window.scrollTo(0, 0);
  }

  var card = null, busy = false;
  (async function () {
    try {
      if (!window.Square) throw new Error("square.js did not load");
      var payments = window.Square.payments(C.appId, C.location);
      card = await payments.card({ style: { input: { fontSize: "16px" }, "input::placeholder": { color: "#9a968f" } } });
      await card.attach("#card");
      btn.disabled = false;
    } catch (e) {
      log("load", e && e.message ? e.message : e);
      say("The card form could not load. Please reload the page.", true);
    }
  })();

  async function send(body) {
    for (var i = 0; i < 6; i++) {
      var r = null;
      try {
        var res = await fetch(location.pathname, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        r = await res.json();
      } catch (e) { r = null; }
      if (r && r.state !== "pending") return r;
      say(r && r.message ? r.message : "Confirming your payment. Please keep this page open.", false);
      await new Promise(function (ok) { setTimeout(ok, 2500 + i * 1500); });
    }
    return { state: "pending", message: "Your payment is being confirmed. Please don't pay again. Your receipt will arrive by email." };
  }

  form.addEventListener("submit", async function (ev) {
    ev.preventDefault();
    if (busy || !card) return;
    var name = document.getElementById("name").value.trim(), email = document.getElementById("email").value.trim();
    if (name.length < 2) { say("Please enter your full name.", true); return; }
    if (!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(email)) { say("Please enter a valid email.", true); return; }
    busy = true; btn.disabled = true; say("Processing…", false);
    var parts = name.split(" "), given = parts.shift(), family = parts.join(" ");
    var contact = { givenName: given, familyName: family, email: email, countryCode: sel.value };
    var addr = document.getElementById("address").value.trim(), city = document.getElementById("city").value.trim(), postal = document.getElementById("postal").value.trim();
    if (addr) contact.addressLines = [addr];
    if (city) contact.city = city;
    if (postal) contact.postalCode = postal;
    var result;
    try {
      result = await card.tokenize({ amount: C.amount, currencyCode: C.currency, intent: "CHARGE", customerInitiated: true, sellerKeyedIn: false, billingContact: contact });
    } catch (e) {
      log("tokenize-throw", e && e.message ? e.message : e);
      result = { status: "Error", errors: [{ message: "The card could not be verified" }] };
    }
    if (!result || result.status !== "OK" || !result.token) {
      var why = result && result.errors && result.errors[0] && result.errors[0].message;
      log("tokenize", (result && result.status) + " " + JSON.stringify((result && result.errors) || []));
      say(why ? String(why).replace(/[.\\s]*$/, "") + ". Nothing has been charged." : "Please check your card details. Nothing has been charged.", true);
      busy = false; btn.disabled = false; return;
    }
    var r = await send({ token: result.token, idem: uuid(), name: name, email: email, country: sel.value });
    if (r.state === "paid") { done(r); return; }
    if (r.state === "pending") { say(r.message, false); return; }
    say(r.message || "The payment could not be completed. Nothing has been charged.", true);
    busy = false; btn.disabled = false;
  });
})();
</script>
</body></html>`;
}

function closedPage(text) {
  return new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow"><title>Mysterious Archive</title></head><body style="margin:0;background:#faf9f6;font-family:Helvetica Neue,Helvetica,Arial,sans-serif;color:#111;display:flex;min-height:100vh;align-items:center;justify-content:center;text-align:center;padding:24px"><div><img src="/archive-logo-script.png" alt="Mysterious Archive" style="height:46px"><p style="margin-top:22px;font-size:16px">${esc(text)}</p></div></body></html>`,
    { status: 410, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow" } });
}

export async function checkout(request, env, cfg) {
  const ready = env.SQUARE_TOKEN && env.SQUARE_APP_ID;
  if (request.method === "POST") {
    if (!ready) return json({ state: "error", message: "Please use the secure Square page.", fallback: cfg.fallback }, 503);
    return charge(request, env, cfg);
  }
  if (request.method !== "GET" && request.method !== "HEAD") return new Response(null, { status: 405, headers: { Allow: "GET, HEAD, POST" } });
  const away = () => new Response(null, { status: 302, headers: { Location: cfg.fallback, "Cache-Control": "no-store" } });
  if (!ready) return away();
  const co = await readCheckout(env, cfg);
  if (co && co.gone) return closedPage("This checkout is closed.");
  if (!co) return away();
  const ord = await ourOrder(env, cfg, co);
  const paid = (await paidOn(env, co.order)) || (ord.status === 200 && ord.json.order ? await paidOn(env, ord.json.order) : null);
  if (paid) return closedPage("This piece has been paid. Thank you.");
  const image = await imageFor(env, co);
  const guess = (request.cf && request.cf.country) || request.headers.get("CF-IPCountry") || "US";
  const html = page(env, co, image, String(guess).toUpperCase());
  return new Response(request.method === "HEAD" ? null : html, {
    status: 200,
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "strict-origin-when-cross-origin" },
  });
}

// Owner command: make a Square payment link (Alex, 24 Dec 2026: "make me a square link, you have the key").
// POST /__owner/square-link with header X-Owner-Key and JSON {amount_usd, name, note?, key}. Reads the merchant and the
// location first (rule 18) and refuses if either is not ACTIVE. `key` makes it idempotent: the same key never makes two links.
export async function ownerLink(request, env) {
  if (request.method !== "POST") return json({ error: "POST only" }, 405);
  if (!env.OWNER_KEY || request.headers.get("X-Owner-Key") !== env.OWNER_KEY) return json({ error: "forbidden" }, 403);
  const b = await request.json().catch(() => null);
  const cents = Math.round(Number(b && b.amount_usd) * 100);
  const name = String((b && b.name) || "").trim().slice(0, 120);
  const key = String((b && b.key) || "").trim().slice(0, 45);
  if (!Number.isFinite(cents) || cents < 100 || cents > 1000000 || !name || !key) return json({ error: "need amount_usd 1-10000, name, key" }, 400);
  const me = await sq(env, "GET", "/merchants/me");
  const merchant = me.json && me.json.merchant;
  if (!merchant || merchant.status !== "ACTIVE") return json({ error: "merchant not active", status: me.status, merchant_status: merchant && merchant.status, errors: me.json.errors }, 502);
  const locs = await sq(env, "GET", "/locations");
  const loc = ((locs.json && locs.json.locations) || []).find((l) => l.id === merchant.main_location_id) || ((locs.json && locs.json.locations) || []).find((l) => l.status === "ACTIVE");
  if (!loc || loc.status !== "ACTIVE") return json({ error: "no active location", locations: (locs.json.locations || []).map((l) => [l.id, l.status]) }, 502);
  const body = {
    idempotency_key: "owner-" + key,
    quick_pay: { name, price_money: { amount: cents, currency: loc.currency || "USD" }, location_id: loc.id },
    checkout_options: { accepted_payment_methods: { apple_pay: true, google_pay: true } },
  };
  if (b.note) body.payment_note = String(b.note).slice(0, 500);
  const r = await sq(env, "POST", "/online-checkout/payment-links", body);
  const l = r.json && r.json.payment_link;
  if (!l) return json({ error: "square refused", status: r.status, errors: r.json.errors }, 502);
  return json({ url: l.url, long_url: l.long_url, id: l.id, order_id: l.order_id, amount_usd: cents / 100, merchant_status: merchant.status, business: merchant.business_name, location: loc.id, location_status: loc.status, capabilities: loc.capabilities });
}
