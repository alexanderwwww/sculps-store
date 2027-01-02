// node --test test/unit.test.mjs   — the guard (every refusal), the form-reading parsers, and the contract.
import test from "node:test";
import assert from "node:assert/strict";
import { num, qtyUnit, sideOf, parseSubmit, parsePnl, parseLossLine, parseLeverage, pageOf, pathFor, baseOfMarket, slugForMarket, parsePositions, isForbidden } from "../src/lib/parse.js";
import { checkOrder, limitsOf, coinQty, worstLoss } from "../src/lib/guard.js";
import { envelope, validate, newLedger, applyExt, EXT_TYPES } from "../../../amethystus/src/contract.js";
import { assertExecutor, METHODS } from "../../engine/src/executor/executor.js";
import { makePilot, exitPrice } from "../src/page/pilot.js";

// ---------------- parsers ----------------
test("num reads Kraken's number formats", () => {
  assert.equal(num("1,200"), 1200); assert.equal(num("$1,200.50"), 1200.5); assert.equal(num("-$14.80"), -14.8);
  assert.equal(num("−$14.80"), -14.8); assert.equal(num("≈ 0.0198 BTC"), 0.0198); assert.equal(num("+$0.601"), 0.601);
  assert.equal(num("(5.20)"), -5.2); assert.equal(num("60,011"), 60011); assert.equal(num("0.00008331"), 0.00008331);
  assert.equal(num("-"), null); assert.equal(num("N/A"), null); assert.equal(num(""), null); assert.equal(num(null), null); assert.equal(num("$72M"), 72e6);
});
test("quantity unit, side words, submit button", () => {
  assert.equal(qtyUnit("Quantity BTC"), "BTC"); assert.equal(qtyUnit("Quantity CONT."), "CONT"); assert.equal(qtyUnit("Quantity USD"), "USD"); assert.equal(qtyUnit("Quantity GOLD"), "GOLD"); assert.equal(qtyUnit("Total USD"), null);
  assert.equal(sideOf("Buy"), "buy"); assert.equal(sideOf("Long"), "buy"); assert.equal(sideOf("Sell"), "sell"); assert.equal(sideOf("Short"), "sell"); assert.equal(sideOf("Market"), null);
  assert.deepEqual(parseSubmit("Long (buy) GOLD"), { side: "buy", base: "GOLD", text: "Long (buy) GOLD", trade: true });
  assert.deepEqual(parseSubmit("Short (sell) GOLD"), { side: "sell", base: "GOLD", text: "Short (sell) GOLD", trade: true });
  assert.equal(parseSubmit("Buy BTC").side, "buy"); assert.equal(parseSubmit("Sell BTC").base, "BTC");
  assert.equal(parseSubmit("Sign up to trade").trade, false); assert.equal(parseSubmit("Log in").trade, false); assert.equal(parseSubmit("Withdraw").trade, false); assert.equal(parseSubmit("").trade, false);
});
test("Kraken's P&L, loss line, leverage", () => {
  assert.deepEqual(parsePnl(["+$0.601", "/", "-$0.601"]), { profit: 0.601, loss: 0.601 });
  assert.deepEqual(parsePnl("+$24.10 / -$12.05"), { profit: 24.1, loss: 12.05 });
  assert.deepEqual(parsePnl(["-", "/", "-"]), { profit: null, loss: null });
  assert.equal(parseLossLine("Take profit 3,540.0 Profit $24.10 Stop loss 3,500.0 Loss -$12.05"), 12.05);
  assert.equal(parseLossLine("nothing here"), null);
  assert.equal(parseLeverage("GOLD 5x"), 5); assert.equal(parseLeverage("10x"), 10); assert.equal(parseLeverage("x"), null); assert.equal(parseLeverage("500x"), null);
});
test("page kinds and market names", () => {
  assert.deepEqual(pageOf("/app/trade/btc-usd"), { kind: "spot", account: null, slug: "btc-usd", base: "BTC", quote: "USD" });
  assert.deepEqual(pageOf("/prop/account/AB12/trade/gold-usd"), { kind: "prop", account: "AB12", slug: "gold-usd", base: "GOLD", quote: "USD" });
  assert.equal(pageOf("/app/funding/withdraw").kind, "other"); assert.equal(pageOf("/prop/account/AB12/settings").kind, "other"); assert.equal(pageOf("/app/trade").kind, "other");
  assert.equal(pathFor(pageOf("/prop/account/AB12/trade/gold-usd"), "btc-usd"), "/prop/account/AB12/trade/btc-usd");
  assert.equal(pathFor(pageOf("/app/trade/btc-usd"), "sol-usd"), "/app/trade/sol-usd"); assert.equal(pathFor(pageOf("/x"), "sol-usd"), null);
  assert.equal(baseOfMarket("BTC/USD"), "BTC"); assert.equal(baseOfMarket("GOLD (PF_XAUUSD)"), "GOLD"); assert.equal(baseOfMarket("XBT/USD"), "BTC"); assert.equal(slugForMarket("SOL/USD"), "sol-usd"); assert.equal(slugForMarket("GOLD (PF_XAUUSD)"), "gold-usd");
});
test("Positions table", () => {
  const rows = [["Market", "Side", "Size", "Entry price", "Mark price", "UP&L", ""], ["GOLD", "Long", "0.85", "3,513.4", "3,520.1", "+$5.70", "Close"], ["BTC/USD", "Short", "0.02", "60,620.4", "60,500", "-$2.40", "Close"], ["", "", "", "", "", "", ""]];
  const p = parsePositions(rows);
  assert.equal(p.length, 2);
  assert.deepEqual(p[0], { symbol: "GOLD", base: "GOLD", side: "long", size: 0.85, entry: 3513.4, upnl: 5.7 });
  assert.deepEqual(p[1], { symbol: "BTC/USD", base: "BTC", side: "short", size: 0.02, entry: 60620.4, upnl: -2.4 });
  assert.deepEqual(parsePositions([["Market", "Size"], ["ETH", "-1.5"]])[0].side, "short");
  assert.deepEqual(parsePositions([["Time", "Price"], ["1", "2"]]), []);
  assert.deepEqual(parsePositions([]), []);
});
test("forbidden controls", () => {
  for (const t of ["Withdraw", "Transfer", "Deposit", "Settings", "Security", "Log out", "API key"]) assert.equal(isForbidden(t), true, t);
  assert.equal(isForbidden("Close", "/app/funding/withdraw"), true);
  for (const t of ["Long (buy) GOLD", "Market", "TP/SL", "Close", "Confirm"]) assert.equal(isForbidden(t), false, t);
});

// ---------------- the guard ----------------
const NOW = 1_800_000_000_000;
const D = () => ({ id: "d1", market: "BTC/USD", side: "buy", size: 0.04, stop: 59700, target: 60600, refPrice: 60000, why: "long · test", ts: NOW - 3000 });
const F = () => ({ page: { kind: "prop", base: "BTC" }, side: "buy", orderType: "market", qty: 0.04, qtyUnit: "BTC", price: 60000, tpsl: true, tp: 60600, sl: 59700, loss: 12, lev: 10,
  submit: { trade: true, side: "buy", base: "BTC", enabled: true, text: "Long (buy) BTC" } });
const A = () => ({ equity: 5000, available: 4000, dayStartBalance: 5000 });
const C = () => ({ state: "RUNNING", inFlightId: "d1", positions: [], nowMs: NOW, phase: "submit" });
const run = (patch = {}) => {
  const d = { ...D(), ...patch.d }, f = patch.f === null ? null : { ...F(), ...patch.f }, a = { ...A(), ...patch.a }, c = { ...C(), ...patch.c };
  return checkOrder(d, f, a, patch.L || {}, c);
};
test("guard passes the exact order inside every limit", () => {
  const g = run(); assert.deepEqual(g.reasons, []); assert.equal(g.ok, true);
  assert.ok(Math.abs(g.numbers.worst - (12 + 0.04 * 119700 * 0.0004)) < 1e-9);
  assert.equal(g.numbers.lev, 10); assert.equal(g.numbers.margin, 240);
  assert.equal(run({ f: { qtyUnit: "USD", qty: 2400 } }).ok, true, "quantity in USD is converted at the form's price");
  assert.equal(run({ f: { loss: 13.9 } }).ok, true, "Kraken's loss may already include fees");
  assert.equal(run({ c: { phase: "fill" }, f: { submit: { trade: false, text: "x" } } }).ok, true, "button only checked right before the press");
});
const refusals = [
  ["paused", { c: { state: "PAUSED" } }, /paused/],
  ["stopped", { c: { state: "STOPPED" } }, /stopped/],
  ["order without a stop", { d: { stop: 0 } }, /not valid.*stop/],
  ["order without a target", { d: { target: undefined } }, /not valid.*target/],
  ["CHIEF stands aside", { d: { side: "none" } }, /stand aside/],
  ["another order in flight", { c: { inFlightId: "d0" } }, /in flight/],
  ["a position already open on this market", { c: { positions: [{ base: "BTC" }] } }, /already holding BTC/],
  ["positions not readable", { c: { positions: null } }, /Positions table not readable/],
  ["stale order", { d: { ts: NOW - 60000 } }, /60s old/],
  ["no order form", { f: null }, /form not found/],
  ["not a trade page", { f: { page: { kind: "other", base: null } } }, /not on a Kraken trade page/],
  ["wrong market on the page", { f: { page: { kind: "prop", base: "GOLD" } } }, /page shows GOLD/],
  ["form on the wrong side", { f: { side: "sell" } }, /form side sell/],
  ["limit order type", { f: { orderType: "limit" } }, /must be market/],
  ["TP/SL off", { f: { tpsl: false } }, /TP\/SL is off/],
  ["take profit differs", { f: { tp: 60700 } }, /take profit shows 60700/],
  ["stop loss differs", { f: { sl: 59500 } }, /stop loss shows 59500/],
  ["stop loss empty", { f: { sl: null } }, /stop loss shows nothing/],
  ["no market price", { f: { price: null } }, /no market price/],
  ["quantity differs", { f: { qty: 0.05 } }, /quantity 0.05 BTC ≠ order 0.04/],
  ["quantity in contracts", { f: { qtyUnit: "CONT", qty: 4 } }, /not readable in BTC/],
  ["price moved since the decision", { f: { price: 60400, loss: 0.04 * 700 } }, /price moved 0.67%/],
  ["stop on the wrong side now", { d: { refPrice: 59750 }, f: { price: 59690 } }, /wrong side/],
  ["Kraken shows no loss", { f: { loss: null } }, /shows no loss/],
  ["button says sign up", { f: { submit: { trade: false, text: "Sign up to trade", enabled: false } } }, /button says "Sign up to trade"/],
  ["button on the other side", { f: { submit: { trade: true, side: "sell", base: "BTC", enabled: true } } }, /button says sell/],
  ["button for another market", { f: { submit: { trade: true, side: "buy", base: "GOLD", enabled: true } } }, /button says GOLD/],
  ["button disabled", { f: { submit: { trade: true, side: "buy", base: "BTC", enabled: false } } }, /disabled/],
  ["loss over $15 with fees", { d: { size: 0.05 }, f: { qty: 0.05, loss: 15 }, L: { riskMaxUsd: 15 } }, /loss at the stop \$1\d\.\d\d incl\. fees > \$15/],
  ["Kraken's loss over $15", { f: { loss: 15.2 }, L: { riskMaxUsd: 15 } }, /> \$15/],
  ["Kraken's loss disagrees with the quantity", { f: { loss: 0.6 } }, /does not match the quantity/],
  ["equity not readable", { a: { equity: null } }, /equity not readable/], // on a prop account: refused (the $150 line cannot be proven)
  ["open stops plus this one reach the $150 line", { a: { equity: 4900 }, c: { open: [{ base: "BTC", side: "long", size: 0.1, entry: 60000, stop: 60400 }], positions: [{ base: "BTC", side: "long", size: 0.1 }] } }, /all stops together/],
  ["stop would break the $4,880 floor", { a: { equity: 4893, dayStartBalance: 4900 } }, /< \$4880/],
  ["office day stop hit", { a: { equity: 5000, dayStartBalance: 5060 } }, /day stop hit/],
  ["Kraken daily loss", { a: { equity: 5000, dayStartBalance: 5005 }, L: { propDailyLossUsd: 15, dayStopUsd: 50 } }, /Kraken's daily loss/],
  ["over the market's leverage", { d: { size: 0.2, stop: 59990, target: 60100 }, f: { qty: 0.2, sl: 59990, tp: 60100, loss: 2, lev: 2 } }, /> 2x equity/],
  ["over Available to trade", { a: { available: 100 } }, /margin \$240.00 > available \$100.00/],
  ["Available to trade not readable", { a: { available: null } }, /Available to trade" not readable/],
];
// Alex 2026-11-22: "trades dont have restriction … you just need to be well positioned". Risk checks only note; positioning refuses.
const NOTES = new Set(["positions not readable", "stale order", "no market price", "price moved since the decision", "Kraken shows no loss", "loss over $15 with fees", "Kraken's loss over $15", "Kraken's loss disagrees with the quantity", "stop would break the $4,880 floor", "office day stop hit", "Kraken daily loss", "over the market's leverage", "over Available to trade", "Available to trade not readable"]);
for (const [name, patch, re] of refusals) test(NOTES.has(name) ? `guard notes but trades: ${name}` : `guard refuses: ${name}`, () => {
  const g = run(patch);
  if (NOTES.has(name) && name !== "no market price") { assert.equal(g.ok, true, `${name}: ${JSON.stringify(g.reasons)}`); assert.ok((g.numbers.notes || []).some((r) => re.test(r)), `${name}: ${JSON.stringify(g.numbers.notes)}`); return; }
  if (name === "no market price") { assert.ok((g.numbers.notes || []).some((r) => re.test(r))); return; } // the USD quantity then cannot be read: positioning decides
  assert.equal(g.ok, false, name); assert.ok(g.reasons.some((r) => re.test(r)), `${name}: ${JSON.stringify(g.reasons)}`);
});
test("many positions at once: a position on another market does not block (Alex 2026-11-22)", () => {
  const g = run({ c: { positions: [{ base: "GOLD" }, { base: "ETH" }] } }); assert.equal(g.ok, true, JSON.stringify(g.reasons));
});
test("settings can never loosen the hard limits", () => {
  const L = limitsOf({ riskMaxUsd: 50, officeFloor: 4000, propDailyLossUsd: 500, dayStopUsd: 400, maxOpen: 5 });
  assert.equal(L.riskMaxUsd, 25); assert.equal(L.officeFloor, 4850); assert.equal(L.propDailyLossUsd, 150); assert.equal(L.dayStopUsd, 150); assert.equal(L.maxOpen, 1);
  assert.equal(limitsOf({}).officeFloor, 4880);
  assert.equal(run({ d: { size: 0.05 }, f: { qty: 0.05, loss: 15 }, L: { riskMaxUsd: 100 } }).ok, true); // over $15 is a note now
});
test("coinQty and worstLoss", () => {
  assert.equal(coinQty({ qty: 0.5, qtyUnit: "GOLD", price: 3500 }, "GOLD"), 0.5);
  assert.equal(coinQty({ qty: 0.5, qtyUnit: "XBT", price: 3500 }, "BTC"), 0.5);
  assert.equal(coinQty({ qty: 1750, qtyUnit: "USD", price: 3500 }, "GOLD"), 0.5);
  assert.equal(coinQty({ qty: 3, qtyUnit: "CONT", price: 3500 }, "GOLD"), null);
  const w = worstLoss({ qty: 1, price: 100, stop: 99, feePerSide: 0.0004, shownLoss: 1.2 });
  assert.ok(Math.abs(w.fees - 0.0796) < 1e-9); assert.ok(Math.abs(w.worst - 1.2) < 1e-9, "1.20 reads as fees included");
  assert.ok(Math.abs(worstLoss({ qty: 1, price: 100, stop: 99, feePerSide: 0.0004, shownLoss: 1.0 }).worst - 1.0796) < 1e-9, "1.00 reads as fees not included");
});
test("Alex's sizing: $15 / stop distance fits the guard; one cent more risk does not", () => {
  // GOLD 5x, stop $4 away: size = 15 / (4 + fees per unit) and the guard accepts it at Kraken's shown loss
  const price = 3500, stop = 3496, perUnit = 4 + (price + stop) * 0.0004, size = +(15 / perUnit).toFixed(4);
  const d = { id: "g1", market: "GOLD (PF_XAUUSD)", side: "buy", size, stop, target: 3508, refPrice: price, why: "long", ts: NOW };
  const f = { ...F(), page: { kind: "prop", base: "GOLD" }, qty: size, qtyUnit: "GOLD", price, tp: 3508, sl: stop, loss: size * 4, lev: 5, submit: { trade: true, side: "buy", base: "GOLD", enabled: true } };
  const g = checkOrder(d, f, A(), {}, { ...C(), inFlightId: "g1" }); assert.deepEqual(g.reasons, []);
  assert.ok(g.numbers.worst <= 15 && g.numbers.worst > 14.99);
  const big = checkOrder({ ...d, size: size * 1.01 }, { ...f, qty: size * 1.01, loss: size * 1.01 * 4 }, A(), { riskMaxUsd: 15 }, { ...C(), inFlightId: "g1" });
  assert.equal(big.ok, true); assert.ok(big.numbers.notes.some((r) => /> \$15/.test(r))); // over $15 is a note now
});

// ---------------- the contract (amethystus/src/contract.js v1) ----------------
test("every message the cursor sends validates against the contract", () => {
  const msgs = [
    envelope("ext", "hello", { app: "supercomputer cursor", build: "1", cursor: "ready" }),
    envelope("ext", "hello", { app: "supercomputer cursor", build: "1", cursor: "halted" }),
    envelope("ext", "state", { state: "PAUSED", by: "esc" }), envelope("ext", "state", { state: "STOPPED", by: "widget" }),
    envelope("ext", "fill", { decisionId: "d1", orderId: "d1-fill", market: "BTC/USD", side: "buy", size: 0.04, price: 60000, fee: 0.96, ts: NOW }),
    envelope("ext", "closed", { decisionId: "d1", market: "BTC/USD", pnl: 24, fee: 0.97, ts: NOW }),
    envelope("ext", "account", { equity: 5012.4, available: 4800, ts: NOW }), envelope("ext", "account", { equity: 5012.4, dayStartBalance: 5000, ts: NOW }),
    envelope("ext", "fetched", { id: "f1", ok: false, status: 403, body: "" }),
    envelope("ext", "error", { message: "cursor refused buy BTC/USD (d1): TP/SL is off" }),
  ];
  for (const m of msgs) assert.deepEqual(validate(m, "ext"), [], `${m.type} ${JSON.stringify(m.payload)}`);
  assert.ok(msgs.every((m) => EXT_TYPES.includes(m.type)));
  assert.notDeepEqual(validate(envelope("ext", "hello", { app: "x", cursor: "maybe" }), "ext"), []);
  assert.notDeepEqual(validate(envelope("ext", "fill", { decisionId: "d1", orderId: "o", market: "BTC/USD", side: "long", size: 1, price: 1, fee: 0, ts: 1 }), "ext"), [], "side must be buy|sell");
});
test("the office's decisions validate, and an order without stop or target is rejected", () => {
  assert.deepEqual(validate(envelope("page", "decision", D()), "page"), []);
  assert.deepEqual(validate(envelope("page", "decision", { id: "d2", market: "BTC/USD", side: "none", size: 0, stop: 0, target: 0, refPrice: 60000, why: "stand aside", ts: NOW }), "page"), []);
  assert.notDeepEqual(validate(envelope("page", "decision", { ...D(), stop: 60100 }), "page"), [], "buy with stop above price");
});
test("the widget's ledger: fill + closed through applyExt, counted once", () => {
  let L = newLedger();
  const fill = envelope("ext", "fill", { decisionId: "d1", orderId: "o", market: "BTC/USD", side: "buy", size: 0.04, price: 60000, fee: 0.96, ts: NOW });
  const closed = envelope("ext", "closed", { decisionId: "d1", market: "BTC/USD", pnl: 24, fee: 0.97, ts: NOW });
  L = applyExt(applyExt(applyExt(L, fill), fill), closed);
  assert.equal(L.fills, 1); assert.equal(L.wins, 1); assert.ok(Math.abs(L.fees - 1.93) < 1e-9); assert.ok(Math.abs(L.net - 22.07) < 1e-9);
});
test("the pilot is a complete executor (engine interface)", () => {
  const stubDoc = { querySelector: () => null, querySelectorAll: () => [] };
  const p = makePilot({ ui: {}, send: () => {}, store: {}, loc: { pathname: "/app/trade/btc-usd" }, doc: stubDoc });
  assert.equal(assertExecutor(p), p); assert.deepEqual(METHODS.filter((m) => typeof p[m] !== "function"), []);
  assert.equal(p.symbolFor("SOL"), "sol-usd"); assert.equal(p.symbolFor("GOLD"), "gold-usd");
  assert.equal(p.state, "STOPPED"); assert.equal(p.isHalted(), true);
});
test("exit price estimate for a closed position", () => {
  const L = { side: "long", entry: 100, stop: 98, target: 104 };
  assert.equal(exitPrice(L, 104.3), 104); assert.equal(exitPrice(L, 103.95), 104); assert.equal(exitPrice(L, 97.5), 98); assert.equal(exitPrice(L, 101), 101);
  const S = { side: "short", entry: 100, stop: 102, target: 96 };
  assert.equal(exitPrice(S, 95), 96); assert.equal(exitPrice(S, 102.4), 102); assert.equal(exitPrice(S, 99), 99);
});

// whale signals (Ninja + Tier wallets) on the Kraken page: plain words for Hyperliquid fill directions
import { verb, headline, details } from "../src/page/signals.js";
test("signals: fills read as plain words and the square shows the exact size", () => {
  assert.equal(verb("Open Short").word, "SHORT"); assert.equal(verb("Close Short").word, "CLOSED SHORT");
  assert.equal(verb("Open Long").side, "long"); assert.equal(verb("Long > Short").word, "FLIP SHORT");
  const s = { name: "Ninja", dir: "Open Short", coin: "BTC", sz: 1400, px: 60947.14, usd: 85326000, at: Date.UTC(2026, 10, 22, 12, 30), pnl: 0, now: { coin: "BTC", side: "short", sz: 1000, entry: 60928, liq: 70086, usd: 60900000 } };
  assert.equal(headline(s), "Ninja SHORT 1,400 BTC @ 60,947");
  const d = Object.fromEntries(details(s));
  assert.equal(d.Size, "1,400 BTC"); assert.equal(d.Value, "$85.3M"); assert.equal(d.Time, "14:30 Athens"); assert.equal(d["Wiped out at"], "70,086");
  const c = Object.fromEntries(details({ ...s, dir: "Close Short", sz: 587, pnl: 36000 })); assert.equal(c["Closed PnL"], "+$36K");
});
test("an old tracked position that is not on the page does not count toward the $150 line", () => {
  const g = run({ a: { equity: 4990 }, c: { open: [{ base: "ETH", side: "short", size: 50, entry: 1700, stop: 1800 }], positions: [] } });
  assert.ok(!g.reasons.some((r) => /all stops together/.test(r)), JSON.stringify(g.reasons));
});
test("Claude's own trade fields (agent, dry) pass the contract", () => {
  const g = run({ d: { agent: true, dry: true, pct: 0 } }); assert.deepEqual(g.reasons, []);
});
