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
  p = CR.fromPage({ url: "https://www.tradingview.com/chart/x/", title: "XAUUSD 4,150 ▲", hints: [{ tf: "4h", tfHow: "toolbar" }] });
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
  for (const [t, want] of [["1", "1m"], ["60", "1h"], ["240", "4h"], ["D", "1d"], ["1D", "1d"], ["W", "1w"], ["15m", "15m"], ["4h", "4h"], ["1M", null], ["1s", null], ["3d", null]]) assert.equal(CR.snapTf(CR.normTf(t)), want, t);
});
test("timeframe off TradingView: the chart object in any frame, Binance's bar and saved setting, else none (the panel asks)", () => {
  // Binance's own chart on 1D (seen live 26 Nov: #1d painted bright, localStorage chart_spot.state.interval "1d")
  let p = CR.fromPage({ url: "https://www.binance.com/en/trade/BTC_USDT?type=spot", title: "", hints: [{ active: { tf: "1d", how: "the highlighted interval button" }, saved: [{ key: "chart_spot", interval: "1d" }] }] });
  assert.deepEqual([p.tf, p.tfHow], ["1d", "Binance's interval bar"]);
  p = CR.fromPage({ url: "https://www.binance.com/en/futures/BTCUSDT", title: "", hints: [{ saved: [{ key: "chart_spot", interval: "1d" }, { key: "chart_futures", interval: "15m" }] }] });
  assert.deepEqual([p.tf, p.tfHow], ["15m", "Binance's saved chart setting"]);
  // Hyperliquid / Kraken Pro / Kraken Prop: the charting library's tradingViewApi inside an iframe (resolution "15")
  p = CR.fromPage({ url: "https://app.hyperliquid.xyz/trade/xyz:XYZ100", title: "", tv: { symbol: "HYPERLIQUID:XYZ:XYZ100USD", resolution: "15", range: { from: 1, to: 2 } } });
  assert.deepEqual([p.tf, p.symbol], ["15m", "xyz:XYZ100"]);                      // the address names the market, the chart names the timeframe
  p = CR.fromPage({ url: "https://pro.kraken.com/prop/account/A/trade/xyz100-usd", title: "26,018 | XYZ100 Kraken Prop", tv: { symbol: "BTC/USD", resolution: "60" } });
  assert.deepEqual([p.venue, p.tf, CR.candidates(p.symbol, p.venue)[0].id], ["kraken-prop", "1h", "xyz:XYZ100"]);
  // nothing on the page says it: no timeframe at all (never a silent 15m)
  for (const u of ["https://app.hyperliquid.xyz/trade/BTC", "https://pro.kraken.com/prop/account/A/trade/xyz100-usd", "https://www.binance.com/en/trade/BTC_USDT", "https://trader.ninjatrader.com/"])
    assert.equal(CR.fromPage({ url: u, title: "MNQ DEC25" }).tf, null, u);
  // Binance on "1s" or a line chart: not a timeframe chartread can fetch -> none
  assert.equal(CR.fromPage({ url: "https://www.binance.com/en/trade/BTC_USDT", title: "", hints: [{ saved: [{ key: "chart_spot", interval: "1s" }] }] }).tf, null);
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
test("the call: only a rule that passed the test in that market and timeframe calls; everything else says why", () => {
  const a = { hsum: 2, htf: [{}, {}], locPts: 3, score: 50, rsi: 60, macdDir: 1, lx: { price: 100, atr: 2, e20: 99.5, sup: [97.5], res: [106], instrument: {} } };
  const ctx = { sweep: 1, failed: 0 }, votes = { n: 30, pLong: .8, pShort: .3 };
  const cell = { verdict: "no rule beat the same-side base rate on old data (best: CRT range sweep, 51% vs 50% base, p = 0.40, -0.05R after fees)" };
  const ev = { cells: { "NQ 15m": cell, "NQ 1h": cell }, enabled: [{ g: "NQ", tf: "1h", rule: "CRT range sweep" }] };
  let c = CR.decide(a, ctx, votes, ev, { g: "NQ", tf: "15m" });
  assert.equal(c.side, "NO TRADE"); assert.ok(c.reason.startsWith("No call: on NQ 15m, no rule beat the same-side base rate"), c.reason);
  c = CR.decide(a, ctx, votes, ev, { g: "NQ", tf: "1h" }); assert.equal(c.side, "LONG"); assert.equal(c.rule, "CRT range sweep"); CR.levelsFor("LONG", a.lx).stop === c.stop || assert.fail("levels");
  assert.equal(CR.decide(a, { sweep: 0 }, votes, ev, { g: "NQ", tf: "1h" }).side, "NO TRADE");   // the passed rule has no signal on this chart
  assert.ok(/only NQ, gold and BTC/.test(CR.decide(a, ctx, votes, ev, { g: null, tf: "1h" }).reason));
  assert.equal(CR.marketGroup({ kind: "nq" }, { id: "xyz:XYZ100" }), "NQ"); assert.equal(CR.marketGroup({}, { id: "BTCUSDT" }), "BTC"); assert.equal(CR.marketGroup({}, { id: "SOLUSDT" }), null);
});
test("grading in R: TP1, stop, mark to market at the horizon, unfilled limit", () => {
  const call = { side: "LONG", entry: 100, stop: 98, tp1: 102, entryNote: "at market" };
  assert.deepEqual(CR.gradeR(call, [{ h: 101, l: 99, c: 100.5 }, { h: 102.5, l: 100, c: 102 }]), { res: "tp", R: 1 });
  assert.deepEqual(CR.gradeR(call, [{ h: 101, l: 97, c: 100 }]), { res: "sl", R: -1 });
  assert.deepEqual(CR.gradeR(call, [{ h: 101, l: 99, c: 101 }]), { res: "open", R: 0.5 });
  assert.equal(CR.gradeR({ ...call, entryNote: "limit", entry: 99 }, Array(20).fill({ h: 101, l: 99.5, c: 100 })).res, "missed");
});
test("levels to watch, CRT state with times, and what the matches did", () => {
  const T = 36e5, bars = [];
  for (let i = 0; i < 24; i++) bars.push({ t: i * T, o: 100, h: 101, l: 99, c: 100, v: 10 });
  for (let i = 24; i < 44; i++) bars.push({ t: i * T, o: 100, h: 100.6, l: 99.6, c: 100.2, v: 10 });
  bars.push({ t: 44 * T, o: 100.2, h: 101.5, l: 100.1, c: 100.3, v: 50 });
  const a = CR.analyze({ bars, tf: "1h", now: 45 * T }), c = CR.context(bars, "1h", a);
  const lv = CR.keyLevels(bars, "1h", a, c);
  const names = lv.map(l => l.name); assert.ok(names.includes("Prior day high") && names.includes("Prior day low") && names.includes("VWAP"), names.join());
  assert.ok(lv.every((l, k) => !k || lv[k - 1].price >= l.price), "highest first"); near(lv.find(l => l.name === "Prior day high").dist, 101 - 100.3, 1e-9, "distance");
  const crt = CR.crtState(bars, "1h"); assert.equal(crt.state, "swept-high"); assert.ok(/Swept above the 18:00-22:00 Athens 4h high 100\.60 \(to 101\.50 at 22:00\), back inside now\./.test(crt.text), crt.text); assert.ok(crt.side === 'high' && crt.inside && crt.at === 44 * T);
  const f = CR.matchFacts({ matches: [{ out: { pct: [1, 2, -1], long: 1, short: -1 }, series: { label: "A" } }, { out: { pct: [-1, 1, 3], long: -1, short: 1 }, series: { label: "B", deep: true } }] });
  assert.deepEqual([f.n, f.after[0].up, f.after[1].up, f.long.tp, f.short.tp, f.deep], [2, 1, 2, 1, 1, 1]);
});
test("candles read off a screenshot line up with the real bars: rectangle -> exact candles, timeframe found by the fit", () => {
  // draw 120 real-looking candles (Binance colours) plus a legend row, a price label, average line and volume pane, as RGBA
  const bars = walk(400, 3, 0, 100), W = 800, H = 440, img = new Uint8ClampedArray(W * H * 4).fill(20);
  for (let k = 3; k < img.length; k += 4) img[k] = 255;
  const vis = bars.slice(250, 370), lo = Math.min(...vis.map(b => b.l)), hi = Math.max(...vis.map(b => b.h)), Y = p => Math.round(30 + (hi - p) / (hi - lo) * 280), sp = 6.4;
  const put = (x, y, rgb) => { if (x < 0 || y < 0 || x >= W || y >= H) return; const k = (y * W + x) * 4; img[k] = rgb[0]; img[k + 1] = rgb[1]; img[k + 2] = rgb[2]; };
  vis.forEach((b, i) => { const cx = Math.round(10 + i * sp), col = b.c >= b.o ? [14, 203, 129] : [246, 70, 93];
    for (let y = Y(b.h); y <= Y(b.l); y++) put(cx, y, col);
    for (let y = Math.min(Y(b.o), Y(b.c)); y <= Math.max(Y(b.o), Y(b.c)); y++) for (let dx = -2; dx <= 2; dx++) put(cx + dx, y, col);
    for (let y = 430 - (i * 7) % 60; y <= 430; y++) for (let dx = -2; dx <= 2; dx++) put(cx + dx, y, col); });                 // volume pane
  for (let x = 0; x < W; x++) put(x, Math.round(150 + 40 * Math.sin(x / 90)), [240, 185, 11]);                                // an average line
  for (let g = 0; g < 12; g++) for (let y = 8; y <= 16; y++) put(300 + g * 9, y, [14, 203, 129]);                            // legend digits
  for (let x = 700; x < 790; x++) for (let y = 200; y < 218; y++) put(x, y, [14, 203, 129]);                                  // price label box
  const blobs = CR.candlesFromRGBA(img, W, H), fit = CR.alignPixels({ blobs, k: 1, left: 0, top: 0 }, bars);
  assert.ok(fit && fit.ok, JSON.stringify(fit && { r: fit.r, colour: fit.colour }));
  near(fit.sp, sp, 0.05, "spacing"); assert.equal(CR.pixelIndex(fit, 10), 250); assert.equal(CR.pixelIndex(fit, 10 + 119 * sp), 369);
  assert.equal(CR.pixelIndex(fit, 10 + 40 * sp + 2), 290);                                                             // a rectangle edge inside candle 40
  near(CR.pixelPrice(fit, Y(vis[10].h)), vis[10].h, (hi - lo) / 140, "price from y");
  // the same screen against the wrong bars does not fit
  const other = walk(400, 11, 0, 100); const bad = CR.alignPixels({ blobs, k: 1, left: 0, top: 0 }, other); assert.ok(!bad || !bad.ok, "random bars must not fit");
});

test("selection maps to candle slots, not clock time (a closed hour is skipped)", () => {
  const T = 9e5, bars = [];
  for (let i = 0; i < 40; i++) bars.push({ t: i * T });          // 40 candles, then a 4-candle market halt
  for (let i = 44; i < 84; i++) bars.push({ t: i * T });         // 40 more
  const sm = CR.mapSelection({ range: { from: 0, to: 89 * T / 1000 }, pane: { left: 0, top: 0, width: 850, height: 100 } }, { x: 0, y: 0, w: 425, vw: 1000 });
  // 80 candles + 6 empty slots on the right = 86 slots; the middle of the pane is slot 43 -> candle 43 -> the one at 47*T
  const st = CR.slotTimes(sm, bars, "15m"); assert.equal(st.t0, 0); assert.equal(st.t1, 47 * T);
  const right = CR.slotTimes({ ...sm, f1: 0.99 }, bars, "15m"); assert.equal(right.t1, Infinity);
  // the empty space on the right crosses a closed session: 30 candles of clock time, but the chart says 6 slots (its rightOffset)
  const sm2 = CR.mapSelection({ range: { from: 0, to: 113 * T / 1000 }, rightOffset: 6, pane: { left: 0, top: 0, width: 850, height: 100 } }, { x: 0, y: 0, w: 425, vw: 1000 });
  assert.equal(CR.slotTimes(sm2, bars, "15m").t1, 47 * T);
  assert.notEqual(CR.slotTimes({ ...sm2, ro: undefined }, bars, "15m").t1, 47 * T);   // the clock-time margin lands late
  // the chart gives its slot count (width / bar spacing): right even when the feed stops early (the last 30 candles missing)
  const sm3 = CR.mapSelection({ range: { from: 0, to: 113 * T / 1000 }, rightOffset: 6, barSpacing: 10, scaleWidth: 860, pane: { left: 0, top: 0, width: 850, height: 100 } }, { x: 0, y: 0, w: 425, vw: 1000 });
  assert.equal(CR.slotTimes(sm3, bars.slice(0, 50), "15m").t1, 47 * T);
});
test("stale Yahoo futures: the fresh xyz market stands in, scaled to the live futures quote and cut to CME hours", async () => {
  const now = Date.now(), M = 9e5, t0 = Math.floor(now / M) * M - 999 * M;
  const stale = Array.from({ length: 400 }, (_, i) => t0 - 2000 * M + i * M);   // Yahoo: candles stop long before now
  const rpc = async (_, req) => {
    if (/yahoo/.test(req.url)) return { chart: { result: [{ timestamp: stale.map(t => t / 1000), meta: { regularMarketTime: now / 1000, regularMarketPrice: 26226 },
      indicators: { quote: [{ open: stale.map(() => 26300), high: stale.map(() => 26310), low: stale.map(() => 26290), close: stale.map(() => 26300), volume: stale.map(() => 1) }] } }] } };
    const body = JSON.parse(req.body); assert.equal(body.req.coin, "xyz:XYZ100");
    return Array.from({ length: 1000 }, (_, i) => ({ t: t0 + i * M, o: "26100", h: "26110", l: "26090", c: i === 999 ? "26167.5" : "26100", v: "5" }));
  };
  const { spec, main } = await CR.fetchFirst({ rpc }, "NQ1!", "tradingview", "15m", 1000);
  assert.equal(spec.src, "hl"); assert.equal(spec.kind, "nq"); assert.ok(!main.stale);
  const lastHl = main.bars[main.bars.length - 1]; if (lastHl.t === t0 + 999 * M) near(lastHl.c, 26226, 1e-6, "last close = the live futures quote");
  near(main.bars[0].c / 26100, 26226 / 26167.5, 1e-9, "every candle scaled by the basis");
  assert.ok(main.bars.every(b => CR.cmeOpen(b.t)), "no candles outside CME hours");
  assert.ok(/stale/.test(main.label));
  // CME hours (New York): Sunday 18:00 open, daily 17:00 break, Friday 17:00 close
  assert.equal(CR.cmeOpen(Date.parse("2026-11-22T22:30:00Z")), false);   // Sun 17:30 NY
  assert.equal(CR.cmeOpen(Date.parse("2026-11-22T23:15:00Z")), true);    // Sun 18:15 NY
  assert.equal(CR.cmeOpen(Date.parse("2026-11-24T22:15:00Z")), false);   // Tue 17:15 NY
  assert.equal(CR.cmeOpen(Date.parse("2026-11-27T22:30:00Z")), false);   // Fri 17:30 NY
  assert.equal(CR.cmeOpen(Date.parse("2026-11-25T05:00:00Z")), true);    // Wed 00:00 NY
  // fresh Yahoo: used as it is
  const rpc2 = async (_, req) => { const r = await rpc(_, req); if (r.chart) { r.chart.result[0].meta.regularMarketTime = stale[stale.length - 1] / 1000 + 900; } return r; };
  assert.equal((await CR.fetchFirst({ rpc: rpc2 }, "NQ1!", "tradingview", "15m", 1000)).spec.src, "yahoo");
});

test("v4 CRT clock: TradingView NQ1!/GC1! 4h candles start 18:00 New York (CME session), Hyperliquid/Kraken at 00:00 UTC", () => {
  const ny = t => new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(t), H = 36e5;
  // read off TradingView's own NQ1! 4h chart on 26 Nov 2026: bars at 18:00, 22:00, 10:00, 14:00 New York (EDT in Oct, EST in Nov)
  for (const iso of ["2026-10-22T22:00:00Z", "2026-10-27T14:00:00Z", "2026-11-11T19:00:00Z", "2026-11-27T03:00:00Z"]) { const t = Date.parse(iso); assert.equal(CR.bucketStart(t + 2.5 * H + 7 * 6e4, 4 * H, "cme"), t, iso); }
  const starts = new Set(); for (let t = Date.parse("2026-11-23T00:00:00Z"); t < Date.parse("2026-11-24T00:00:00Z"); t += 9e5) starts.add(ny(CR.bucketStart(t, 4 * H, "cme")));
  assert.deepEqual([...starts].sort(), ["02:00", "06:00", "10:00", "14:00", "18:00", "22:00"]);
  assert.equal(CR.bucketStart(Date.parse("2026-11-26T13:20:00Z"), 4 * H, "utc"), Date.parse("2026-11-26T12:00:00Z"));   // 14:00-18:00 Athens
  assert.equal(CR.bucketEnd(Date.parse("2026-11-24T19:00:00Z"), 4 * H, "cme"), Date.parse("2026-11-24T22:00:00Z"));    // 14:00 NY candle ends at the 17:00 close
  assert.equal(ny(CR.bucketStart(Date.parse("2026-11-25T03:00:00Z"), 864e5, "cme")), "18:00");                           // the CME day starts 18:00 NY
  // the same 15m candles, two clocks: different ranges, each named
  const bars = []; const t0 = Date.parse("2026-11-24T00:00:00Z");
  for (let i = 0; i < 160; i++) { const t = t0 + i * 9e5; if (!CR.cmeOpen(t)) continue; const x = 100 + Math.sin(i / 7) * 2 + i * 0.01; bars.push({ t, o: x, h: x + 0.3, l: x - 0.3, c: x + 0.05, v: 1 }); }
  const cme = CR.crtState(bars, "15m", "cme"), utc = CR.crtState(bars, "15m", "utc", null, "Hyperliquid");
  assert.ok(["18:00", "22:00", "02:00", "06:00", "10:00", "14:00"].includes(ny(cme.t0)), ny(cme.t0)); assert.equal(utc.t0 % (4 * H), 0);
  assert.notEqual(cme.t0, utc.t0); assert.ok(/CME session 4h/.test(cme.clockName) && /Hyperliquid's own 4h/.test(utc.clockName));
  assert.ok(/^\d\d:\d\d-\d\d:\d\d Athens 4h$/.test(cme.rng), cme.rng);
  // the venue's own 4h candle wins over the rebuilt one (its wick can be outside the 15m candles we have)
  const own = [{ t: utc.t0, h: utc.hi + 5, l: utc.lo - 5 }], u2 = CR.crtState(bars, "15m", "utc", own, "Hyperliquid");
  assert.equal(u2.hi, utc.hi + 5); assert.ok(/own 4h candle/.test(u2.src));
  // CME 4h aggregation of 1h candles: every candle starts on the session grid
  const h1 = []; for (let t = Date.parse("2026-11-23T00:00:00Z"); t < Date.parse("2026-11-26T00:00:00Z"); t += H) if (CR.cmeOpen(t)) h1.push({ t, o: 1, h: 2, l: 0, c: 1, v: 1 });
  assert.ok(CR.aggregate(h1, 4 * H, "cme").every(b => ["18:00", "22:00", "02:00", "06:00", "10:00", "14:00"].includes(ny(b.t))));
  // the previous candle across the weekend: Sunday 18:00's previous 4h candle is Friday 14:00
  const wk = [{ t: Date.parse("2026-11-20T19:00:00Z") }, { t: Date.parse("2026-11-20T21:45:00Z") }, { t: Date.parse("2026-11-22T23:00:00Z") }];
  assert.equal(CR.prevBucket(wk, CR.bucketStart(wk[2].t, 4 * H, "cme"), 4 * H, "cme"), Date.parse("2026-11-20T19:00:00Z"));
});
test("v4 fees for his account: FundedNext MNQ by default, R after each account's real cost, the gate on his fees", () => {
  const fn = CR.account(null); assert.equal(fn.id, "fundednext"); assert.equal(fn.com, 1.8);
  assert.equal(CR.account({ id: "fundednext", com: { fundednext: 2.1 } }).com, 2.1); assert.equal(CR.account({ id: "nope" }).id, "fundednext");
  const st = { gross: 0.1, m1: 1000, m2: 0.04 };
  near(CR.feeR(st, fn, "NQ"), (1.8 / 2 + 0.25) * 0.04, 1e-12, "MNQ: $1.80 / $2 a point + 1 tick, per point of risk");
  near(CR.feeR(st, fn, "GOLD"), (1.8 / 10 + 0.1) * 0.04, 1e-12, "MGC: $10 per $1");
  near(CR.feeR(st, CR.account({ id: "krakenprop" }), "NQ"), (0.0008 + 0.0002) * 1000, 1e-12, "Kraken Prop 0.04% a side");
  near(CR.feeR(st, CR.account({ id: "hyperliquid" }), "GOLD"), (0.0018 + 0.0002) * 1000, 1e-12, "xyz:GOLD 0.09% a side");
  near(CR.feeR(st, fn, "BTC"), (0.0009 + 0.0002) * 1000, 1e-12, "BTC on a CME micro account: Hyperliquid's fees");
  // the shipped evaluation, re-costed: Kraken Futures' taker reproduces judge.py's own net R; FundedNext is far cheaper on NQ 5m
  const kf = { id: "kf", name: "KF", kind: "pct", taker: { NQ: 0.0005, GOLD: 0.0005, BTC: 0.00045 } };
  for (const [key, c] of Object.entries(CR.EVAL.cells)) for (const r of Object.values(c.rules)) for (const sp of ["old", "test"]) if (r[sp].n)
    near(CR.netR(r[sp], kf, key.split(" ")[0]), r[sp].net, 2e-3 * Math.max(1, Math.abs(r[sp].net)), `${key} ${sp} net`);
  const t5 = CR.EVAL.cells["NQ 5m"].rules["failed breakout"].test; assert.ok(CR.netR(t5, fn, "NQ") > CR.netR(t5, kf, "NQ") + 1, "FundedNext MNQ costs ~0.05R on 5m, Kraken Futures ~1.5R");
  assert.ok(/\$1\.80 a round trip per MNQ = 0\.90 pts/.test(CR.feeText(fn, "NQ", 26000)));
  // no rule calls on ANY of his accounts (gross R is ~0 everywhere), and each verdict names the account
  for (const id of Object.keys(CR.ACCOUNTS)) { const J = CR.judgeFor(CR.EVAL, CR.account({ id })); assert.equal(J.enabled.length, 0, id); assert.ok(Object.values(J.verdict).every(v => v.includes("fees") || /no rule made calls/.test(v)), id); }
  // the gate moves with the fees: a rule with a real hit-rate edge and +0.06R gross passes on cheap fees, fails on dear ones
  const mk = (gross, n, p) => ({ n, hit: .6, base: .5, p, gross, m1: 1000, m2: 0.04, base_gross: 0, base_m1: 1000, base_m2: 0.04 });
  const ev = { cells: { "NQ 1h": { feed: "x", best: "R", rules: { R: { hit_old: true, old: mk(0.06, 80, 0.001), test: mk(0.06, 40, 0.001) } } } } };
  assert.equal(CR.judgeFor(ev, fn).enabled.length, 1); assert.equal(CR.judgeFor(ev, CR.account({ id: "krakenprop" })).enabled.length, 0);
  const a = { hsum: 2, htf: [{}, {}], score: 50, lx: { price: 100, atr: 2, e20: 99.5, sup: [97.5], res: [106], instrument: {} } };
  ev.cells["NQ 1h"].rules = { "CRT range sweep": ev.cells["NQ 1h"].rules.R }; ev.cells["NQ 1h"].best = "CRT range sweep";
  assert.equal(CR.decide(a, { sweep: 1 }, { n: 0 }, ev, { g: "NQ", tf: "1h", acct: fn }).side, "LONG");
  assert.ok(/Kraken Prop fees/.test(CR.decide(a, { sweep: 1 }, { n: 0 }, ev, { g: "NQ", tf: "1h", acct: CR.account({ id: "krakenprop" }) }).reason));
});
test("v4 full read simulation: TradingView NQ1! with stale Yahoo on a CME holiday -> chart's own candles, exact rectangle, CME CRT, FundedNext $", async () => {
  const M = 9e5, now = Date.now(), end = Math.floor(now / M) * M, H = 36e5;
  const halt = [end - 20 * H, end - 15 * H], open = t => CR.cmeOpen(t) && !(t >= halt[0] && t < halt[1]);   // the chart knows a holiday halt
  const chartLast = end - 3 * H;   // the chart's last real candle (the market shut after it)
  const yStale = Array.from({ length: 300 }, (_, i) => end - 1500 * M + i * M);
  const hl = iv => { const ms = CR.TF_MS[iv], e = Math.floor(now / ms) * ms; return Array.from({ length: 1000 }, (_, i) => { const t = e - (999 - i) * ms, x = 26000 + Math.sin(i / 9) * 40 + i * 0.05; return { t, o: String(x), h: String(x + 6), l: String(x - 6), c: String(x + 1), v: "3" }; }); };
  const store = {};
  const rpc = async (m, req) => {
    if (m === "get") return store[req.key] ?? null; if (m === "set") { store[req.key] = req.value; return true; }
    if (/yahoo/.test(req.url)) return { chart: { result: [{ timestamp: yStale.map(t => t / 1000), meta: { regularMarketTime: now / 1000, regularMarketPrice: 26050 }, indicators: { quote: [{ open: yStale.map(() => 26300), high: yStale.map(() => 26310), low: yStale.map(() => 26290), close: yStale.map(() => 26300), volume: yStale.map(() => 1) }] } }] } };
    const b = JSON.parse(req.body); if (b.type !== "candleSnapshot") throw new Error("not needed here"); return hl(b.req.interval);
  };
  // the chart on screen: 200 candles that it has, 6 px apart, the pane at x 100; the shell's samples every half candle
  const chartBars = []; for (let t = chartLast; chartBars.length < 200; t -= M) if (open(t)) chartBars.unshift(t);
  const times = []; for (let k = 0; k < 200; k++) times.push([k * 6, chartBars[k] / 1000]); times.push([1200, null]);   // runs: candle k starts at x = 6k
  const tv = { symbol: "CME_MINI:NQ1!", resolution: "15", range: { from: chartBars[0] / 1000, to: (chartLast + 10 * M) / 1000 }, rightOffset: 10, barSpacing: 6, scaleWidth: 1260, times, lastBar: chartLast / 1000, pane: { left: 100, top: 50, width: 1260, height: 700 } };
  const sel = { x: 100 + 120 * 6 + 2, y: 100, w: 60 * 6 - 4, h: 300, vw: 1440 };   // candles 120..179 on screen
  const sm = CR.mapSelection(tv, sel, null);
  const state = { text: "CME_MINI:NQ1!", venue: "tradingview", tf: "15m", tfHow: "the chart's own setting", sm };
  const r = await CR.read({ rpc, mem: null }, state);
  assert.equal(r.spec.src, "hl"); assert.ok(/cut to the chart's own candles/.test(r.label), r.label);
  assert.equal(r.lastT, chartLast, "data ends where the chart ends (no candles in the CME halt or after the close)");
  assert.ok(r.used.every(b => b.t < chartBars[0] || chartBars.includes(b.t)), "every candle in view is one the chart has");
  assert.equal(r.selection.t0, chartBars[120]); assert.equal(r.selection.t1, chartBars[179]); assert.equal(r.selection.n, 60);
  assert.equal(r.sm.how, "chart-times"); assert.equal(r.clock, "cme"); assert.equal(r.crt.clock, "cme");
  assert.ok(!r.stale, "fresh to the chart's own last candle");
  const ny = new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(r.crt.t0);
  assert.ok(["18:00", "22:00", "02:00", "06:00", "10:00", "14:00"].includes(ny), ny);
  assert.equal(r.acct.id, "fundednext"); assert.ok(r.levels.length >= 3 && r.trends.length >= 4);
  assert.equal(r.analysis.call.side, "NO TRADE"); assert.ok(/FundedNext MNQ fees|no rule made calls/.test(r.analysis.call.reason), r.analysis.call.reason);
  // his choice is kept and used
  store.acct = { id: "krakenprop" }; const r2 = await CR.read({ rpc, mem: null }, { ...state, sm: CR.mapSelection(tv, sel, null) }); assert.equal(r2.acct.id, "krakenprop");
  // the chart has newer candles than the data: stale, said, no call
  const tv2 = { ...tv, lastBar: (end + 5 * M) / 1000 }, r3 = await CR.read({ rpc, mem: null }, { ...state, text: "BTCUSDT", venue: "tradingview", sm: CR.mapSelection(tv2, { whole: true }, null) });
  assert.ok(r3.stale && r3.stale.chart, "stale against the chart's last candle"); assert.equal(r3.analysis.call.side, "NO TRADE");
});
test("v5 TradingView's own candles first: every candle the chart has is the chart's, CRT = the chart's CME 4h, true span on a halt day, past date in the card", async () => {
  const M = 9e5, now = Date.now(), end = Math.floor(now / M) * M, H = 36e5;
  const halt = [end - 20 * H, end - 15 * H], open = t => CR.cmeOpen(t) && !(t >= halt[0] && t < halt[1]);
  const chartLast = end - 3 * H;
  const yStale = Array.from({ length: 300 }, (_, i) => end - 1500 * M + i * M);
  // Hyperliquid's xyz stand-in: a different path (the cash index), so a candle taken from it instead of the chart shows up at once
  const hl = iv => { const ms = CR.TF_MS[iv], e = Math.floor(now / ms) * ms; return Array.from({ length: 1000 }, (_, i) => { const t = e - (999 - i) * ms, x = 25000 + Math.cos(i / 7) * 30; return { t, o: String(x), h: String(x + 4), l: String(x - 4), c: String(x + 1), v: "3" }; }); };
  const store = {};
  const rpc = async (m, req) => {
    if (m === "get") return store[req.key] ?? null; if (m === "set") { store[req.key] = req.value; return true; }
    if (/yahoo/.test(req.url)) return { chart: { result: [{ timestamp: yStale.map(t => t / 1000), meta: { regularMarketTime: now / 1000, regularMarketPrice: 26050 }, indicators: { quote: [{ open: yStale.map(() => 26300), high: yStale.map(() => 26310), low: yStale.map(() => 26290), close: yStale.map(() => 26300), volume: yStale.map(() => 1) }] } }] } };
    const b = JSON.parse(req.body); if (b.type !== "candleSnapshot") throw new Error("not needed here"); return hl(b.req.interval);
  };
  const ts = []; for (let t = chartLast; ts.length < 300; t -= M) if (open(t)) ts.unshift(t);
  const own = ts.map((t, k) => { const x = 26100 + Math.sin(k / 5) * 25 + k * 0.25; return [t / 1000, x, x + 3.25, x - 2.75, x + 0.5, 100 + k]; });
  const times = []; for (let k = 0; k < 300; k++) times.push([k * 4, ts[k] / 1000]); times.push([1200, null]);
  const tv = { symbol: "CME_MINI:NQ1!", resolution: "15", range: { from: ts[0] / 1000, to: (chartLast + 10 * M) / 1000 }, rightOffset: 10, barSpacing: 4, scaleWidth: 1240, times, lastBar: chartLast / 1000, lastClose: own[299][4], bars: own, pane: { left: 100, top: 50, width: 1240, height: 700 } };
  const state = { text: "CME_MINI:NQ1!", venue: "tradingview", tf: "15m", tfHow: "the chart's own setting", sm: CR.mapSelection(tv, { x: 100 + 200 * 4 + 1, y: 100, w: 60 * 4 - 2, h: 300, vw: 1440 }, null) };
  const r = await CR.read({ rpc, mem: null }, state);
  assert.ok(/^TradingView's own 300 15m candles from .* Athens; older from Hyperliquid/.test(r.label), r.label);
  const byT = new Map(own.map(v => [v[0] * 1000, v]));
  let worst = 0, n = 0; for (const b of r.used) { const v = byT.get(b.t); if (!v) { assert.ok(b.t < ts[0], "a candle the chart does not have, inside the chart's range"); continue; } n++; worst = Math.max(worst, Math.abs(b.o - v[1]), Math.abs(b.h - v[2]), Math.abs(b.l - v[3]), Math.abs(b.c - v[4])); }
  assert.equal(n, 260, "every chart candle up to the end of his rectangle (a past selection: 260 of 300)");
  for (const b of r.after) { const v = byT.get(b.t); assert.ok(v && b.h === v[2] && b.l === v[3] && b.c === v[4], "what came after = the chart's candles"); } assert.equal(worst, 0, "point error vs the chart's own candles");
  assert.equal(r.lastT, chartLast); assert.ok(!r.stale); assert.equal(r.clock, "cme"); assert.ok(!r.live, "a past selection");
  assert.equal(r.selection.t0, ts[200]); assert.equal(r.selection.t1, ts[259]); assert.equal(r.analysis.price, r.used[r.used.length - 1].c);
  // CRT: the chart's own candles on the CME 4h grid; its high/low = the max/min of the chart's candles in it
  const c = r.crt, inC = r.used.filter(b => b.t >= c.t0 && b.t < CR.bucketEnd(c.t0, 4 * H, "cme"));
  assert.equal(c.hi, Math.max(...inC.map(b => b.h))); assert.equal(c.lo, Math.min(...inC.map(b => b.l)));
  assert.ok(/TradingView's own 15m/.test(c.src), c.src);
  // the higher timeframes: 1h and 4h from the chart's own candles
  const ny = new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(c.t0);
  assert.ok(["18:00", "22:00", "02:00", "06:00", "10:00", "14:00"].includes(ny), ny);
  const h4 = CR.ownHigher(own.map(v => ({ t: v[0] * 1000, o: v[1], h: v[2], l: v[3], c: v[4], v: v[5] })), "15m", "4h", "cme");
  assert.ok(h4.every(b => ["18:00", "22:00", "02:00", "06:00", "10:00", "14:00"].includes(new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(b.t))));
  assert.ok(h4[0].t >= ts[0], "a 4h the chart only half has is not built");
  // halt day: the range candle that stopped early ends at its last candle's close, not at the 4h grid
  const hb = []; for (let k = 0; k < 40; k++) hb.push({ t: Date.UTC(2026, 10, 26, 15, 0) + k * M, o: 1, h: 2, l: 0.5, c: 1, v: 1 });   // 10:00-20:00 NY ... cut below
  const halted = hb.filter(b => b.t < Date.UTC(2026, 10, 26, 18, 0) || b.t >= Date.UTC(2026, 10, 26, 23, 0));   // CME shut 13:00-18:00 NY (Thanksgiving)
  halted.push({ t: Date.UTC(2026, 10, 26, 23, 0), o: 1, h: 1.5, l: 0.8, c: 1.2, v: 1 }, { t: Date.UTC(2026, 10, 26, 23, 15), o: 1, h: 1.5, l: 0.8, c: 1.2, v: 1 });
  const hc = CR.crtState(halted.filter(b => b.t < Date.UTC(2026, 10, 26, 18, 0) || b.t >= Date.UTC(2026, 10, 26, 23, 0)), "15m", "cme");
  assert.equal(hc.t0, Date.UTC(2026, 10, 26, 15, 0)); assert.equal(hc.t1, Date.UTC(2026, 10, 26, 18, 0), "ended at the 13:00 New York halt");
  assert.ok(/17:00-20:00 Athens 4h/.test(hc.rng), hc.rng);
  // he typed another symbol or tapped another timeframe: the chart's candles are not used for it
  const r2 = await CR.read({ rpc, mem: null }, { ...state, tf: "1h", tfHow: "you chose it", sm: CR.mapSelection(tv, { whole: true }, null) });
  assert.ok(!/TradingView's own/.test(r2.label), r2.label);
});
test("v5 labels: Kraken Pro's range names Binance (where the candles come from), never 'Kraken's own'", async () => {
  const now = Date.now();
  const rpc = async (m, req) => {
    if (m === "get") return null; if (m === "set") return true;
    if (/binance/.test(req.url)) { const iv = new URL(req.url).searchParams.get("interval"), ms = CR.TF_MS[iv], e = Math.floor(now / ms) * ms; return Array.from({ length: 500 }, (_, i) => { const x = 90000 + Math.sin(i / 6) * 300; return [e - (499 - i) * ms, String(x), String(x + 50), String(x - 50), String(x + 10), "1"]; }); }
    throw new Error("not needed");
  };
  const r = await CR.read({ rpc, mem: null }, { text: "btc-usd", venue: "kraken", tf: "15m", tfHow: "the chart's own setting", sm: { mode: "whole" } });
  assert.ok(/^Binance/.test(r.label)); assert.ok(r.crt && /^Binance/.test(r.crt.clockName) && !/Kraken's own/.test(r.crt.clockName + r.crt.src), r.crt && r.crt.clockName + " | " + r.crt.src);
});
test("v5 a 429 from the source is asked again (twice) before the read gives up; other errors are not retried", async () => {
  const now = Date.now(), ms = CR.TF_MS["15m"], e = Math.floor(now / ms) * ms; let calls = 0;
  const bars = Array.from({ length: 500 }, (_, i) => ({ t: e - (499 - i) * ms, o: "100", h: "101", l: "99", c: "100.5", v: "1" }));
  const rpc = async (m, req) => { if (m === "get") return null; if (m === "set") return true; calls++; if (calls <= 2) throw new Error("api.hyperliquid.xyz answered 429"); return bars; };
  const r = await CR.fetchFirst({ rpc }, "xyz:XYZ100", "hyperliquid", "15m", 500);
  assert.equal(calls, 3, "two 429s, then the candles"); assert.equal(r.main.bars.length, 500); assert.ok(!r.main.fallback, "same source, no fallback");
  let c2 = 0; const bad = async (m) => { if (m === "get") return null; c2++; throw new Error("api.hyperliquid.xyz answered 500"); };
  await assert.rejects(CR.fetchFirst({ rpc: bad }, "xyz:XYZ100", "hyperliquid", "15m", 500)); assert.ok(c2 <= 3, "a 500 is not retried: " + c2);
});
test("v6 TradingView day levels from its OWN daily candles (folded half day labelled), forming candle on a delayed feed, stale chart, MNQ name", async () => {
  // TradingView's daily candle dates, read live 27 Nov 2026 off NQ1! 1D: 1795561200 = 25 Nov (Tue 17:00 Chicago start), 1795647600 = the
  // 27 Nov candle that opened Wed 25 Nov 17:00 and holds the 26 Nov Thanksgiving half session
  const tz = "America/Chicago", d25 = CR.dailyDates(1795561200e3, 1795647600e3 - 60e3, tz), d27 = CR.dailyDates(1795647600e3, Date.UTC(2026, 10, 27, 15), tz);
  assert.equal(d25.date, Date.UTC(2026, 10, 25)); assert.deepEqual(d25.fold, []);
  assert.equal(d27.date, Date.UTC(2026, 10, 27)); assert.deepEqual(d27.fold, [Date.UTC(2026, 10, 26)]);
  // a past selection on Thu 26 Nov inside that candle: the chart's newest candle (Fri) names it, as TradingView does
  const b26 = Array.from({ length: 300 }, (_, i) => { const x = 2 + Math.sin(i / 6) * 0.3; return { t: Date.UTC(2026, 10, 26, 10) + i * 6e4, o: x, h: x + 0.2, l: x - 0.2, c: x + 0.05, v: 1 }; });
  const ctx26 = CR.context(b26, "1m", CR.analyze({ bars: b26, tf: "1m" }), "cme",
    { daily: [{ t: 1795561200e3, o: 1, h: 3, l: 0, c: 1 }, { t: 1795647600e3, o: 1.2, h: 3, l: 0, c: 1 }], ownT0: 0, tz, endT: Date.UTC(2026, 10, 27, 15) });
  assert.equal(ctx26.dayDef.d.date, Date.UTC(2026, 10, 27)); assert.deepEqual(ctx26.dayDef.d.fold, [Date.UTC(2026, 10, 26)]); assert.equal(ctx26.dayOpen, 1.2);
  assert.deepEqual(CR.dailyDates(Date.UTC(2026, 10, 22, 23), Date.UTC(2026, 10, 23, 15), tz).fold, [], "Sunday 17:00 start = Monday's candle, nothing folded");
  assert.equal(CR.dailyDates(Date.UTC(2026, 10, 26), Date.UTC(2026, 10, 26, 13), "Etc/UTC").date, Date.UTC(2026, 10, 26), "BTC: the UTC day");
  const M = 6e4, H = 36e5, now = Date.now(), delay = 600, fT = Math.floor((now - delay * 1000) / M) * M - M;   // the forming 1m candle on a 10 min delayed feed
  const hl = iv => { const ms = CR.TF_MS[iv], e = Math.floor(now / ms) * ms; return Array.from({ length: 1000 }, (_, i) => { const t = e - (999 - i) * ms, x = 25000 + Math.cos(i / 7) * 30; return { t, o: String(x), h: String(x + 4), l: String(x - 4), c: String(x + 1), v: "3" }; }); };
  const rpc = async (m, req) => { if (m === "get") return null; if (m === "set") return true; if (/yahoo/.test(req.url)) throw new Error("query1.finance.yahoo.com answered 429");
    const b = JSON.parse(req.body); if (b.type !== "candleSnapshot") throw new Error("not needed"); return hl(b.req.interval); };
  const mk = (n, lastT) => Array.from({ length: n }, (_, k) => { const x = 26100 + Math.sin(k / 9) * 20 + k * 0.05; return [(lastT - (n - 1 - k) * M) / 1000, x, x + 1.25, x - 1, x + 0.25, 50 + k]; });
  const run = async (own, extra) => {
    const last = own[own.length - 1][0] * 1000, times = own.map((v, k) => [k * 4, v[0]]); times.push([1200, null]);
    const tv = { symbol: "CME_MINI:MNQ1!", resolution: "1", range: { from: own[0][0], to: own[own.length - 1][0] + 600 }, rightOffset: 5, barSpacing: 4, scaleWidth: 1220, times, lastBar: own[own.length - 1][0], lastClose: own[own.length - 1][4], bars: own, pane: { left: 100, top: 50, width: 1220, height: 700 }, ...extra };
    return CR.read({ rpc, mem: null }, { text: "CME_MINI:MNQ1!", venue: "tradingview", tf: "1m", tfHow: "the chart's own setting", sm: CR.mapSelection(tv, { whole: true }, null) });
  };
  const own = mk(300, fT); own[299][2] = own[299][1] + 500;   // the forming candle spikes: nothing closed may carry it
  const D = Math.floor(fT / H) * H - 8 * H, daily = [[(D - 48 * H) / 1000, 25500, 25900, 25400, 25800, 1], [(D - 24 * H) / 1000, 25800, 26436, 25997.5, 26300, 1], [D / 1000, 26068.5, 26700, 26000, 26100, 1]];
  const r = await run(own, { daily, delay, market: "market", tz });
  const lv = n => r.levels.find(l => l.name === n);
  assert.equal(lv("Prior day high").price, 26436); assert.equal(lv("Prior day low").price, 25997.5); assert.equal(lv("Day open").price, 26068.5);
  assert.ok(/TradingView's \d+ [A-Z][a-z]+ daily candle/.test(lv("Prior day high").note), lv("Prior day high").note);
  assert.ok(!lv("VWAP") && r.ctx.dayDrop.includes("VWAP"), "VWAP dropped: the chart's own 300 candles start after the day's open");
  assert.equal(r.name, "MNQ"); assert.ok(/10 min delayed/.test(r.label), r.label);
  assert.equal(r.delayMs, 600e3); assert.ok(!r.levels.some(l => l.price >= own[299][2] - 1), "the forming candle's spike is in no level");
  assert.ok(r.crt == null || r.crt.hi < own[299][2] - 1, "nor in the CRT range"); assert.ok(!r.stale);
  // the same chart stopped 2 h ago while the market is open: stale, no call; with the market shut it is just the last session
  const old = mk(300, fT - 2 * H), rs = await run(old, { daily, delay, market: "market", tz });
  assert.ok(rs.stale && rs.stale.own && rs.analysis.call.side === "NO TRADE" && /stopped/.test(rs.analysis.call.reason), JSON.stringify(rs.stale));
  assert.ok(!(await run(old, { daily, delay, market: "out_of_session", tz })).stale, "closed market: not stale");
  // no daily candles (a build 5 shell): the prior day is not on the chart's own 1m candles -> dropped, never filled from Hyperliquid
  const r5 = await run(own, { delay, market: "market" });
  assert.ok(!r5.levels.some(l => /Prior day/.test(l.name)) && r5.ctx.dayDrop.includes("prior day"), r5.levels.map(l => l.name).join());
});
test("v7 429 backoff 0.5/1/2/4 s (+jitter, under 10 s in all); then the last good candles, marked stale, no call", async () => {
  const W = CR.RETRY429, real = [...W.waits];
  assert.deepEqual(real, [500, 1000, 2000, 4000]); assert.ok(real.reduce((s, x) => s + x, 0) + real.length * W.jitter < 10000, "total wait under 10 s");
  W.waits = [5, 10, 20, 40]; W.jitter = 3;
  try {
    const now = Date.now(), ms = CR.TF_MS["15m"], e = Math.floor(now / ms) * ms;
    const snap = (iv, n = 1000) => { const m = CR.TF_MS[iv], ee = Math.floor(now / m) * m; return Array.from({ length: n }, (_, i) => { const x = 25000 + Math.sin(i / 9) * 40 + i * 0.1; return { t: ee - (n - 1 - i) * m, o: String(x), h: String(x + 6), l: String(x - 6), c: String(x + 2), v: "5" }; }); };
    // 4 x 429, then candles: the 5th try reads (the inspector's ~3.5 s storm fits inside the schedule)
    let calls = 0; const r4 = await CR.fetchFirst({ rpc: async (m) => { if (m === "get") return null; if (++calls <= 4) throw new Error("api.hyperliquid.xyz answered 429"); return snap("15m", 500); } }, "xyz:XYZ100", "hyperliquid", "15m", 500);
    assert.equal(calls, 5); assert.equal(r4.main.bars.length, 500);
    let c5 = 0; await assert.rejects(CR.fetchFirst({ rpc: async (m) => { if (m === "get") return null; c5++; throw new Error("api.hyperliquid.xyz answered 429"); } }, "xyz:XYZ100", "hyperliquid", "15m", 500), /429/);
    assert.equal(c5, 5 * CR.candidates("xyz:XYZ100", "hyperliquid").length, "1 try + 4 retries per source");
    // a good read saves its candles; then Hyperliquid refuses everything: the read goes on from the saved copy, stale, NO TRADE, said
    const store = new Map(); let down = false, fetches = 0;
    const rpc = async (m, req) => { if (m === "get") return store.has(req.key) ? store.get(req.key) : null; if (m === "set") { store.set(req.key, req.value); return true; }
      fetches++; if (down) throw new Error("api.hyperliquid.xyz answered 429"); const b = JSON.parse(req.body); if (b.type !== "candleSnapshot") throw new Error("not needed"); return snap(b.req.interval); };
    const st = () => ({ text: "xyz:XYZ100", venue: "hyperliquid", tf: "15m", tfHow: "the chart's own setting", sm: { mode: "whole" } });
    const ok1 = await CR.read({ rpc, mem: null }, st());
    assert.ok(!ok1.cached && !ok1.stale && store.get("cand.index").length === 1 && store.get("cand." + CR.candleId(st(), "15m")).bars.length === 1000);
    down = true; fetches = 0;
    const t0 = Date.now(), r = await CR.read({ rpc, mem: null }, st());
    assert.ok(r.cached && r.stale && r.stale.cached, "read from the saved copy, marked stale");
    assert.equal(r.analysis.call.side, "NO TRADE"); assert.ok(/^No call on saved candles: Hyperliquid xyz:XYZ100 did not answer now; the saved copy ends/.test(r.analysis.call.reason), r.analysis.call.reason);
    assert.ok(r.analysis.call.reason.length < 260); assert.ok(/saved .* Athens: Hyperliquid xyz:XYZ100 did not answer now, .*429/.test(r.label), r.label);
    assert.ok(/saved copy, \d\d:\d\d Athens/.test(r.labelShort), r.labelShort);
    assert.equal(r.lastT, ok1.lastT, "the saved candles, unchanged"); assert.ok(Date.now() - t0 < 3000);
    // the copy outlives the panel (storage), and a fresh panel's in-memory copy is not needed: drop it by reading another id first
    for (let k = 0; k < 7; k++) await CR.saveCandles(rpc, "x|" + k + "|15m", { src: "hl", id: "x" }, { bars: snap("15m", 130).map(b => ({ ...b })), label: "x" });
    assert.equal(store.get("cand.index").length, 6, "only the newest 6 markets kept"); assert.equal(store.get("cand.x|0|15m"), null, "the oldest copy removed");
    // nothing saved and every source refuses: an honest error, no read
    await assert.rejects(CR.read({ rpc, mem: null }, { ...st(), text: "xyz:GOLD" }), /Could not find candles .*429/);
  } finally { W.waits = real; W.jitter = 250; }
});
test("v7 labels: the 1m range says 1h; VWAP merged into the day open keeps its name; the source line is short with every fact in the full text", () => {
  const H = 36e5, M = 6e4, t0 = Date.UTC(2026, 10, 25, 14);
  const bars = Array.from({ length: 300 }, (_, i) => { const x = 100 + Math.sin(i / 10); return { t: t0 + i * M, o: x, h: x + 0.3, l: x - 0.3, c: x + 0.1, v: 1 }; });
  const cme = CR.crtState(bars, "1m", "cme"), utc = CR.crtState(bars, "1m", "utc"), u4 = CR.crtState(bars.map((b, i) => ({ ...b, t: t0 + i * 15 * M })), "15m", "cme");
  assert.equal(cme.ref, "1h"); assert.ok(/^CME session 1h/.test(cme.clockName) && !/4h/.test(cme.clockName), cme.clockName);
  assert.ok(/own 1h \(UTC\)/.test(utc.clockName), utc.clockName); assert.ok(/^CME session 4h/.test(u4.clockName), u4.clockName);
  const a = { price: 100, atr: 1, resistance: [], support: [] }, lv = CR.keyLevels(bars, "1m", a, { pdh: 103, pdl: 97, dayOpen: 100.5, vwap: 100.52 }, {}, "utc", null);
  const d = lv.find(l => l.name === "Day open"); assert.ok(d && d.also && d.also.includes("VWAP") && CR.lvName(d) === "Day open / VWAP" && !lv.some(l => l.name === "VWAP"), JSON.stringify(lv));
  const feed = "Hyperliquid xyz:XYZ100 ×1.0018 (to NQ1!'s own last price; Yahoo did not answer), cut to the chart's own candles (NQ=F did not answer: query1.finance.yahoo.com answered 429)";
  const main = { own: { n: 300, feed }, label: `TradingView's own 300 1m candles (its feed is 10 min delayed) from 27 Nov 09:00 Athens; older from ${feed}` };
  const s = CR.shortSource(main, "1m");
  assert.equal(s, "TradingView's own 300 1m candles · 10 min delayed · older: Hyperliquid xyz:XYZ100 ×1.0018"); assert.ok(s.length <= 100);
  assert.equal(CR.shortSource({ label: "Hyperliquid xyz:GOLD (Gold futures did not answer: 429)", fallback: { from: "GC=F" } }, "4h"), "Hyperliquid xyz:GOLD · standing in for GC=F");
});
