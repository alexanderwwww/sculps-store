// Causality and bench tests for the smart-money rules (lab.js, smartMoney.js, smartWallets.js).
// The look-ahead test drives each generator on real cached bars: every signal found on the full data must also be found
// when the data stops at that signal's fill time (bars after it removed, rows not yet published removed).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as L from "../src/strategy/lab.js";
import * as SM from "../src/strategy/smartMoney.js";

const cache = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../.cache");
const have = fs.existsSync(path.join(cache, "bn-BTC-1m.json"));

function synth(n = 3000, seed = 3) { const r = L.rng(seed), b = []; let p = 100;
  for (let i = 0; i < n; i++) { const o = p, c = o * (1 + (r() - 0.5) * 0.004); b.push({ t: 1780000000 + i * 60, o, h: Math.max(o, c) * 1.0005, l: Math.min(o, c) * 0.9995, c, v: 1, tb: r() }); p = c; }
  return b; }

test("bracket: stop, target and fees on a hand-made path", () => {
  const b = synth(400); const ctx = L.market(b); const t = b[200].t;
  const tr = L.trade(ctx, t, 1, { riskPct: 0.01, rr: 2, maxHoldMin: 60 });
  assert.ok(tr); assert.equal(tr.entry, b[200].o); assert.ok(Math.abs(tr.stop - tr.entry * 0.99) < 1e-9);
  assert.ok(["stop", "target", "time"].includes(tr.why)); assert.ok(tr.exitT <= t + 3600);
  assert.ok(Math.abs(tr.feeR - 0.0004 * (tr.entry + tr.exit) / tr.risk) < 1e-12);
  // $ at $25 risk: a full stop loses $25 including both fees (when the leverage cap does not bind)
  const loss = L.usd({ market: "BTC", riskPct: 0.01, netR: -1 - 0.0008 / 0.01 });
  assert.ok(Math.abs(loss + 25) < 1e-6, String(loss));
});

test("replay: one position at a time, 3 a day, day stop", () => {
  const mk = (h, r) => ({ market: "BTC", entryT: 1780012800 + h * 3600, exitT: 1780012800 + h * 3600 + 1800, riskPct: 0.01, netR: r });
  const r = L.replay([mk(0, -1.08), mk(0.2, 2), mk(1, -1.08), mk(2, -1.08), mk(3, 2), mk(4, 2)]);
  assert.equal(r.taken, 3); // second overlaps the first; after 3 losers (-$75) the day is over
  assert.ok(r.pnlUsd <= -74.9);
});

test("rolling z excludes the current sample (synthetic jump)", () => {
  const b = synth(20000, 5); b[15000].v = 50; b[15000].tb = 50; b[15000].c = b[15000].o * 1.01; b[15000].h = b[15000].c;
  const s = SM.flowSignals(L.market(b), null, { src: "taker", w: 5, th: 3, mode: "follow" });
  assert.ok(s.some((x) => x.t === b[15000].t + 60 && x.dir === 1), "the imbalance minute fires at its close");
});

const cut = (ctx, T) => L.market(ctx.b1.filter((b) => b.t <= T)); // the fill bar exists (its open is the fill), nothing after it
test("no look-ahead: every generator's signal survives cutting the data at its fill time", { skip: !have && "no cached bars" }, () => {
  const b1 = JSON.parse(fs.readFileSync(path.join(cache, "bn-BTC-1m.json"), "utf8")).slice(0, 60 * 24 * 40);
  const ctx = L.market(b1), T1 = b1[b1.length - 1].t;
  const met = fs.existsSync(path.join(cache, "bn-BTC-metrics.json")) ? JSON.parse(fs.readFileSync(path.join(cache, "bn-BTC-metrics.json"), "utf8")).filter((r) => r.t + 360 <= T1) : null;
  const fun = fs.existsSync(path.join(cache, "kf-funding-BTC.json")) ? JSON.parse(fs.readFileSync(path.join(cache, "kf-funding-BTC.json"), "utf8")).rates.map((r) => ({ t: Date.parse(r.timestamp) / 1000, rate: r.relativeFundingRate })).filter((r) => r.t <= T1) : null;
  const gens = {
    sweep: (c) => SM.sweepSignals(c, { level: "all", reclaim: 3 }),
    fvg: (c) => SM.fvgSignals(c, { tf: 5, disp: 1, trend: "ema" }),
    bos: (c) => SM.bosSignals(c, { tf: 15, k: 2, stop: "swing" }),
    taker: (c) => SM.flowSignals(c, null, { src: "taker", w: 15, th: 2, mode: "follow" }),
    ...(met ? { oi: (c, T) => SM.oiSignals(c, met.filter((r) => r.t + 360 <= T), { w: 12, th: 2, mode: "unwind-fade" }), top: (c, T) => SM.topTraderSignals(c, met.filter((r) => r.t + 360 <= T), { w: 12, th: 2, div: false, mode: "follow" }) } : {}),
    ...(fun ? { funding: (c, T) => SM.fundingSignals(c, fun.filter((r) => r.t + 60 <= T), { th: 2, mode: "contra" }) } : {}),
  };
  for (const [name, g] of Object.entries(gens)) {
    const all = g(ctx, T1).filter((s) => s.t > b1[0].t + 15 * 86400); // after the 7-day z warm-up of the cut copy
    assert.ok(all.length > 0, `${name}: no signals to test`);
    const pick = all.filter((_, i) => i % Math.max(1, Math.floor(all.length / 6)) === 0).slice(0, 6);
    for (const s of pick) {
      const c = cut(ctx, s.t), again = g(c, s.t);
      assert.ok(again.some((x) => x.t === s.t && x.dir === s.dir), `${name}: signal at ${new Date(s.t * 1000).toISOString()} needs data after its fill time`);
    }
  }
});

import * as SW from "../src/strategy/smartWallets.js";
const F = (t, side, sz, sp, px = 100, coin = "BTC") => ({ coin, px: String(px), sz: String(sz), side, time: t * 1000, startPosition: String(sp), closedPnl: "0", fee: "0.1" });
test("smart wallets: opens, adds, partial closes, flips and exits", () => {
  const fills = [F(1000, "B", 1, 0), F(1030, "B", 2, 1), F(1100, "A", 1, 3), F(2000, "A", 2, 2), // long 0->1->3->2->0
    F(3000, "A", 1, 0, 101), F(3500, "B", 3, -1, 99), F(4000, "A", 2, 2), F(5000, "B", 1, 0, 100, "@107")]; // short, flip to long, close; spot ignored
  const ev = SW.positionEvents(fills, 60);
  assert.equal(ev.length, 3);
  assert.deepEqual(ev.map((e) => [e.t, e.dir, e.kind, e.exitT]), [[1000, 1, "open", 2000], [3000, -1, "open", 3500], [3500, 1, "flip", 4000]]);
  assert.equal(ev[0].usdIn, 300); // 1 + 2 BTC bought at 100 within the 60 s delay
});
test("smart wallets: consensus needs a second wallet on the same side and market", () => {
  const e = (w, t, dir, market = "BTC") => ({ wallet: w, t, dir, market });
  const c = SW.consensus([e("a", 0, 1), e("a", 100, 1), e("b", 200, -1), e("b", 1000, 1), e("c", 3000, 1), e("c", 4700, 1), e("d", 4800, 1), e("e", 4900, 1, "ETH")], 2, 60);
  assert.deepEqual(c.map((x) => [x.t, x.wallets.sort().join("")]), [[1000, "ab"], [4800, "cd"]]); // c@3000 has b within 60 min but falls in the cooldown after 1000
});
test("smart wallets: decide enters right after the delay, then waits", () => {
  const choice = { variant: { delaySec: 60, minUsd: 0, k: 1, exit: { stopAtr: 1.5, rr: 2, maxHoldMin: 240 } }, wallets: [{ address: "0xabc", oos: { trades: 9, winRate: 0.55 } }] };
  const fills = { "0xabc": [F(10000, "A", 2, 0, 100, "SOL")], "0xother": [F(10000, "B", 2, 0)] };
  const d = SW.decide({ fills, nowSec: 10090 }, choice);
  assert.equal(d.action, "enter"); assert.equal(d.side, "sell"); assert.equal(d.market, "SOL"); assert.equal(d.confidence, 0.55);
  assert.equal(SW.decide({ fills, nowSec: 10030 }, choice).action, "wait");   // before the delay
  assert.equal(SW.decide({ fills, nowSec: 10400 }, choice).action, "wait");   // too late
  assert.equal(SW.decide({ fills, nowSec: 10090 }, { variant: null }).action, "stand-aside");
});
test("gold session follows CME hours in New York time (DST-correct)", () => {
  const u = (s) => Date.parse(s) / 1000;
  assert.equal(L.goldSession(u("2026-11-13T15:00:00Z")), true);   // Fri 10:00 NY
  assert.equal(L.goldSession(u("2026-11-13T22:30:00Z")), false);  // Fri 17:30 NY
  assert.equal(L.goldSession(u("2026-11-14T12:00:00Z")), false);  // Sat
  assert.equal(L.goldSession(u("2026-11-15T22:30:00Z")), false);  // Sun 17:30 NY
  assert.equal(L.goldSession(u("2026-11-15T23:30:00Z")), true);   // Sun 18:30 NY (winter, UTC-5)
  assert.equal(L.goldSession(u("2026-07-12T22:30:00Z")), true);   // Sun 18:30 NY (summer, UTC-4)
  assert.equal(L.goldSession(u("2026-11-17T22:30:00Z")), false);  // Tue 17:30 NY daily break
});

import * as OR from "../src/strategy/orbRetest.js";
test("orb retest: decide() fires on exactly the backtest's fill minutes (live = backtest)", { skip: !have && "no cached bars" }, () => {
  const b1 = JSON.parse(fs.readFileSync(path.join(cache, "bn-BTC-1m.json"), "utf8")).slice(0, 60 * 24 * 60);
  const ctx = L.market(b1, "BTC"), v = { brk: "1m", stop: "wick", rr: 3 }, choice = { variant: OR.variantId(v), markets: ["BTC"] };
  const { trades } = OR.backtest(ctx, v); assert.ok(trades.length >= 5, "need some trades");
  for (const t of trades.slice(0, 6)) {
    const d = OR.decide({ bars: b1.filter((b) => b.t < t.entryT), nowSec: t.entryT + 5, market: "BTC" }, choice);
    assert.equal(d.action, "enter", `${new Date(t.entryT * 1000).toISOString()}: ${d.reason}`);
    assert.equal(d.side, t.dir > 0 ? "buy" : "sell");
    assert.ok(Math.abs(d.stopPrice - t.stop) < 1e-9);
    const before = OR.decide({ bars: b1.filter((b) => b.t < t.entryT - 60), nowSec: t.entryT - 55, market: "BTC" }, choice);
    assert.notEqual(before.action, "enter");
  }
  assert.equal(OR.decide({ bars: b1, market: "BTC" }, { variant: null }).action, "stand-aside");
});
