import { test } from "node:test";
import assert from "node:assert/strict";
import { zoneToUtc, nyToUtc, VARIANTS, scanAnchor, simulate, index, aggregate, backtest, randomBaseline, stats, decide, anchorsFor } from "../src/strategy/firstCandle.js";

const iso = (t) => new Date(t * 1000).toISOString().slice(0, 16);
test("session opens follow each zone's DST", () => {
  assert.equal(iso(nyToUtc("2026-07-01", "09:30")), "2026-07-01T13:30"); // EDT
  assert.equal(iso(nyToUtc("2026-12-01", "09:30")), "2026-12-01T14:30"); // EST
  assert.equal(iso(nyToUtc("2026-03-09", "09:30")), "2026-03-09T13:30"); // day after US switch (8 Mar 2026)
  assert.equal(iso(nyToUtc("2026-03-06", "09:30")), "2026-03-06T14:30");
  assert.equal(iso(zoneToUtc("2026-07-01", "08:00", "Europe/London")), "2026-07-01T07:00");
  assert.equal(iso(zoneToUtc("2026-12-01", "08:00", "Europe/London")), "2026-12-01T08:00");
  assert.equal(iso(zoneToUtc("2026-07-01", "09:00", "Asia/Tokyo")), "2026-07-01T00:00");
  // between the US and UK switches (US 8 Mar, UK 29 Mar 2026) NY opens one hour earlier relative to London
  assert.equal((nyToUtc("2026-03-16", "09:30") - zoneToUtc("2026-03-16", "08:00", "Europe/London")) / 3600, 5.5); // 6.5 h the rest of the winter
  assert.equal(VARIANTS.sessions.anchors("2026-07-01").length, 3); assert.equal(VARIANTS.hourly.anchors("2026-07-01").length, 24);
});

// A day built bar by bar: flat until 9:30 NY, anchor 100..102, then a break up with a gap, a retest, an engulfing candle.
function day(ymd = "2026-07-01") {
  const s = nyToUtc(ymd, "09:30"), bars = [];
  const add = (t, o, h, l, c, v = 1) => bars.push({ t, o, h, l, c, v });
  for (let k = -30; k < 0; k++) add(s + k * 60, 101, 101.2, 100.8, 101);
  add(s, 101, 102, 100, 101.5); for (let k = 1; k < 5; k++) add(s + k * 60, 101.5, 101.8, 100.5, 101);
  let t = s + 300;
  add(t, 101, 101.9, 100.9, 101.8); t += 60;       // c1: closes inside, high 101.9
  add(t, 101.8, 103.5, 101.7, 103.4); t += 60;     // c2: closes above 102
  add(t, 103.4, 104, 102.5, 103.9); t += 60;       // c3: low 102.5 > c1 high 101.9 -> gap 101.9..102.5
  add(t, 103.9, 103.95, 102.4, 102.6); t += 60;    // retest: low 102.4 in the gap, bearish
  add(t, 102.55, 103.2, 102.3, 103.1); t += 60;    // engulfing bull: opens <= prev close 102.6, closes >= prev open 103.9? no
  add(t, 103.1, 103.15, 102.35, 102.45); t += 60;  // bearish
  add(t, 102.4, 103.3, 102.3, 103.2); t += 60;     // engulfs: open 102.4 <= 102.45, close 103.2 >= 103.1 -> SIGNAL, swing low 102.3
  const sig = t;
  for (let k = 0; k < 400; k++) { const p = 103.2 + k * 0.02; add(t, p, p + 0.05, p - 0.03, p + 0.02); t += 60; }
  return { bars, s, sig };
}
test("scanAnchor: levels, FVG break, retest, engulfing -> signal with stop at the retest swing", () => {
  const { bars, sig } = day(), [a] = VARIANTS.nyOpen.anchors("2026-07-01");
  const st = scanAnchor(bars, index(bars), a);
  assert.deepEqual(st.levels, { high: 102, low: 100 });
  assert.equal(st.stage, "signal"); assert.equal(st.signal.dir, 1); assert.equal(st.signal.stop, 102.3); assert.equal(st.signal.closeT, sig);
  assert.equal(st.setup.gapLow, 101.9); assert.equal(st.setup.gapHigh, 102.5);
  // causal: before the engulfing bar closes it is still waiting
  assert.equal(scanAnchor(bars, index(bars), a, sig - 60).stage, "waiting-engulfing");
});
test("simulate: next-open fill, 3R target, fees in R", () => {
  const { bars, sig } = day(), ix = index(bars), [a] = VARIANTS.nyOpen.anchors("2026-07-01");
  const tr = simulate(bars, ix, sig, 1, 102.3, a.exitBy);
  assert.equal(tr.entry, 103.2); assert.ok(Math.abs(tr.risk - 0.9) < 1e-9); assert.ok(Math.abs(tr.target - 105.9) < 1e-9);
  assert.equal(tr.why, "target"); assert.ok(Math.abs(tr.grossR - 3) < 1e-9);
  assert.ok(Math.abs(tr.feeR - 0.0004 * (103.2 + 105.9) / 0.9) < 1e-12); assert.ok(tr.netR < 3);
  // a bar touching both stop and target counts as a stop
  const both = [{ t: 0, o: 100, h: 100, l: 100, c: 100, v: 1 }, { t: 60, o: 100, h: 110, l: 90, c: 100, v: 1 }, { t: 120, o: 100, h: 100, l: 100, c: 100, v: 1 }];
  assert.equal(simulate(both, index(both), 0, 1, 99, 1e9).why, "stop");
  // stop gapped through fills at the open
  const gap = [{ t: 0, o: 100, h: 100, l: 100, c: 100, v: 1 }, { t: 60, o: 95, h: 96, l: 94, c: 95, v: 1 }, { t: 120, o: 95, h: 95, l: 95, c: 95, v: 1 }];
  const g = simulate(gap, index(gap), 0, 1, 99, 1e9); assert.equal(g.exit, 95); assert.ok(g.grossR < -1);
  assert.equal(simulate(gap, index(gap), 0, 1, 101, 1e9), null); // stop above a long entry: no trade
});
test("backtest, random baseline and stats run end to end; 5m aggregation is aligned", () => {
  const { bars } = day();
  const r = backtest("nyOpen", bars); assert.equal(r.trades.length, 1); assert.equal(r.trades[0].why, "target");
  const s = stats(r.trades, 1); assert.equal(s.trades, 1); assert.equal(s.winRate, 1); assert.equal(s.maxDrawdownR, 0);
  assert.ok(randomBaseline("nyOpen", bars, 0.005, 3).length <= 1);
  const a5 = aggregate(bars, 5); assert.ok(a5.every((b) => b.t % 300 === 0 && b.k === 5));
  assert.ok(anchorsFor("hourly", bars).length >= 1);
});
test("decide: stand aside without a chosen variant; enter exactly on the signal bar; wait otherwise", () => {
  const { bars, sig } = day();
  assert.equal(decide({ bars }, { variant: null }).action, "stand-aside");
  const upTo = (t) => bars.filter((b) => b.t < t);
  const e = decide({ bars: upTo(sig), nowSec: sig }, { variant: "nyOpen" });
  assert.equal(e.action, "enter"); assert.equal(e.side, "buy"); assert.equal(e.stop, 102.3); assert.ok(Math.abs(e.target - (103.2 + 3 * 0.9)) < 1e-9);
  const w = decide({ bars: upTo(sig - 60), nowSec: sig - 60 }, { variant: "nyOpen" });
  assert.equal(w.action, "wait"); assert.equal(w.stage, "waiting-engulfing");
  const after = decide({ bars: upTo(sig + 120), nowSec: sig + 120 }, { variant: "nyOpen" });
  assert.equal(after.action, "wait");
  assert.equal(decide({ bars: upTo(sig), nowSec: sig, tradedAnchors: new Set(["2026-07-01:newyork"]) }, { variant: "nyOpen" }).stage, "done");
});
