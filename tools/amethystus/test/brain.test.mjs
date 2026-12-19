// The desks' facts and the CHIEF: Alex's hard limits are never broken, and no trade without a measured edge.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { DEFAULT_LIMITS, clampLimits, accountView, riskCheck, riskFact, sizeFor, chiefDecide, grokVote, grokFact, chartFact } from "../src/brain.js";
import { newLedger, validate, envelope } from "../src/contract.js";
import { predictPath } from "../../supercomputer/engine/src/predict.js";
import { parseOhlc, resample } from "../src/data.js";

const L0 = clampLimits({});
const view = (equity, dayStart = 5000) => ({ equity, dayStart, today: equity - dayStart, estimated: false });
const candles = resample(parseOhlc(JSON.parse(fs.readFileSync(new URL("./fixtures/ohlc-btc-1m.json", import.meta.url)))), 5);
const NOW = 1795300000000;

test("limits are clamped to Alex's numbers", () => {
  const c = clampLimits({ riskUsd: 40, officeFloor: 4000, dayStopUsd: 500 });
  assert.equal(c.riskUsd, 25); assert.equal(c.officeFloor, 4850);
  assert.equal(clampLimits({ v: 2, riskUsd: 40, dayStopUsd: 500 }).dayStopUsd, 150); assert.equal(clampLimits({ v: 2, riskUsd: 40 }).riskUsd, 25);
  assert.equal(clampLimits({ v: 2, riskUsd: 2 }).riskUsd, 10);
  assert.equal(clampLimits({ riskUsd: 15, riskMaxUsd: 15 }).riskUsd, 25, "limits saved before 2026-11-22 take the new $25");
  assert.equal(L0.maxTradesDay, 3); assert.equal(L0.posPct, 80); assert.equal(L0.trade, "all"); assert.equal(clampLimits({ v: 2, trade: ["BTC", "SOL", "GOLD"] }).trade, "all");
  assert.equal(L0.officeFloor, 4880); assert.equal(L0.dayStopUsd, 75); assert.equal(L0.propFloor, 4850); assert.equal(L0.feePerSide, 0.0004);
});

test("risk: day stop at -$50, never a stop that could reach $4,880, never two open", () => {
  assert.equal(riskCheck(L0, view(5000), 0).ok, true);
  assert.equal(riskCheck(L0, view(5000), 0).budget, 25);
  assert.match(riskCheck(L0, view(4925), 0).block, /day stop/);
  assert.equal(riskCheck(L0, view(4926), 0).ok, true);
  // a new day after losses: equity 4,888 -> only $8 above the floor: below the $10 minimum risk, blocked
  assert.match(riskCheck(L0, view(4888, 4888), 0).block, /left above/);
  assert.equal(riskCheck(L0, view(4895, 4895), 0).budget, 15, "only $15 room to the floor");
  assert.equal(riskCheck(L0, view(5000, 5000), 0).budget, 25, "Alex 2026-11-22: $25 risk per trade");
  assert.equal(riskCheck(clampLimits({ v: 2, riskUsd: 10 }), view(4895, 4895), 0).budget, 10);
  assert.equal(riskCheck(clampLimits({ riskUsd: 15 }), view(4892, 4892), 0).budget, 12, "budget shrinks to the room above the floor");
  // Alex 2026-11-22: many positions at once, up to 5, and never so many that all stops together break Kraken's $150 day
  assert.equal(riskCheck(L0, view(5000), 1).ok, true);
  assert.match(riskCheck(L0, view(5000), 5).block, /5 open, max 5/);
  assert.match(riskCheck(L0, view(4950, 5000), 4).block, /Kraken's daily loss/);
  assert.equal(clampLimits({ maxOpen: 1 }).maxOpen, 5, "limits saved with one-at-a-time move to many");
  const est = accountView(L0, newLedger(), null); assert.equal(est.equity, 5000); assert.equal(est.estimated, true);
  assert.match(riskFact(L0, est, 0).text, /^OK · today \$0\.00 \(est\.\)/);
});

test("size: the stop plus both fees costs at most the budget; leverage caps the notional", () => {
  const s = sizeFor(60000, 100, L0, 10, 5000, "BTC");
  assert.ok(Math.abs(s.risk - 10) < 1e-9);
  assert.ok(s.size * (s.dist + 60000 * 0.0004 * 2) <= 10 + 1e-9);
  const tight = sizeFor(60000, 1, L0, 10, 5000, "BTC");
  assert.ok(tight.notional <= 5000 * 10 + 1e-6, "10x cap on BTC"); assert.ok(tight.risk <= 10);
  assert.equal(sizeFor(0, 1, L0), null);
});

const base = (over = {}) => {
  const pred = predictPath(candles.slice(-200), "5m", { pUp: 0.8 });
  return { office: "RUNNING", market: "BTC/USD", base: "BTC", price: pred.from.price, pred, band: { edge: true, valid: { hit: 0.58 } },
    flow: { net: 2e6 * pred.direction, n: 3 }, news: { lean: 0 }, grok: 0, risk: riskCheck(L0, view(5000), 0), limits: L0, equity: 5000, nowMs: NOW, ...over };
};

test("CHIEF stands aside on every missing piece, and says why", () => {
  const cases = [
    [{ office: "STOPPED" }, /stopped/], [{ office: "PAUSED" }, /Alex trades by hand/], [{ pred: null }, /waiting/],
    [{ band: null }, /never tested/], [{ band: { edge: false, valid: { hit: 0.55 } } }, /no measured edge/],
    [{ risk: riskCheck(L0, view(4920), 0) }, /day stop/], [{ flow: { net: 0, n: 0 } }, /no whale/],
  ];
  for (const [o, re] of cases) { const d = chiefDecide(base(o)); assert.equal(d.side, "none"); assert.match(d.why, re); assert.deepEqual(validate(envelope("page", "decision", d), "page"), []); }
  const b = base(); assert.notEqual(b.pred.direction, 0, "fixture gives a direction");
  assert.match(chiefDecide(base({ flow: { net: -2e6 * b.pred.direction, n: 2 } })).why, /whales disagree/);
  assert.match(chiefDecide(base({ news: { lean: -b.pred.direction }, grok: -b.pred.direction })).why, /lean the other way/);
});

test("CHIEF trades only when everything agrees, inside the limits, as a valid order", () => {
  const b = base(), d = chiefDecide(b);
  assert.equal(d.side, b.pred.direction > 0 ? "buy" : "sell");
  assert.deepEqual(validate(envelope("page", "decision", d), "page"), []);
  const dist = Math.abs(d.refPrice - d.stop), loss = d.size * (dist + d.refPrice * L0.feePerSide * 2);
  assert.ok(loss <= 25 + 0.01, `loss at stop ${loss}`);
  assert.ok(5000 - loss >= L0.officeFloor);
  assert.ok(Math.abs(d.target - d.refPrice) >= dist * L0.rewardRisk - 1e-6, "target at least 2R");
  // one news vote against is outvoted by GROK for: still trades
  assert.notEqual(chiefDecide(base({ news: { lean: -b.pred.direction }, grok: b.pred.direction })).side, "none");
  // near the floor the budget shrinks; the order still never risks more than what is left
  const tight = chiefDecide(base({ risk: riskCheck(clampLimits({ riskUsd: 15 }), view(4893, 4893), 0), limits: clampLimits({ riskUsd: 15 }), equity: 4893 }));
  const tl = tight.size * (Math.abs(tight.refPrice - tight.stop) + tight.refPrice * 0.0008);
  assert.ok(tl <= 13 + 0.01 && 4893 - tl >= 4880 - 0.01);
});

test("GROK is one vote, only while fresh and for its own coin", () => {
  const call = { coin: "BTC", h5: "up", p5: 0.6, at: NOW - 60e3, note: "X is bullish" };
  assert.equal(grokVote(call, "BTC", NOW), 1); assert.equal(grokVote(call, "ETH", NOW), 0);
  assert.equal(grokVote({ ...call, at: NOW - 16 * 60e3 }, "BTC", NOW), 0);
  assert.equal(grokVote(null, "BTC", NOW), 0);
  assert.match(grokFact(call, NOW).text, /GROK \(pasted 1m ago\): BTC UP 60% · X is bullish/);
  assert.match(grokFact(null, NOW).text, /no xAI key/);
});

test("CHART fact names the fib level and the honest model state", () => {
  const p = predictPath(candles.slice(-200), "5m", { pUp: 0.7 });
  const f = chartFact("BTC/USD", p, { edge: false, valid: { hit: 0.536 } });
  assert.match(f.text, /^BTC 5m: line (up|down|flat).* · 54% sure, no edge after fees$/);
  assert.match(chartFact("GOLD", p, null).text, /model never tested here/);
});

test("size = $15 / stop distance, capped by leverage and by Kraken's Available to trade", () => {
  const L = clampLimits({});
  const s = sizeFor(3500, 2, L, 15, 5000, "GOLD"); // stop 3 away: 15 / (3 + 2.8) = 2.586 GOLD, notional $9,052 < 5x equity
  assert.ok(Math.abs(s.risk - 15) < 1e-9 && s.size > 2.5);
  const capped = sizeFor(3500, 2, L, 15, 5000, "GOLD", 1000); // Alex 2026-11-22: at most 80% of Available to trade (it already includes leverage)
  assert.ok(Math.abs(capped.notional - 800) < 1e-6 && capped.risk < 15);
});
