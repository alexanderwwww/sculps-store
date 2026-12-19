import worker from "./worker.mjs";
import { makeSquare } from "./mock.mjs";
const realLog = console.log; const logs = []; console.log = (...a) => logs.push(a.join(" "));
const ENV = { GATE_HOST: "mysteriousarchive.com", GATE_CODE: "499259", SQUARE_TOKEN: "TESTTOKEN", SQUARE_APP_ID: "sq0idp-test",
  SHOP: { fetch: async (r) => new Response("shop:" + new URL(r.url).pathname, { status: 200 }) } };
const BASE = "https://mysteriousarchive.com";
let ok = 0, bad = 0;
function check(name, cond, extra = "") { if (cond) ok++; else { bad++; realLog("FAIL", name, extra); } }
async function call(path, init = {}, env = ENV) { const r = await worker.fetch(new Request(BASE + path, init), env); const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch {} return { r, t, j }; }
const good = (idem = "11111111-2222-3333-4444-555555555555") => ({ token: "cnon:card-ok", idem, name: "Kim Minjun", email: "kim@example.com", country: "KR", amount: 1 });
async function pay(sq, body, env = ENV) { globalThis.fetch = sq.fetch; return call("/pay/cocktail-ring", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }, env); }

// 1 render
let sq = makeSquare(); globalThis.fetch = sq.fetch;
let x = await call("/pay/cocktail-ring");
check("render 200", x.r.status === 200, x.r.status);
check("render price", x.t.includes("$2,000.00") && x.t.includes("Cocktail Ring 22K Gold") && x.t.includes("Partial payment") && x.t.includes("web.squarecdn.com/v1/square.js") && x.t.includes("sq0idp-test") && x.t.includes("LHHPJDT56SA9Z"));
check("render no-store", x.r.headers.get("Cache-Control") === "no-store");
x = await call("/pay/cocktail-ring/"); check("trailing slash", x.r.status === 200);
x = await call("/PAY/Cocktail-Ring"); check("case", x.r.status === 200);
// 2 success, amount from Square not browser
sq = makeSquare(); x = await pay(sq, good());
check("success paid", x.j && x.j.state === "paid" && x.j.receipt.includes("receipt"), x.t);
check("charged 200000", sq.lastPayBody.amount_money.amount === 200000 && sq.lastPayBody.note === "Partial payment" && sq.lastPayBody.buyer_email_address === "kim@example.com" && sq.lastPayBody.autocomplete === true);
check("one payment", sq.payCount() === 1);
// 3 double submit same idem -> no second CreatePayment
x = await pay(sq, good()); check("double same idem paid", x.j.state === "paid"); check("double no second charge", sq.payCount() === 1, sq.payCount());
// 4 second try with new idem after paid -> paid, no charge
x = await pay(sq, good("99999999-2222-3333-4444-555555555555")); check("new idem after paid -> no charge", x.j.state === "paid" && sq.payCount() === 1);
x = await call("/pay/cocktail-ring"); check("page after paid shows paid", x.r.status === 410 && x.t.includes("has been paid"));
// 5 decline
sq = makeSquare({ decline: "CARD_DECLINED" }); x = await pay(sq, good());
check("decline", x.j.state === "declined" && /declined. Nothing has been charged/.test(x.j.message), x.t);
check("decline logged with card", logs.some((l) => l.includes("pay-attempt") && l.includes("CARD_DECLINED") && l.includes("\"country\":\"KR\"")));
sq.mode.decline = "INSUFFICIENT_FUNDS"; x = await pay(sq, good("aaaaaaaa-2222-3333-4444-555555555555")); check("insufficient", /insufficient funds/.test(x.j.message));
sq.mode.decline = "CVV_FAILURE"; x = await pay(sq, good("bbbbbbbb-2222-3333-4444-555555555555")); check("cvv", /security code/.test(x.j.message));
sq.mode.decline = null; x = await pay(sq, good("cccccccc-2222-3333-4444-555555555555")); check("after declines then good card", x.j.state === "paid");
// 6 500 then ok (Square did not create) -> retry same key -> paid, one payment
sq = makeSquare({ fail500: 1 }); x = await pay(sq, good()); check("500 then ok", x.j.state === "paid" && Object.keys(sq.payKeys).length === 1, x.t);
// 7 500 but created -> retry returns same payment
sq = makeSquare({ fail500: 1, createdBefore500: true }); x = await pay(sq, good()); check("500 created -> same payment", x.j.state === "paid" && Object.keys(sq.payKeys).length === 1 && Object.keys(sq.payments).length === 2, JSON.stringify(Object.keys(sq.payments)));
// 8 500 twice -> pending; re-send -> paid; only one payment exists
sq = makeSquare({ fail500: 2, createdBefore500: true }); x = await pay(sq, good()); check("500x2 pending", x.j.state === "pending" && x.r.status === 202, x.t);
x = await pay(sq, good()); check("resend after pending -> paid", x.j.state === "paid"); check("still one real payment", Object.keys(sq.payKeys).length === 1);
// 9 network throw then ok
sq = makeSquare({ throwFirst: true }); x = await pay(sq, good()); check("network throw retry", x.j.state === "paid", x.t);
// 10 link already paid via square.link
sq = makeSquare({ linkPaid: true }); x = await pay(sq, good()); check("link paid -> no charge", x.j.state === "paid" && sq.payCount() === 0, x.t);
// 11 total mismatch -> no charge
sq = makeSquare({ tamperTotal: true }); x = await pay(sq, good()); check("mismatch refused", x.r.status === 409 && sq.payCount() === 0, x.t);
// 12 link gone
sq = makeSquare({ linkGone: true }); x = await pay(sq, good()); check("gone post", x.r.status === 410 && sq.payCount() === 0);
globalThis.fetch = sq.fetch; x = await call("/pay/cocktail-ring"); check("gone page", x.r.status === 410 && x.t.includes("closed"));
// 13 bad inputs -> no Square calls
sq = makeSquare();
for (const [nm, b] of [["no token", { ...good(), token: "" }], ["bad idem", { ...good(), idem: "x" }], ["no name", { ...good(), name: "" }], ["bad email", { ...good(), email: "nope" }], ["bad country", { ...good(), country: "Korea" }]]) {
  x = await pay(sq, b); check(nm, x.r.status === 400, x.t);
}
globalThis.fetch = sq.fetch; x = await call("/pay/cocktail-ring", { method: "POST", body: "not json" }); check("not json", x.r.status === 400);
x = await call("/pay/cocktail-ring", { method: "POST", body: "x".repeat(9000) }); check("too big", x.r.status === 413);
check("bad inputs made no Square calls", sq.calls.length === 0, sq.calls.join(","));
x = await call("/pay/cocktail-ring", { method: "PUT" }); check("PUT 405", x.r.status === 405);
// 14 no token -> fallback
x = await call("/pay/cocktail-ring", {}, { ...ENV, SQUARE_TOKEN: "" }); check("no secret -> fallback", x.r.status === 302 && x.r.headers.get("Location") === "https://square.link/u/WxwGOC99");
// 15 throttle
sq = makeSquare({ decline: "CARD_DECLINED" });
for (let i = 0; i < 6; i++) await pay(sq, good(`dddddddd-2222-3333-4444-55555555555${i}`));
const before = sq.payCount(); x = await pay(sq, good("eeeeeeee-2222-3333-4444-555555555555"));
check("throttle", x.j.state === "paused" && sq.payCount() === before, x.t);
// 16 client log endpoint
x = await pay(sq, { action: "log", stage: "tokenize", detail: "Error x" }); check("log ok", x.j.ok === true && logs.some((l) => l.includes("pay-client")));
// 17 gate untouched
globalThis.fetch = sq.fetch;
x = await call("/"); check("home locked", x.t.includes("Private access"));
x = await call("/archive"); check("archive locked", x.t.includes("Private access"));
x = await call("/media/a.webp"); check("media pass", x.t === "shop:/media/a.webp");
x = await call("/archive-logo-script.png"); check("logo pass", x.t === "shop:/archive-logo-script.png");
x = await call("/pay/other"); check("other pay locked", x.t.includes("Private access"));
const w = await worker.fetch(new Request("http://mysteriousarchive.com/pay/cocktail-ring"), ENV); check("http->https", w.status === 301);
const g = await worker.fetch(new Request(BASE + "/__gate", { method: "POST", body: new URLSearchParams({ code: "499259", next: "/archive" }) }), ENV); check("gate code", g.status === 303 && (g.headers.get("Set-Cookie") || "").includes("ma_gate="));
realLog(`passed ${ok}, failed ${bad}`);
