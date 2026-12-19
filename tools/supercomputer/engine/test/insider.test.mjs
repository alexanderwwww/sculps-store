// Drives the insider-wallet event study on synthetic prices and wallets (no network). node --test test/insider.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import * as I from "../src/strategy/insiderWallets.js";

const D = 86400, T0 = Date.UTC(2026, 0, 1) / 1000, JUMP = T0 + 20 * D + 12 * 3600;
// 40 days of 5m bars at 100; at JUMP the price steps to 105 and stays there.
function flatWithJump(jumpPct = 0.05) {
  const bars = []; for (let t = T0; t < T0 + 40 * D; t += 300) { const p = t >= JUMP ? 100 * (1 + jumpPct) : 100; bars.push([t, p, p]); }
  return I.series(bars, 300);
}
const W = { id: "w", address: "0xabc" };
const fill = (tSec, side, sz, sp, px = 100, coin = "BTC") => ({ coin, px, sz, side, t: tSec * 1000, sp });

test("a buy 2 h before a +5% step scores ~+5% at 4 h and 24 h; the random baseline is near zero", () => {
  const s = flatWithJump(), ev = I.fillEvents(W, [fill(JUMP - 2 * 3600, "B", 30000, 0)], () => true, 1e6);
  assert.equal(ev.length, 1); assert.equal(ev[0].dir, 1); assert.equal(ev[0].kind, "add"); assert.equal(ev[0].t, JUMP - 2 * 3600 + 60);
  const [e] = I.score(ev, () => s);
  assert.equal(e.r[0], 0); // 1 h later: still before the step
  assert.ok(Math.abs(e.r[1] - 0.05) < 1e-9 && Math.abs(e.r[2] - 0.05) < 1e-9);
  assert.ok(e.base[1] < 0.01, `baseline 4h ${e.base[1]}`); // only random times within 4 h before the step see it
});

test("no look-ahead: the same buy seen AFTER the step gets nothing", () => {
  const s = flatWithJump(), ev = I.fillEvents(W, [fill(JUMP + 3600, "B", 30000, 0, 105)], () => true, 1e6);
  const [e] = I.score(ev, () => s);
  assert.deepEqual(e.r, [0, 0, 0]); assert.ok(Math.abs(e.pre - 0.05) < 1e-9); // the move is in the pre-event window instead
});

test("fills: bursts split on a 30-min gap, the count restarts after each event, shorts are down, closes are cuts", () => {
  const t = JUMP - 10 * D;
  const fills = [
    fill(t, "A", 6000, 0), fill(t + 60, "A", 6000, -6000),          // -12,000 BTC x $100 = $1.2M short -> one event at the 2nd fill
    fill(t + 120, "A", 2000, -12000),                                  // +$0.2M more: below a fresh $1M, no event
    fill(t + 40 * 60, "B", 12000, -14000),                             // 40 min later = new burst: buys back $1.2M -> a cut
  ];
  const ev = I.fillEvents(W, fills, () => true, 1e6);
  assert.equal(ev.length, 2);
  assert.equal(ev[0].dir, -1); assert.equal(ev[0].kind, "add"); assert.equal(ev[0].t, t + 60 + 60);
  assert.equal(ev[1].dir, 1); assert.equal(ev[1].kind, "cut");
});

test("daily positions: the day's average is known at the next 00:00 UTC; hourly rows weigh 1/24", () => {
  const d0 = T0 + 5 * D, funding = [
    { t: (d0 + D) * 1000, coin: "BTC", szi: 20000, n: 12 },                                        // day 1: 20,000 for 12 h = avg 10,000
    ...Array.from({ length: 24 }, (_, h) => ({ t: (d0 + 2 * D + h * 3600) * 1000, coin: "BTC", szi: 10000, n: null })), // day 2: hourly, avg 10,000
  ];
  const s = flatWithJump(), ev = I.dailyEvents(W, funding, () => true, (c, t) => I.closeBefore(s, t), 5e5);
  // day 1 opens +10,000 ($1M), day 2 is flat (no event), day 3 the position is gone (-$1M, a cut)
  assert.equal(ev.length, 2);
  assert.equal(ev[0].t, d0 + 2 * D); assert.equal(ev[0].dir, 1); assert.equal(ev[0].kind, "add"); assert.ok(Math.abs(ev[0].usd - 1e6) < 1);
  assert.equal(ev[1].t, d0 + 4 * D); assert.equal(ev[1].dir, -1); assert.equal(ev[1].kind, "cut");
});

test("transfers: inflow is up, outflow down, a token the filter rejects is ignored, same-direction transfers within 1 h add up", () => {
  const a = W.address, tx = (t, from, to, units, c = "weth") => ({ t, c, sym: "WETH", dec: 18, v: (BigInt(units) * 10n ** 18n).toString(), from, to });
  const t = JUMP - 5 * D, xs = [tx(t, "0xcex", a, 6000), tx(t + 600, "0xcex", a, 6000), tx(t + 9000, a, "0xcex", 20000), tx(t + 9100, "0xspam", a, 1e9, "spam")];
  const ev = I.transferEvents(W, xs, (x) => (x.c === "weth" ? "ETHUSDT" : null), () => 100, 1e6);
  assert.equal(ev.length, 2);
  assert.equal(ev[0].dir, 1); assert.equal(ev[0].t, t + 600 + 60); assert.ok(Math.abs(ev[0].usd - 1.2e6) < 1);
  assert.equal(ev[1].dir, -1); assert.equal(ev[1].kind, "out");
});

test("independent events: one per market per 24 h; verdict needs t >= 3 on >= 30 and both halves positive", () => {
  const ev = [0, 3600, 2 * D, 2 * D + 100].map((x) => ({ coin: "BTC", t: T0 + x })).concat([{ coin: "ETH", t: T0 + 10 }]);
  assert.equal(I.independent(ev).length, 3);
  const mk = (n, f) => Array.from({ length: n }, (_, i) => ({ coin: "BTC", t: T0 + i * 2 * D, r: [f(i), f(i), f(i)], base: [0, 0, 0], baseHit: [0.5, 0.5, 0.5], pre: 0 }));
  assert.equal(I.verdict(I.summarize(mk(40, (i) => 0.01 + (i % 3) * 0.002))), "EDGE");
  assert.equal(I.verdict(I.summarize(mk(40, (i) => (i % 2 ? 0.01 : -0.01)))), "NONE");
  assert.equal(I.verdict(I.summarize(mk(10, () => 0.01))), "TOO FEW");
});
