import { test } from "node:test";
import assert from "node:assert/strict";
import { sessionDay, scanDay, makeContext, backtestOrb, randomOrb, sizing, decide, allVariants, variantId, parseVariant, trendDir, priorDayDir } from "../src/strategy/orb.js";

const iso = (t) => new Date(t * 1000).toISOString().slice(0, 16);
const V = (s) => parseVariant(s);

test("session days: NY 09:30 and London 08:00 follow DST, flat 22:55 Athens, weekends skipped", () => {
  const s = sessionDay("2026-07-01", V("ny-15m-mid-1R-none"));
  assert.equal(iso(s.start), "2026-07-01T13:30"); assert.equal(iso(s.rangeEnd), "2026-07-01T13:45"); assert.equal(iso(s.exitBy), "2026-07-01T19:55");
  assert.equal(iso(sessionDay("2026-12-01", V("ny-5m-mid-1R-none")).start), "2026-12-01T14:30");
  assert.equal(iso(sessionDay("2026-12-01", V("ny-5m-mid-1R-none")).exitBy), "2026-12-01T20:55");
  assert.equal(iso(sessionDay("2026-07-01", V("london-60m-far-2R-none")).start), "2026-07-01T07:00");
  assert.equal(iso(sessionDay("2026-12-01", V("london-60m-far-2R-none")).start), "2026-12-01T08:00");
  assert.equal(sessionDay("2026-11-21", V("ny-5m-mid-1R-none")), null); // Saturday
  assert.equal(allVariants().length, 192); assert.equal(variantId(V("london-30m-far-1.5R-trend1h")), "london-30m-far-1.5R-trend1h");
});

// One NY day: 1m bars from 00:00 UTC, flat at 100, range 9:30-9:45 = 99..101, then a 5m close at 101.6 and a rally.
function day(ymd = "2026-07-01", up = true) {
  const d0 = Date.parse(ymd + "T00:00:00Z") / 1000, s = d0 + 13.5 * 3600, bars = [];
  for (let t = d0 - 86400; t < d0 + 86400; t += 60) {
    let o = 100, h = 100.05, l = 99.95, c = 100;
    if (t >= s && t < s + 900) { h = 101; l = 99; }
    if (t >= s + 900 && t < s + 1200) { o = 100; c = up ? 101.6 : 98.4; h = Math.max(o, c) + 0.05; l = Math.min(o, c) - 0.05; } // 13:45-13:50: the break bar
    if (t >= s + 1200) { const k = (t - s - 1200) / 60, p = up ? 101.6 + k * 0.01 : 98.4 - k * 0.01; o = p; c = p + (up ? 0.01 : -0.01); h = Math.max(o, c) + 0.005; l = Math.min(o, c) - 0.005; }
    bars.push({ t, o, h, l, c, v: 1 });
  }
  return { bars, s };
}
test("scanDay: range, first 5m close beyond it, stop at mid or far, causal", () => {
  const { bars, s } = day(), ctx = makeContext(bars), d = sessionDay("2026-07-01", V("ny-15m-mid-1R-none"));
  const st = scanDay(ctx, V("ny-15m-mid-1R-none"), d);
  assert.deepEqual(st.range, { high: 101, low: 99, mid: 100, height: 2 });
  assert.equal(st.stage, "signal"); assert.equal(st.signal.dir, 1); assert.equal(st.signal.stop, 100); assert.equal(st.signal.closeT, s + 1200);
  assert.equal(scanDay(ctx, V("ny-15m-far-1R-none"), d).signal.stop, 99);
  assert.equal(scanDay(ctx, V("ny-15m-mid-1R-none"), d, s + 1199).stage, "waiting-break"); // break bar not closed yet
  const dn = day("2026-07-01", false), c2 = makeContext(dn.bars), s2 = scanDay(c2, V("ny-15m-far-1R-none"), d);
  assert.equal(s2.signal.dir, -1); assert.equal(s2.signal.stop, 101);
});
test("backtest: next-1m-open fill, 1R and range-height targets, one trade a day", () => {
  const { bars, s } = day(), ctx = makeContext(bars);
  const r = backtestOrb(ctx, V("ny-15m-mid-1R-none")); assert.equal(r.trades.length, 1);
  const t = r.trades[0]; assert.equal(t.entryT, s + 1200); assert.ok(Math.abs(t.entry - 101.6) < 1e-9); assert.ok(Math.abs(t.risk - 1.6) < 1e-9);
  assert.equal(t.why, "target"); assert.ok(Math.abs(t.target - 103.2) < 1e-9);
  const rh = backtestOrb(ctx, V("ny-15m-mid-range-none")).trades[0]; assert.ok(Math.abs(rh.target - 103.6) < 1e-9); assert.ok(Math.abs(rh.rr - 2 / 1.6) < 1e-9);
  const big = backtestOrb(ctx, V("ny-15m-far-2R-none")).trades[0]; assert.equal(big.why, "time"); // 2 x 2.6 = 5.2 never reached: flat at 22:55 Athens
  assert.ok(big.exitT < sessionDay("2026-07-01", V("ny-15m-far-2R-none")).exitBy);
  assert.ok(randomOrb(ctx, V("ny-15m-mid-1R-none"), 0.01, 1, 3).length <= 2); // two session days in the data, one random trade each at most
});
test("filters: 1h trend and prior day are causal and block the other side", () => {
  const { bars } = day(), ctx = makeContext(bars), d = sessionDay("2026-07-01", V("ny-15m-mid-1R-trend1h"));
  assert.equal(trendDir(ctx, d.rangeEnd), 0); // flat history -> no trend
  assert.equal(scanDay(ctx, V("ny-15m-mid-1R-trend1h"), d).stage, "filter-flat");
  assert.equal(priorDayDir(ctx, "2026-07-01"), 0);
  const tilt = bars.map((b) => (b.t < d.start - 86400 + 86400 && b.t >= d.start - 86400 ? { ...b, c: b.t > d.start - 3600 * 12 ? 99 : b.c } : b));
  const c2 = makeContext(tilt);
  assert.equal(trendDir(c2, d.rangeEnd), -1); assert.equal(scanDay(c2, V("ny-15m-mid-1R-trend1h"), d).stage, "against-filter");
});
test("sizing: $15 incl. fees, leverage cap flagged", () => {
  const z = sizing([{ riskPct: 0.0012 }, { riskPct: 0.01 }], { riskUsd: 15, equity: 5000, lev: 2 });
  assert.ok(Math.abs(z.maxNotional - 15 / 0.002) < 1e-6); assert.equal(z.overCap, 0);
  assert.equal(sizing([{ riskPct: 0.0002 }], { riskUsd: 15, equity: 5000, lev: 2 }).overCap, 1); // 15/0.001 = $15,000 > $10,000
});
test("decide: stand aside with no choice; enter on the break bar; wrong market stands aside", () => {
  const { bars, s } = day(), up = (t) => bars.filter((b) => b.t < t);
  assert.equal(decide({ bars }, { variant: null }).action, "stand-aside");
  const c = { variant: "ny-15m-mid-1R-none", markets: ["BTC"] };
  const e = decide({ bars: up(s + 1200), nowSec: s + 1200, market: "BTC" }, c);
  assert.equal(e.action, "enter"); assert.equal(e.side, "buy"); assert.equal(e.stop, 100); assert.ok(Math.abs(e.target - 103.2) < 1e-9);
  assert.equal(decide({ bars: up(s + 1140), nowSec: s + 1140, market: "BTC" }, c).stage, "waiting-break");
  assert.equal(decide({ bars: up(s + 1200), nowSec: s + 1200, market: "ETH" }, c).action, "stand-aside");
  assert.equal(decide({ bars: up(s + 1200), nowSec: s + 1200, market: "BTC", tradedDays: new Set(["2026-07-01:ny"]) }, c).stage, "done");
});
