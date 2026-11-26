// Indicator math against known values, the call rules, the grader, symbol detection (Kraken Prop too), aligned matching, context, the call model.
import test from "node:test"; import assert from "node:assert/strict"; import { createRequire } from "node:module"; import fs from "node:fs";
const require = createRequire(import.meta.url); const CR = require("../ext/engine.js");
const near = (a, b, tol, msg) => assert.ok(Math.abs(a - b) <= tol, `${msg}: ${a} vs ${b}`);

test("EMA of a straight line lags by (n-1)/2", () => {
  const x = Array.from({ length: 40 }, (_, i) => i + 1), e = CR.ema(x, 10);
  assert.ok(isNaN(e[8])); near(e[9], 5.5, 1e-12, "seed"); for (let i = 9; i < 40; i++) near(e[i], x[i] - 4.5, 1e-9, "lag");
});
test("RSI 14 matches the StockCharts Wilder table", () => {
  const c = [44.34,44.09,44.15,43.61,44.33,44.83,45.10,45.42,45.84,46.08,45.89,46.03,45.61,46.28,46.28,46.00,46.03,46.41,46.22,45.64,46.21,46.25,45.71,46.45,45.78,45.35,44.03,44.18,44.22,44.57,43.42,42.66,43.13];
  const want = [70.53,66.32,66.55,69.41,66.36,57.97,62.93,63.26,56.06,62.38,54.71,50.42,39.99,41.46,41.87,45.46,37.30,33.08,37.77];
  // StockCharts rounds its running averages to 2 decimals, so its table sits up to ~0.1 off the exact Wilder values;
  // exact = the same table recomputed without rounding.
  const exact = [70.46,66.25,66.48,69.35,66.29,57.92,62.88,63.21,56.01,62.34,54.67,50.39,40.02,41.49,41.90,45.50,37.32,33.09,37.79];
  const r = CR.rsi(c); want.forEach((w, k) => { near(r[14 + k], w, 0.1, "rsi vs StockCharts " + (14 + k)); near(r[14 + k], exact[k], 0.005, "rsi exact " + (14 + k)); });
});
test("ATR: constant 2-point bars give 2; a gap counts in the true range", () => {
  const bars = Array.from({ length: 30 }, (_, i) => ({ h: 101, l: 99, c: 100 }));
  const a = CR.atr(bars.map(b => b.h), bars.map(b => b.l), bars.map(b => b.c)); near(a[29], 2, 1e-12, "flat");
  const h = [...bars.map(b => b.h), 111], l = [...bars.map(b => b.l), 109], c = [...bars.map(b => b.c), 110];
  near(CR.atr(h, l, c)[30], (2 * 13 + 11) / 14, 1e-12, "gap TR = 111-100");
});
test("MACD of a straight line is 7 with a zero histogram", () => {
  const x = Array.from({ length: 80 }, (_, i) => 100 + i), m = CR.macd(x);
  near(m.macd[60], 7, 1e-9, "macd"); near(m.hist[60], 0, 1e-9, "hist"); assert.ok(isNaN(m.signal[32]) && !isNaN(m.signal[33]));
});
test("candle patterns", () => {
  const base = Array.from({ length: 5 }, () => ({ o: 100, h: 101, l: 99, c: 100.2 }));
  const eng = CR.candles([...base, { o: 101, h: 101.2, l: 99.8, c: 100 }, { o: 99.8, h: 101.8, l: 99.6, c: 101.5 }], 1);
  assert.ok(eng.some(p => p.name === "Bullish engulfing" && p.bias > 0));
  const ham = CR.candles([...base, { o: 100, h: 100.5, l: 99.5, c: 100 }, { o: 100, h: 100.25, l: 97, c: 100.2 }], 1);
  assert.ok(ham.some(p => p.name.startsWith("Hammer")));
  const doji = CR.candles([...base, { o: 100, h: 102, l: 98, c: 100 }, { o: 100, h: 101, l: 99, c: 100.05 }], 1);
  assert.ok(doji.some(p => p.name === "Doji") && doji.some(p => p.name === "Inside bar"));
});
test("call: LONG needs 65+ and the higher timeframes; stop beyond swing, TP1 1R, MNQ dollars", () => {
  const x = { price: 100, atr: 2, e20: 99.5, sup: [97.5, 95], res: [106, 110], hsum: 2, instrument: { kind: "nq" } };
  const c = CR.makeCall(70, x);
  assert.equal(c.side, "LONG"); near(c.stop, 97.5 - 0.3, 1e-9, "stop"); near(c.tp1, 100 + 2.8, 1e-9, "tp1");
  near(c.tp2, 106, 1e-9, "tp2 = next swing"); near(c.dollar.usd, 2.8 * 2, 1e-9, "MNQ $");
  assert.equal(CR.makeCall(70, { ...x, hsum: -1 }).side, "NO TRADE");
  assert.equal(CR.makeCall(55, x).side, "NO TRADE");
  const s = CR.makeCall(30, { ...x, hsum: -2, res: [101, 104], sup: [90], instrument: { kind: "gold" } });
  assert.equal(s.side, "SHORT"); near(s.stop, 101.3, 1e-9, "short stop"); near(s.dollar.usd, 1.3 * 10, 1e-9, "MGC $");
  const far = CR.makeCall(70, { ...x, sup: [80] }); near(far.stop, 98, 1e-9, "1 ATR stop when the swing is far");
});
test("grading: TP first, SL first, same bar = SL, missed limit", () => {
  const call = { side: "LONG", entry: 100, entryNote: "at market", stop: 98, tp1: 102, t: 1000 };
  const bar = (t, h, l) => ({ t, o: 100, h, l, c: 100 });
  assert.equal(CR.gradeCall(call, [bar(500, 110, 90), bar(1000, 101, 99), bar(2000, 102.5, 99.5)]), "tp");
  assert.equal(CR.gradeCall(call, [bar(1000, 101, 97.9)]), "sl");
  assert.equal(CR.gradeCall(call, [bar(1000, 103, 97)]), "sl");
  assert.equal(CR.gradeCall({ ...call, entryNote: "limit", entry: 95 }, Array.from({ length: 21 }, (_, i) => bar(1000 + i, 101, 99))), "missed");
  // a limit long at 99 whose fill candle also printed the target (102.5) is not a win: the high came first
  const lim = { side: "LONG", entry: 99, entryNote: "limit at the 20 EMA pullback", stop: 97, tp1: 101, t: 1000 };
  assert.equal(CR.gradeCall(lim, [bar(1000, 102.5, 98.5), bar(2000, 100, 98)]), "open");
  assert.equal(CR.gradeCall(lim, [bar(1000, 102.5, 98.5), bar(2000, 101.2, 98)]), "tp");
  assert.deepEqual(CR.record([{ result: "tp" }, { result: "sl" }, { result: "tp" }, { result: "open" }]), { tp: 2, graded: 3, open: 1 });
});
test("page detection and symbol routing", () => {
  let p = CR.fromPage({ url: "https://www.tradingview.com/chart/?symbol=CME_MINI%3ANQ1!&interval=15", title: "NQ1! 21,000" });
  assert.equal(p.venue, "tradingview"); assert.equal(p.tf, "15m"); assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "NQ=F");
  p = CR.fromPage({ url: "https://www.tradingview.com/chart/x/", title: "XAUUSD 4,150 ▲", hints: [{ tf: "4h" }] });
  assert.equal(p.tf, "4h"); assert.equal(CR.candidates(p.symbol, p.venue)[0].kind, "gold");
  p = CR.fromPage({ url: "https://app.hyperliquid.xyz/trade/xyz:XYZ100", title: "" });
  assert.deepEqual([p.venue, p.symbol], ["hyperliquid", "xyz:XYZ100"]); assert.equal(CR.candidates(p.symbol, p.venue)[0].kind, "nq");
  p = CR.fromPage({ url: "https://gmgn.ai/sol/token/JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", title: "" });
  assert.equal(CR.candidates(p.symbol, p.venue)[0].src, "gecko");
  p = CR.fromPage({ url: "https://www.binance.com/en/trade/SOL_USDT?type=spot", title: "" });
  assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "SOLUSDT");
  p = CR.fromPage({ url: "https://pro.kraken.com/app/trade/btc-usd", title: "" }); assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "BTCUSDT");
  // Kraken Prop: indices and commodities are priced from Hyperliquid's xyz markets (Kraken support article "xyz100")
  p = CR.fromPage({ url: "https://pro.kraken.com/prop/account/9/trade/gold-usd", title: "3,513.4 | GOLD Kraken Prop" });
  assert.equal(p.venue, "kraken-prop"); assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "xyz:GOLD"); assert.equal(CR.candidates(p.symbol, p.venue)[0].kind, "gold");
  p = CR.fromPage({ url: "https://pro.kraken.com/prop/account/AB12cd/trade/xyz100-usd", title: "26,018 | XYZ100 Kraken Prop" });
  assert.deepEqual([p.venue, CR.candidates(p.symbol, p.venue)[0].id, CR.candidates(p.symbol, p.venue)[0].kind], ["kraken-prop", "xyz:XYZ100", "nq"]);
  p = CR.fromPage({ url: "https://pro.kraken.com/prop/account/AB12cd/trade/margin-xyz100-usd", title: "" }); assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "xyz:XYZ100");
  p = CR.fromPage({ url: "https://pro.kraken.com/prop/account/AB12cd/trade/xyz100", title: "" }); assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "xyz:XYZ100");
  p = CR.fromPage({ url: "https://pro.kraken.com/prop/account/AB12cd", title: "26,018 | XYZ100 Kraken Prop" }); assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "xyz:XYZ100");
  p = CR.fromPage({ url: "https://pro.kraken.com/prop/account/AB12cd/trade/s%26p500-usd", title: "" }); assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "xyz:SP500");
  const btcProp = CR.candidates(CR.fromPage({ url: "https://pro.kraken.com/prop/account/1/trade/btc-usd", title: "" }).symbol, "kraken-prop");
  assert.deepEqual(btcProp.slice(0, 2).map(c => c.id), ["xyz:BTC", "BTCUSDT"]);   // not an xyz market: Hyperliquid refuses it, Binance answers
  p = CR.fromPage({ url: "https://trader.ninjatrader.com/", title: "MNQ DEC25 - NinjaTrader" }); assert.equal(p.venue, "ninjatrader"); assert.equal(CR.candidates(p.symbol)[0].id, "NQ=F");
  for (const [t, want] of [["1", "1m"], ["60", "1h"], ["240", "4h"], ["D", "1d"], ["1D", "1d"], ["W", "1w"], ["15m", "15m"], ["4h", "4h"]]) assert.equal(CR.snapTf(CR.normTf(t)), want, t);
  assert.equal(CR.candidates("NQ")[0].id, "NQ=F"); assert.equal(CR.candidates("gold")[0].id, "GC=F"); assert.equal(CR.candidates("btc")[0].id, "BTCUSDT"); assert.equal(CR.candidates("SOL")[0].id, "SOLUSDT");
});
/* a small memory in the v2 layout, built in the test */
function makeMem(series) {
  const n = series.reduce((s, x) => s + x.length, 0), buf = new ArrayBuffer(14 * n), t = new Uint32Array(buf, 0, n), c = new Float32Array(buf, 4 * n, n);
  const o = new Int16Array(buf, 8 * n, n), h = new Int16Array(buf, 10 * n, n), l = new Int16Array(buf, 12 * n, n), blocks = []; let k = 0;
  series.forEach((bars, si) => { blocks.push([si, k, bars.length]); for (const b of bars) { const lc = Math.log(b.c); t[k] = b.t / 1000; c[k] = lc;
    o[k] = Math.round((Math.log(b.o) - lc) * 1e4); h[k] = Math.round((Math.log(b.h) - lc) * 1e4); l[k] = Math.round((Math.log(b.l) - lc) * 1e4); k++; } });
  return { bin: buf, meta: { v: 2, n, scale: 1e4, blocks, series: series.map((_, i) => ({ name: "s" + i, src: "test", id: "S" + i, tf: "1h", label: "S" + i })) } };
}
function walk(n, seed, t0 = 0, p0 = 100) { let x = seed, p = p0; const out = [];
  for (let i = 0; i < n; i++) { x = (x * 1103515245 + 12345) % 2147483648; const r = (x / 2147483648 - 0.5) * 0.02, o = p; p = p * Math.exp(r);
    out.push({ t: t0 + i * 36e5, o, h: Math.max(o, p) * 1.002, l: Math.min(o, p) * 0.998, c: p, v: 1 }); } return out; }
test("aligned matches: a planted copy of the selection is found at 100%, overlaid, and only the past counts", () => {
  const noise = walk(3000, 7), sel = walk(60, 99, 5e12, 2500);              // his chart: another price level, another time
  const planted = noise.slice(0, 1000).concat(sel.map((b, i) => ({ ...b, t: noise[1000 + i].t, o: b.o * 0.04, h: b.h * 0.04, l: b.l * 0.04, c: b.c * 0.04 })), noise.slice(1060));
  const ix = CR.memIndex(makeMem([planted]));
  const r = CR.alignMatches(ix, sel, { tq: 9e12, minCorr: 0.9 });
  assert.ok(r.matches.length >= 1); assert.equal(r.matches[0].s, 1000); assert.ok(r.matches[0].corr > 0.9999, "corr " + r.matches[0].corr);
  assert.ok(r.matches.every(m => m.corr >= 0.9));
  // causal: when he reads a moment before the planted chart's outcome ended, it is not allowed
  assert.ok(!CR.alignMatches(ix, sel, { tq: noise[1100].t, minCorr: 0.9 }).matches.some(m => m.s === 1000));
  // the drawing maps the match onto his price scale: same closes, so the blue path sits on his closes
  const svg = CR.overlaySVG(sel, CR.memBars(ix, 1000, 60), 180, 64); assert.ok(/stroke="#0a84ff"/.test(svg));
  const mb = CR.memBars(ix, 1000, 60); near(mb[59].c / mb[0].c, sel[59].c / sel[0].c, 1e-4, "same shape back out of the memory");
  // what it did next, graded for a 1 ATR stop both ways
  const v = CR.matchVotes(ix, r, 60, 1, 1); assert.equal(v.n, r.matches.length); assert.ok(v.pLong >= 0 && v.pLong <= 1);
});
test("context: prior day, VWAP, CRT sweep back inside, failed breakout, session", () => {
  const day = 864e5, T = 36e5, bars = [];
  for (let i = 0; i < 24; i++) bars.push({ t: i * T, o: 100, h: 101, l: 99, c: 100, v: 10 });                 // yesterday 99-101
  for (let i = 24; i < 44; i++) bars.push({ t: i * T, o: 100, h: 100.6, l: 99.6, c: 100.2, v: 10 });
  // 4h range 40-43 (16:00-20:00 UTC day 2) = 99.6-100.6; the next 4h candle sweeps above it and closes back inside
  bars.push({ t: 44 * T, o: 100.2, h: 101.5, l: 100.1, c: 100.3, v: 50 });
  const a = CR.analyze({ bars, tf: "1h", now: 45 * T });
  const c = CR.context(bars, "1h", a);
  near(c.pdh, 101, 1e-9, "prior day high"); near(c.pdl, 99, 1e-9, "prior day low"); assert.equal(c.sweep, -1); assert.equal(c.range.tf, "4h");
  assert.equal(c.session, "late"); assert.equal(c.hour, 21); assert.ok(c.atrPct >= 0 && c.atrPct <= 1); assert.ok(isFinite(c.vwapDist));
});
test("the call model: side-aligned factors, and the gate says NO TRADE below its odds", () => {
  const x = { ctx: { trend: 1, bos: 1, choch: 0, pdPos: 1, openDist: 1, vwapDist: 1, sweep: 1, failed: 0, atrPct: .5, session: "ny" }, votes: { n: 30, pLong: .8, pShort: .3, fwd: 1 }, hsum: 2, htfN: 2, locPts: 3, score: 70, rsi: 60, macdDir: 1 };
  const L = CR.modelFeatures(x, "LONG"), S = CR.modelFeatures(x, "SHORT");
  assert.equal(L.htf, 1); assert.equal(S.htf, -1); near(L.match, 0.6, 1e-9, "match"); near(S.match, -0.4, 1e-9, "match short"); assert.equal(L.ny, 1); assert.equal(S.ny, 1);
  const model = { bias: 0, weights: [["htf", 0.5, 0, 1], ["match", 1, 0, 1]], gate: { p: 0.6, trend: true, minMatches: 8, agree: 0.7 } };
  const a = { hsum: 2, htf: [{}, {}], locPts: 3, score: 70, rsi: 60, macdDir: 1, lx: { price: 100, atr: 2, e20: 99.5, sup: [97.5], res: [106], instrument: {} } };
  const c = CR.decide(a, x.ctx, x.votes, model); assert.equal(c.side, "LONG"); assert.ok(c.p > 0.6); near(c.stop, 97.2, 1e-9, "stop");
  assert.equal(CR.decide({ ...a, hsum: -2 }, x.ctx, x.votes, model).side, "NO TRADE");                       // trend disagrees
  assert.equal(CR.decide(a, x.ctx, { ...x.votes, pLong: .65 }, model).side, "NO TRADE");                      // matches do not agree enough
  assert.equal(CR.decide(a, x.ctx, x.votes, { ...model, gate: { ...model.gate, p: 0.95 } }).side, "NO TRADE"); // odds too low
});

test("selection maps to candle slots, not clock time (a closed hour is skipped)", () => {
  const T = 9e5, bars = [];
  for (let i = 0; i < 40; i++) bars.push({ t: i * T });          // 40 candles, then a 4-candle market halt
  for (let i = 44; i < 84; i++) bars.push({ t: i * T });         // 40 more
  const sm = CR.mapSelection({ range: { from: 0, to: 89 * T / 1000 }, pane: { left: 0, top: 0, width: 850, height: 100 } }, { x: 0, y: 0, w: 425, vw: 1000 });
  // 80 candles + 6 empty slots on the right = 86 slots; the middle of the pane is slot 43 -> candle 43 -> the one at 47*T
  const st = CR.slotTimes(sm, bars, "15m"); assert.equal(st.t0, 0); assert.equal(st.t1, 47 * T);
  const right = CR.slotTimes({ ...sm, f1: 0.99 }, bars, "15m"); assert.equal(right.t1, Infinity);
});
