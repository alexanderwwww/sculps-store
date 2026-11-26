// Indicator math against known values, the call rules, the grader, symbol detection, and the Python parity.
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
  p = CR.fromPage({ url: "https://pro.kraken.com/prop/account/9/trade/gold-usd", title: "" }); assert.equal(CR.candidates(p.symbol, p.venue)[0].id, "GC=F");
  p = CR.fromPage({ url: "https://trader.ninjatrader.com/", title: "MNQ DEC25 - NinjaTrader" }); assert.equal(p.venue, "ninjatrader"); assert.equal(CR.candidates(p.symbol)[0].id, "NQ=F");
  for (const [t, want] of [["1", "1m"], ["60", "1h"], ["240", "4h"], ["D", "1d"], ["1D", "1d"], ["W", "1w"], ["15m", "15m"], ["4h", "4h"]]) assert.equal(CR.snapTf(CR.normTf(t)), want, t);
  assert.equal(CR.candidates("NQ")[0].id, "NQ=F"); assert.equal(CR.candidates("gold")[0].id, "GC=F"); assert.equal(CR.candidates("btc")[0].id, "BTCUSDT"); assert.equal(CR.candidates("SOL")[0].id, "SOLUSDT");
});
const PAR = process.env.CR_MEM_DIR ? process.env.CR_MEM_DIR + "/parity.json" : new URL("../ext/memory/parity.json", import.meta.url).pathname;
test("shape vector and projection match the Python builder exactly", { skip: !fs.existsSync(PAR) && "no parity.json" }, () => {
  const P = JSON.parse(fs.readFileSync(PAR)), bars = P.ohlcv.map(([o, h, l, c, v], i) => ({ t: i, o, h, l, c, v }));
  const meta = JSON.parse(fs.readFileSync(PAR.replace("parity.json", "mem.json")));
  for (const [i, want] of Object.entries(P.rows)) {
    const f = CR.shapeVector(bars, +i); want.forEach((w, d) => near(f[d], w, 1e-6, `row ${i} dim ${d}`));
    const q = []; for (let d = 0; d < meta.dims; d++) { let s = 0; for (let j = 0; j < f.length; j++) s += (f[j] - meta.mu[j]) / meta.sd[j] * meta.V[j][d]; q.push(Math.max(-127, Math.min(127, Math.round(s / meta.q)))); }
    P.proj[i].forEach((w, d) => assert.ok(Math.abs(q[d] - w) <= 1, `proj row ${i} dim ${d}: ${q[d]} vs ${w}`));
  }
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
