/* chartread engine: the whole read (data, indicators, score, call, pattern memory) and the panel UI.
   Runs inside the sandboxed panel page. The bundled copy is the fallback; a newer copy published on the
   chartread worker replaces it at the next read (version.json), so fixes land without a re-install.
   Pure functions are exported for the Node tests (test/*.test.mjs). */
(function (root) {
"use strict";
const ENGINE_BUILD = 9;

/* ------------------------------------------------------------------ indicators */
function ema(x, n) {
  const out = new Array(x.length).fill(NaN); if (x.length < n) return out;
  const a = 2 / (n + 1); let s = 0; for (let i = 0; i < n; i++) s += x[i];
  out[n - 1] = s / n; for (let i = n; i < x.length; i++) out[i] = out[i - 1] + a * (x[i] - out[i - 1]);
  return out;
}
function emaFrom(x, n, start) {
  const out = new Array(x.length).fill(NaN); if (x.length < start + n) return out;
  const a = 2 / (n + 1); let s = 0; for (let i = start; i < start + n; i++) s += x[i];
  out[start + n - 1] = s / n; for (let i = start + n; i < x.length; i++) out[i] = out[i - 1] + a * (x[i] - out[i - 1]);
  return out;
}
function atr(h, l, c, n = 14) {
  const tr = c.map((_, i) => i === 0 ? h[0] - l[0] : Math.max(h[i] - l[i], Math.abs(h[i] - c[i - 1]), Math.abs(l[i] - c[i - 1])));
  const out = new Array(c.length).fill(NaN); if (c.length < n) return out;
  let s = 0; for (let i = 0; i < n; i++) s += tr[i]; out[n - 1] = s / n;
  for (let i = n; i < c.length; i++) out[i] = (out[i - 1] * (n - 1) + tr[i]) / n;
  return out;
}
function rsi(c, n = 14) {
  const out = new Array(c.length).fill(NaN); if (c.length <= n) return out;
  let ag = 0, al = 0;
  for (let i = 1; i <= n; i++) { const d = c[i] - c[i - 1]; ag += Math.max(d, 0); al += Math.max(-d, 0); }
  ag /= n; al /= n; out[n] = al === 0 ? 100 : 100 - 100 / (1 + ag / al);
  for (let i = n + 1; i < c.length; i++) {
    const d = c[i] - c[i - 1]; ag = (ag * (n - 1) + Math.max(d, 0)) / n; al = (al * (n - 1) + Math.max(-d, 0)) / n;
    out[i] = al === 0 ? 100 : 100 - 100 / (1 + ag / al);
  }
  return out;
}
function macd(c) {
  const e12 = ema(c, 12), e26 = ema(c, 26), m = c.map((_, i) => e12[i] - e26[i]);
  const s = emaFrom(m, 9, 25); return { macd: m, signal: s, hist: m.map((v, i) => v - s[i]) };
}
/* swing points: a bar whose high (low) is the highest (lowest) of k bars each side */
function pivots(bars, k = 3, upto = bars.length - 1) {
  const hi = [], lo = [];
  for (let i = k; i <= upto - k; i++) {
    let isH = true, isL = true;
    for (let j = i - k; j <= i + k; j++) { if (j === i) continue;
      if (j < i ? bars[j].h > bars[i].h : bars[j].h >= bars[i].h) isH = false;
      if (j < i ? bars[j].l < bars[i].l : bars[j].l <= bars[i].l) isL = false; }
    if (isH) hi.push({ i, p: bars[i].h }); if (isL) lo.push({ i, p: bars[i].l });
  }
  return { hi, lo };
}
function structure(bars, piv) {
  const H = piv.hi.slice(-2), L = piv.lo.slice(-2);
  let trend = "range";
  if (H.length === 2 && L.length === 2) {
    if (H[1].p > H[0].p && L[1].p > L[0].p) trend = "up";
    else if (H[1].p < H[0].p && L[1].p < L[0].p) trend = "down";
  }
  // last break of structure: the latest close through the swing before it
  let bos = null;
  for (let j = bars.length - 1; j > 0 && !bos; j--) {
    const ph = [...piv.hi].reverse().find(p => p.i + 3 < j), pl = [...piv.lo].reverse().find(p => p.i + 3 < j);
    if (ph && bars[j].c > ph.p && bars[j - 1].c <= ph.p) bos = { dir: "up", level: ph.p, i: j };
    else if (pl && bars[j].c < pl.p && bars[j - 1].c >= pl.p) bos = { dir: "down", level: pl.p, i: j };
  }
  return { trend, bos, lastHighs: H, lastLows: L };
}
function levels(bars, piv, price) {
  const from = bars.length - 300;
  const res = piv.hi.filter(p => p.i >= from && p.p > price).map(p => p.p).sort((a, b) => a - b);
  const sup = piv.lo.filter(p => p.i >= from && p.p < price).map(p => p.p).sort((a, b) => b - a);
  const dedupe = (arr, tol) => arr.filter((v, i) => i === 0 || Math.abs(v - arr[i - 1]) > tol);
  return { res, sup, dedupe };
}
function candles(bars, A) {
  // the last closed bars: b1 newest
  const n = bars.length, out = [], b1 = bars[n - 1], b2 = bars[n - 2];
  const body = b => Math.abs(b.c - b.o), up = b => b.h - Math.max(b.o, b.c), dn = b => Math.min(b.o, b.c) - b.l, rng = b => b.h - b.l;
  if (b2.c < b2.o && b1.c > b1.o && b1.c >= b2.o && b1.o <= b2.c && body(b1) > body(b2))
    out.push({ name: "Bullish engulfing", bias: 3, text: "Buyers swallowed the last red candle: often a turn up." });
  if (b2.c > b2.o && b1.c < b1.o && b1.o >= b2.c && b1.c <= b2.o && body(b1) > body(b2))
    out.push({ name: "Bearish engulfing", bias: -3, text: "Sellers swallowed the last green candle: often a turn down." });
  for (const [b, tag] of [[b1, "last candle"], [b2, "candle before"]]) {
    if (rng(b) < 0.3 * A) continue;
    if (dn(b) >= 2 * body(b) && up(b) <= Math.max(body(b), 0.15 * rng(b)))
      { out.push({ name: "Hammer / bullish pin (" + tag + ")", bias: tag === "last candle" ? 2 : 1, text: "Price was pushed down and bought back up: buyers defended this level." }); break; }
    if (up(b) >= 2 * body(b) && dn(b) <= Math.max(body(b), 0.15 * rng(b)))
      { out.push({ name: "Shooting star / bearish pin (" + tag + ")", bias: tag === "last candle" ? -2 : -1, text: "Price was pushed up and sold back down: sellers defended this level." }); break; }
  }
  if (rng(b1) > 0 && body(b1) <= 0.1 * rng(b1)) out.push({ name: "Doji", bias: 0, text: "Indecision: neither side won the last candle." });
  if (b1.h < b2.h && b1.l > b2.l) out.push({ name: "Inside bar", bias: 0, text: "A pause inside the previous candle: a breakout is loading, direction not chosen yet." });
  return out;
}

/* ------------------------------------------------------------------ the read */
const TF_MS = { "1m": 6e4, "3m": 18e4, "5m": 3e5, "15m": 9e5, "30m": 18e5, "1h": 36e5, "2h": 72e5, "4h": 144e5, "1d": 864e5, "1w": 6048e5 };
const HTF = { "1m": ["5m", "15m"], "3m": ["15m", "1h"], "5m": ["15m", "1h"], "15m": ["1h", "4h"], "30m": ["1h", "4h"], "1h": ["4h", "1d"], "2h": ["4h", "1d"], "4h": ["1d", "1w"], "1d": ["1w", "1w"], "1w": ["1w", "1w"] };
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const r1 = x => Math.round(x * 10) / 10;
const sgn = x => x > 0 ? 1 : x < 0 ? -1 : 0;

function closedBars(bars, tf, now) {
  const last = bars[bars.length - 1];
  return last && last.t + TF_MS[tf] > now ? bars.slice(0, -1) : bars;
}
function htfBias(bars) {
  if (!bars || bars.length < 60) return { dir: 0, text: "not enough data" };
  const c = bars.map(b => b.c), e20 = ema(c, 20), e50 = ema(c, 50), i = c.length - 1;
  if (c[i] > e50[i] && e20[i] > e50[i]) return { dir: 1, text: "up" };
  if (c[i] < e50[i] && e20[i] < e50[i]) return { dir: -1, text: "down" };
  return { dir: 0, text: "sideways" };
}

/* everything except data fetching: bars (oldest first), the higher-timeframe bars, and the memory answer */
function analyze({ bars, tf, htf = [], now = Date.now(), instrument = {} }) {
  const all = bars, closed = closedBars(bars, tf, now);
  const c = all.map(b => b.c), h = all.map(b => b.h), l = all.map(b => b.l);
  const i = all.length - 1, price = c[i];
  const A = atr(h, l, c), e20 = ema(c, 20), e50 = ema(c, 50), e200 = ema(c, 200), R = rsi(c), M = macd(c);
  const a = A[i], factors = [];
  const add = (key, name, pts, max, text) => factors.push({ key, name, pts: r1(clamp(pts, -max, max)), max, text });

  // 1. trend: EMA stack and slope
  const stack = sgn(price - e20[i]) + sgn(e20[i] - e50[i]) + (isNaN(e200[i]) ? 0 : sgn(e50[i] - e200[i]));
  const slope = (e50[i] - e50[i - 10]) / a, sl = Math.abs(slope) > 0.1 ? sgn(slope) : 0;
  add("trend", "Trend", stack / 3 * 7 + sl * 3, 10,
    (stack >= 2 ? "Price above the 20/50" + (isNaN(e200[i]) ? "" : "/200") + " averages, stacked up" : stack <= -2 ? "Price below the 20/50" + (isNaN(e200[i]) ? "" : "/200") + " averages, stacked down" : "Averages tangled: no clean trend") +
    (sl > 0 ? ", 50 EMA rising." : sl < 0 ? ", 50 EMA falling." : ", 50 EMA flat."));

  // 2. market structure
  const piv = pivots(closed, 3), st = structure(closed, piv);
  const bosPts = st.bos ? (st.bos.dir === "up" ? 2 : -2) : 0;
  add("structure", "Structure", (st.trend === "up" ? 6 : st.trend === "down" ? -6 : 0) + bosPts, 8,
    (st.trend === "up" ? "Higher highs and higher lows." : st.trend === "down" ? "Lower highs and lower lows." : "No clean sequence of highs and lows.") +
    (st.bos ? ` Last break: ${st.bos.dir === "up" ? "above" : "below"} ${fmt(st.bos.level)}.` : ""));

  // 3. momentum
  const r = R[i];
  add("rsi", "RSI 14", r > 75 ? 1 : r < 25 ? -1 : (r - 50) / 15 * 4, 4,
    `RSI ${Math.round(r)}: ` + (r > 75 ? "overbought, stretched, late to buy." : r < 25 ? "oversold, stretched, late to sell." : r > 55 ? "buyers have the momentum." : r < 45 ? "sellers have the momentum." : "neutral."));
  const mh = M.hist[i], mhp = M.hist[i - 1];
  add("macd", "MACD", (mh > 0 ? 2 : -2) + (mh > mhp ? 2 : -2), 4,
    (mh > 0 ? "MACD above its signal" : "MACD below its signal") + (mh > mhp ? ", momentum building up." : ", momentum fading down."));

  // 4. volume vs average (last closed bar)
  const cb = closed[closed.length - 1], vols = closed.slice(-21, -1).map(b => b.v), vavg = vols.reduce((s, x) => s + x, 0) / Math.max(vols.length, 1);
  const vr = vavg > 0 ? cb.v / vavg : NaN, cdir = sgn(cb.c - cb.o);
  add("volume", "Volume", !isFinite(vr) ? 0 : vr > 1.3 ? 3 * cdir : vr > 1 ? 1.5 * cdir : 0, 3,
    !isFinite(vr) ? "No volume from this source." : `Last candle ${vr.toFixed(1)}x the 20-bar average` + (vr > 1.3 ? (cdir > 0 ? ": real buying behind it." : cdir < 0 ? ": real selling behind it." : ".") : ": little conviction."));

  // 5. support / resistance
  const lv = levels(closed, piv, price);
  const tol = 0.25 * a, sup = lv.dedupe(lv.sup, tol), res = lv.dedupe(lv.res, tol);
  const dS = sup.length ? (price - sup[0]) / a : null, dR = res.length ? (res[0] - price) / a : null;
  let locPts = 0, locText;
  if (dS !== null && dS < 1 && (dR === null || dR > 2)) { locPts = 5; locText = `Sitting on support ${fmt(sup[0])} with room above.`; }
  else if (dR !== null && dR < 1 && (dS === null || dS > 2)) { locPts = -5; locText = `Right under resistance ${fmt(res[0])}.`; }
  else if (dS !== null && dR !== null) { locPts = clamp((dR - dS) / 4 * 3, -3, 3); locText = `${r1(dS)} ATR above support, ${r1(dR)} ATR below resistance.`; }
  else if (dR === null) { locPts = 2; locText = "No swing high above in view: open sky."; }
  else { locPts = -2; locText = "No swing low below in view."; }
  add("levels", "Support / resistance", locPts, 5, locText);

  // 6. candle patterns on the last closed bars
  const pats = candles(closed, a);
  add("candles", "Candles", pats.reduce((s, p) => s + p.bias, 0), 4, pats.length ? pats.map(p => p.name).join(", ") + "." : "No notable pattern on the last candles.");

  // 7. higher timeframes
  const hb = htf.map(x => ({ tf: x.tf, ...htfBias(x.bars) }));
  const hsum = hb.reduce((s, x) => s + x.dir, 0);
  add("htf", "Higher timeframes", hb.length ? hsum / hb.length * 9 : 0, 9,
    hb.length ? hb.map(x => `${x.tf} ${x.text}`).join(", ") + "." : "Not available.");

  const sum = factors.reduce((s, f) => s + f.pts, 0);
  const score = Math.round(clamp(50 + sum, 0, 100));
  const label = score >= 80 ? "Strong bullish" : score >= 60 ? "Bullish" : score > 40 ? "Neutral" : score > 20 ? "Bearish" : "Strong bearish";
  const ctx = { price, atr: a, e20: e20[i], sup, res, htf: hb, hsum, st, rsi: r, tf, instrument };
  const call = makeCall(score, ctx);
  return { score, label, factors, price, atr: a, rsi: r, structure: st, support: sup.slice(0, 2), resistance: res.slice(0, 2), patterns: pats,
    htf: hb, hsum, locPts, macdDir: sgn(mh), lx: ctx, call, summary: summary(score, ctx, call), lastBarT: all[i].t };
}

function makeCall(score, x) {
  const htfUp = x.hsum > 0, htfDn = x.hsum < 0;
  let side = null, reason;
  if (score >= 65 && htfUp) side = "LONG";
  else if (score <= 35 && htfDn) side = "SHORT";
  else if (score >= 65) reason = `Score ${score} is bullish but the higher timeframes do not agree.`;
  else if (score <= 35) reason = `Score ${score} is bearish but the higher timeframes do not agree.`;
  else reason = `Score ${score} is not one-sided enough (needs 65+ for long, 35 or less for short).`;
  if (!side) return { side: "NO TRADE", reason };
  return levelsFor(side, x);
}
/* entry, stop and targets for a side (the v1 rules; the model decides IF there is a trade, these say where) */
function levelsFor(side, x) {
  const L = side === "LONG", a = x.atr, p = x.price;
  let entry = p, entryNote = "at market";
  if (L && p - x.e20 > a) { entry = x.e20; entryNote = "limit at the 20 EMA pullback"; }
  if (!L && x.e20 - p > a) { entry = x.e20; entryNote = "limit at the 20 EMA pullback"; }
  const swing = L ? x.sup.find(s => s < entry) : x.res.find(s => s > entry);
  let stop, stopNote;
  if (swing !== undefined && Math.abs(entry - swing) >= 0.5 * a && Math.abs(entry - swing) <= 3 * a) {
    stop = L ? swing - 0.15 * a : swing + 0.15 * a; stopNote = `beyond the swing ${L ? "low" : "high"} ${fmt(swing)}`;
  } else { stop = L ? entry - a : entry + a; stopNote = "1 ATR"; }
  const R = Math.abs(entry - stop), tp1 = L ? entry + R : entry - R;
  const next = L ? x.res.find(s => s > tp1 && s <= entry + 4 * R) : x.sup.find(s => s < tp1 && s >= entry - 4 * R);
  const tp2 = next !== undefined ? next : (L ? entry + 2 * R : entry - 2 * R);
  const out = { side, entry, entryNote, stop, stopNote, tp1, tp2, tp2Note: next !== undefined ? "next swing level" : "2R", rr: Math.abs(tp2 - entry) / R, risk: R };
  const inst = x.instrument || {};
  if (inst.prop) out.dollar = { per: "1 " + inst.prop, usd: R, rate: "$1 per point, Kraken Prop" };
  else if (inst.kind === "nq") out.dollar = { per: "1 MNQ", usd: R * 2, rate: "$2 per point" };
  if (inst.kind === "gold") out.dollar = { per: "1 MGC", usd: R * 10, rate: "$10 per $1" };
  return out;
}

function summary(score, x, call) {
  const up = x.htf.filter(h => h.dir > 0).map(h => h.tf), dn = x.htf.filter(h => h.dir < 0).map(h => h.tf);
  const own = x.st.trend === "up" ? "up" : x.st.trend === "down" ? "down" : "sideways";
  const l1 = up.length === x.htf.length && up.length ? `Trend up on ${up.join(" and ")}, ${x.tf} ${own}.`
    : dn.length === x.htf.length && dn.length ? `Trend down on ${dn.join(" and ")}, ${x.tf} ${own}.`
    : `${x.tf} ${own}; ${x.htf.map(h => `${h.tf} ${h.text}`).join(", ")}: timeframes disagree.`;
  const near = x.sup.length && (x.price - x.sup[0]) < x.atr ? `Near support ${fmt(x.sup[0])}` : x.res.length && (x.res[0] - x.price) < x.atr ? `Near resistance ${fmt(x.res[0])}` : "Mid-range";
  const r = Math.round(x.rsi), l2 = `${near}, RSI ${r} ${r > 70 ? "overbought" : r < 30 ? "oversold" : "not stretched"}.`;
  let l3;
  if (call.side === "LONG") l3 = `Buyers in control. Invalid below ${fmt(call.stop)}.`;
  else if (call.side === "SHORT") l3 = `Sellers in control. Invalid above ${fmt(call.stop)}.`;
  else l3 = score >= 60 ? "Leaning up, not clean enough to act." : score <= 40 ? "Leaning down, not clean enough to act." : "No side in control: wait for a cleaner chart.";
  return [l1, l2, l3];
}

/* ------------------------------------------------------------------ call record (graded with later candles) */
function gradeCall(call, bars, tf) {
  // bars that opened after the call was made; same-bar TP and SL counts as SL (the conservative reading)
  const L = call.side === "LONG", after = bars.filter(b => b.t >= call.t);
  let filled = call.entryNote === "at market", n = 0;
  for (const b of after) {
    n++;
    let fillBar = false;
    if (!filled) { if (L ? b.l <= call.entry : b.h >= call.entry) filled = fillBar = true; else { if (n >= 20) return "missed"; continue; } }
    const hitSL = L ? b.l <= call.stop : b.h >= call.stop, hitTP = L ? b.h >= call.tp1 : b.l <= call.tp1;
    // on the candle that fills a limit, the target may have printed BEFORE the fill (price came down to the limit from above):
    // that candle can only count against the call, never for it
    if (hitSL) return "sl"; if (hitTP && !fillBar) return "tp";
  }
  return "open";
}
/* the same grading with the result in R: +1 at TP1, -1 at the stop, the close of the last candle when neither was hit (mark to market),
   0 when a limit never filled. Fees are taken off later (they depend on the venue). */
function gradeR(call, bars) {
  const L = call.side === "LONG", d = L ? 1 : -1, risk = Math.abs(call.entry - call.stop);
  let filled = call.entryNote === "at market", n = 0;
  for (const b of bars) {
    n++; let fillBar = false;
    if (!filled) { if (L ? b.l <= call.entry : b.h >= call.entry) filled = fillBar = true; else { if (n >= 20) return { res: "missed", R: 0 }; continue; } }
    const hitSL = L ? b.l <= call.stop : b.h >= call.stop, hitTP = L ? b.h >= call.tp1 : b.l <= call.tp1;
    if (hitSL) return { res: "sl", R: -1 }; if (hitTP && !fillBar) return { res: "tp", R: Math.abs(call.tp1 - call.entry) / risk };
  }
  if (!filled) return { res: "missed", R: 0 };
  const last = bars[bars.length - 1]; return { res: "open", R: last ? d * (last.c - call.entry) / risk : 0 };
}
function record(calls) {
  const graded = calls.filter(c => c.result === "tp" || c.result === "sl");
  return { tp: graded.filter(c => c.result === "tp").length, graded: graded.length, open: calls.filter(c => !c.result || c.result === "open").length };
}

/* ------------------------------------------------------------------ pattern memory v2: real candles, aligned matches
   The memory is raw OHLC of 1.25M candles (blocks from every series). His exact selection (N bars) slides over every
   position: z-normalised ln(close) path, PAA prefilter (16 segments, prefix sums), exact rerank on the top 2,000 with the
   close path plus the high/low envelope. A match is kept only if its close path correlates >= 0.9 with his. */
function memIndex(mem) {
  if (mem.ix) return mem.ix;
  const m = mem.meta, n = m.n, b = mem.bin;
  const ix = { meta: m, n, t: new Uint32Array(b, 0, n), c: new Float32Array(b, 4 * n, n), o: new Int16Array(b, 8 * n, n), h: new Int16Array(b, 10 * n, n), l: new Int16Array(b, 12 * n, n),
    P1: new Float64Array(n + 1), P2: new Float64Array(n + 1), sc: m.scale || 1e4 };
  for (const [, st, len] of m.blocks) { const base = ix.c[st];
    for (let k = st; k < st + len; k++) { const x = ix.c[k] - base; ix.P1[k + 1] = ix.P1[k] + x; ix.P2[k + 1] = ix.P2[k] + x * x; } }
  mem.ix = ix; return ix;
}
function quickselect(a, k) {   // the k-th smallest value of a (a is reordered)
  let lo = 0, hi = a.length - 1;
  while (lo < hi) { const p = a[(lo + hi) >> 1]; let i = lo, j = hi;
    while (i <= j) { while (a[i] < p) i++; while (a[j] > p) j--; if (i <= j) { const t = a[i]; a[i] = a[j]; a[j] = t; i++; j--; } }
    if (k <= j) hi = j; else if (k >= i) lo = i; else return a[k]; }
  return a[k];
}
/* q: the selection, bars oldest first (o,h,l,c,t ms). tq: only windows whose outcome (H bars after) ended before this time (ms). */
function alignMatches(ix, q, { tq = Infinity, H = 50, minCorr = 0.9, K = 40, pre = 2000 } = {}) {
  const N = q.length; if (N < 12) return { matches: [], scanned: 0 };
  const qc = q.map(b => Math.log(b.c)); let mu = 0; for (const x of qc) mu += x; mu /= N;
  let sd = 0; for (const x of qc) sd += (x - mu) ** 2; sd = Math.sqrt(sd / N); if (!(sd > 0)) return { matches: [], scanned: 0 };
  const qz = qc.map(x => (x - mu) / sd), qh = q.map(b => (Math.log(b.h) - mu) / sd), ql = q.map(b => (Math.log(b.l) - mu) / sd);
  const S = Math.min(16, N), bd = Array.from({ length: S + 1 }, (_, k) => Math.round(k * N / S)), qp = new Float64Array(S), sl = new Float64Array(S);
  for (let k = 0; k < S; k++) { let s = 0; for (let j = bd[k]; j < bd[k + 1]; j++) s += qz[j]; sl[k] = bd[k + 1] - bd[k]; qp[k] = s / sl[k]; }
  const { t, P1, P2 } = ix, tqs = tq / 1000, dist = new Float32Array(ix.n), pos = new Int32Array(ix.n), blk = new Int32Array(ix.n); let cnt = 0;
  ix.meta.blocks.forEach(([si, st, len], bi) => {
    const bar = TF_MS[ix.meta.series[si].tf] / 1000;
    for (let s = st; s <= st + len - N - H; s++) {
      if (t[s + N - 1 + H] + bar > tqs) break;   // causal: the match and the 50 candles after it had CLOSED before the candle he selected last
      const a = P1[s], m = (P1[s + N] - a) / N, v = (P2[s + N] - P2[s]) / N - m * m; if (v <= 1e-14) continue;
      const isd = 1 / Math.sqrt(v); let d = 0;
      for (let k = 0; k < S; k++) { const z = ((P1[s + bd[k + 1]] - P1[s + bd[k]]) / sl[k] - m) * isd - qp[k]; d += z * z * sl[k]; }
      dist[cnt] = d; pos[cnt] = s; blk[cnt] = bi; cnt++;
    }
  });
  if (!cnt) return { matches: [], scanned: 0 };
  const take = Math.min(pre, cnt), thr = take < cnt ? quickselect(dist.slice(0, cnt), take - 1) : Infinity, cand = [];
  for (let r = 0; r < cnt && cand.length < take * 1.2; r++) if (dist[r] <= thr) cand.push(r);
  const sc = 1 / ix.sc, scored = [];
  for (const r of cand) {
    const s = pos[r]; let m = 0; for (let j = 0; j < N; j++) m += ix.c[s + j]; m /= N;
    let v = 0; for (let j = 0; j < N; j++) v += (ix.c[s + j] - m) ** 2; const msd = Math.sqrt(v / N); if (!(msd > 0)) continue;
    let dc = 0, de = 0;
    for (let j = 0; j < N; j++) { const cc = ix.c[s + j], z = (cc - m) / msd; dc += (z - qz[j]) ** 2;
      de += ((cc + ix.h[s + j] * sc - m) / msd - qh[j]) ** 2 + ((cc + ix.l[s + j] * sc - m) / msd - ql[j]) ** 2; }
    const corr = 1 - dc / (2 * N); if (corr < minCorr) continue;
    scored.push({ s, block: blk[r], corr, env: de / (2 * N), D: dc + 0.5 * de, m, msd });
  }
  scored.sort((a, b) => a.D - b.D);
  const out = [];
  for (const x of scored) {
    const [si] = ix.meta.blocks[x.block]; x.series = ix.meta.series[si]; x.tEnd = t[x.s + N - 1] * 1000;
    // one vote per moment: the same stretch of time on BTC and ETH (or two feeds of gold) is one past chart, not two
    const span = N / 2 * TF_MS[x.series.tf];
    if (out.some(y => (y.block === x.block && Math.abs(y.s - x.s) < N / 2) || (y.series.tf === x.series.tf && Math.abs(y.tEnd - x.tEnd) < span))) continue;
    x.ix = ix; out.push(x);
    if (out.length >= K) break;
  }
  return { matches: out, scanned: cnt, N, qmu: mu, qsd: sd };
}
/* the same search over several memories (the bundled one + the deep pack of his market): best first, one vote per moment */
function alignAll(ixs, q, opts = {}) {
  ixs = (Array.isArray(ixs) ? ixs : [ixs]).filter(Boolean);
  const K = opts.K || 40, parts = ixs.map(ix => alignMatches(ix, q, { ...opts, K: K * 2 }));
  const all = parts.flatMap(p => p.matches).sort((a, b) => a.D - b.D), out = [], N = q.length;
  for (const x of all) {
    const span = N / 2 * TF_MS[x.series.tf];
    if (out.some(y => (y.ix === x.ix && y.block === x.block && Math.abs(y.s - x.s) < N / 2) || (y.series.tf === x.series.tf && Math.abs(y.tEnd - x.tEnd) < span))) continue;
    out.push(x); if (out.length >= K) break;
  }
  return { matches: out, scanned: parts.reduce((s, p) => s + (p.scanned || 0), 0), N, memories: ixs.length };
}
/* the candles of a match in price, from the memory: N bars, plus `after` bars that followed */
function memBars(ix, s, N, after = 0) {
  const out = [], sc = 1 / ix.sc;
  for (let j = s; j < s + N + after; j++) { const c = ix.c[j]; out.push({ t: ix.t[j] * 1000, o: Math.exp(c + ix.o[j] * sc), h: Math.exp(c + ix.h[j] * sc), l: Math.exp(c + ix.l[j] * sc), c: Math.exp(c) }); }
  return out;
}
/* what each match did next for a call of `side` whose stop is rAtr of its own ATR away: TP1 (1R) first = 1, stop first = -1 */
function matchOutcome(ix, x, N, rAtr, H = 50) {
  const b = memBars(x.ix || ix, x.s, N, H), e = N - 1; let tr = 0;
  for (let j = e - 13; j <= e; j++) tr += Math.max(b[j].h - b[j].l, Math.abs(b[j].h - b[j - 1].c), Math.abs(b[j].l - b[j - 1].c));
  const A = tr / 14, C = b[e].c, R = rAtr * A, res = {};
  for (const d of [1, -1]) {
    let r = 0;
    for (let j = e + 1; j < b.length; j++) { const sl = d > 0 ? b[j].l <= C - R : b[j].h >= C + R, tp = d > 0 ? b[j].h >= C + R : b[j].l <= C - R;
      if (sl) { r = -1; break; } if (tp) { r = 1; break; } }
    res[d > 0 ? "long" : "short"] = r;
  }
  res.fwd10 = (b[Math.min(e + 10, b.length - 1)].c - C) / A;
  // plain facts for the panel: the move after 10 / 20 / 50 candles, in % of price
  res.pct = [10, 20, 50].map(k => (b[Math.min(e + k, b.length - 1)].c / C - 1) * 100);
  return res;
}
function matchVotes(ix, res, N, rLong, rShort) {
  let lt = 0, ls = 0, st = 0, ss = 0, f = 0;
  for (const x of res.matches) {
    const o1 = matchOutcome(ix, x, N, rLong), o2 = rShort === rLong ? o1 : matchOutcome(ix, x, N, rShort);
    x.out = { long: o1.long, short: o2.short, fwd10: o1.fwd10, pct: o1.pct };
    if (o1.long > 0) lt++; else if (o1.long < 0) ls++;
    if (o2.short > 0) st++; else if (o2.short < 0) ss++;
    f += o1.fwd10;
  }
  const n = res.matches.length;
  return { n, pLong: lt + ls ? lt / (lt + ls) : 0.5, pShort: st + ss ? st / (st + ss) : 0.5, fwd: n ? f / n : 0, lt, ls, st, ss };
}

/* ------------------------------------------------------------------ the analysis behind the call (Alex: "you need calculations there") */
/* the start of the candle that holds t, on the venue's clock. "cme": CME Globex opens 18:00 New York, so TradingView's NQ1!/GC1! 4h
   candles start 18:00, 22:00, 02:00, 06:00, 10:00, 14:00 New York (read off TradingView's own NQ1! 4h chart, 26 Nov 2026) and its day
   runs 18:00-17:00. Everything else ("utc"): Hyperliquid, Kraken and Binance cut 4h and days at 00:00 UTC. */
function bucketStart(t, ms, clock) {
  if (clock !== "cme" || ms > 864e5 || ms < 36e5) return Math.floor(t / ms) * ms;
  const p = tzParts(t, "America/New_York"), hh = (+p.hour - 18 + 24) % 24, L = ms / 36e5;   // tzParts leaves "00" as a string: +
  return t - ((hh % L) * 60 + +p.minute) * 60e3 - (t % 60e3);
}
/* where that candle ends: CME's last 4h candle of a session stops at the 17:00 New York close (a 3 h candle) */
function bucketEnd(t0, ms, clock) {
  const e = t0 + ms; if (clock !== "cme" || ms > 864e5) return e;
  for (let t = t0 + 36e5; t <= e; t += 36e5) if (+tzParts(t, "America/New_York").hour === 17) return t;
  return e;
}
/* the start of the candle before the one starting at r0: the candle of the last bar before r0 (skips weekends, holidays, halts) */
function prevBucket(bars, r0, ms, clock) {
  if (clock === "legacy") return r0 - ms;
  for (let k = bars.length - 1; k >= 0; k--) if (bars[k].t < r0) return bucketStart(bars[k].t, ms, clock);
  return null;
}
const SWEEP_REF = { "1m": "1h", "3m": "1h", "5m": "4h", "15m": "4h", "30m": "4h", "1h": "4h", "2h": "1d", "4h": "1d", "1d": "1w", "1w": "1w" };
/* the calendar date (UTC midnight ms) of t in tz */
const ymd = (t, tz) => { const p = tzParts(t, tz); return Date.UTC(p.year, p.month - 1, +p.day); };
const dayName = d => new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", day: "numeric", month: "short" }).format(new Date(d));
/* a daily candle's trading date and the weekday sessions it folds in, TradingView's way: CME's candle starts 17:00 Chicago the evening
   before (so its first trading date is the next day) and runs to its last bar; on Thanksgiving week TradingView's 27 Nov candle opens
   Wed 25 Nov 17:00 and holds the 26 Nov half session too (seen live 27 Nov: 1D bars 1795561200, 1795647600). end: a time inside its last bar */
function dailyDates(t0, end, tz) {
  const p = tzParts(t0, tz), first = ymd(t0, tz) + (+p.hour >= 12 ? 864e5 : 0), last = Math.max(first, ymd(end, tz)), fold = [];
  for (let d = first; d < last; d += 864e5) { const w = new Date(d).getUTCDay(); if (w && w !== 6) fold.push(d); }
  return { date: last, fold };
}
function context(bars, tf, a, clock = "legacy", day = null) {
  // bars: closed bars (oldest first), a = the analysis of them. Everything is measured, nothing is drawn.
  // clock: whose candles: "utc" (Hyperliquid, Kraken, Binance: days and 4h blocks start 00:00 UTC) or "cme" (TradingView NQ1!/GC1!:
  // the session opens 18:00 New York, so its 4h candles are 18-22-02-06-10-14 New York and its day is 18:00 to 17:00).
  // "legacy" (the default, what test/evaluate.mjs measured for EVAL): UTC blocks, the previous one = the block right before (empty after a gap)
  const n = bars.length, last = bars[n - 1], p = last.c, A = a.atr, tfm = TF_MS[tf], DAY = 864e5, dayIn = day;
  const out = {};
  // prior day high/low and today's open + VWAP (the venue's day)
  const d0 = bucketStart(last.t, DAY, clock), pd = prevBucket(bars, d0, DAY, clock), today = bars.filter(b => b.t >= d0), prev = pd != null ? bars.filter(b => b.t >= pd && b.t < d0) : [];
  // dd: TradingView's OWN daily candles (build 6 shell, chart on TradingView): prior day = its previous daily candle, day open = its
  // current one's open, exactly. VWAP only when the chart's own candles reach back to that open (never from another feed).
  const dd = dayIn && Array.isArray(dayIn.daily) && dayIn.daily.length >= 2 ? dayIn.daily : null, ownT0 = dayIn && dayIn.ownT0 != null ? dayIn.ownT0 : null;
  let k = -1; if (dd) for (let i = 0; i < dd.length; i++) if (dd[i].t <= last.t) k = i;
  out.dayDrop = [];
  if (tfm < DAY && dd && k >= 1) {
    const D = dd[k], P = dd[k - 1], tz = dayIn.tz || (clock === "cme" ? "America/Chicago" : "UTC");
    out.pdh = P.h; out.pdl = P.l; const mid = (P.h + P.l) / 2, half = (P.h - P.l) / 2 || A; out.pdPos = clamp((p - mid) / half, -2, 2);
    out.dayOpen = D.o; out.openDist = clamp((p - D.o) / A, -4, 4);
    const td = bars.filter(b => b.t >= D.t);
    if (td.length && bars[0].t < D.t && (ownT0 == null || ownT0 <= D.t)) {
      let pv = 0, vv = 0; for (const b of td) { const ty = (b.h + b.l + b.c) / 3, v = b.v > 0 ? b.v : 1; pv += ty * v; vv += v; }
      out.vwap = pv / vv; out.vwapDist = clamp((p - out.vwap) / A, -4, 4);
    } else { out.vwapDist = 0; out.dayDrop.push("VWAP"); }
    out.dayDef = { src: "tradingview", P: P.t, D: D.t, p: dailyDates(P.t, D.t - 60e3, tz), d: dailyDates(D.t, dd[k + 1] ? dd[k + 1].t - 60e3 : Math.max(last.t, dayIn.endT || 0), tz) };
  } else if (tfm < DAY && ownT0 != null && !(prev.length && today.length && pd >= ownT0)) {
    // TradingView without its daily candles (a build-5 shell, or the request failed) and the chart's own candles do not reach the prior
    // day (1m/5m load 300): that level is dropped, never filled from another feed (v5 did, from Hyperliquid xyz scaled to the chart:
    // 122-213 points off TradingView's own day on NQ1! 1m). Today's open and VWAP stay only when the chart's own candles hold the open.
    out.pdPos = 0; out.dayDrop.push("prior day");
    if (prev.length && today.length && d0 >= ownT0) {
      out.dayOpen = today[0].o; out.openDist = clamp((p - today[0].o) / A, -4, 4);
      let pv = 0, vv = 0; for (const b of today) { const ty = (b.h + b.l + b.c) / 3, v = b.v > 0 ? b.v : 1; pv += ty * v; vv += v; }
      out.vwap = pv / vv; out.vwapDist = clamp((p - out.vwap) / A, -4, 4);
    } else { out.openDist = 0; out.vwapDist = 0; out.dayDrop.push("day open", "VWAP"); }
  } else if (tfm < DAY && prev.length && today.length) {
    const pdh = Math.max(...prev.map(b => b.h)), pdl = Math.min(...prev.map(b => b.l)), mid = (pdh + pdl) / 2, half = (pdh - pdl) / 2 || A;
    out.pdh = pdh; out.pdl = pdl; out.pdPos = clamp((p - mid) / half, -2, 2);
    out.dayOpen = today[0].o; out.openDist = clamp((p - today[0].o) / A, -4, 4);
    let pv = 0, vv = 0; for (const b of today) { const ty = (b.h + b.l + b.c) / 3, v = b.v > 0 ? b.v : 1; pv += ty * v; vv += v; }
    out.vwap = pv / vv; out.vwapDist = clamp((p - out.vwap) / A, -4, 4);
  } else { out.pdPos = 0; out.openDist = 0; out.vwapDist = 0; }
  // CRT: the previous range candle was swept, then price closed back inside it
  const rms = TF_MS[SWEEP_REF[tf]], r0 = bucketStart(last.t, rms, clock), rp = prevBucket(bars, r0, rms, clock);
  const prevR = rp != null ? bars.filter(b => b.t >= rp && b.t < r0) : [], curR = bars.filter(b => b.t >= r0);
  out.sweep = 0;
  if (prevR.length && curR.length && rms > tfm) {
    const ph = Math.max(...prevR.map(b => b.h)), pl = Math.min(...prevR.map(b => b.l)), ch = Math.max(...curR.map(b => b.h)), cl = Math.min(...curR.map(b => b.l));
    const inside = p < ph && p > pl, up = ch > ph, dn = cl < pl;
    if (inside && up && !dn) out.sweep = -1; else if (inside && dn && !up) out.sweep = 1;
    out.range = { hi: ph, lo: pl, tf: SWEEP_REF[tf], t0: rp, t1: bucketEnd(rp, rms, clock) };
  }
  // failed breakout of the last swing high / low in the last 3 candles
  const piv = pivots(bars.slice(0, n - 3), 3), rh = piv.hi[piv.hi.length - 1], rl = piv.lo[piv.lo.length - 1], l3 = bars.slice(-3);
  out.failed = 0;
  if (rh && l3.some(b => b.h > rh.p) && p < rh.p) out.failed = -1;
  else if (rl && l3.some(b => b.l < rl.p) && p > rl.p) out.failed = 1;
  // break of structure, and whether it is a change of character (the break goes against the trend before it)
  const st = a.structure; out.bos = 0; out.choch = 0;
  if (st.bos && st.bos.i >= n - 12) {
    out.bos = st.bos.dir === "up" ? 1 : -1;
    const pb = pivots(bars.slice(0, st.bos.i), 3), before = structure(bars.slice(0, st.bos.i), pb).trend;
    if ((before === "down" && out.bos > 0) || (before === "up" && out.bos < 0)) out.choch = out.bos;
  }
  out.trend = st.trend === "up" ? 1 : st.trend === "down" ? -1 : 0;
  // volatility regime: where today's ATR sits among the last 500 bars
  const h = bars.map(b => b.h), l = bars.map(b => b.l), c = bars.map(b => b.c), AT = atr(h, l, c).slice(-500).filter(x => isFinite(x));
  out.atrPct = AT.length ? AT.filter(x => x <= A).length / AT.length : 0.5;
  // session (UTC hour of the next candle)
  const hr = new Date(last.t + tfm).getUTCHours();
  out.hour = hr; out.session = hr < 7 ? "asia" : hr < 13 ? "london" : hr < 21 ? "ny" : "late";
  return out;
}

/* The call: only a rule that beat the SAME-SIDE base rate after fees on held-out history, in that market and timeframe, may call
   (test/evaluate.mjs -> memory/judge.py -> memory/inject_eval.py). Everything else is NO TRADE with the measured reason. */
/*EVAL*/const EVAL = {"fees":{"NQ":0.0012000000000000001,"GOLD":0.0012000000000000001,"BTC":0.0011},"enabled":[],"tested":1,"built":"2026-11-26","cells":{"NQ 5m":{"feed":"duka_NAS100","charts":{"old":520,"test":265},"from_":1759433400000,"test_from":1783581300000,"to":1795596300000,"verdict":"no rule beat the same-side base rate on old data (best: failed breakout, 54% vs 49% base, p = 0.21, -1.71R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.50209,"net":-1.3108,"n":239,"gross":0.0060249,"m1":1097.4,"m2":0.037331},"SHORT":{"hit":0.5,"net":-1.3106,"n":242,"gross":0.0,"m1":1092.1,"m2":0.037142}},"base_old":{"LONG":{"hit":0.43681,"net":-1.784,"n":451,"gross":-0.12639,"m1":1381.3,"m2":0.052924},"SHORT":{"hit":0.52542,"net":-1.6666,"n":472,"gross":0.050847,"m1":1431.2,"m2":0.054972}},"rules":{"v1 score rules":{"old":{"n":202,"hit":0.47525,"base":0.4662,"p":0.42547,"net":-1.6438,"base_net":-1.745,"longs":135,"gross":-0.049505,"m1":1328.6,"m2":0.05101,"base_gross":-0.067601,"base_m1":1397.8,"base_m2":0.053603},"test":{"n":111,"hit":0.51351,"base":0.50085,"p":0.43173,"net":-1.2149,"base_net":-1.3107,"longs":45,"gross":0.027027,"m1":1034.9,"m2":0.035146,"base_gross":0.0024425,"base_m1":1094.3,"base_m2":0.037219},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":87,"hit":0.48276,"base":0.48061,"p":0.52686,"net":-1.6823,"base_net":-1.7259,"longs":44,"gross":-0.034483,"m1":1373.2,"m2":0.052757,"base_gross":-0.038788,"base_m1":1406.0,"base_m2":0.053936},"test":{"n":48,"hit":0.66667,"base":0.50113,"p":0.015802,"net":-1.0833,"base_net":-1.3107,"longs":26,"gross":0.33333,"m1":1180.5,"m2":0.04011,"base_gross":0.0032635,"base_m1":1095.0,"base_m2":0.037244},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":237,"hit":0.4557,"base":0.46672,"p":0.65789,"net":-1.8948,"base_net":-1.7443,"longs":157,"gross":-0.088608,"m1":1505.2,"m2":0.058074,"base_gross":-0.06656,"base_m1":1398.1,"base_m2":0.053615},"test":{"n":113,"hit":0.55752,"base":0.50076,"p":0.13291,"net":-1.142,"base_net":-1.3107,"longs":41,"gross":0.11504,"m1":1047.5,"m2":0.035527,"base_gross":0.002186,"base_m1":1094.0,"base_m2":0.037211},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":132,"hit":0.47727,"base":0.48246,"p":0.58205,"net":-1.8001,"base_net":-1.7235,"longs":64,"gross":-0.045455,"m1":1462.2,"m2":0.056062,"base_gross":-0.035084,"base_m1":1407.0,"base_m2":0.053979},"test":{"n":66,"hit":0.56061,"base":0.50108,"p":0.1993,"net":-1.2271,"base_net":-1.3107,"longs":34,"gross":0.12121,"m1":1123.6,"m2":0.038247,"base_gross":0.0031037,"base_m1":1094.8,"base_m2":0.037239},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":24,"hit":0.375,"base":0.45527,"p":0.84066,"net":-2.2872,"base_net":-1.7595,"longs":19,"gross":-0.25,"m1":1697.7,"m2":0.066202,"base_gross":-0.089462,"base_m1":1391.7,"base_m2":0.053351},"test":{"n":4,"hit":0.75,"base":0.50105,"p":0.31001,"net":-1.3523,"base_net":-1.3107,"longs":2,"gross":0.5,"m1":1543.6,"m2":0.053171,"base_gross":0.0030124,"base_m1":1094.8,"base_m2":0.037236},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":108,"hit":0.53704,"base":0.49424,"p":0.21298,"net":-1.7119,"base_net":-1.7079,"longs":38,"gross":0.074074,"m1":1488.3,"m2":0.057638,"base_gross":-0.011512,"base_m1":1413.6,"base_m2":0.054251},"test":{"n":68,"hit":0.48529,"base":0.50108,"p":0.64861,"net":-1.4984,"base_net":-1.3107,"longs":35,"gross":-0.029412,"m1":1224.1,"m2":0.041582,"base_gross":0.003101,"base_m1":1094.8,"base_m2":0.037239},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"NQ 15m":{"feed":"duka_NAS100","charts":{"old":174,"test":87},"from_":1759433400000,"test_from":1783645200000,"to":1795461300000,"verdict":"no rule beat the same-side base rate on old data (best: trend on both higher timeframes, 57% vs 49% base, p = 0.10, -0.77R after fees)","best":"trend on both higher timeframes","base":{"LONG":{"hit":0.38356,"net":-0.96015,"n":73,"gross":-0.23288,"m1":606.06,"m2":0.020603},"SHORT":{"hit":0.51948,"net":-0.69508,"n":77,"gross":0.038961,"m1":611.7,"m2":0.020755}},"base_old":{"LONG":{"hit":0.48,"net":-0.8759,"n":150,"gross":-0.04,"m1":696.58,"m2":0.026705},"SHORT":{"hit":0.51899,"net":-0.82031,"n":158,"gross":0.037975,"m1":715.24,"m2":0.027432}},"rules":{"v1 score rules":{"old":{"n":46,"hit":0.45652,"base":0.49271,"p":0.73854,"net":-0.82365,"base_net":-0.85777,"longs":31,"gross":-0.086957,"m1":613.91,"m2":0.023375,"base_gross":-0.014573,"base_m1":702.67,"base_m2":0.026942},"test":{"n":24,"hit":0.5,"base":0.44586,"p":0.37018,"net":-0.77079,"base_net":-0.83866,"longs":13,"gross":0.0,"m1":642.32,"m2":0.021656,"base_gross":-0.10828,"base_m1":608.65,"base_m2":0.020673},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":34,"hit":0.44118,"base":0.50179,"p":0.8103,"net":-0.94286,"base_net":-0.84484,"longs":15,"gross":-0.11765,"m1":687.68,"m2":0.026292,"base_gross":0.0035741,"base_m1":707.01,"base_m2":0.027111},"test":{"n":9,"hit":0.55556,"base":0.44397,"p":0.36637,"net":-0.86891,"base_net":-0.84234,"longs":5,"gross":0.11111,"m1":816.69,"m2":0.027791,"base_gross":-0.11206,"base_m1":608.57,"base_m2":0.02067},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":81,"hit":0.5679,"base":0.49203,"p":0.10465,"net":-0.76857,"base_net":-0.85874,"longs":56,"gross":0.1358,"m1":753.64,"m2":0.028906,"base_gross":-0.015934,"base_m1":702.34,"base_m2":0.026929},"test":{"n":38,"hit":0.42105,"base":0.48014,"p":0.81546,"net":-0.81187,"base_net":-0.77181,"longs":11,"gross":-0.15789,"m1":544.98,"m2":0.018618,"base_gross":-0.039729,"base_m1":610.07,"base_m2":0.020711},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":56,"hit":0.44643,"base":0.49949,"p":0.82344,"net":-1.0136,"base_net":-0.84811,"longs":28,"gross":-0.10714,"m1":755.39,"m2":0.028682,"base_gross":-0.0010127,"base_m1":705.91,"base_m2":0.027068},"test":{"n":21,"hit":0.52381,"base":0.44181,"p":0.29393,"net":-0.71273,"base_net":-0.84655,"longs":12,"gross":0.047619,"m1":633.62,"m2":0.021547,"base_gross":-0.11637,"base_m1":608.48,"base_m2":0.020668},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":12,"hit":0.41667,"base":0.48975,"p":0.78687,"net":-1.4291,"base_net":-0.862,"longs":9,"gross":-0.16667,"m1":1052.0,"m2":0.040841,"base_gross":-0.020506,"base_m1":701.25,"base_m2":0.026887},"test":{"n":6,"hit":0.5,"base":0.47417,"p":0.61197,"net":-0.76869,"base_net":-0.78344,"longs":2,"gross":0.0,"m1":640.58,"m2":0.021815,"base_gross":-0.051652,"base_m1":609.82,"base_m2":0.020704},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":32,"hit":0.34375,"base":0.49584,"p":0.97121,"net":-1.242,"base_net":-0.85332,"longs":19,"gross":-0.3125,"m1":774.59,"m2":0.028871,"base_gross":-0.0083228,"base_m1":704.16,"base_m2":0.027},"test":{"n":19,"hit":0.47368,"base":0.44079,"p":0.47676,"net":-0.93506,"base_net":-0.84854,"longs":11,"gross":-0.052632,"m1":735.36,"m2":0.024938,"base_gross":-0.11842,"base_m1":608.44,"base_m2":0.020667},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"NQ 1h":{"feed":"duka_NAS100","charts":{"old":342,"test":154},"from_":1513580400000,"test_from":1700211600000,"to":1792987200000,"verdict":"no rule beat the same-side base rate on old data (best: CRT sweep with the trend, 62% vs 49% base, p = 0.13, -0.23R after fees)","best":"CRT sweep with the trend","base":{"LONG":{"hit":0.42222,"net":-0.5916,"n":135,"gross":-0.15556,"m1":363.37,"m2":0.01662},"SHORT":{"hit":0.45714,"net":-0.53843,"n":140,"gross":-0.085714,"m1":377.26,"m2":0.017532}},"base_old":{"LONG":{"hit":0.48649,"net":-0.4064,"n":296,"gross":-0.027027,"m1":316.14,"m2":0.031295},"SHORT":{"hit":0.49677,"net":-0.40153,"n":310,"gross":-0.0064516,"m1":329.23,"m2":0.03321}},"rules":{"v1 score rules":{"old":{"n":127,"hit":0.51969,"base":0.48908,"p":0.27383,"net":-0.38402,"base_net":-0.40517,"longs":95,"gross":0.03937,"m1":352.82,"m2":0.034271,"base_gross":-0.021843,"base_m1":319.44,"base_m2":0.031777},"test":{"n":57,"hit":0.4386,"base":0.42957,"p":0.49847,"net":-0.56352,"base_net":-0.5804,"longs":45,"gross":-0.12281,"m1":367.26,"m2":0.015884,"base_gross":-0.14085,"base_m1":366.29,"base_m2":0.016812},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":61,"hit":0.44262,"base":0.49003,"p":0.80751,"net":-0.49556,"base_net":-0.40472,"longs":40,"gross":-0.11475,"m1":317.34,"m2":0.029989,"base_gross":-0.019944,"base_m1":320.65,"base_m2":0.031954},"test":{"n":45,"hit":0.37778,"base":0.43852,"p":0.83447,"net":-0.68493,"base_net":-0.56679,"longs":24,"gross":-0.24444,"m1":367.07,"m2":0.017656,"base_gross":-0.12296,"base_m1":369.85,"base_m2":0.017046},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":177,"hit":0.51412,"base":0.48904,"p":0.27681,"net":-0.39445,"base_net":-0.40519,"longs":133,"gross":0.028249,"m1":352.25,"m2":0.035355,"base_gross":-0.021912,"base_m1":319.4,"base_m2":0.031771},"test":{"n":79,"hit":0.40506,"base":0.42885,"p":0.70578,"net":-0.66191,"base_net":-0.5815,"longs":64,"gross":-0.18987,"m1":393.36,"m2":0.018076,"base_gross":-0.14229,"base_m1":366.01,"base_m2":0.016793},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":85,"hit":0.54118,"base":0.49254,"p":0.2152,"net":-0.31053,"base_net":-0.40353,"longs":35,"gross":0.082353,"m1":327.4,"m2":0.032182,"base_gross":-0.014924,"base_m1":323.84,"base_m2":0.032421},"test":{"n":45,"hit":0.51111,"base":0.43929,"p":0.20582,"net":-0.45675,"base_net":-0.5656,"longs":23,"gross":0.022222,"m1":399.15,"m2":0.018601,"base_gross":-0.12141,"base_m1":370.16,"base_m2":0.017066},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":24,"hit":0.625,"base":0.48992,"p":0.13142,"net":-0.23349,"base_net":-0.40478,"longs":16,"gross":0.25,"m1":402.91,"m2":0.040499,"base_gross":-0.020169,"base_m1":320.51,"base_m2":0.031933},"test":{"n":10,"hit":0.5,"base":0.42571,"p":0.43827,"net":-0.48241,"base_net":-0.58628,"longs":9,"gross":0.0,"m1":402.01,"m2":0.018185,"base_gross":-0.14857,"base_m1":364.76,"base_m2":0.016711},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":74,"hit":0.43243,"base":0.49288,"p":0.87625,"net":-0.52566,"base_net":-0.40337,"longs":28,"gross":-0.13514,"m1":325.44,"m2":0.034476,"base_gross":-0.014237,"base_m1":324.28,"base_m2":0.032485},"test":{"n":37,"hit":0.48649,"base":0.44393,"p":0.361,"net":-0.4268,"base_net":-0.55855,"longs":14,"gross":-0.027027,"m1":333.14,"m2":0.015069,"base_gross":-0.11214,"base_m1":372.01,"base_m2":0.017187},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"NQ 4h":{"feed":"duka_NAS100","charts":{"old":94,"test":41},"from_":1513670400000,"test_from":1701460800000,"to":1791230400000,"verdict":"no rule beat the same-side base rate on old data (best: CRT range sweep, 68% vs 43% base, p = 0.02, +0.15R after fees)","best":"CRT range sweep","base":{"LONG":{"hit":0.35897,"net":-0.48337,"n":39,"gross":-0.28205,"m1":167.77,"m2":0.0078055},"SHORT":{"hit":0.43243,"net":-0.3631,"n":37,"gross":-0.13514,"m1":189.97,"m2":0.0089217}},"base_old":{"LONG":{"hit":0.39024,"net":-0.40519,"n":82,"gross":-0.21951,"m1":154.73,"m2":0.015434},"SHORT":{"hit":0.46591,"net":-0.26735,"n":88,"gross":-0.068182,"m1":165.97,"m2":0.016876}},"rules":{"v1 score rules":{"old":{"n":34,"hit":0.41176,"base":0.4036,"p":0.53102,"net":-0.39968,"base_net":-0.38086,"longs":28,"gross":-0.17647,"m1":186.01,"m2":0.019813,"base_gross":-0.19281,"base_m1":156.71,"base_m2":0.015689},"test":{"n":20,"hit":0.25,"base":0.36265,"p":0.89993,"net":-0.70923,"base_net":-0.47736,"longs":19,"gross":-0.5,"m1":174.36,"m2":0.008271,"base_gross":-0.27471,"base_m1":168.88,"base_m2":0.0078613},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":13,"hit":0.69231,"base":0.42517,"p":0.047194,"net":0.18089,"base_net":-0.34157,"longs":7,"gross":0.38462,"m1":169.77,"m2":0.019351,"base_gross":-0.14967,"base_m1":159.92,"base_m2":0.0161},"test":{"n":9,"hit":0.33333,"base":0.39978,"p":0.77316,"net":-0.54596,"base_net":-0.41655,"longs":4,"gross":-0.33333,"m1":177.19,"m2":0.0079748,"base_gross":-0.20043,"base_m1":180.1,"base_m2":0.0084256},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":51,"hit":0.41176,"base":0.40063,"p":0.49225,"net":-0.38717,"base_net":-0.38627,"longs":44,"gross":-0.17647,"m1":175.58,"m2":0.017539,"base_gross":-0.19874,"base_m1":156.27,"base_m2":0.015632},"test":{"n":29,"hit":0.27586,"base":0.35897,"p":0.87004,"net":-0.67025,"base_net":-0.48337,"longs":29,"gross":-0.44828,"m1":184.98,"m2":0.0086488,"base_gross":-0.28205,"base_m1":167.77,"base_m2":0.0078055},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":22,"hit":0.68182,"base":0.43152,"p":0.015332,"net":0.14791,"base_net":-0.33,"longs":10,"gross":0.36364,"m1":179.77,"m2":0.018585,"base_gross":-0.13697,"base_m1":160.86,"base_m2":0.016221},"test":{"n":8,"hit":0.625,"base":0.42325,"p":0.2124,"net":0.048205,"base_net":-0.37814,"longs":1,"gross":0.25,"m1":168.16,"m2":0.0073476,"base_gross":-0.1535,"base_m1":187.2,"base_m2":0.0087822},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":7,"hit":0.71429,"base":0.39024,"p":0.085325,"net":0.14248,"base_net":-0.40519,"longs":7,"gross":0.42857,"m1":238.41,"m2":0.023329,"base_gross":-0.21951,"base_m1":154.73,"base_m2":0.015434},"test":{"n":1,"hit":1.0,"base":0.35897,"p":0.38438,"net":0.73313,"base_net":-0.48337,"longs":1,"gross":1.0,"m1":222.4,"m2":0.0095134,"base_gross":-0.28205,"base_m1":167.77,"base_m2":0.0078055},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":22,"hit":0.5,"base":0.42464,"p":0.30821,"net":-0.19836,"base_net":-0.34253,"longs":12,"gross":0.0,"m1":165.3,"m2":0.015962,"base_gross":-0.15073,"base_m1":159.84,"base_m2":0.01609},"test":{"n":8,"hit":0.375,"base":0.41407,"p":0.72054,"net":-0.47283,"base_net":-0.39317,"longs":2,"gross":-0.25,"m1":185.69,"m2":0.0089975,"base_gross":-0.17186,"base_m1":184.42,"base_m2":0.0086427},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"GOLD 5m":{"feed":"duka_XAUUSD","charts":{"old":540,"test":274},"from_":1759428600000,"test_from":1783598700000,"to":1795613700000,"verdict":"no rule beat the same-side base rate on old data (best: failed breakout, 54% vs 50% base, p = 0.22, -1.03R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.45492,"net":-1.2651,"n":244,"gross":-0.084088,"m1":984.21,"m2":0.23671},"SHORT":{"hit":0.55466,"net":-1.0237,"n":247,"gross":0.11141,"m1":945.92,"m2":0.2266}},"base_old":{"LONG":{"hit":0.49491,"net":-1.0125,"n":491,"gross":-0.010183,"m1":835.24,"m2":0.18755},"SHORT":{"hit":0.51107,"net":-0.98395,"n":497,"gross":0.022868,"m1":839.02,"m2":0.18855}},"rules":{"v1 score rules":{"old":{"n":199,"hit":0.52764,"base":0.50173,"p":0.25457,"net":-0.91813,"base_net":-1.0004,"longs":115,"gross":0.055276,"m1":811.18,"m2":0.18261,"base_gross":0.0037678,"base_m1":836.83,"base_m2":0.18797},"test":{"n":85,"hit":0.54118,"base":0.52063,"p":0.39285,"net":-0.99859,"base_net":-1.1061,"longs":29,"gross":0.082353,"m1":900.79,"m2":0.2162,"base_gross":0.044712,"base_m1":958.99,"base_m2":0.23005},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":81,"hit":0.4321,"base":0.50369,"p":0.91923,"net":-1.0423,"base_net":-0.99698,"longs":37,"gross":-0.1358,"m1":755.39,"m2":0.16881,"base_gross":0.0077702,"base_m1":837.29,"base_m2":0.18809},"test":{"n":41,"hit":0.60976,"base":0.50357,"p":0.11319,"net":-0.94685,"base_net":-1.1474,"longs":21,"gross":0.21951,"m1":971.97,"m2":0.23269,"base_gross":0.011278,"base_m1":965.53,"base_m2":0.23178},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":280,"hit":0.52143,"base":0.50195,"p":0.27684,"net":-0.96713,"base_net":-1.0,"longs":158,"gross":0.042857,"m1":841.65,"m2":0.18924,"base_gross":0.0042174,"base_m1":836.88,"base_m2":0.18799},"test":{"n":122,"hit":0.54098,"base":0.52604,"p":0.40484,"net":-1.0326,"base_net":-1.093,"longs":35,"gross":0.081967,"m1":928.81,"m2":0.22381,"base_gross":0.055326,"base_m1":956.91,"base_m2":0.2295},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":150,"hit":0.5,"base":0.50353,"p":0.56673,"net":-1.0871,"base_net":-0.99726,"longs":70,"gross":0.0,"m1":905.93,"m2":0.20389,"base_gross":0.0074438,"base_m1":837.25,"base_m2":0.18808},"test":{"n":64,"hit":0.54688,"base":0.50011,"p":0.26556,"net":-1.1139,"base_net":-1.1557,"longs":35,"gross":0.09375,"m1":1006.4,"m2":0.24122,"base_gross":0.0044979,"base_m1":966.86,"base_m2":0.23213},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":16,"hit":0.5625,"base":0.50501,"p":0.41684,"net":-0.89417,"base_net":-0.99465,"longs":6,"gross":0.125,"m1":849.31,"m2":0.19289,"base_gross":0.010473,"base_m1":837.6,"base_m2":0.18817},"test":{"n":6,"hit":0.83333,"base":0.52141,"p":0.13011,"net":-0.6576,"base_net":-1.1042,"longs":2,"gross":0.66667,"m1":1103.6,"m2":0.2592,"base_gross":0.046245,"base_m1":958.69,"base_m2":0.22997},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":118,"hit":0.54237,"base":0.50299,"p":0.22251,"net":-1.0319,"base_net":-0.99821,"longs":59,"gross":0.084746,"m1":930.52,"m2":0.21085,"base_gross":0.0063421,"base_m1":837.13,"base_m2":0.18805},"test":{"n":55,"hit":0.50909,"base":0.50569,"p":0.53382,"net":-1.2487,"base_net":-1.1422,"longs":27,"gross":0.018182,"m1":1055.8,"m2":0.2548,"base_gross":0.015439,"base_m1":964.72,"base_m2":0.23156},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"GOLD 15m":{"feed":"duka_XAUUSD","charts":{"old":180,"test":90},"from_":1759491000000,"test_from":1783659600000,"to":1795487400000,"verdict":"no rule beat the same-side base rate on old data (best: failed breakout, 55% vs 51% base, p = 0.38, -0.52R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.4875,"net":-0.64775,"n":80,"gross":-0.025,"m1":518.96,"m2":0.12438},"SHORT":{"hit":0.45679,"net":-0.73267,"n":81,"gross":-0.08642,"m1":538.54,"m2":0.12885}},"base_old":{"LONG":{"hit":0.5,"net":-0.55632,"n":160,"gross":0.0,"m1":463.6,"m2":0.1042},"SHORT":{"hit":0.52381,"net":-0.50563,"n":168,"gross":0.047619,"m1":461.04,"m2":0.10401}},"rules":{"v1 score rules":{"old":{"n":66,"hit":0.42424,"base":0.51263,"p":0.94063,"net":-0.68027,"base_net":-0.52944,"longs":31,"gross":-0.15152,"m1":440.63,"m2":0.10023,"base_gross":0.025253,"base_m1":462.24,"base_m2":0.1041},"test":{"n":32,"hit":0.40625,"base":0.46351,"p":0.7959,"net":-0.85579,"base_net":-0.71409,"longs":7,"gross":-0.1875,"m1":556.91,"m2":0.13368,"base_gross":-0.072984,"base_m1":534.26,"base_m2":0.12787},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":26,"hit":0.46154,"base":0.51099,"p":0.75828,"net":-0.52643,"base_net":-0.53293,"longs":14,"gross":-0.076923,"m1":374.59,"m2":0.082486,"base_gross":0.021978,"base_m1":462.42,"base_m2":0.10411},"test":{"n":11,"hit":0.45455,"base":0.48471,"p":0.69213,"net":-0.68967,"base_net":-0.65547,"longs":10,"gross":-0.090909,"m1":498.97,"m2":0.12167,"base_gross":-0.030584,"base_m1":520.74,"base_m2":0.12479},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":90,"hit":0.46667,"base":0.51111,"p":0.82874,"net":-0.61601,"base_net":-0.53267,"longs":48,"gross":-0.066667,"m1":457.79,"m2":0.10303,"base_gross":0.022222,"base_m1":462.41,"base_m2":0.10411},"test":{"n":57,"hit":0.36842,"base":0.46272,"p":0.94075,"net":-0.88177,"base_net":-0.71628,"longs":11,"gross":-0.26316,"m1":515.51,"m2":0.12351,"base_gross":-0.074567,"base_m1":534.76,"base_m2":0.12799},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":48,"hit":0.4375,"base":0.5129,"p":0.88294,"net":-0.68917,"base_net":-0.52886,"longs":22,"gross":-0.125,"m1":470.14,"m2":0.10591,"base_gross":0.025794,"base_m1":462.22,"base_m2":0.1041},"test":{"n":24,"hit":0.625,"base":0.47342,"p":0.099672,"net":-0.4143,"base_net":-0.68667,"longs":13,"gross":0.25,"m1":553.59,"m2":0.13283,"base_gross":-0.053151,"base_m1":527.93,"base_m2":0.12643},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":8,"hit":0.625,"base":0.51488,"p":0.39375,"net":-0.29298,"base_net":-0.52464,"longs":3,"gross":0.25,"m1":452.49,"m2":0.099871,"base_gross":0.029762,"base_m1":462.0,"base_m2":0.10408},"test":{"n":8,"hit":0.375,"base":0.46447,"p":0.8057,"net":-0.87761,"base_net":-0.71144,"longs":2,"gross":-0.25,"m1":523.01,"m2":0.12526,"base_gross":-0.071065,"base_m1":533.65,"base_m2":0.12773},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":40,"hit":0.55,"base":0.5131,"p":0.3787,"net":-0.52415,"base_net":-0.52844,"longs":18,"gross":0.1,"m1":520.13,"m2":0.11824,"base_gross":0.02619,"base_m1":462.19,"base_m2":0.10409},"test":{"n":21,"hit":0.47619,"base":0.46703,"p":0.55353,"net":-0.71748,"base_net":-0.70436,"longs":7,"gross":-0.047619,"m1":558.22,"m2":0.13209,"base_gross":-0.065947,"base_m1":532.01,"base_m2":0.12736},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"GOLD 1h":{"feed":"duka_XAUUSD","charts":{"old":299,"test":146},"from_":1550692800000,"test_from":1712862000000,"to":1792749600000,"verdict":"no rule beat the same-side base rate on old data (best: aligned matches 60%+, 57% vs 49% base, p = 0.16, -0.34R after fees)","best":"aligned matches 60%+","base":{"LONG":{"hit":0.47414,"net":-0.39764,"n":116,"gross":-0.051724,"m1":288.26,"m2":0.091778},"SHORT":{"hit":0.42336,"net":-0.5174,"n":137,"gross":-0.15328,"m1":303.43,"m2":0.096649}},"base_old":{"LONG":{"hit":0.46008,"net":-0.58209,"n":263,"gross":-0.079848,"m1":418.54,"m2":0.24356},"SHORT":{"hit":0.52416,"net":-0.45554,"n":269,"gross":0.048327,"m1":419.89,"m2":0.24427}},"rules":{"v1 score rules":{"old":{"n":111,"hit":0.48649,"base":0.48548,"p":0.52945,"net":-0.47062,"base_net":-0.53193,"longs":67,"gross":-0.027027,"m1":369.66,"m2":0.21588,"base_gross":-0.02904,"base_m1":419.07,"base_m2":0.24384},"test":{"n":41,"hit":0.46341,"base":0.46299,"p":0.56013,"net":-0.39708,"base_net":-0.42393,"longs":32,"gross":-0.073171,"m1":269.92,"m2":0.08472,"base_gross":-0.074018,"base_m1":291.59,"base_m2":0.092847},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":51,"hit":0.56863,"base":0.49023,"p":0.16309,"net":-0.33622,"base_net":-0.52254,"longs":27,"gross":0.13725,"m1":394.56,"m2":0.2329,"base_gross":-0.01953,"base_m1":419.17,"base_m2":0.2439},"test":{"n":24,"hit":0.29167,"base":0.44663,"p":0.9586,"net":-0.76399,"base_net":-0.46251,"longs":11,"gross":-0.41667,"m1":289.44,"m2":0.098142,"base_gross":-0.10674,"base_m1":296.48,"base_m2":0.094416},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":145,"hit":0.48276,"base":0.48483,"p":0.55298,"net":-0.50064,"base_net":-0.53322,"longs":89,"gross":-0.034483,"m1":388.47,"m2":0.22577,"base_gross":-0.030346,"base_m1":419.06,"base_m2":0.24384},"test":{"n":64,"hit":0.42188,"base":0.46303,"p":0.78416,"net":-0.49993,"base_net":-0.42384,"longs":50,"gross":-0.15625,"m1":286.4,"m2":0.090501,"base_gross":-0.073941,"base_m1":291.58,"base_m2":0.092843},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":92,"hit":0.41304,"base":0.4956,"p":0.95463,"net":-0.67667,"base_net":-0.51194,"longs":41,"gross":-0.17391,"m1":418.96,"m2":0.24283,"base_gross":-0.0087944,"base_m1":419.29,"base_m2":0.24396},"test":{"n":40,"hit":0.525,"base":0.4424,"p":0.18573,"net":-0.31928,"base_net":-0.47249,"longs":15,"gross":0.05,"m1":307.73,"m2":0.10124,"base_gross":-0.1152,"base_m1":297.74,"base_m2":0.094822},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":22,"hit":0.36364,"base":0.48047,"p":0.90533,"net":-0.74362,"base_net":-0.54183,"longs":15,"gross":-0.27273,"m1":392.41,"m2":0.22019,"base_gross":-0.039065,"base_m1":418.97,"base_m2":0.24379},"test":{"n":7,"hit":0.57143,"base":0.44512,"p":0.38494,"net":-0.098458,"base_net":-0.46607,"longs":3,"gross":0.14286,"m1":201.1,"m2":0.050306,"base_gross":-0.10976,"base_m1":296.93,"base_m2":0.094561},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":72,"hit":0.43056,"base":0.49479,"p":0.88695,"net":-0.69743,"base_net":-0.51354,"longs":33,"gross":-0.13889,"m1":465.45,"m2":0.27104,"base_gross":-0.01042,"base_m1":419.27,"base_m2":0.24395},"test":{"n":23,"hit":0.47826,"base":0.44544,"p":0.45735,"net":-0.39926,"base_net":-0.46533,"longs":10,"gross":-0.043478,"m1":296.48,"m2":0.086884,"base_gross":-0.10913,"base_m1":296.83,"base_m2":0.094531},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"GOLD 4h":{"feed":"duka_XAUUSD","charts":{"old":80,"test":39},"from_":1552406400000,"test_from":1712836800000,"to":1787760000000,"verdict":"no rule beat the same-side base rate on old data (best: CRT range sweep, 62% vs 46% base, p = 0.20, -0.01R after fees)","best":"CRT range sweep","base":{"LONG":{"hit":0.69697,"net":0.21752,"n":33,"gross":0.39394,"m1":147.02,"m2":0.049455},"SHORT":{"hit":0.33333,"net":-0.52935,"n":36,"gross":-0.33333,"m1":163.35,"m2":0.053954}},"base_old":{"LONG":{"hit":0.45588,"net":-0.33893,"n":68,"gross":-0.088235,"m1":208.91,"m2":0.12128},"SHORT":{"hit":0.47368,"net":-0.30766,"n":76,"gross":-0.052632,"m1":212.52,"m2":0.12425}},"rules":{"v1 score rules":{"old":{"n":26,"hit":0.5,"base":0.45862,"p":0.41034,"net":-0.23174,"base_net":-0.33412,"longs":22,"gross":0.0,"m1":193.12,"m2":0.11105,"base_gross":-0.082758,"base_m1":209.47,"base_m2":0.12173},"test":{"n":15,"hit":0.8,"base":0.67273,"p":0.21468,"net":0.3871,"base_net":0.16773,"longs":14,"gross":0.6,"m1":177.42,"m2":0.061392,"base_gross":0.34545,"base_m1":148.11,"base_m2":0.049755},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":10,"hit":0.3,"base":0.46478,"p":0.9134,"net":-0.64314,"base_net":-0.3233,"longs":5,"gross":-0.4,"m1":202.61,"m2":0.12066,"base_gross":-0.070433,"base_m1":210.72,"base_m2":0.12276},"test":{"n":5,"hit":0.4,"base":0.47879,"p":0.80417,"net":-0.37257,"base_net":-0.2306,"longs":2,"gross":-0.2,"m1":143.81,"m2":0.049935,"base_gross":-0.042424,"base_m1":156.82,"base_m2":0.052155},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":36,"hit":0.44444,"base":0.45835,"p":0.6311,"net":-0.32359,"base_net":-0.33459,"longs":31,"gross":-0.11111,"m1":177.07,"m2":0.10243,"base_gross":-0.08329,"base_m1":209.42,"base_m2":0.12169},"test":{"n":26,"hit":0.73077,"base":0.69697,"p":0.43579,"net":0.26682,"base_net":0.21752,"longs":26,"gross":0.46154,"m1":162.26,"m2":0.057254,"base_gross":0.39394,"base_m1":147.02,"base_m2":0.049455},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":13,"hit":0.61538,"base":0.46273,"p":0.20443,"net":-0.0092912,"base_net":-0.32691,"longs":8,"gross":0.23077,"m1":200.05,"m2":0.11926,"base_gross":-0.074542,"base_m1":210.3,"base_m2":0.12242},"test":{"n":6,"hit":0.33333,"base":0.57576,"p":0.95741,"net":-0.57647,"base_net":-0.031438,"longs":4,"gross":-0.33333,"m1":202.61,"m2":0.068479,"base_gross":0.15152,"base_m1":152.46,"base_m2":0.050955},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":5,"hit":0.6,"base":0.45944,"p":0.42779,"net":0.020145,"base_net":-0.33268,"longs":4,"gross":0.2,"m1":149.88,"m2":0.088095,"base_gross":-0.081115,"base_m1":209.64,"base_m2":0.12187},"test":{"n":4,"hit":0.5,"base":0.69697,"p":0.91942,"net":-0.25092,"base_net":0.21752,"longs":4,"gross":0.0,"m1":209.1,"m2":0.073002,"base_gross":0.39394,"base_m1":147.02,"base_m2":0.049455},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":17,"hit":0.47059,"base":0.46426,"p":0.57569,"net":-0.31368,"base_net":-0.32422,"longs":9,"gross":-0.058824,"m1":212.38,"m2":0.11664,"base_gross":-0.071481,"base_m1":210.61,"base_m2":0.12267},"test":{"n":4,"hit":0.5,"base":0.60606,"p":0.84112,"net":-0.25706,"base_net":0.030801,"longs":3,"gross":0.0,"m1":214.22,"m2":0.075957,"base_gross":0.21212,"base_m1":151.1,"base_m2":0.05058},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"BTC 5m":{"feed":"binance_BTCUSDT","charts":{"old":800,"test":399},"from_":1759719600000,"test_from":1783719600000,"to":1795659600000,"verdict":"no rule beat the same-side base rate on old data (best: failed breakout, 52% vs 48% base, p = 0.14, -0.94R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.45706,"net":-1.3273,"n":361,"gross":-0.085873,"m1":1128.6,"m2":0.015581},"SHORT":{"hit":0.48459,"net":-1.2637,"n":357,"gross":-0.029032,"m1":1122.5,"m2":0.015488}},"base_old":{"LONG":{"hit":0.48133,"net":-0.88246,"n":723,"gross":-0.037344,"m1":768.28,"m2":0.0095246},"SHORT":{"hit":0.47619,"net":-0.89305,"n":714,"gross":-0.047067,"m1":769.07,"m2":0.0095825}},"rules":{"v1 score rules":{"old":{"n":284,"hit":0.4507,"base":0.47876,"p":0.84275,"net":-0.87543,"base_net":-0.88775,"longs":142,"gross":-0.098592,"m1":706.21,"m2":0.0086967,"base_gross":-0.042205,"base_m1":768.68,"base_m2":0.0095535},"test":{"n":135,"hit":0.41481,"base":0.47093,"p":0.91819,"net":-1.0829,"base_net":-1.2953,"longs":67,"gross":-0.16566,"m1":833.82,"m2":0.011437,"base_gross":-0.057242,"base_m1":1125.5,"base_m2":0.015534},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":118,"hit":0.50847,"base":0.47915,"p":0.29271,"net":-0.65128,"base_net":-0.88694,"longs":68,"gross":0.016949,"m1":607.48,"m2":0.0076699,"base_gross":-0.041464,"base_m1":768.62,"base_m2":0.0095491},"test":{"n":54,"hit":0.53704,"base":0.47032,"p":0.1987,"net":-1.1562,"base_net":-1.2967,"longs":28,"gross":0.074074,"m1":1118.4,"m2":0.014715,"base_gross":-0.058505,"base_m1":1125.6,"base_m2":0.015536},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":408,"hit":0.45343,"base":0.47865,"p":0.85749,"net":-0.90622,"base_net":-0.88799,"longs":195,"gross":-0.093137,"m1":739.17,"m2":0.0092402,"base_gross":-0.04242,"base_m1":768.7,"base_m2":0.0095548},"test":{"n":196,"hit":0.42347,"base":0.47167,"p":0.92276,"net":-1.2754,"base_net":-1.2936,"longs":92,"gross":-0.14982,"m1":1023.3,"m2":0.014195,"base_gross":-0.055712,"base_m1":1125.3,"base_m2":0.015532},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":199,"hit":0.49749,"base":0.47833,"p":0.31919,"net":-0.95697,"base_net":-0.88863,"longs":83,"gross":-0.0050251,"m1":865.4,"m2":0.010528,"base_gross":-0.043012,"base_m1":768.74,"base_m2":0.0095583},"test":{"n":101,"hit":0.48515,"base":0.47042,"p":0.42193,"net":-1.2255,"base_net":-1.2965,"longs":52,"gross":-0.029703,"m1":1087.1,"m2":0.014625,"base_gross":-0.058297,"base_m1":1125.6,"base_m2":0.015536},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":34,"hit":0.44118,"base":0.47861,"p":0.7286,"net":-1.1115,"base_net":-0.88806,"longs":16,"gross":-0.11765,"m1":903.48,"m2":0.011036,"base_gross":-0.042491,"base_m1":768.7,"base_m2":0.0095552},"test":{"n":17,"hit":0.52941,"base":0.47326,"p":0.41258,"net":-1.4841,"base_net":-1.2899,"longs":7,"gross":0.058824,"m1":1402.7,"m2":0.019265,"base_gross":-0.052437,"base_m1":1125.0,"base_m2":0.015526},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":164,"hit":0.52439,"base":0.4786,"p":0.13661,"net":-0.93709,"base_net":-0.88807,"longs":77,"gross":0.04878,"m1":896.25,"m2":0.011101,"base_gross":-0.042502,"base_m1":768.7,"base_m2":0.0095553},"test":{"n":89,"hit":0.52809,"base":0.47222,"p":0.17107,"net":-1.1378,"base_net":-1.2923,"longs":40,"gross":0.05618,"m1":1085.4,"m2":0.014936,"base_gross":-0.054578,"base_m1":1125.2,"base_m2":0.01553},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"BTC 15m":{"feed":"binance_BTCUSDT","charts":{"old":1301,"test":650},"from_":1620063000000,"test_from":1737180900000,"to":1795590900000,"verdict":"no rule beat the same-side base rate on old data (best: aligned matches 60%+, 57% vs 50% base, p = 0.04, -0.18R after fees)","best":"aligned matches 60%+","base":{"LONG":{"hit":0.49656,"net":-0.47612,"n":582,"gross":-0.00033136,"m1":432.54,"m2":0.0050615},"SHORT":{"hit":0.4837,"net":-0.50653,"n":583,"gross":-0.027521,"m1":435.47,"m2":0.0050626}},"base_old":{"LONG":{"hit":0.50843,"net":-0.36866,"n":1186,"gross":0.017929,"m1":351.44,"m2":0.010723},"SHORT":{"hit":0.49292,"net":-0.39247,"n":1201,"gross":-0.012975,"m1":344.99,"m2":0.010525}},"rules":{"v1 score rules":{"old":{"n":445,"hit":0.53483,"base":0.50056,"p":0.080924,"net":-0.27037,"base_net":-0.38075,"longs":219,"gross":0.069663,"m1":309.12,"m2":0.0095313,"base_gross":0.0022339,"base_m1":348.17,"base_m2":0.010622},"test":{"n":221,"hit":0.50679,"base":0.48993,"p":0.33213,"net":-0.3844,"base_net":-0.49181,"longs":107,"gross":0.033168,"m1":379.61,"m2":0.0043387,"base_gross":-0.014357,"base_m1":434.05,"base_m2":0.0050621},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":179,"hit":0.56983,"base":0.50202,"p":0.040929,"net":-0.17744,"base_net":-0.3785,"longs":105,"gross":0.13966,"m1":288.27,"m2":0.0086626,"base_gross":0.005153,"base_m1":348.78,"base_m2":0.010641},"test":{"n":88,"hit":0.55682,"base":0.49043,"p":0.12728,"net":-0.32312,"base_net":-0.49064,"longs":46,"gross":0.11364,"m1":397.05,"m2":0.0045173,"base_gross":-0.013308,"base_m1":433.93,"base_m2":0.005062},"passed_old":false,"hit_old":true,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":687,"hit":0.49636,"base":0.50105,"p":0.61178,"net":-0.37462,"base_net":-0.37999,"longs":360,"gross":-0.0054383,"m1":335.62,"m2":0.0099897,"base_gross":0.0032192,"base_m1":348.37,"base_m2":0.010629},"test":{"n":335,"hit":0.49552,"base":0.48958,"p":0.43525,"net":-0.44466,"base_net":-0.49264,"longs":153,"gross":0.0039708,"m1":407.85,"m2":0.0048207,"base_gross":-0.015103,"base_m1":434.13,"base_m2":0.0050621},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":376,"hit":0.50266,"base":0.5013,"p":0.49947,"net":-0.39219,"base_net":-0.37961,"longs":203,"gross":0.0072211,"m1":363.1,"m2":0.011399,"base_gross":0.0037098,"base_m1":348.48,"base_m2":0.010632},"test":{"n":156,"hit":0.47436,"base":0.48956,"p":0.67719,"net":-0.55998,"base_net":-0.49269,"longs":71,"gross":-0.051282,"m1":462.46,"m2":0.0056718,"base_gross":-0.015146,"base_m1":434.13,"base_m2":0.0050621},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":96,"hit":0.52083,"base":0.50213,"p":0.39571,"net":-0.40696,"base_net":-0.37833,"longs":57,"gross":0.041667,"m1":407.84,"m2":0.013396,"base_gross":0.0053742,"base_m1":348.82,"base_m2":0.010643},"test":{"n":46,"hit":0.5,"base":0.48846,"p":0.49635,"net":-0.49978,"base_net":-0.49529,"longs":17,"gross":0.0,"m1":454.35,"m2":0.0056768,"base_gross":-0.017473,"base_m1":434.38,"base_m2":0.0050622},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":299,"hit":0.51839,"base":0.50133,"p":0.29718,"net":-0.40251,"base_net":-0.37957,"longs":162,"gross":0.036789,"m1":399.37,"m2":0.012682,"base_gross":0.0037689,"base_m1":348.49,"base_m2":0.010632},"test":{"n":148,"hit":0.52703,"base":0.48927,"p":0.20134,"net":-0.41823,"base_net":-0.49338,"longs":64,"gross":0.054054,"m1":429.35,"m2":0.0049819,"base_gross":-0.015763,"base_m1":434.2,"base_m2":0.0050621},"passed_old":false,"hit_old":false,"adj":1,"on":false}}},"BTC 1h":{"feed":"binance_BTCUSDT","charts":{"old":325,"test":161},"from_":1620378000000,"test_from":1737403200000,"to":1795003200000,"verdict":"failed breakout looked good on old data but did not hold on unseen data (51% vs 52% base, p = 0.58 after Holm, -0.22R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.5102,"net":-0.19486,"n":147,"gross":0.020408,"m1":195.7,"m2":0.0022879},"SHORT":{"hit":0.52055,"net":-0.17287,"n":146,"gross":0.041096,"m1":194.51,"m2":0.0022574}},"base_old":{"LONG":{"hit":0.52431,"net":-0.11543,"n":288,"gross":0.048611,"m1":149.13,"m2":0.0046491},"SHORT":{"hit":0.47297,"net":-0.21584,"n":296,"gross":-0.054054,"m1":147.07,"m2":0.0044562}},"rules":{"v1 score rules":{"old":{"n":100,"hit":0.51,"base":0.49864,"p":0.44932,"net":-0.12484,"base_net":-0.16564,"longs":50,"gross":0.02,"m1":131.67,"m2":0.0035063,"base_gross":-0.0027215,"base_m1":148.1,"base_m2":0.0045527},"test":{"n":56,"hit":0.625,"base":0.51593,"p":0.066857,"net":0.041805,"base_net":-0.18269,"longs":25,"gross":0.25,"m1":189.27,"m2":0.0021151,"base_gross":0.03186,"base_m1":195.04,"base_m2":0.002271},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":45,"hit":0.62222,"base":0.50035,"p":0.06838,"net":0.094388,"base_net":-0.16229,"longs":24,"gross":0.24444,"m1":136.42,"m2":0.004561,"base_gross":0.0007007,"base_m1":148.17,"base_m2":0.0045591},"test":{"n":28,"hit":0.60714,"base":0.51685,"p":0.22153,"net":-0.024012,"base_net":-0.18072,"longs":10,"gross":0.21429,"m1":216.63,"m2":0.0025399,"base_gross":0.033707,"base_m1":194.94,"base_m2":0.0022683},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":160,"hit":0.51875,"base":0.4996,"p":0.34241,"net":-0.12154,"base_net":-0.16375,"longs":83,"gross":0.0375,"m1":144.58,"m2":0.0042778,"base_gross":-0.0007965,"base_m1":148.14,"base_m2":0.0045563},"test":{"n":76,"hit":0.59211,"base":0.51578,"p":0.11187,"net":-0.017138,"base_net":-0.183,"longs":35,"gross":0.18421,"m1":183.04,"m2":0.0020898,"base_gross":0.031569,"base_m1":195.06,"base_m2":0.0022715},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":95,"hit":0.52632,"base":0.49891,"p":0.33279,"net":-0.11477,"base_net":-0.16511,"longs":48,"gross":0.052632,"m1":152.18,"m2":0.0044348,"base_gross":-0.0021811,"base_m1":148.11,"base_m2":0.0045537},"test":{"n":26,"hit":0.57692,"base":0.51617,"p":0.3359,"net":-0.05929,"base_net":-0.18218,"longs":11,"gross":0.15385,"m1":193.76,"m2":0.0023302,"base_gross":0.032343,"base_m1":195.02,"base_m2":0.0022703},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":30,"hit":0.6,"base":0.50719,"p":0.20182,"net":0.030789,"base_net":-0.1489,"longs":20,"gross":0.2,"m1":153.83,"m2":0.0045074,"base_gross":0.014389,"base_m1":148.45,"base_m2":0.0045848},"test":{"n":6,"hit":0.5,"base":0.5171,"p":0.68876,"net":-0.22922,"base_net":-0.1802,"longs":2,"gross":0.0,"m1":208.38,"m2":0.0025702,"base_gross":0.0342,"base_m1":194.91,"base_m2":0.0022676},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":81,"hit":0.60494,"base":0.49959,"p":0.036927,"net":0.039787,"base_net":-0.16378,"longs":42,"gross":0.20988,"m1":154.63,"m2":0.0042638,"base_gross":-0.00082026,"base_m1":148.14,"base_m2":0.0045562},"test":{"n":39,"hit":0.51282,"base":0.51524,"p":0.57554,"net":-0.21846,"base_net":-0.18415,"longs":20,"gross":0.025641,"m1":221.91,"m2":0.002587,"base_gross":0.030487,"base_m1":195.12,"base_m2":0.0022731},"passed_old":true,"hit_old":true,"adj":0.5755,"on":false}}},"BTC 4h":{"feed":"binance_BTCUSDT","charts":{"old":81,"test":40},"from_":1621252800000,"test_from":1737892800000,"to":1794052800000,"verdict":"no rule beat the same-side base rate on old data (best: trend on both higher timeframes, 52% vs 51% base, p = 0.54, -0.04R after fees)","best":"trend on both higher timeframes","base":{"LONG":{"hit":0.52778,"net":-0.044339,"n":36,"gross":0.055556,"m1":90.814,"m2":0.0010699},"SHORT":{"hit":0.43243,"net":-0.23617,"n":37,"gross":-0.13514,"m1":91.853,"m2":0.0010687}},"base_old":{"LONG":{"hit":0.48529,"net":-0.10251,"n":68,"gross":-0.029412,"m1":66.449,"m2":0.0020878},"SHORT":{"hit":0.5493,"net":0.023928,"n":71,"gross":0.098592,"m1":67.876,"m2":0.002128}},"rules":{"v1 score rules":{"old":{"n":19,"hit":0.36842,"base":0.50214,"p":0.91885,"net":-0.33377,"base_net":-0.069234,"longs":14,"gross":-0.26316,"m1":64.192,"m2":0.0017029,"base_gross":0.0042733,"base_m1":66.824,"base_m2":0.0020984},"test":{"n":12,"hit":0.33333,"base":0.48805,"p":0.91419,"net":-0.45365,"base_net":-0.12427,"longs":7,"gross":-0.33333,"m1":109.38,"m2":0.0012928,"base_gross":-0.023899,"base_m1":91.247,"base_m2":0.0010694},"passed_old":false,"hit_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":8,"hit":0.375,"base":0.5253,"p":0.8864,"net":-0.33573,"base_net":-0.023485,"longs":3,"gross":-0.25,"m1":77.934,"m2":0.0019941,"base_gross":0.05059,"base_m1":67.341,"base_m2":0.0021129},"test":{"n":4,"hit":0.0,"base":0.50394,"p":0.99421,"net":-1.1275,"base_net":-0.092298,"longs":3,"gross":-1.0,"m1":115.93,"m2":0.001559,"base_gross":0.0078829,"base_m1":91.073,"base_m2":0.0010696},"passed_old":false,"hit_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":33,"hit":0.51515,"base":0.50857,"p":0.53929,"net":-0.043994,"base_net":-0.05653,"longs":21,"gross":0.030303,"m1":67.542,"m2":0.0021889,"base_gross":0.017135,"base_m1":66.968,"base_m2":0.0021024},"test":{"n":16,"hit":0.375,"base":0.47415,"p":0.85298,"net":-0.36158,"base_net":-0.15225,"longs":7,"gross":-0.25,"m1":101.44,"m2":0.0012175,"base_gross":-0.051708,"base_m1":91.398,"base_m2":0.0010692},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":28,"hit":0.42857,"base":0.51958,"p":0.87603,"net":-0.20905,"base_net":-0.034773,"longs":13,"gross":-0.14286,"m1":60.176,"m2":0.0016057,"base_gross":0.039161,"base_m1":67.213,"base_m2":0.0021094},"test":{"n":17,"hit":0.58824,"base":0.47169,"p":0.23488,"net":0.077095,"base_net":-0.15718,"longs":7,"gross":0.17647,"m1":90.342,"m2":0.0010831,"base_gross":-0.056615,"base_m1":91.425,"base_m2":0.0010692},"passed_old":false,"hit_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":8,"hit":0.5,"base":0.50929,"p":0.65799,"net":-0.062631,"base_net":-0.055093,"longs":5,"gross":0.0,"m1":56.937,"m2":0.0017444,"base_gross":0.018589,"base_m1":66.984,"base_m2":0.0021029},"test":{"n":3,"hit":0.66667,"base":0.46421,"p":0.45034,"net":0.21793,"base_net":-0.17223,"longs":1,"gross":0.33333,"m1":104.91,"m2":0.0014182,"base_gross":-0.071572,"base_m1":91.506,"base_m2":0.0010691},"passed_old":false,"hit_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":15,"hit":0.33333,"base":0.51943,"p":0.95585,"net":-0.40511,"base_net":-0.035074,"longs":7,"gross":-0.33333,"m1":65.252,"m2":0.0016426,"base_gross":0.038857,"base_m1":67.21,"base_m2":0.0021093},"test":{"n":11,"hit":0.54545,"base":0.4671,"p":0.41309,"net":-0.0093734,"base_net":-0.16642,"longs":4,"gross":0.090909,"m1":91.166,"m2":0.0011361,"base_gross":-0.065793,"base_m1":91.475,"base_m2":0.0010691},"passed_old":false,"hit_old":false,"adj":1,"on":false}}}}};/*/EVAL*/
const RULES = {
  "v1 score rules": x => x.v1 === "LONG" || x.v1 === "SHORT" ? x.v1 : null,
  "aligned matches 60%+": x => { const v = x.votes; if (!v || v.n < 8) return null; return v.pLong >= 0.6 && v.pLong > v.pShort ? "LONG" : v.pShort >= 0.6 && v.pShort > v.pLong ? "SHORT" : null; },
  "trend on both higher timeframes": x => x.hsum >= x.htfN ? "LONG" : x.hsum <= -x.htfN ? "SHORT" : null,
  "CRT range sweep": x => x.ctx.sweep > 0 ? "LONG" : x.ctx.sweep < 0 ? "SHORT" : null,
  "CRT sweep with the trend": x => { const a = RULES["CRT range sweep"](x), b = RULES["trend on both higher timeframes"](x); return a && a === b ? a : null; },
  "failed breakout": x => x.ctx.failed > 0 ? "LONG" : x.ctx.failed < 0 ? "SHORT" : null,
};
/* which tested market a chart belongs to */
function marketGroup(inst, spec) {
  if (inst && inst.kind === "nq") return "NQ"; if (inst && inst.kind === "gold") return "GOLD";
  const id = String(spec && spec.id || "").toUpperCase(); return /^(BTC|XBT)/.test(id) && !/^xyz:/i.test(id) ? "BTC" : null;
}

/* ------------------------------------------------------------------ his account: what a round trip costs, and R after it (v4)
   Alex, 26 Nov 2026: fees for HIS account, defaulting to FundedNext MNQ. The tested table, the call gate and the $ per level use it. */
const ACCOUNTS = {
  fundednext: { id: "fundednext", name: "FundedNext MNQ", kind: "cme", com: 1.80, src: "about $1.80 a round trip per micro (FundedNext publishes no figure); you can change it" },
  bulenox: { id: "bulenox", name: "Bulenox MNQ", kind: "cme", com: 1.90, src: "Bulenox publishes no figure: $1.90 is the highest third-party MNQ number; you can change it" },
  // taker per side: Hyperliquid's base 0.045%; xyz markets (HIP-3) add the deployer's share (scale 1 = x2), growth mode takes 90% off
  // (xyz:XYZ100 growth mode on, xyz:GOLD off, read from Hyperliquid's own meta on 26 Nov 2026; the panel re-reads it live)
  hyperliquid: { id: "hyperliquid", name: "Hyperliquid", kind: "pct", taker: { NQ: 0.00009, GOLD: 0.0009, BTC: 0.00045 }, src: "taker per side from Hyperliquid's fee schedule and the xyz market's own settings" },
  krakenprop: { id: "krakenprop", name: "Kraken Prop", kind: "pct", taker: { NQ: 0.0004, GOLD: 0.0004, BTC: 0.0004 }, src: "0.04% of the trade per side (Kraken support); the holding swap (0.033% a day) is not counted" },
};
const ACCOUNT_DEFAULT = "fundednext";
const CONTRACT = { NQ: { sym: "MNQ", pv: 2, tick: 0.25 }, GOLD: { sym: "MGC", pv: 10, tick: 0.1 } };
const PCT_UNIT = { NQ: "XYZ100", GOLD: "GOLD" };   // Kraken Prop / Hyperliquid: 1 unit = $1 per point (index) / per $1 (gold)
const SLIP = 0.0002;   // % venues: slippage over a round trip (as the evaluation used); CME: 1 tick
function account(set) {
  const id = set && ACCOUNTS[set.id] ? set.id : ACCOUNT_DEFAULT, a = { ...ACCOUNTS[id] };
  if (a.kind === "cme" && set && set.com && set.com[id] > 0) { a.com = +set.com[id]; a.edited = true; }
  if (a.kind === "pct" && set && set.taker && set.taker[id]) a.taker = { ...a.taker, ...set.taker[id] };
  return a;
}
/* the account a market is costed on: BTC is not on a CME micro account, so its numbers stay on Hyperliquid's fees */
const acctFor = (acct, g) => acct.kind === "cme" && !CONTRACT[g] ? ACCOUNTS.hyperliquid : acct;
/* fees of one round trip in R, from the evaluation's fee-free parts: m1 = mean 1/risk (risk as a share of price), m2 = mean 1/(price x risk) */
function feeR(st, acct, g, pre = "") {
  const A = acctFor(acct, g);
  if (A.kind === "cme") { const k = CONTRACT[g]; return (A.com / k.pv + k.tick) * st[pre + "m2"]; }
  return (2 * (A.taker[g] != null ? A.taker[g] : A.taker.BTC) + SLIP) * st[pre + "m1"];
}
function netR(st, acct, g, pre = "") { if (!st || st[pre + "gross"] == null || st[pre + "m1"] == null) return null; return st[pre + "gross"] - feeR(st, acct, g, pre); }
/* what one round trip of 1 contract costs on his account, in money and in points, at this price */
function feeText(acct, g, price) {
  const A = acctFor(acct, g);
  if (A.kind === "cme") { const k = CONTRACT[g]; return `$${A.com.toFixed(2)} a round trip per ${k.sym} = ${(A.com / k.pv).toFixed(2)} pts, + 1 tick slip`; }
  const tk = A.taker[g] != null ? A.taker[g] : A.taker.BTC, f = 2 * tk + SLIP;
  return `${(tk * 100).toFixed(4).replace(/0+$/, "")}% a side + ${(SLIP * 100).toFixed(2)}% slip = ${fmtLike(f * price, price)} pts at ${fmt(price)}${A !== acct ? " (BTC: Hyperliquid fees)" : ""}`;
}
/* the call gate and the verdicts on HIS account's fees: the same pre-registered rules as judge.py (hit rate vs the same-side base is
   fee-free; net R > 0 old AND test now uses his fees; Holm over every rule that beat its base on old data, so it cannot be gamed by fees) */
function judgeFor(ev, acct) {
  const hits = [];
  for (const [key, c] of Object.entries(ev.cells)) for (const [name, r] of Object.entries(c.rules)) if (r.hit_old) hits.push({ key, name, r, g: c.feed && key.split(" ")[0] });
  hits.sort((x, y) => x.r.test.p - y.r.test.p);
  const enabled = [], verdict = {};
  hits.forEach((h, rank) => {
    h.adj = Math.min(1, h.r.test.p * (hits.length - rank));
    const no = netR(h.r.old, acct, h.g), nt = netR(h.r.test, acct, h.g);
    h.passedOld = no != null && no > 0; h.on = h.passedOld && h.adj < 0.05 && nt != null && nt > 0 && h.r.test.n >= 20;
    if (h.on) enabled.push({ g: h.g, tf: h.key.split(" ")[1], rule: h.name });
  });
  for (const [key, c] of Object.entries(ev.cells)) {
    const g = key.split(" ")[0], v = c.rules[c.best], o = v.old, t = v.test, h = hits.find(x => x.key === key && x.name === c.best);
    const on = enabled.find(e => `${e.g} ${e.tf}` === key), no = netR(o, acct, g), nt = netR(t, acct, g), A = acctFor(acct, g).name;
    verdict[key] = on ? `calls on: ${on.rule}` : !(h && h.passedOld)
      ? (o.n ? `no rule beat the same-side base rate on old data (best: ${c.best}, ${(o.hit * 100).toFixed(0)}% vs ${(o.base * 100).toFixed(0)}% base, p = ${o.p.toFixed(2)}, ${no >= 0 ? "+" : ""}${no.toFixed(2)}R after ${A} fees)` : "no rule made calls here")
      : (t.n ? `${c.best} looked good on old data but did not hold on unseen data (${(t.hit * 100).toFixed(0)}% vs ${(t.base * 100).toFixed(0)}% base, p = ${h.adj.toFixed(2)} after Holm, ${nt >= 0 ? "+" : ""}${nt.toFixed(2)}R after ${A} fees)` : `${c.best}: no calls on unseen data`);
  }
  return { enabled, verdict, hits };
}
/* Hyperliquid's taker per side, live: its fee schedule (tier 0) and each xyz market's growth mode / deployer share (rule 36) */
let hlFeeCache = null;
async function liveHlTaker(rpc) {
  if (!hlFeeCache) hlFeeCache = (async () => {
    const [uf, meta] = await Promise.all([rpc("fetch", { url: "https://api.hyperliquid.xyz/info", method: "POST", body: JSON.stringify({ type: "userFees", user: "0x0000000000000000000000000000000000000000" }) }),
      rpc("fetch", { url: "https://api.hyperliquid.xyz/info", method: "POST", body: JSON.stringify({ type: "meta", dex: "xyz" }) })]);
    const base = +uf.feeSchedule.cross; if (!(base > 0)) throw new Error("no fee schedule");
    const m = n => meta.universe.find(u => u.name === n) || {}, x = n => { const u = m(n); return base * (u.growthMode === "enabled" ? 0.1 : 1) * (1 + (+u.deployerFeeScale || 0)); };
    return { NQ: x("xyz:XYZ100"), GOLD: x("xyz:GOLD"), BTC: base, at: Date.now() };
  })().catch(e => { hlFeeCache = null; throw e; });
  return hlFeeCache;
}

/* ------------------------------------------------------------------ one chart, end to end (the panel and test/evaluate.mjs both run this) */
function decide(a, c, votes, ev, where = {}) {
  const x = { ctx: c, votes, hsum: a.hsum, htfN: Math.max(1, a.htf.length), v1: makeCall(a.score, a.lx).side };
  const lean = votes.n >= 8 ? (votes.pLong >= votes.pShort ? "LONG" : "SHORT") : sgn(a.hsum) >= 0 ? "LONG" : "SHORT";
  const base = { lean, agree: lean === "LONG" ? votes.pLong : votes.pShort };
  if (!ev) return { ...base, side: "NO TRADE", noEdge: true, reason: "No call: this engine carries no tested results." };
  const key = `${where.g} ${where.tf}`, cell = where.g ? ev.cells[key] : null;
  const J = where.acct ? judgeFor(ev, where.acct) : null;   // his account's fees decide (panel); evaluate.mjs: the shipped gate
  const on = (J ? J.enabled : ev.enabled || []).find(e => e.g === where.g && e.tf === where.tf);
  if (on) {
    const side = RULES[on.rule] ? RULES[on.rule](x) : null;
    if (!side) return { ...base, side: "NO TRADE", cell, rule: on.rule, reason: `No signal: ${on.rule} (the rule that passed the test on ${key}) is not set up on this chart.` };
    return { ...base, cell, rule: on.rule, ...levelsFor(side, a.lx) };
  }
  return { ...base, side: "NO TRADE", noEdge: true, cell, reason: cell ? `No call: on ${key}, ${J ? J.verdict[key] : cell.verdict}.`
    : `No call: only NQ, gold and BTC on 5m-4h are tested; ${where.g ? where.g + " " + where.tf : "this market"} has no test, so chartread does not call it.` };
}
/* bars: the candles up to his selection's end (the forming one last when live); closed: only finished candles.
   sel: how many of the last closed candles he selected. */
function evaluateChart({ bars, closed, tf, htf, ix, selN = 60, instrument = {}, now, ev = EVAL, g = null, clock = "legacy", acct = null, day = null }) {
  const analysis = analyze({ bars, tf, htf, now, instrument });
  const ctxA = context(closed, tf, analysis, clock, day);
  const N = clamp(Math.min(selN, closed.length - 20), 20, 200), sel = closed.slice(-N);
  const rLong = levelsFor("LONG", analysis.lx).risk / analysis.atr, rShort = levelsFor("SHORT", analysis.lx).risk / analysis.atr;
  let found = { matches: [], scanned: 0 }, votes = { n: 0, pLong: .5, pShort: .5, fwd: 0 };
  if (ix && (!Array.isArray(ix) || ix.length)) {
    found = alignAll(ix, sel, { tq: sel[sel.length - 1].t }); votes = matchVotes(null, found, N, rLong, rShort);
    // none at 90%: a choppy window is mostly noise and rarely repeats. Show the closest ones, labelled, never counted.
    if (!found.matches.length) { found.closest = alignAll(ix, sel, { tq: sel[sel.length - 1].t, minCorr: 0.7, K: 4 }).matches; matchVotes(null, { matches: found.closest }, N, rLong, rShort); }
  }
  analysis.call = decide(analysis, ctxA, votes, ev, { g, tf, acct });
  return { analysis, ctx: ctxA, found, votes, sel, N, rLong, rShort };
}

/* ------------------------------------------------------------------ symbols and data */
const FUT = [
  [/^(M?NQ\d*!?|NQ=F|MNQ=F|NAS100(USD)?|US100|USTEC|NDX|NQ[A-Z]\d{1,2}|MNQ[A-Z]\d{1,2})$/, "NQ=F", "nq", "Nasdaq 100 futures"],
  [/^(M?ES\d*!?|ES=F|SPX500(USD)?|US500|SPX|ES[A-Z]\d{1,2}|MES[A-Z]\d{1,2})$/, "ES=F", "es", "S&P 500 futures"],
  [/^(M?GC\d*!?|GC=F|MGC=F|XAUUSD|XAU|GOLD|GOLD-USD|GC[A-Z]\d{1,2}|MGC[A-Z]\d{1,2})$/, "GC=F", "gold", "Gold futures"],
  [/^(SI\d*!?|SIL\d*!?|XAGUSD|SILVER)$/, "SI=F", "silver", "Silver futures"],
  [/^(CL\d*!?|MCL\d*!?|USOIL|WTI|XTIUSD)$/, "CL=F", "oil", "Crude oil futures"],
  [/^(M?YM\d*!?|US30|DJI)$/, "YM=F", "dow", "Dow futures"],
];
function clean(s) { return String(s || "").trim().replace(/^.*:/, "").replace(/\s+/g, "").toUpperCase(); }
function candidates(raw, venue) {
  // returns data specs to try in order; the first that answers wins
  const text = String(raw || "").trim();
  if (/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(text)) return [{ src: "gecko", id: text, name: text.slice(0, 4) + "…" + text.slice(-4) }];
  if (venue === "hyperliquid" && text) return [{ src: "hl", id: text, name: text, kind: /XYZ100/i.test(text) ? "nq" : /GOLD/i.test(text) ? "gold" : "" }];
  if (venue === "kraken-prop" && text) {
    // try Hyperliquid's xyz market of the same name first (that is Kraken Prop's price source); a crypto pair falls through to Binance
    // Kraken Prop's own route format (its app code, 26 Nov 2026): /trade/<base>-<quote>, or margin-<base>-<quote> with leverage
    const base = decodeURIComponent(text).replace(/^margin[-_]/i, "").split(/[-_/]/)[0].replace(/[^a-z0-9]/gi, "").toUpperCase();
    const kind = /^(XYZ100|US100|NAS100)$/.test(base) ? "nq" : base === "GOLD" ? "gold" : base === "SP500" ? "es" : "";
    return [{ src: "hl", id: "xyz:" + base, name: base + " (Kraken Prop)", short: base, kind, prop: base }, ...candidates(base, "")];
  }
  let s = clean(text);
  const XYZ = { nq: "xyz:XYZ100", gold: "xyz:GOLD", es: "xyz:SP500", silver: "xyz:SILVER" };
  for (const [re, y, kind, name] of FUT) if (re.test(s)) return [{ src: "yahoo", id: y, name, kind, short: y.replace("=F", "") },
    ...(XYZ[kind] ? [{ src: "hl", id: XYZ[kind], name: `${XYZ[kind]} (Hyperliquid, Yahoo did not answer)`, kind, short: XYZ[kind].slice(4) }] : [])];
  s = s.replace(/(PERP|\.P)$/, "").replace(/[-_/]/g, "");
  if (s === "XBT" || s.startsWith("XBT")) s = s.replace("XBT", "BTC");
  const base = s.replace(/(USDT|USDC|BUSD|USD|PERP)$/, "") || s;
  const out = [{ src: "binance", id: base + "USDT", name: base + "/USDT" }];
  out.push({ src: "hl", id: base, name: base + " (Hyperliquid)" });
  if (/^[A-Z.^]{1,6}$/.test(s)) out.push({ src: "yahoo", id: s, name: s });
  return out;
}

/* a CME future (Yahoo NQ=F/GC=F..., or Hyperliquid's xyz market standing in for one): its candles follow the CME session clock */
const cmeSpec = spec => !!spec && ((spec.src === "yahoo" && /=F$/.test(spec.id)) || !!spec.scale);
const YAHOO = { "1m": ["1m", "5d"], "3m": ["2m", "5d"], "5m": ["5m", "30d"], "15m": ["15m", "60d"], "30m": ["30m", "60d"], "1h": ["60m", "90d"], "2h": ["60m", "180d", 2], "4h": ["60m", "1y", 4], "1d": ["1d", "3y"], "1w": ["1wk", "10y"] };
const GECKO = { "1m": ["minute", 1], "3m": ["minute", 1], "5m": ["minute", 5], "15m": ["minute", 15], "30m": ["minute", 15], "1h": ["hour", 1], "2h": ["hour", 1], "4h": ["hour", 4], "1d": ["day", 1], "1w": ["day", 1] };
function aggregate(bars, ms, clock = "utc") {
  const out = []; for (const b of bars) { const t = bucketStart(b.t, ms, clock), last = out[out.length - 1];
    if (last && last.t === t) { last.h = Math.max(last.h, b.h); last.l = Math.min(last.l, b.l); last.c = b.c; last.v += b.v; }
    else out.push({ t, o: b.o, h: b.h, l: b.l, c: b.c, v: b.v }); }
  return out;
}
async function fetchBars(rpc, spec, tf, limit = 500) {
  const now = Date.now();
  if (spec.src === "binance") {
    let j;
    for (const host of ["https://data-api.binance.vision", "https://api.binance.com"]) {
      j = await rpc("fetch", { url: `${host}/api/v3/klines?symbol=${spec.id}&interval=${tf}&limit=${limit}` }).catch(e => ({ error: String(e) }));
      if (Array.isArray(j)) break;
    }
    if (!Array.isArray(j) || !j.length) throw new Error("Binance has no " + spec.id);
    return { bars: j.map(r => ({ t: r[0], o: +r[1], h: +r[2], l: +r[3], c: +r[4], v: +r[5] })), label: "Binance " + spec.id };
  }
  if (spec.src === "hl") {
    // standing in for a CME future: its 4h candles are the CME session's (18:00 New York), built from its 1h, not Hyperliquid's UTC 4h
    if (spec.scale && tf === "4h") { const h = await fetchBars(rpc, spec, "1h", Math.min(5000, limit * 4)); return { ...h, bars: aggregate(h.bars, TF_MS["4h"], "cme").slice(-limit), label: h.label + " (4h on CME hours)" }; }
    const j = await rpc("fetch", { url: "https://api.hyperliquid.xyz/info", method: "POST", body: JSON.stringify({ type: "candleSnapshot", req: { coin: spec.id, interval: tf, startTime: now - limit * TF_MS[tf] } }) });
    if (!Array.isArray(j) || j.length < 30) throw new Error("Hyperliquid has no " + spec.id);
    let bars = j.map(c => ({ t: c.t, o: +c.o, h: +c.h, l: +c.l, c: +c.c, v: +c.v }));
    if (spec.scale) {   // standing in for a stale CME future (see fetchFirst): its price level, and only the hours CME trades
      const k = spec.scale; bars = bars.map(b => ({ ...b, o: b.o * k, h: b.h * k, l: b.l * k, c: b.c * k }));
      if (TF_MS[tf] <= 36e5) bars = bars.filter(b => cmeOpen(b.t));
    }
    return { bars, label: "Hyperliquid " + spec.id + (spec.scale ? ` ×${spec.scale.toFixed(4)} (to ${spec.for}'s ${spec.why || "live price; its own candles are stale"})` : "") };
  }
  if (spec.src === "yahoo") {
    const [iv, range, agg] = YAHOO[tf]; let j;
    for (const host of ["query1", "query2"]) {
      j = await rpc("fetch", { url: `https://${host}.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(spec.id)}?interval=${iv}&range=${range}` }).catch(e => ({ error: String(e) }));
      if (j && j.chart && j.chart.result) break;
    }
    const r = j && j.chart && j.chart.result && j.chart.result[0];
    if (!r || !r.timestamp) throw new Error("Yahoo has no " + spec.id + (j && j.error ? " (" + j.error + ")" : ""));
    const q = r.indicators.quote[0]; let bars = [];
    r.timestamp.forEach((t, k) => { if (q.open[k] != null && q.close[k] != null && q.high[k] != null && q.low[k] != null) bars.push({ t: t * 1000, o: q.open[k], h: q.high[k], l: q.low[k], c: q.close[k], v: q.volume[k] || 0 }); });
    const rawMs = { "1m": 6e4, "2m": 12e4, "5m": 3e5, "15m": 9e5, "30m": 18e5, "60m": 36e5, "1d": 864e5, "1wk": 6048e5 }[iv];
    const rawEnd = bars.length ? bars[bars.length - 1].t + rawMs : 0;
    if (agg) bars = aggregate(bars, TF_MS[tf], cmeSpec(spec) ? "cme" : "utc");   // NQ=F / GC=F 4h: CME session candles, as TradingView draws them
    // Yahoo's intraday feed can stop while its quote keeps moving (seen 26 Nov 2026: candles ended 06:45 Athens, quote live at 15:18)
    const mt = (r.meta.regularMarketTime || 0) * 1000;
    const stale = mt - rawEnd > Math.max(2 * rawMs, 30 * 60e3) ? { since: bars[bars.length - 1].t, live: r.meta.regularMarketPrice, liveAt: mt } : null;
    return { bars: bars.slice(-limit), label: "Yahoo " + spec.id + (agg ? ` (${tf} built from 1h)` : ""), stale };
  }
  if (spec.src === "gecko") {
    if (!spec.pool) {
      const pairs = await rpc("fetch", { url: "https://api.dexscreener.com/token-pairs/v1/solana/" + spec.id });
      if (!Array.isArray(pairs) || !pairs.length) throw new Error("No pool found for this token");
      // price comes from where people trade now: the pair with the most volume in the last hour
      pairs.sort((a, b) => ((b.volume || {}).h1 || 0) - ((a.volume || {}).h1 || 0));
      spec.pool = pairs[0].pairAddress; spec.name = (pairs[0].baseToken || {}).symbol || spec.name;
    }
    const [unit, agg] = GECKO[tf];
    const j = await rpc("fetch", { url: `https://api.geckoterminal.com/api/v2/networks/solana/pools/${spec.pool}/ohlcv/${unit}?aggregate=${agg}&limit=1000&currency=usd` });
    const list = j && j.data && j.data.attributes && j.data.attributes.ohlcv_list;
    if (!list || !list.length) throw new Error("GeckoTerminal has no candles for this pool");
    let bars = list.map(r => ({ t: r[0] * 1000, o: r[1], h: r[2], l: r[3], c: r[4], v: r[5] })).sort((a, b) => a.t - b.t);
    if (GECKO[tf][0] !== (tf.endsWith("m") ? "minute" : tf.endsWith("h") ? "hour" : "day") || (tf === "30m" || tf === "2h" || tf === "1w")) bars = aggregate(bars, TF_MS[tf]);
    return { bars: bars.slice(-limit), label: "GeckoTerminal " + spec.name + (tf === "30m" || tf === "2h" || tf === "1w" ? ` (${tf} built)` : "") };
  }
  throw new Error("unknown source");
}

/* page detection result -> symbol text, venue, timeframe */
function normTf(s) {
  if (!s) return null; s = String(s).trim();
  const m = s.match(/^(\d+)\s*(s|m|min|h|d|w|D|W|M)?$/i) || s.match(/^(D|W|M)$/);
  if (!m) return null;
  if (/^\d+$/.test(s)) { const n = +s; return n < 60 ? `${n}m` : n % 1440 === 0 ? `${n / 1440}d` : n % 60 === 0 ? `${n / 60}h` : `${n}m`; }
  if (/^[DW]$/i.test(s) || /^1?D$/i.test(s)) return s.toUpperCase().includes("W") ? "1w" : "1d";
  const n = +m[1] || 1, u = (m[2] || "m").toLowerCase();
  const t = u.startsWith("m") && u !== "m" ? `${n}m` : u === "m" ? (m[2] === "M" ? `${n}M` : `${n}m`) : u === "h" ? `${n}h` : u === "d" ? `${n}d` : u === "w" ? "1w" : null;
  return t;
}
function snapTf(tf) { return TF_MS[tf] ? tf : null; }   // a timeframe chartread cannot fetch is asked for, never swapped for a "nearest" one
/* page -> symbol, venue, timeframe and HOW the timeframe was found (tfHow). No timeframe found = null: the panel asks. */
function fromPage(p) {
  const url = new URL(p.url), host = url.hostname, path = decodeURIComponent(url.pathname), out = { venue: "page", symbol: null, tf: null, tfHow: null };
  const hints = p.hints || [];
  const tvOk = p.tv && p.tv.symbol && !p.tv.error;
  const setTf = (v, how) => { if (out.tf) return; const t = snapTf(normTf(v)); if (t) { out.tf = t; out.tfHow = how; } };
  // 1. a TradingView chart object anywhere on the page (tradingview.com, or the charting library inside Hyperliquid, Kraken Pro/Prop,
  //    Binance's "TradingView" tab, GMGN): its own resolution, exact
  if (tvOk) setTf(p.tv.resolution, "the chart's own setting");
  if (/tradingview\.com$/.test(host)) {
    out.venue = "tradingview";
    out.symbol = tvOk ? p.tv.symbol : url.searchParams.get("symbol") || hints.map(h => h.symbol).find(Boolean) || (p.title || "").split(/\s/)[0];
    setTf(url.searchParams.get("interval"), "the page address");
  } else if (/hyperliquid\.xyz$/.test(host)) {
    out.venue = "hyperliquid"; const m = path.match(/\/trade\/([^/?#]+)/); out.symbol = m ? m[1] : "BTC";
  } else if (/gmgn\.ai$/.test(host)) {
    out.venue = "gmgn"; const m = path.match(/\/token\/(?:[a-z]+_)?([1-9A-HJ-NP-Za-km-z]{32,44})/); out.symbol = m ? m[1] : null;
  } else if (/binance\.com$/.test(host)) {
    out.venue = "binance"; const m = path.match(/\/(?:trade|futures)\/([A-Z0-9_]+)/i); out.symbol = m ? m[1] : null;
    // Binance's own chart ("Original"): the interval button it paints bright, else the interval it saved (chart_spot / chart_futures)
    const act = hints.map(h => h.active).find(Boolean); if (act) setTf(act.tf, "Binance's interval bar");
    const want = /\/futures\//.test(path) ? "chart_futures" : "chart_spot";
    const saved = hints.flatMap(h => h.saved || []); const sv = saved.find(x => x.key === want) || saved[0];
    if (sv) setTf(sv.interval, "Binance's saved chart setting");
  } else if (/kraken\.com$/.test(host)) {
    // Kraken Pro spot: /app/trade/btc-usd. Kraken Prop: /prop/account/<id>/trade/<market>, title "26,018 | XYZ100 Kraken Prop".
    // Prop indices and commodities (XYZ100, S&P500, GOLD, SILVER, CL...) are priced from Hyperliquid's xyz markets (Kraken support, "xyz100").
    const prop = /\/prop\//.test(path) || /Kraken Prop/i.test(p.title || "");
    out.venue = prop ? "kraken-prop" : "kraken"; const m = path.match(/\/trade\/([^/?#]+)/i); out.symbol = m ? m[1] : null;
    const tm = String(p.title || "").match(/\|\s*([A-Za-z0-9&.\/ -]+?)\s+Kraken Prop/i);
    if (!out.symbol && tm) out.symbol = tm[1];
  } else if (/dexscreener\.com$/.test(host)) {
    out.venue = "dexscreener"; const m = path.match(/\/solana\/([1-9A-HJ-NP-Za-km-z]{32,44})/); out.symbol = m ? m[1] : null;
  }
  // 2. a site with no chart object chartread knows: an interval button the page marks as selected (aria-pressed/selected)
  if (!out.tf && /^(page|ninjatrader|dexscreener|gmgn)$/.test(out.venue) || !out.tf && /ninjatrader/.test(host)) { const act = hints.map(h => h.active).find(Boolean); if (act) setTf(act.tf, act.how || "the page's interval button"); }
  if (!out.tf && /tradingview\.com$/.test(host)) { const h = hints.find(x => x.tf && x.tfHow === "toolbar"); if (h) setTf(h.tf, "TradingView's toolbar"); }
  if (!out.symbol && tvOk && out.venue === "page") out.symbol = p.tv.symbol;
  if (!out.symbol) {
    // NinjaTrader web and anything else: scan the title for a known instrument
    if (/ninjatrader/.test(host)) out.venue = "ninjatrader";
    const words = String(p.title || "").split(/[\s|,·()\-–]+/);
    for (const w of words) { const c = clean(w); if (FUT.some(([re]) => re.test(c)) || /^(BTC|ETH|SOL|XRP|DOGE|BNB)(USDT?|USD)?$/.test(c)) { out.symbol = w; break; } }
  }
  return out;
}

/* ------------------------------------------------------------------ formatting */
function fmt(x) {
  if (x == null || !isFinite(x)) return "–"; const a = Math.abs(x);
  const d = a >= 100 ? 2 : a >= 1 ? 4 : a >= 0.01 ? 5 : 8;
  return x.toLocaleString("en-US", { minimumFractionDigits: a >= 1000 ? 2 : Math.min(d, 2), maximumFractionDigits: d });
}
/* a distance in the price's own precision (76.35 next to 60,760.24, not 76.3534) */
function fmtLike(x, ref) { const a = Math.abs(ref), d = a >= 100 ? 2 : a >= 1 ? 4 : a >= 0.01 ? 5 : 8; return x.toLocaleString("en-US", { minimumFractionDigits: Math.min(d, 2), maximumFractionDigits: d }); }
const athens = (t, withDate) => new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", hour: "2-digit", minute: "2-digit", ...(withDate ? { day: "numeric", month: "short" } : {}) }).format(new Date(t));
const athensDay = t => new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", day: "numeric", month: "short", year: "numeric" }).format(new Date(t));
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const sleep = ms => new Promise(r => setTimeout(r, ms));

/* ------------------------------------------------------------------ the selection: screen rectangle -> time range */
function mapSelection(tv, sel, plot) {
  // 1. a TradingView chart object with its pane on screen (tradingview.com, Hyperliquid, Kraken Pro/Prop...): exact time axis.
  //    Whole screen = everything the chart shows (its visible range), not "the last 100".
  if (tv && tv.range && tv.pane && tv.pane.width > 0) {
    // TradingView spaces candles evenly and skips closed hours, so x maps to a candle slot, not to clock time (see slotTimes)
    const f = x => clamp((x - tv.pane.left) / tv.pane.width, 0, 1), whole = !sel || sel.whole;
    const out = { mode: "mapped", whole, f0: whole ? 0 : f(sel.x), f1: whole ? 1 : f(sel.x + sel.w), from: tv.range.from * 1000, to: tv.range.to * 1000 };
    if (isFinite(tv.rightOffset)) out.ro = tv.rightOffset;
    out.pane = tv.pane;
    // build 4 shell: the chart's own time under the pixels and its last real candle (exact over closed sessions and holidays)
    if (Array.isArray(tv.times) && tv.times.length > 4) { out.times = tv.times; out.x0 = whole ? null : sel.x - tv.pane.left; out.x1 = whole ? null : sel.x + sel.w - tv.pane.left; }
    if (tv.lastBar > 0) out.lastBar = tv.lastBar * 1000;
    if (tv.lastClose > 0) out.lastClose = tv.lastClose;
    // build 5 shell: the chart's own candles (what he sees, to the tick); used first on TradingView, at the chart's own timeframe only
    if (Array.isArray(tv.bars) && tv.bars.length >= 20) out.own = { tf: snapTf(normTf(tv.resolution)), sym: tv.symbol, bars: tv.bars.map(v => ({ t: v[0] * 1000, o: +v[1], h: +v[2], l: +v[3], c: +v[4], v: +v[5] || 0 })) };
    // build 6 shell: TradingView's own daily candles, the feed's delay (s), market open now, the exchange's time zone
    if (Array.isArray(tv.daily) && tv.daily.length >= 2) out.daily = tv.daily.map(v => ({ t: v[0] * 1000, o: +v[1], h: +v[2], l: +v[3], c: +v[4] }));
    if (tv.delay > 0) out.delay = +tv.delay;
    if (typeof tv.market === "string") out.market = tv.market;
    if (tv.tz) out.tz = tv.tz;
    if (tv.more) out.more = tv.more; if (tv.dailyErr) out.dailyErr = tv.dailyErr;
    if (tv.barSpacing > 0 && tv.scaleWidth > 0) out.slots = tv.scaleWidth / tv.barSpacing;   // candle slots across the pane, exact
    if (!whole && tv.price && tv.pane.height > 0) { const g = y => tv.price.to - (y - tv.pane.top) / tv.pane.height * (tv.price.to - tv.price.from); out.price = { top: g(sel.y), bottom: g(sel.y + sel.h) }; }
    return out;
  }
  // 2. no chart object, but a plot canvas: the candles are read off the screenshot and lined up with the real bars (alignPixels)
  if (plot && plot.width > 0) {
    const whole = !sel || sel.whole;
    return { mode: "pixels", whole, x0: whole ? plot.left : sel.x, x1: whole ? plot.left + plot.width : sel.x + sel.w, y0: whole ? null : sel.y, y1: whole ? null : sel.y + sel.h, plot };
  }
  if (!sel || sel.whole) return { mode: "whole" };
  return { mode: "estimated", frac: sel.w / sel.vw };
}
function selectionStats(bars, s, e, a) {
  const b = bars.slice(s, e + 1); if (!b.length) return null;
  const hi = Math.max(...b.map(x => x.h)), lo = Math.min(...b.map(x => x.l)), ch = (b[b.length - 1].c / b[0].o - 1) * 100;
  const piv = pivots(b, 2), st = structure(b, piv);
  return { n: b.length, t0: b[0].t, t1: b[b.length - 1].t, change: ch, hi, lo, rangeAtr: (hi - lo) / a, ups: b.filter(x => x.c > x.o).length, trend: st.trend };
}

/* the chart's own time at a pane x (ms), from the shell's samples; null = right of the last candle (the live edge) */
function chartTimeAt(sm, x) {
  // sm.times: runs [first x of a candle, its time (s)], left to right; the candle under x is the last run starting at or before it
  let hit = sm.times[0]; for (const s of sm.times) { if (s[0] <= x) hit = s; else break; }
  return hit && hit[1] != null ? hit[1] * 1000 : null;
}
function slotTimes(sm, bars, tf) {
  const vis = bars.filter(b => b.t >= sm.from && b.t <= sm.to); if (vis.length < 5) return null;
  // empty space right of the last candle: the chart's own count when it gives one (build 4+ shell); clock time is wrong when that
  // space covers a closed session (TradingView NQ1! on Thanksgiving: 7.5 h of clock time = 10 candle slots, the rectangle landed 3 h late)
  const margin = isFinite(sm.ro) ? Math.max(0, Math.round(sm.ro)) : Math.max(0, Math.round((sm.to - vis[vis.length - 1].t) / TF_MS[tf]));
  // the chart's own slot count when it gives one: right even when the data stops before the chart does (a stale feed)
  const slots = sm.slots > 0 ? Math.round(sm.slots) : vis.length + margin, pick = fr => { const k = Math.floor(fr * slots); return k >= vis.length ? Infinity : vis[clamp(k, 0, vis.length - 1)].t; };
  return { t0: pick(sm.f0), t1: pick(sm.f1) };
}

/* ------------------------------------------------------------------ what he should watch (Alex: "usefulness 4")
   All measured on the candles, nothing predicted. Times in Athens. */
const tzParts = (t, tz) => { const p = {}; for (const x of new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).formatToParts(new Date(t))) p[x.type] = +x.value || x.value; return p; };
/* CME Globex hours (NQ, GC): Sunday 18:00 to Friday 17:00 New York, closed 17:00-18:00 every day */
function cmeOpen(t) {
  const p = tzParts(t, "America/New_York"), dow = new Date(Date.UTC(p.year, p.month - 1, p.day)).getUTCDay(), h = p.hour;
  if (dow === 6 || h === 17) return false;
  if (dow === 5 && h >= 17) return false;
  if (dow === 0 && h < 18) return false;
  return true;
}
/* the first bar at or after hh:mm local time in tz, on the same local day as the last bar */
function sessionOpen(bars, tz, hh, mm) {
  const last = bars[bars.length - 1], d = tzParts(last.t, tz);
  for (let k = bars.length - 1; k >= 0 && k >= bars.length - 400; k--) {
    const p = tzParts(bars[k].t, tz); if (p.year !== d.year || p.month !== d.month || p.day !== d.day) break;
    if (p.hour * 60 + p.minute < hh * 60 + mm) { const nx = bars[k + 1]; return nx && tzParts(nx.t, tz).day === d.day ? nx : null; }
  }
  return null;
}
function keyLevels(bars, tf, a, c, inst = {}, clock = "utc", crt = null) {
  // bars: closed candles up to the read; a: analyze(); c: context() on the same clock; crt: crtState() (its range wins)
  const p = a.price, A = a.atr, out = [], add = (name, price, note) => { if (price != null && isFinite(price)) out.push({ name, price, note }); };
  if (TF_MS[tf] < 864e5) {
    const dn = clock === "cme" ? "CME session, from 18:00 New York" : "UTC day";
    const d0 = bucketStart(bars[bars.length - 1].t, 864e5, clock === "cme" ? "cme" : "utc");
    const dd = c.dayDef, folds = x => x.fold.length ? `, with the ${x.fold.map(dayName).join(", ")} half session folded in` : "";
    if (dd) {
      add("Prior day high", c.pdh, `TradingView's ${dayName(dd.p.date)} daily candle${folds(dd.p)}`); add("Prior day low", c.pdl, `TradingView's ${dayName(dd.p.date)} daily candle${folds(dd.p)}`);
      add("Day open", c.dayOpen, `TradingView's ${dayName(dd.d.date)} daily candle, opened ${athens(dd.D, true)} Athens${folds(dd.d)}`);
    } else {
      add("Prior day high", c.pdh, `yesterday's top (${dn})`); add("Prior day low", c.pdl, `yesterday's bottom (${dn})`);
      add("Day open", c.dayOpen, clock === "cme" ? `${athens(d0)} Athens (18:00 New York, CME open)` : "02:00 Athens (00:00 UTC)");
    }
    add("VWAP", c.vwap, "volume-weighted average since the day open");
    if (TF_MS[tf] <= 36e5) {
      const ny = sessionOpen(bars, "America/New_York", 9, 30); if (ny) add("New York open", ny.o, `09:30 New York = ${athens(ny.t)} Athens`);
      const ld = sessionOpen(bars, "Europe/London", 8, 0); if (ld) add("London open", ld.o, `08:00 London = ${athens(ld.t)} Athens`);
    }
  } else if (bars.length > 2) { const pb = bars[bars.length - 2]; add("Prior candle high", pb.h, "the last finished candle"); add("Prior candle low", pb.l, "the last finished candle"); }
  const rg = crt ? { tf: crt.ref, hi: crt.hi, lo: crt.lo, t0: crt.t0, t1: crt.t1 } : c.range;
  if (rg) { add(`Previous ${rg.tf} high`, rg.hi, `${athens(rg.t0)}-${athens(rg.t1)} Athens range`); add(`Previous ${rg.tf} low`, rg.lo, `${athens(rg.t0)}-${athens(rg.t1)} Athens range`); }
  a.resistance.forEach((x, k) => add(k ? "Swing high 2" : "Swing high", x, "last swing top above price"));
  a.support.forEach((x, k) => add(k ? "Swing low 2" : "Swing low", x, "last swing bottom below price"));
  // the same price twice (a swing that is also the prior day high) is one line: keep the first name
  // VWAP merged into another line stays named on it ("Day open / VWAP"): the v6 inspector saw VWAP vanish next to the day open
  const kept = []; const uniq = out.filter(l => { const k = kept.find(x => Math.abs(x.price - l.price) < 0.05 * A);
    if (k) { if (l.name === "VWAP") k.also = [...(k.also || []), "VWAP"]; return false; } kept.push(l); return true; });
  return uniq.map(l => ({ ...l, dist: l.price - p, pct: (l.price / p - 1) * 100, atr: (l.price - p) / A })).sort((x, y) => y.price - x.price);
}
/* CRT: the previous range candle (4h for 5m-1h charts) ON THE VENUE'S OWN CLOCK, and what price did to it since.
   clock "cme" = TradingView NQ1!/GC1! (session 4h from 18:00 New York); "utc" = Hyperliquid / Kraken / Binance's own 4h.
   own: the venue's own candles of the range timeframe (when given, the range high/low is THEIR candle's, not rebuilt). */
const refWord = ref => ref === "1d" ? "day" : ref === "1w" ? "week" : ref;
// the range's OWN timeframe in the name: on 1m the range is the 1h (the v6 inspector found "CME session 4h" under a 1h range)
const CLOCK_NAME = { cme: ref => `CME session ${refWord(ref)}, as TradingView draws NQ1! / GC1!`, utc: ref => `the venue's own ${refWord(ref)} (UTC)` };
function crtState(bars, tf, clock = "utc", own = null, venue = "", srcName = "") {
  const ref = SWEEP_REF[tf], rms = TF_MS[ref]; if (!rms || rms <= TF_MS[tf] || bars.length < 3) return null;
  const last = bars[bars.length - 1], r0 = bucketStart(last.t, rms, clock), rp = prevBucket(bars, r0, rms, clock);
  if (rp == null) return null;
  const prev = bars.filter(b => b.t >= rp && b.t < r0), cur = bars.filter(b => b.t >= r0);
  if (!prev.length || !cur.length) return null;
  let hi = Math.max(...prev.map(b => b.h)), lo = Math.min(...prev.map(b => b.l)), src = srcName || "built from the " + tf + " candles";
  const oc = own && own.find(b => b.t === rp);
  if (oc) { hi = oc.h; lo = oc.l; src = (venue ? venue + "'s" : "the venue's") + " own " + ref + " candle"; }
  // where the range candle really ended: its last candle's close (26 Nov, Thanksgiving: CME stopped at 13:00 New York = 20:00 Athens,
  // so the 10:00-14:00 New York 4h ran 17:00-20:00 Athens, not to 21:00)
  const p = last.c, t1 = Math.min(bucketEnd(rp, rms, clock), prev[prev.length - 1].t + TF_MS[tf]);
  const up = cur.filter(b => b.h > hi), dn = cur.filter(b => b.l < lo);
  const peak = up.length ? up.reduce((m, b) => b.h > m.h ? b : m) : null, low = dn.length ? dn.reduce((m, b) => b.l < m.l ? b : m) : null;
  const rng = `${athens(rp)}-${athens(t1)} Athens ${ref === "1d" ? "day" : ref}`, inside = p < hi && p > lo;
  let state, text, side = null, ext = null, at = null;
  if (up.length && dn.length) { state = "both"; side = "both"; text = `Swept both sides of the ${rng} (high ${fmt(peak.h)} at ${athens(peak.t)}, low ${fmt(low.l)} at ${athens(low.t)}); now ${p > hi ? "above it" : p < lo ? "below it" : "back inside"}.`; at = Math.max(peak.t, low.t); }
  else if (up.length) { side = "high"; ext = peak.h; at = peak.t; state = p < hi ? "swept-high" : "broke-high"; text = p < hi ? `Swept above the ${rng} high ${fmt(hi)} (to ${fmt(peak.h)} at ${athens(peak.t)}), back inside now.` : `Broke above the ${rng} high ${fmt(hi)} and is holding above it.`; }
  else if (dn.length) { side = "low"; ext = low.l; at = low.t; state = p > lo ? "swept-low" : "broke-low"; text = p > lo ? `Swept below the ${rng} low ${fmt(lo)} (to ${fmt(low.l)} at ${athens(low.t)}), back inside now.` : `Broke below the ${rng} low ${fmt(lo)} and is holding below it.`; }
  else { state = "inside"; text = `Inside the ${rng} range (${fmt(lo)} - ${fmt(hi)}): neither side swept yet.`; }
  return { ref, hi, lo, t0: rp, t1, state, text, side, ext, at, inside, rng, clock, src, clockName: clock === "cme" ? CLOCK_NAME.cme(ref) : venue ? `${venue}'s own ${refWord(ref)} (UTC)` : CLOCK_NAME.utc(ref), pos: (p - lo) / (hi - lo || 1) };
}
const lvName = l => l.name + (l.also && l.also.length ? " / " + l.also.join(" / ") : "");
/* the source line under the name: at most 2 lines (the v6 inspector counted 6 on 1m); every fact stays one tap away (and in the
   tooltip): the full wording and how the timeframe was found */
function shortSource(main, tf) {
  const cut = s => String(s || "").replace(/ \(.*$/, "").replace(/, .*$/, "");
  if (main.own) { const d = /its feed is (\d+) min delayed/.exec(main.label);
    return `TradingView's own ${main.own.n} ${tf} candles${d ? ` · ${d[1]} min delayed` : ""} · older: ${cut(main.own.feed)}${/\(saved \d/.test(main.own.feed) ? " (saved copy)" : ""}`; }
  return cut(main.label) + (main.fallback ? ` · standing in for ${main.fallback.from}` : "") + (main.cached ? ` · saved copy, ${athens(main.cached.at)} Athens` : "");
}
/* what the aligned past charts did after they ended: plain counts, no forecast */
function matchFacts(found) {
  const ms = (found && found.matches || []).filter(m => m.out && m.out.pct);
  if (!ms.length) return null;
  const med = a => { const s = [...a].sort((x, y) => x - y); return s.length ? s[s.length >> 1] : 0; };
  const after = [0, 1, 2].map(k => { const v = ms.map(m => m.out.pct[k]); return { up: v.filter(x => x > 0).length, n: v.length, med: med(v), best: Math.max(...v), worst: Math.min(...v) }; });
  const L = ms.filter(m => m.out.long > 0).length, Ls = ms.filter(m => m.out.long < 0).length, S = ms.filter(m => m.out.short > 0).length, Ss = ms.filter(m => m.out.short < 0).length;
  return { n: ms.length, after, long: { tp: L, sl: Ls }, short: { tp: S, sl: Ss }, deep: ms.filter(m => m.series.deep).length, markets: [...new Set(ms.map(m => m.series.label))].slice(0, 6) };
}

/* ------------------------------------------------------------------ reading the candles off the screenshot
   For charts with no API to ask (Binance's own "Original" chart, NinjaTrader web, anything else): find every candle on the plot by
   its colour, then slide that row of candles along the real bars until highs and lows line up (a straight-line fit of screen y to
   price). The best fit says which bar each candle on screen is, so his rectangle maps to exact candles, the same as on TradingView. */
function rgbClass(r, g, b) {
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn; if (mx < 70 || d < 50) return 0;
  let hue = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; hue *= 60; if (hue < 0) hue += 360;
  if (hue >= 95 && hue <= 195) return 1;          // up: green / teal
  if (hue >= 340 || hue <= 15) return -1;         // down: red
  return 0;
}
/* data: RGBA of the plot area (W x H device px). Returns candles [{x, top, bot, up}] in device px of that crop. */
function candlesFromRGBA(data, W, H) {
  const runs = [];   // per column: the longest run of each colour (candle bodies + wicks are long; average lines are thin)
  for (let x = 0; x < W; x++) {
    const raw = [];
    let cls = 0, start = 0;
    for (let y = 0; y <= H; y++) {
      const k = (y * W + x) * 4, c = y < H ? rgbClass(data[k], data[k + 1], data[k + 2]) : 0;
      if (c !== cls) { if (cls) raw.push({ c: cls, y0: start, y1: y - 1 }); cls = c; start = y; }
    }
    // an average line crossing a candle cuts its run in two: pieces of one colour up to 3 px apart are one candle
    const col = [];
    for (const r of raw) { const l = col[col.length - 1]; if (l && l.c === r.c && r.y0 - l.y1 <= 4) l.y1 = r.y1; else col.push({ ...r }); }
    runs.push(col.filter(r => r.y1 - r.y0 >= 2));
  }
  // a volume pane: many bars ending on the same baseline row. Nothing from the top of its tallest bar down is a candle
  // (the volume legend and its average lines live there too).
  const bottoms = new Map(); runs.forEach(col => col.forEach(r => bottoms.set(r.y1, (bottoms.get(r.y1) || 0) + 1)));
  let base = -1, bc = 0; for (const [y, n] of bottoms) if (n > bc) { bc = n; base = y; }
  let volTop = H; if (bc > W * 0.08) runs.forEach(col => col.forEach(r => { if (Math.abs(r.y1 - base) <= 2) volTop = Math.min(volTop, r.y0); }));
  const isVol = r => r.y1 >= volTop - 2;
  // group neighbouring columns of one colour into blobs, keeping every column's extent (a blob may be several touching candles)
  const out = []; let cur = null;
  for (let x = 0; x <= W; x++) {
    const col = x < W ? runs[x].filter(r => !isVol(r)) : [];
    const best = col.sort((a, b) => (b.y1 - b.y0) - (a.y1 - a.y0))[0];
    if (best && cur && cur.c === best.c && best.y0 <= cur.bot + 2 && best.y1 >= cur.top - 2) { cur.x1 = x; cur.top = Math.min(cur.top, best.y0); cur.bot = Math.max(cur.bot, best.y1); cur.cols.push([best.y0, best.y1]); continue; }
    if (cur) out.push(cur); cur = best ? { c: best.c, x0: x, x1: x, top: best.y0, bot: best.y1, cols: [[best.y0, best.y1]] } : null;
  }
  return out.map(o => ({ x0: o.x0, x1: o.x1, x: (o.x0 + o.x1) / 2, top: o.top, bot: o.bot, up: o.c > 0, cols: o.cols }));
}
/* blobs -> one candle per slot of the chart's grid. The spacing is the most common distance between neighbouring blobs; the grid's
   phase is the one most blobs sit on; a blob wider than one slot (touching candles, JPEG smear) is cut at the slot edges; legend
   glyphs and labels fall off the grid or out of the fit. */
function gridCandles(blobs) {
  const ws = blobs.map(b => b.x1 - b.x0 + 1).sort((a, b) => a - b), wm = ws[ws.length >> 1] || 1;
  const narrow = blobs.filter(b => b.x1 - b.x0 + 1 <= Math.max(3, 1.6 * wm));
  const gaps = []; for (let i = 1; i < narrow.length; i++) { const g = narrow[i].x - narrow[i - 1].x; if (g >= 2 && g <= 60) gaps.push(g); }
  if (gaps.length < 8) return null;
  // spacing: the densest 0.25 px bin of gaps, refined by the mean of the gaps inside it
  const hist = new Map(); for (const g of gaps) { const k = Math.round(g * 4); hist.set(k, (hist.get(k) || 0) + 1); }
  let bk = 0, bn = 0; for (const [k, n] of hist) { const m = n + (hist.get(k - 1) || 0) + (hist.get(k + 1) || 0); if (m > bn) { bn = m; bk = k; } }
  const inBin = gaps.filter(g => Math.abs(g * 4 - bk) <= 1.5); let sp = inBin.reduce((a, b) => a + b, 0) / inBin.length;
  // refine: the spacing (and phase) at which the most blob centres line up on one grid across the whole plot (Rayleigh periodogram)
  let ph = 0, R = -1, sp0 = sp;
  for (let f = 0.85; f <= 1.15; f += 0.0005) {
    const q = sp0 * f; let cs = 0, sn = 0; for (const b of narrow) { const a = 2 * Math.PI * b.x / q; cs += Math.cos(a); sn += Math.sin(a); }
    const r = Math.hypot(cs, sn) / narrow.length; if (r > R) { R = r; sp = q; ph = ((Math.atan2(sn, cs) / (2 * Math.PI)) * q + q) % q; }
  }
  if (R < 0.5) return null;   // no regular row of candles on this plot
  const bySlot = new Map();
  for (const b of blobs) {
    const w = b.x1 - b.x0 + 1;
    // a price label or a button: far wider than a few candles, or a wide box whose every column is the same height
    if (w > 3.2 * sp || (w > 1.5 * sp && b.cols.every(c => Math.abs(c[0] - b.cols[0][0]) <= 1 && Math.abs(c[1] - b.cols[0][1]) <= 1))) continue;
    const k0 = Math.round((b.x0 - ph) / sp), k1 = Math.round((b.x1 - ph) / sp);
    for (let k = k0; k <= k1; k++) {
      const cx = ph + k * sp, lo = Math.max(b.x0, Math.ceil(cx - sp / 2)), hi = Math.min(b.x1, Math.floor(cx + sp / 2));
      if (hi < lo) continue;
      if (k0 === k1 && Math.abs(b.x - cx) > 0.3 * sp) continue;        // off the grid: not a candle
      let top = Infinity, bot = -Infinity; for (let x = lo; x <= hi; x++) { const c = b.cols[x - b.x0]; if (c) { top = Math.min(top, c[0]); bot = Math.max(bot, c[1]); } }
      if (!isFinite(top)) continue;
      const prev = bySlot.get(k); if (!prev || bot - top > prev.bot - prev.top) bySlot.set(k, { k, x: cx, top, bot, up: b.up });
    }
  }
  const out = [...bySlot.values()].sort((a, b) => a.k - b.k);
  return out.length >= 12 ? { cands: out, sp, ph } : null;
}
/* candles on screen vs real bars: which bar is the last slot, and how well they fit (r = correlation of screen y with price;
   -1 is perfect). Two passes: what the first fit cannot explain (a legend glyph, a marker) is dropped, then it fits again. */
function alignPixels(blobsOrCands, bars, opts = {}) {
  const P = blobsOrCands && blobsOrCands.blobs ? blobsOrCands : { blobs: blobsOrCands || [], k: 1, left: 0, top: 0 };
  const g = gridCandles(P.blobs); if (!g) return null;
  let cands = g.cands, fit = alignPass(cands, bars, opts);
  for (let pass = 0; pass < 2 && fit; pass++) {
    const res = cands.map(c => { const b = bars[fit.j + c.k - fit.kl]; return b ? Math.max(Math.abs(c.top - (fit.icpt + fit.slope * b.h)), Math.abs(c.bot - (fit.icpt + fit.slope * b.l))) : Infinity; });
    const med = [...res].sort((a, b) => a - b)[res.length >> 1], keep = cands.filter((_, i) => res[i] <= Math.max(3, 4 * med));
    if (keep.length === cands.length || keep.length < 12) break;
    const f2 = alignPass(keep, bars, opts); if (!f2) break;
    fit = { ...f2, dropped: g.cands.length - keep.length }; cands = keep;
  }
  return fit && { ...fit, sp: g.sp, ph: g.ph, n: cands.length, k: P.k, left: P.left, top: P.top, ok: fit.r <= -0.985 && fit.colour >= 0.75 };
}
function alignPass(cands, bars, { maxBack = 900 } = {}) {
  const n = cands.length; if (n < 12) return null;
  const kl = cands[n - 1].k, span = kl - cands[0].k; let best = null, second = null;
  for (let j = bars.length - 1; j >= span && j >= bars.length - 1 - maxBack; j--) {
    let sx = 0, sy = 0, sxx = 0, syy = 0, sxy = 0, m = 0, col = 0;
    for (const c of cands) {
      const b = bars[j + c.k - kl]; if (!b) continue;
      sx += b.h + b.l; sy += c.top + c.bot; sxx += b.h * b.h + b.l * b.l; syy += c.top * c.top + c.bot * c.bot; sxy += b.h * c.top + b.l * c.bot; m += 2;
      if ((b.c >= b.o) === c.up) col++;
    }
    const cov = sxy - sx * sy / m, vx = sxx - sx * sx / m, vy = syy - sy * sy / m, r = cov / Math.sqrt(vx * vy);
    const f = { j, r, kl, colour: col / n, slope: cov / vx, icpt: (sy - cov / vx * sx) / m };
    if (!best || r < best.r) { second = best; best = f; } else if (!second || r < second.r) second = f;
  }
  return best && { ...best, gap: second ? second.r - best.r : 1 };
}
/* a page x (CSS px) -> bar index, with a fit from alignPixels */
function pixelIndex(fit, x) { const xd = (x - (fit.left || 0)) * (fit.k || 1); return fit.j + Math.round((xd - fit.ph) / fit.sp) - fit.kl; }
/* screen y (page CSS px) -> price, from the same fit */
function pixelPrice(fit, y) { const yd = (y - (fit.top || 0)) * (fit.k || 1); return (yd - fit.icpt) / fit.slope; }
async function plotCandles(full, plot, vw) {
  if (!full || !plot) return null;
  const img = new Image(); img.src = full; await img.decode();
  const k = img.naturalWidth / vw, W = Math.round(plot.width * k), H = Math.round(plot.height * k);
  const cv = document.createElement("canvas"); cv.width = W; cv.height = H; const g = cv.getContext("2d", { willReadFrequently: true });
  g.drawImage(img, Math.round(plot.left * k), Math.round(plot.top * k), W, H, 0, 0, W, H);
  // blobs stay in device pixels of the plot; k and the plot's corner turn page CSS px into them (pixelIndex)
  return { blobs: candlesFromRGBA(g.getImageData(0, 0, W, H).data, W, H), k, left: plot.left, top: plot.top };
}

/* ------------------------------------------------------------------ drawings */
/* a past chart laid over his selection: same length, same scale (its ln prices mapped onto his by mean and spread).
   His candles underneath, the match as the blue line with its high-low band. Nothing after the selection is drawn. */
function overlaySVG(sel, mb, W, H, opts = {}) {
  const N = sel.length; if (!N || mb.length < N) return "";
  const ln = x => Math.log(x), qc = sel.map(b => ln(b.c)), mc = mb.slice(0, N).map(b => ln(b.c));
  const mean = a => a.reduce((s, x) => s + x, 0) / a.length, sdv = (a, m) => Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / a.length) || 1;
  const qm = mean(qc), qs = sdv(qc, qm), mm = mean(mc), ms = sdv(mc, mm), map = x => Math.exp(qm + (ln(x) - mm) / ms * qs);
  const M = mb.slice(0, N).map(b => ({ h: map(b.h), l: map(b.l), c: map(b.c) }));
  const lo = Math.min(...sel.map(b => b.l), ...M.map(b => b.l)), hi = Math.max(...sel.map(b => b.h), ...M.map(b => b.h)), pad = 4;
  const X = i => pad + (i + 0.5) * (W - 2 * pad) / N, Y = v => pad + (hi - v) / (hi - lo || 1) * (H - 2 * pad), bw = Math.max(1, (W - 2 * pad) / N * 0.6);
  let s = "";
  sel.forEach((b, i) => { const col = b.c >= b.o ? "rgba(31,174,91,.55)" : "rgba(229,72,77,.55)";
    s += `<line x1="${X(i)}" x2="${X(i)}" y1="${Y(b.h)}" y2="${Y(b.l)}" stroke="${col}" stroke-width="${opts.big ? 1.1 : .8}"/><rect x="${X(i) - bw / 2}" y="${Math.min(Y(b.o), Y(b.c))}" width="${bw}" height="${Math.max(.8, Math.abs(Y(b.o) - Y(b.c)))}" fill="${col}"/>`; });
  s += `<path d="M${M.map((b, i) => `${X(i)},${Y(b.h)}`).join(" L")} L${M.map((b, i) => `${X(i)},${Y(b.l)}`).reverse().join(" L")}Z" fill="rgba(10,132,255,.13)"/>`;
  s += `<path d="M${M.map((b, i) => `${X(i)},${Y(b.c)}`).join(" L")}" fill="none" stroke="#0a84ff" stroke-width="${opts.big ? 2.2 : 1.6}" stroke-linejoin="round" stroke-linecap="round"/>`;
  return `<svg width="100%" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${s}</svg>`;
}
/* entry / stop / targets drawn straight onto his cropped screenshot when TradingView told us its price scale */
function cropLinesSVG(sm, call) {
  if (!sm || !sm.price || !call || call.side === "NO TRADE") return "";
  const { top, bottom } = sm.price, Y = v => (top - v) / (top - bottom) * 100;
  return `<svg class="cropl" viewBox="0 0 100 100" preserveAspectRatio="none">${[[call.entry, "#0a84ff"], [call.stop, "#e5484d"], [call.tp1, "#1fae5b"], [call.tp2, "#1fae5b"]].filter(([v]) => Y(v) > 0 && Y(v) < 100)
    .map(([v, c], k) => `<line class="lvl" style="animation-delay:${.4 + k * .1}s" x1="0" x2="100" y1="${Y(v)}" y2="${Y(v)}" stroke="${c}" stroke-width="1.6" vector-effect="non-scaling-stroke" stroke-dasharray="${k ? "5 4" : "0"}"/>`).join("")}</svg>`;
}
function gaugeSVG(score) {
  const W = 240, R = 96, cx = W / 2, cy = 110;
  const pt = (a, r) => [cx + r * Math.cos(a), cy - r * Math.sin(a)];
  const [x1, y1] = pt(Math.PI, R), [x2, y2] = pt(0, R);
  const ticks = [0, 25, 50, 75, 100].map(v => { const a = Math.PI - v / 100 * Math.PI, [ax, ay] = pt(a, R + 12), [bx, by] = pt(a, R + 17); return `<line x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}" stroke="rgba(0,0,0,.25)" stroke-width="1.5" stroke-linecap="round"/>`; }).join("");
  return `<svg width="${W}" height="128" viewBox="0 0 ${W} 128">
  <defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#e5484d"/><stop offset=".5" stop-color="#d1d1d6"/><stop offset="1" stop-color="#1fae5b"/></linearGradient>
  <filter id="sh" x="-50%" y="-50%" width="200%" height="200%"><feDropShadow dx="0" dy="1.5" stdDeviation="2" flood-opacity=".25"/></filter></defs>
  <path d="M${x1} ${y1} A${R} ${R} 0 0 1 ${x2} ${y2}" fill="none" stroke="rgba(118,118,128,.14)" stroke-width="16" stroke-linecap="round"/>
  <path d="M${x1} ${y1} A${R} ${R} 0 0 1 ${x2} ${y2}" fill="none" stroke="url(#g)" stroke-width="16" stroke-linecap="round" opacity=".95"/>
  ${ticks}
  <g class="needle" style="transform-origin:${cx}px ${cy}px;transform:rotate(-90deg);transition:transform 1.2s cubic-bezier(.22,1.3,.36,1)" data-rot="${(score / 100) * 180 - 90}">
    <circle cx="${cx}" cy="${cy - R}" r="9" fill="#fff" filter="url(#sh)"/><circle cx="${cx}" cy="${cy - R}" r="4.5" fill="${score >= 60 ? "#1fae5b" : score <= 40 ? "#e5484d" : "#8e8e93"}"/></g>
  <text x="${x1 - 2}" y="${cy + 18}" font-size="10.5" fill="#86868b" text-anchor="middle">Bearish</text><text x="${x2 + 2}" y="${cy + 18}" font-size="10.5" fill="#86868b" text-anchor="middle">Bullish</text>
  </svg>`;
}

/* ------------------------------------------------------------------ panel UI: liquid glass */
const CSS = `
:root{--ink:#1d1d1f;--ink2:#515154;--ink3:#7c7c80;--line:rgba(0,0,0,.07);--green:#1fae5b;--red:#e5484d;--blue:#0a84ff;--gray:#8e8e93;--spring:cubic-bezier(.22,1,.36,1)}
*{box-sizing:border-box;margin:0}
html,body{background:transparent;height:100%;color-scheme:light}
body{font:13px/1.4 -apple-system,BlinkMacSystemFont,"SF Pro Text","SF Pro Display","Segoe UI Variable Text","Segoe UI",Inter,system-ui,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;overflow:hidden}
.wrap{height:100%;overflow-y:auto;padding:14px 14px 20px;scrollbar-width:none}.wrap::-webkit-scrollbar{display:none}
.glass{position:relative;background:linear-gradient(180deg,rgba(255,255,255,.78),rgba(255,255,255,.64));border-radius:20px;box-shadow:inset 0 1.6px 0 rgba(255,255,255,.95),inset 0 -12px 24px -14px rgba(0,0,0,.10),0 1px 2px rgba(0,0,0,.05),0 10px 30px rgba(0,0,0,.08);border:.5px solid rgba(255,255,255,.6)}
.glass:before{content:"";position:absolute;inset:0;border-radius:inherit;padding:1px;pointer-events:none;background:linear-gradient(160deg,rgba(255,255,255,.95),rgba(255,255,255,0) 28%,rgba(255,255,255,0) 72%,rgba(255,255,255,.55));-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}
.top{display:flex;align-items:center;gap:10px;padding:8px 8px 8px 10px;margin-bottom:10px;border-radius:18px}
.logo{width:30px;height:30px;border-radius:9px;background:linear-gradient(160deg,#3a3a3c,#1c1c1e);display:grid;place-items:center;box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 2px 6px rgba(0,0,0,.2)}
.brand{font-weight:650;font-size:15px;letter-spacing:-.015em}.brand small{display:block;font-weight:500;font-size:11px;color:var(--ink3);letter-spacing:0}
.x{margin-left:auto;width:28px;height:28px;border-radius:50%;border:0;background:rgba(118,118,128,.14);color:var(--ink2);font-size:13px;cursor:pointer;transition:transform .3s var(--spring),background .2s}
.x:hover{background:rgba(118,118,128,.24);transform:scale(1.06)}
.shot{position:relative;border-radius:18px;overflow:hidden;margin-bottom:10px;background:rgba(255,255,255,.4);box-shadow:0 10px 30px rgba(0,0,0,.16),inset 0 0 0 .5px rgba(255,255,255,.6)}
.shot img{width:100%;display:block;max-height:300px;object-fit:contain}
.shot .cropl{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.shot .tag{position:absolute;left:8px;bottom:8px;background:rgba(255,255,255,.72);backdrop-filter:blur(14px) saturate(1.7);-webkit-backdrop-filter:blur(14px) saturate(1.7);padding:3px 9px;border-radius:8px;font-size:11px;font-weight:550;box-shadow:inset 0 1px 0 rgba(255,255,255,.8)}
.ctl{padding:8px;margin-bottom:10px}
.search{display:flex;margin-bottom:8px}
.search input{flex:1;height:34px;border-radius:11px;border:0;background:rgba(118,118,128,.12);padding:0 12px;font:inherit;font-size:14px;color:var(--ink);outline:none;transition:box-shadow .25s}
.search input:focus{box-shadow:0 0 0 3px rgba(10,132,255,.3)}
.seg{display:flex;background:rgba(118,118,128,.12);border-radius:10px;padding:2px}
.seg button{flex:1;border:0;background:transparent;font:inherit;font-size:12px;font-weight:550;padding:5px 0;border-radius:8px;cursor:pointer;color:var(--ink);transition:all .35s var(--spring)}
.seg button.on{background:#fff;box-shadow:0 2px 6px rgba(0,0,0,.12),0 0 0 .5px rgba(0,0,0,.04)}
.card{padding:14px;margin-bottom:10px}
.meta{font-size:12px;color:var(--ink2);padding:9px 12px;margin-bottom:10px;border-radius:16px}.meta b{color:var(--ink);font-weight:650}
.gauge{display:flex;flex-direction:column;align-items:center;padding:4px 0 0}
.big{font-size:44px;font-weight:700;letter-spacing:-.035em;margin-top:-62px;line-height:1}
.lbl{font-size:15px;font-weight:650;margin-top:4px}
.sum{font-size:13.5px;line-height:1.5;margin-top:12px}.sum p+p{margin-top:2px}
.call{border-radius:22px;padding:16px;margin-bottom:10px;color:#fff;position:relative;overflow:hidden;box-shadow:inset 0 1.6px 0 rgba(255,255,255,.35),inset 0 -12px 24px -12px rgba(0,0,0,.16),0 12px 30px rgba(0,0,0,.16)}
.call:after{content:"";position:absolute;inset:0;background:linear-gradient(135deg,transparent 30%,rgba(255,255,255,.13) 50%,transparent 70%);background-size:300% 300%;animation:sheen 2.6s cubic-bezier(.45,0,.55,1) .4s both;pointer-events:none}
@keyframes sheen{from{background-position:100% 100%}to{background-position:0 0}}
.call.long{background:linear-gradient(160deg,rgba(48,209,120,.92),rgba(22,154,78,.94))}.call.short{background:linear-gradient(160deg,rgba(255,99,105,.92),rgba(214,58,64,.94))}.call.none{background:linear-gradient(160deg,rgba(152,152,158,.9),rgba(118,118,124,.92))}
.call .side{font-size:32px;font-weight:800;letter-spacing:-.025em}.call .why{font-size:13px;opacity:.95;margin-top:4px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:12px}
.grid div{background:rgba(255,255,255,.18);border-radius:12px;padding:7px 10px;box-shadow:inset 0 1px 0 rgba(255,255,255,.25)}
.grid small{display:block;font-size:10.5px;opacity:.85;text-transform:uppercase;letter-spacing:.04em}
.grid b{font-size:15px;font-weight:650;font-variant-numeric:tabular-nums}.grid i{display:block;font-style:normal;font-size:10.5px;opacity:.85}
.rec{font-size:12.5px;color:var(--ink2);padding:9px 12px;margin-bottom:10px;border-radius:16px}.rec b{color:var(--ink)}
h3{font-size:11px;font-weight:650;text-transform:uppercase;letter-spacing:.06em;color:var(--ink3);margin:0 0 10px}
.f{display:grid;grid-template-columns:1fr 84px 40px;gap:10px;align-items:center;padding:7px 0;border-top:.5px solid var(--line)}
.f:first-of-type{border-top:0}.f .n{font-weight:600}.f .t{font-size:12px;color:var(--ink2);line-height:1.35}
.bar{position:relative;height:6px;border-radius:3px;background:rgba(118,118,128,.14)}
.bar i{position:absolute;top:0;bottom:0;border-radius:3px}
.bar:after{content:"";position:absolute;left:50%;top:-2px;bottom:-2px;width:1px;background:rgba(0,0,0,.2)}
.pts{text-align:right;font-weight:650;font-variant-numeric:tabular-nums}
.pos{color:var(--green)}.neg{color:var(--red)}.zero{color:var(--gray)}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{padding:5px 10px;border-radius:20px;font-size:12px;font-weight:600;background:rgba(118,118,128,.12)}
.chip.up{background:rgba(31,174,91,.14);color:#12813f}.chip.down{background:rgba(229,72,77,.13);color:#c4282d}
.lv{display:flex;justify-content:space-between;padding:5px 0;font-size:13px;font-variant-numeric:tabular-nums}.lv span:last-child{color:var(--ink2)}
.pat{padding:6px 0;border-top:.5px solid var(--line)}.pat:first-of-type{border-top:0}.pat b{font-weight:600}.pat div{font-size:12px;color:var(--ink2)}
.small{font-size:11.5px;color:var(--ink3);line-height:1.45;margin-top:8px}
.badge{display:inline-block;font-size:11px;font-weight:650;padding:2px 8px;border-radius:7px;vertical-align:1px}
.badge.weak{background:rgba(255,159,10,.18);color:#a05f00}.badge.some{background:rgba(10,132,255,.13);color:#0060c7}.badge.useful{background:rgba(31,174,91,.14);color:#12813f}
.foot{font-size:11px;color:var(--ink2);text-align:center;margin-top:2px;line-height:1.6;padding:6px 12px;border-radius:14px}
.err{background:rgba(255,235,236,.85);color:#b4232a;border-radius:16px;padding:12px;font-size:13px;margin-bottom:10px}
.warn{background:rgba(255,244,224,.88);color:#8a5200;border-radius:16px;padding:10px 12px;font-size:12.5px;margin-bottom:10px;line-height:1.4}
.search-anim{display:flex;align-items:center;gap:10px;padding:4px 2px 10px;color:var(--ink2);font-size:13px}
.scan{width:18px;height:18px;border-radius:50%;border:2.5px solid rgba(10,132,255,.18);border-top-color:var(--blue);animation:sp .8s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}
.matches{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.m{border-radius:14px;background:rgba(255,255,255,.55);padding:6px 6px 5px;cursor:pointer;box-shadow:inset 0 1px 0 rgba(255,255,255,.9),0 2px 8px rgba(0,0,0,.06);transition:transform .35s var(--spring),box-shadow .35s;min-height:92px}
.m:hover{transform:translateY(-2px) scale(1.02);box-shadow:inset 0 1px 0 rgba(255,255,255,.9),0 8px 20px rgba(0,0,0,.12)}
.m svg{height:58px;display:block}.m .l{font-size:10.5px;line-height:1.3;margin-top:3px;color:var(--ink2)}.m .l b{color:var(--ink);font-weight:650}
.m.under{opacity:.72;box-shadow:inset 0 0 0 1px rgba(255,159,10,.45)}
.m.sk{background:linear-gradient(90deg,rgba(255,255,255,.35),rgba(255,255,255,.7),rgba(255,255,255,.35));background-size:200% 100%;animation:shim 1.2s linear infinite}
@keyframes shim{to{background-position:-200% 0}}
.pop{animation:pop .6s var(--spring) both}@keyframes pop{from{opacity:0;transform:scale(.86) translateY(8px)}to{opacity:1;transform:none}}
.in{animation:in .7s var(--spring) both}@keyframes in{from{opacity:0;transform:translateY(12px) scale(.985)}to{opacity:1;transform:none}}
.lvl{opacity:0;animation:fade .5s ease forwards}
@keyframes fade{to{opacity:1}}
.modal{position:fixed;inset:0;background:rgba(240,240,245,.35);backdrop-filter:blur(10px);display:grid;place-items:center;z-index:9;animation:fade .25s ease forwards;opacity:0}
.modal .box{width:calc(100% - 24px);padding:14px;animation:pop .5s var(--spring) both}
.upd{display:block;text-align:center;background:var(--blue);color:#fff;border-radius:12px;padding:8px;font-weight:600;text-decoration:none;margin-bottom:10px}
.how{color:var(--ink3);font-weight:500}
.lv2{display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-top:.5px solid var(--line);font-variant-numeric:tabular-nums}
.lv2:first-of-type{border-top:0}.lv2 span{display:flex;flex-direction:column}.lv2 span:last-child{text-align:right;align-items:flex-end}
.lv2 b{font-weight:600;font-size:13px}.lv2 i{font-style:normal;font-size:11px;color:var(--ink3)}.lv2 i.pos{color:#12813f}.lv2 i.neg{color:#c4282d}
.now{display:flex;justify-content:space-between;align-items:center;margin:4px -6px;padding:6px 8px;border-radius:10px;background:rgba(10,132,255,.1);color:#0060c7;font-weight:650;font-variant-numeric:tabular-nums}
.crt{font-size:13.5px;line-height:1.45;padding:2px 0 4px}.crt.hot{color:#8a4b00}
.rangebar{position:relative;height:30px;margin:8px 0 2px;border-radius:8px;background:linear-gradient(90deg,rgba(229,72,77,.10) 0 11.5%,rgba(118,118,128,.12) 11.5% 88.5%,rgba(31,174,91,.10) 88.5%)}
.rangebar i{position:absolute;top:3px;bottom:3px;width:3px;margin-left:-1.5px;border-radius:2px;background:var(--blue);box-shadow:0 0 0 2px rgba(255,255,255,.8)}
.rangebar span{position:absolute;bottom:-15px;transform:translateX(-50%);font-size:10.5px;color:var(--ink3);font-variant-numeric:tabular-nums}
.agree{font-size:15px;font-weight:650;margin:-2px 0 8px}.chip.me{box-shadow:inset 0 0 0 1.5px currentColor}
.facts{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;margin-bottom:6px}
.facts div{background:rgba(118,118,128,.08);border-radius:12px;padding:7px 8px}.facts small{display:block;font-size:10.5px;color:var(--ink3)}
.facts b{display:block;font-size:13.5px;font-weight:650}.facts i{display:block;font-style:normal;font-size:10.5px;color:var(--ink2);font-variant-numeric:tabular-nums}
.tbl{font-size:11.5px;font-variant-numeric:tabular-nums}.tbl div{display:grid;grid-template-columns:34px 46px 1fr 1fr 34px 46px;gap:4px;padding:5px 2px;border-top:.5px solid var(--line)}
.tbl .th{border-top:0;color:var(--ink3);font-weight:600;font-size:10.5px}.tbl div.me{background:rgba(10,132,255,.08);border-radius:8px}
.tbl span:last-child,.tbl span:nth-child(5){text-align:right}
.seg.pulse{box-shadow:0 0 0 3px rgba(10,132,255,.35);animation:pulse 1.6s ease-in-out infinite}@keyframes pulse{50%{box-shadow:0 0 0 6px rgba(10,132,255,.12)}}
.ask{border:1px solid rgba(10,132,255,.35)}
.acct{display:flex;align-items:center;gap:8px;margin-top:8px;font-size:12px;color:var(--ink2)}
.acct label{font-weight:600}.acct select{flex:1;height:28px;border-radius:9px;border:0;background:rgba(118,118,128,.12);font:inherit;font-size:12.5px;font-weight:600;color:var(--ink);padding:0 8px}
.acct .com{display:flex;align-items:center;gap:4px}.acct .com input{width:58px;height:28px;border-radius:9px;border:0;background:rgba(118,118,128,.12);font:inherit;font-size:12.5px;text-align:right;padding:0 6px;color:var(--ink)}
.acct .com i{font-style:normal;font-size:11px;color:var(--ink3)}
.read{padding:12px 14px 10px;margin-bottom:10px;border-radius:22px;overflow:hidden}
.read:after{content:"";position:absolute;inset:0;border-radius:inherit;background:linear-gradient(135deg,transparent 30%,rgba(255,255,255,.13) 50%,transparent 70%);background-size:300% 300%;animation:sheen 2.6s cubic-bezier(.45,0,.55,1) .3s both;pointer-events:none}
.read .hd{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.read .id{min-width:0}.read .nm{font-size:17px;font-weight:700;letter-spacing:-.02em}.read .tfb{font-size:12px;font-weight:700;padding:2px 7px;border-radius:7px;background:rgba(10,132,255,.13);color:#0060c7;vertical-align:2px}
.read .how{font-size:10.5px;color:var(--ink3);margin-top:5px;line-height:1.3;overflow-wrap:anywhere}.read .how summary{list-style:none;cursor:pointer}.read .how summary::-webkit-details-marker{display:none}
.read .how .more{font-style:normal;font-weight:600;color:#0060c7;margin-left:5px}.read .how[open] .more{display:none}.read .how .full{margin-top:3px;color:var(--ink2)}
.read .px{font-size:26px;font-weight:700;letter-spacing:-.03em;font-variant-numeric:tabular-nums;text-align:right;line-height:1.05;white-space:nowrap}.read .px i{display:block;font-style:normal;font-size:10.5px;font-weight:500;color:var(--ink3);letter-spacing:0}
.read .tr{margin:9px 0 2px;align-items:center}.read .tr .chip{padding:4px 9px}.read .agr{font-size:11.5px;color:var(--ink2);font-weight:600;margin-left:2px}
.read .sw{margin-top:8px;padding:8px 10px 18px;border-radius:14px;background:rgba(118,118,128,.08);font-size:13px;line-height:1.4}
.read .sw.hot{background:rgba(255,159,10,.12);color:#6e3d00}.read .sw .yes{color:#12813f;font-weight:650}.read .sw .no{color:#c4282d;font-weight:650}
.read .sw .rangebar{height:18px;margin:6px 0 0}.read .sw .src{font-size:10.5px;color:var(--ink3);margin-top:16px}
.read .n3{margin-top:8px}.read .n3 div{display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-top:.5px solid var(--line);font-size:13px;font-variant-numeric:tabular-nums}
.read .n3 div:first-child{border-top:0}.read .n3 span{display:flex;flex-direction:column}.read .n3 span:last-child{text-align:right;align-items:flex-end;font-weight:650}
.read .n3 i{font-style:normal;font-size:11px;color:var(--ink3);font-weight:500}
.read .fee{font-size:10.5px;color:var(--ink3);margin-top:6px;border-top:.5px solid var(--line);padding-top:6px}
.call.none{padding:10px 14px;border-radius:18px}.call.none .side{font-size:17px}.call.none .why{font-size:12px;margin-top:2px}
.mmsg{margin:0 0 8px}
`;

function mount(ctx) {
  const doc = ctx.document || document, root = doc.getElementById("app");
  const st = doc.createElement("style"); st.textContent = CSS; doc.head.appendChild(st);
  const page = fromPage(ctx.page);
  const state = { text: page.symbol || "", venue: page.venue, tf: page.tf, tfHow: page.tfHow, busy: false, last: null,
    sm: mapSelection(ctx.page.tv && !ctx.page.tv.error ? ctx.page.tv : null, ctx.sel, ctx.full ? ctx.page.plot : null) };
  // the screenshot's candles, read once (only when no chart object answered and a plot canvas is on the page)
  if (state.sm.mode === "pixels") state.pxP = plotCandles(ctx.full, ctx.page.plot, ctx.sel.vw).catch(() => null);
  const shellNote = ctx.update && ctx.update.shell > ctx.shell.build ? `<a class="upd" href="${esc(ctx.update.zip)}" target="_blank">New chartread build ${ctx.update.shell}: download</a>` : "";
  root.innerHTML = `<div class="wrap">
   <div class="top glass"><div class="logo"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M2 12 L6 7 L9 9.5 L14 3" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="14" cy="3" r="1.7" fill="#30d158"/></svg></div>
   <div class="brand">chartread<small>build ${ctx.shell.build} · engine ${ENGINE_BUILD}</small></div><button class="x" title="Close (Esc)">✕</button></div>
   ${shellNote}
   <div class="ctl glass"><form class="search"><input placeholder="Symbol: NQ, GOLD, BTC, SOL or a mint" value="${esc(state.text)}" spellcheck="false"></form>
   <div class="seg">${["1m", "5m", "15m", "1h", "4h", "1d"].map(t => `<button data-tf="${t}">${t === "1d" ? "1D" : t}</button>`).join("")}</div>
   <div class="acct"><label>Account</label><select>${Object.values(ACCOUNTS).map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join("")}</select>
     <span class="com"><input type="number" step="0.01" min="0" inputmode="decimal" title="your round trip per micro, $"><i>$ round trip</i></span></div></div>
   <div id="out"></div>
   <div class="shot">${ctx.shot ? `<img src="${ctx.shot}">` : ""}<div class="cropw"></div><span class="tag">Captured ${athens(ctx.shotAt || Date.now())} Athens</span></div>
   <div class="foot glass">read, not advice · build ${ctx.shell.build} · engine ${ENGINE_BUILD}</div></div>`;
  const out = root.querySelector("#out"), input = root.querySelector("input");
  root.querySelector(".x").onclick = () => ctx.rpc("close");
  doc.addEventListener("keydown", e => { if (e.key === "Escape") { const m = doc.querySelector(".modal"); if (m) m.remove(); else ctx.rpc("close"); } });
  const segs = [...root.querySelectorAll(".seg button")];
  const paintSeg = () => segs.forEach(b => b.classList.toggle("on", b.dataset.tf === state.tf));
  // a tap on a timeframe is his answer: the rectangle still holds when he only told us the timeframe it was on
  segs.forEach(b => b.onclick = () => { const answered = !state.tf; state.tf = b.dataset.tf; state.tfHow = "you chose it"; if (!answered) state.sm = { mode: "whole" }; paintSeg(); run(); });
  root.querySelector("form").onsubmit = e => { e.preventDefault(); state.text = input.value.trim(); state.venue = "typed"; state.sm = { mode: "whole" }; run(); };
  paintSeg();
  // his account: FundedNext MNQ unless he picks another; the round trip per micro is his to correct (rule 36: a setting, not a constant)
  const sel = root.querySelector(".acct select"), com = root.querySelector(".acct .com input");
  const paintAcct = () => { const a = account(state.acctSet); sel.value = a.id; com.parentElement.style.display = a.kind === "cme" ? "" : "none"; com.value = a.kind === "cme" ? a.com.toFixed(2) : ""; };
  state.acctP = ctx.rpc("get", { key: "acct" }).catch(() => null).then(v => { state.acctSet = v || { id: ACCOUNT_DEFAULT }; paintAcct(); });
  const saveAcct = async () => { await ctx.rpc("set", { key: "acct", value: state.acctSet }).catch(() => {}); paintAcct(); if (state.last && state.last.analysis) run(); };
  sel.onchange = () => { state.acctSet = { ...(state.acctSet || {}), id: sel.value }; saveAcct(); };
  com.onchange = () => { const v = +com.value, id = sel.value; if (v > 0 && v < 50) { state.acctSet = { ...(state.acctSet || {}), com: { ...((state.acctSet || {}).com || {}), [id]: v } }; saveAcct(); } else paintAcct(); };
  const api = { state, run, ctx, get last() { return state.last; } };
  root.__chartread = api; (ctx.window || window).__chartread = api;
  run();

  function ask(why) {
    out.innerHTML = `<div class="card glass in ask"><h3>Which timeframe is this chart?</h3><div style="font-size:13.5px;line-height:1.45">${esc(why)} Tap it above (1m · 5m · 15m · 1h · 4h · 1D) and the read starts.</div></div>`;
    root.querySelector(".seg").classList.add("pulse");
    state.last = { asked: true, why };
  }
  async function run() {
    root.querySelector(".seg").classList.remove("pulse");
    if (!state.text) { out.innerHTML = `<div class="card glass">Type a symbol above to read its chart.</div>`; state.last = { empty: true }; return; }
    const my = Symbol(); state.token = my; state.last = null; await state.acctP;
    if (!state.tf) {
      // the page did not say: read it off the candles on his screen (each timeframe's real bars are lined up with them)
      if (state.pxP) {
        out.innerHTML = `<div class="card glass in"><div class="search-anim"><div class="scan"></div><span class="msg">The page does not say its timeframe: lining your candles up with the real ones…</span></div></div>`;
        const found = await tfFromPixels(ctx, state).catch(() => null);
        if (state.token !== my) return;
        if (found) { state.tf = found.tf; state.tfHow = `matched to the candles on your screen (fit ${(-found.fit.r * 100).toFixed(1)}%)`; state.fit0 = found; paintSeg(); }
      }
      if (!state.tf) return ask(`chartread could not read the timeframe from this page${state.venue && state.venue !== "page" ? ` (${state.venue})` : ""}, and it never guesses one.`);
    }
    out.innerHTML = `<div class="card glass in"><div class="search-anim"><div class="scan"></div><span class="msg">Reading ${esc(state.text)} ${state.tf} from live candles…</span></div>
      <div class="matches">${Array.from({ length: 6 }, () => `<div class="m sk"></div>`).join("")}</div></div>`;
    const msg = out.querySelector(".msg");
    try {
      const res = await read(ctx, state, n => { msg.textContent = `Sliding your ${n} candles over every past chart in the memory…`; });
      if (state.token !== my) return;
      const near = !res.found.matches.length && (res.found.closest || []).length, ms = (near ? res.found.closest : res.found.matches).slice(0, 6), tiles = [...out.querySelectorAll(".m")];
      msg.textContent = res.found.matches.length ? `Laying the closest past charts over yours…` : `No past chart lines up with yours at 90% or better.`;
      for (let k = 0; k < tiles.length; k++) {
        const m = ms[k], tile = tiles[k]; if (!m) { tile.remove(); continue; }
        await sleep(150); if (state.token !== my) return;
        tile.className = "m pop" + (near ? " under" : ""); tile.innerHTML = matchTile(res, m, near); tile.onclick = () => showMatch(res, m);
      }
      msg.textContent = near ? `No past chart lines up with your ${res.N} candles at 90% or better (a choppy stretch is mostly noise and rarely repeats). The closest ${ms.length}, below the bar and NOT counted:`
        : ms.length ? `${res.votes.n} past charts line up with your ${res.N} candles (90%+). The closest ${ms.length}, laid over yours:` : msg.textContent;
      out.querySelector(".scan").style.display = "none";
      await sleep(200); if (state.token !== my) return;
      const tilesCard = out.firstElementChild; out.innerHTML = ""; render(res, tilesCard); state.last = res;
    } catch (e) {
      if (state.token !== my) return;
      state.last = { error: String(e.message || e) };
      out.innerHTML = `<div class="err">${esc(e.message || e)}</div><div class="card glass">Type the symbol in the box above (NQ, GOLD, BTC, SOL or a Solana mint) and press Enter.</div>`;
    }
  }
  function outcomeWord(m, lean) {
    const o = m.out || {}; const r = lean === "SHORT" ? o.short : o.long;
    return r > 0 ? `<span class="pos">then ${lean === "SHORT" ? "short" : "long"} hit TP1</span>` : r < 0 ? `<span class="neg">then ${lean === "SHORT" ? "short" : "long"} hit SL</span>` : `<span class="zero">then flat</span>`;
  }
  function matchTile(res, m, near) {
    const s = m.series, mb = memBars(m.ix, m.s, res.N);
    return overlaySVG(res.sel, mb, 180, 64) + `<div class="l"><b>${esc(s.label)} ${s.tf}</b> · ${athensDay(m.tEnd)}<br><b>${Math.round(m.corr * 100)}%</b> ${near ? "closest, under 90%" : "aligned"} · ${outcomeWord(m, res.analysis.call.lean || res.analysis.call.side)}</div>`;
  }
  function showMatch(res, m) {
    const s = m.series, mb = memBars(m.ix, m.s, res.N), md = doc.createElement("div"); md.className = "modal";
    md.innerHTML = `<div class="box glass"><h3>${esc(s.label)} ${s.tf} · ${athensDay(m.tEnd)} · ${Math.round(m.corr * 100)}% aligned</h3>${overlaySVG(res.sel, mb, 380, 210, { big: true })}
      <div class="small">Your ${res.N} candles underneath; the blue line and band are this past chart's closes and high-low range, laid on the same scale.
      Close-path correlation ${m.corr.toFixed(3)}. After it: ${m.out.pct ? `${m.out.pct[1] >= 0 ? "+" : ""}${m.out.pct[1].toFixed(2)}% 20 candles later; ` : ""}a long ${m.out.long > 0 ? "hit TP1 first" : m.out.long < 0 ? "hit the stop first" : "hit neither"}, a short ${m.out.short > 0 ? "hit TP1 first" : m.out.short < 0 ? "hit the stop first" : "hit neither"} (stops at your chart's distance in ATR).</div>
      <div class="small" style="text-align:center;margin-top:10px">tap anywhere to close</div></div>`;
    md.onclick = () => md.remove(); doc.body.appendChild(md);
  }

  function render(r, tilesCard) {
    const a = r.analysis, c = a.call, v = r.votes;
    const col = v => v > 0.05 ? "pos" : v < -0.05 ? "neg" : "zero";
    const bar = (pts, max) => { const w = Math.min(50, Math.abs(pts) / max * 50); return `<div class="bar"><i style="left:${pts >= 0 ? 50 : 50 - w}%;width:${w}%;background:${pts >= 0 ? "var(--green)" : "var(--red)"}"></i></div>`; };
    root.querySelector(".cropw").innerHTML = cropLinesSVG(r.sm, c);
    const past = !r.live, pct = x => x == null ? "–" : (x * 100).toFixed(0) + "%", sgnR = x => x == null ? "–" : (x >= 0 ? "+" : "") + x.toFixed(2) + "R";
    const callHTML = c.side === "NO TRADE"
      ? `<div class="call none in"><div class="side">NO TRADE</div><div class="why">${esc(c.reason)}</div></div>`
      : `<div class="call ${c.side === "LONG" ? "long" : "short"} in"><div class="side">${c.side}${past ? `<span style="font-size:14px;font-weight:600;opacity:.9"> · back-test</span>` : ""}</div>
         <div class="why">${past ? `What it would have called at ${athens(a.lastBarT, true)} Athens. Result: <b>${r.backtest === "tp" ? "hit TP1" : r.backtest === "sl" ? "hit the stop" : r.backtest === "missed" ? "entry never filled" : "still open"}</b>.` : `${esc(c.rule)}: the rule that beat the same-side base rate after fees on unseen ${esc(r.group)} ${r.tf} charts.`}</div>
         <div class="grid"><div><small>Entry</small><b>${fmt(c.entry)}</b><i>${esc(c.entryNote)}</i></div><div><small>Stop loss</small><b>${fmt(c.stop)}</b><i>${esc(c.stopNote)}</i></div>
         <div><small>TP1 · 1R</small><b>${fmt(c.tp1)}</b><i>${fmt(c.risk)} away</i></div><div><small>TP2 · ${esc(c.tp2Note)}</small><b>${fmt(c.tp2)}</b><i>R:R ${c.rr.toFixed(1)}</i></div>
         ${c.dollar ? `<div style="grid-column:1/3"><small>Risk per ${c.dollar.per}</small><b>$${c.dollar.usd.toFixed(0)}</b><i>${c.dollar.rate} · ${fmt(c.risk)} points to the stop</i></div>` : ""}</div></div>`;
    // 0. THE READ, on one screen (Alex's job: price, trend, sweep state, the 3 nearest levels in points and dollars on HIS account)
    const lv = r.levels || [], acct = r.acct || account(null), G = r.group, kc = acct.kind === "cme" ? CONTRACT[G] : null;
    const per = kc ? { sym: kc.sym, pv: kc.pv } : acct.kind === "pct" && PCT_UNIT[G] ? { sym: PCT_UNIT[G], pv: 1 } : null;
    const usd = d => per ? `$${Math.abs(d * per.pv).toLocaleString("en-US", { maximumFractionDigits: 0 })}` : "";
    const near3 = [...lv].sort((x, y) => Math.abs(x.dist) - Math.abs(y.dist)).slice(0, 3);
    const tr = r.trends || [], ups = tr.filter(t => t.dir > 0).length, dns = tr.filter(t => t.dir < 0).length;
    const crt = r.crt;
    const sweepWord = !crt ? "" : crt.side === "high" ? (crt.inside ? `Swept the <b>high</b>` : `Swept and <b>broke the high</b>`) : crt.side === "low" ? (crt.inside ? `Swept the <b>low</b>` : `Swept and <b>broke the low</b>`) : crt.side === "both" ? `Swept <b>both sides</b>` : `<b>No sweep</b> yet`;
    const back = !crt ? "" : crt.side ? (crt.inside ? `<span class="yes">back inside: yes</span>` : `<span class="no">back inside: no</span>`) : `price inside the range`;
    const topHTML = `<div class="read glass in">
       <div class="hd"><div class="id"><b class="nm">${esc(r.name)}</b> <span class="tfb">${r.tf === "1d" ? "1D" : r.tf}</span></div>
         <div class="px">${fmt(a.price)}<i>last candle ${past || athensDay(a.lastBarT) !== athensDay(Date.now()) ? athens(a.lastBarT, true).replace(",", "") : athens(a.lastBarT)} Athens</i></div></div>
       <details class="how" title="${esc(`Timeframe: ${state.tfHow || "-"}. Candles: ${r.label}`)}"><summary>${esc(r.labelShort || r.label)}<i class="more">details</i></summary><div class="full">Timeframe: ${esc(state.tfHow || "-")}. Candles: ${esc(r.label)}.</div></details>
       <div class="chips tr">${tr.map(t => `<span class="chip ${t.dir > 0 ? "up" : t.dir < 0 ? "down" : ""}${t.tf === r.tf ? " me" : ""}">${t.tf === "1d" ? "1D" : t.tf} ${t.dir > 0 ? "▲" : t.dir < 0 ? "▼" : "◆"}</span>`).join("")}<span class="agr">${ups === tr.length && tr.length ? "all up" : dns === tr.length && tr.length ? "all down" : `${ups} up · ${dns} down`}</span></div>
       ${crt ? `<div class="sw ${/swept/.test(crt.state) ? "hot" : ""}"><div>${sweepWord} of the <b>${esc(crt.rng)}</b> · ${back}${crt.at ? ` · ${athens(crt.at)} Athens` : ""}</div>
         <div class="rangebar"><i style="left:${clamp(crt.pos, -0.15, 1.15) * 100 / 1.3 + 11.5}%"></i><span style="left:11.5%">${fmt(crt.lo)}</span><span style="left:88.5%">${fmt(crt.hi)}</span></div>
         <div class="src">${esc(crt.clockName)}</div></div>` : ""}
       <div class="n3">${near3.map(l => `<div><span>${esc(lvName(l))}<i>${fmt(l.price)}</i></span><span class="${l.dist > 0 ? "pos" : "neg"}">${l.dist > 0 ? "+" : "−"}${fmtLike(Math.abs(l.dist), a.price)} pts${per ? `<i>${usd(l.dist)} per 1 ${per.sym}</i>` : ""}</span></div>`).join("")}</div>
       <div class="fee">${esc(acct.name)}${G ? ` · ${esc(feeText(acct, G, a.price))}` : ""}${acct.live ? " (read live)" : ""}</div></div>`;
    // 1. the levels to watch, highest first, with the price in between
    const above = lv.filter(l => l.dist > 0), below = lv.filter(l => l.dist <= 0);
    const row = l => `<div class="lv2"><span><b>${esc(lvName(l))}</b><i>${esc(l.note)}</i></span><span><b>${fmt(l.price)}</b><i class="${l.dist > 0 ? "pos" : "neg"}">${l.dist > 0 ? "+" : ""}${fmtLike(l.dist, a.price)}${per ? ` · ${usd(l.dist)}/${per.sym}` : ""} · ${l.pct >= 0 ? "+" : ""}${l.pct.toFixed(2)}% · ${r1(Math.abs(l.atr))} ATR</i></span></div>`;
    const levelsHTML = `<div class="card glass in"><h3>All levels</h3>${above.map(row).join("")}
       <div class="now"><span>Price now</span><b>${fmt(a.price)}</b></div>${below.map(row).join("")}
       <div class="small">Distances from ${fmt(a.price)}. ATR ${fmt(a.atr)} (${r.tf}). ${r.ctx && r.ctx.dayDef ? `Prior day and day open are TradingView's own daily candles, its definition${r.ctx.dayDef.d.fold.length || r.ctx.dayDef.p.fold.length ? " (a half session is folded into the next day's candle)" : ""}. ` : ""}${r.ctx && r.ctx.dayDrop && r.ctx.dayDrop.length ? `Not shown: ${r.ctx.dayDrop.join(", ")} (TradingView's own candles do not reach it; never filled from another feed). ` : ""}${r.clock === "cme" ? "Days are CME sessions (18:00 New York = 01:00 Athens), as TradingView draws NQ1! / GC1!." : "Days are UTC days (02:00 Athens), as Kraken and Hyperliquid cut them."}</div></div>`;
    // 2. CRT in words
    const crtHTML = crt ? `<div class="card glass in"><h3>Range sweep (CRT, previous ${crt.ref} candle)</h3><div class="crt ${/swept/.test(crt.state) ? "hot" : ""}">${esc(crt.text)}</div>
       <div class="small">Range: ${esc(crt.clockName)}; high and low from ${esc(crt.src)}.</div></div>` : "";
    // 3. the past charts that line up (tiles from the search, then the facts)
    const f = r.facts;
    const factsHTML = f ? `
       <div class="facts">${f.after.map((x, k) => `<div><small>${[10, 20, 50][k]} candles later</small><b>${x.up} of ${x.n} up</b><i>median ${x.med >= 0 ? "+" : ""}${x.med.toFixed(2)}% · ${x.worst.toFixed(1)}% to +${x.best.toFixed(1)}%</i></div>`).join("")}</div>
       <div class="lv"><span>A long (your stop distance)</span><span>TP1 first <b>${f.long.tp}</b> · stop first <b>${f.long.sl}</b></span></div>
       <div class="lv"><span>A short</span><span>TP1 first <b>${f.short.tp}</b> · stop first <b>${f.short.sl}</b></span></div>
       <div class="small">${f.n} past charts at 90%+ correlation with your ${r.N} candles${f.deep ? `, ${f.deep} from the deep Nasdaq/gold history` : ""} (${esc(f.markets.join(", "))}). Searched ${r.found.scanned.toLocaleString("en-US")} positions. Counts, not a forecast.</div>`
       : `<div class="small">No past chart lines up with your ${r.N} candles at 90% or better (searched ${r.found.scanned.toLocaleString("en-US")} positions).</div>`;
    // 4. the tested numbers for his market, net of HIS account's fees
    const ev = EVAL, g = r.group;
    const cells = ev && g ? Object.entries(ev.cells).filter(([k]) => k.startsWith(g + " ")) : [];
    const A = acctFor(acct, g || "BTC");
    const evalHTML = cells.length ? `<div class="card glass in"><h3>Tested on unseen ${esc(g)} charts · ${esc(A.name)} fees</h3>
       <div class="tbl"><div class="th"><span>TF</span><span>charts</span><span>base L / S</span><span>best rule (test)</span><span>p</span><span>net</span></div>
       ${cells.map(([k, cc]) => { const b = cc.rules[cc.best], t = b.test, nt = netR(t, acct, g); return `<div class="${k === g + " " + r.tf ? "me" : ""}"><span>${esc(k.split(" ")[1])}</span><span>${cc.charts.test}</span><span>${pct(cc.base.LONG.hit)} / ${pct(cc.base.SHORT.hit)}</span><span>${t.n ? `${pct(t.hit)} vs ${pct(t.base)}` : "no calls"}</span><span>${t.n ? t.p.toFixed(2) : "–"}</span><span class="${nt > 0 ? "pos" : "neg"}">${t.n && nt != null ? sgnR(nt) : "–"}</span></div>`; }).join("")}</div>
       <div class="small">Net R after ${esc(A.name)}: ${esc(A.src)}. Each row: newest 20% of that market's history, one chart per 100 candles, one feed (${esc(cells.map(([, cc]) => cc.feed).filter((x, k, AA) => AA.indexOf(x) === k).join(", "))}). "base" = how often ANY long / short hit TP1 before the stop there; a rule counts only above the base of its own side. p &lt; 0.05 and net R &gt; 0 on old AND unseen data, or no call.</div></div>` : "";
    const sel = r.selection;
    const how = { mapped: r.sm.how === "chart-times" ? "the chart's own time under your rectangle" : "mapped on the chart's own time axis", pixels: `matched candle by candle to your screen${r.sm.fit ? ` (fit ${(-r.sm.fit.r * 100).toFixed(1)}%)` : ""}`, estimated: "time range estimated", whole: "whole screen" }[r.sm.mode] || "";
    const selHTML = sel ? `<div class="card glass in"><h3>Your selection · ${esc(how)}</h3>
       <div class="lv"><span>${sel.n} candles${r.truncated ? ` (the last 200 of ${r.truncated})` : ""}</span><span>${athens(sel.t0, true)} → ${athens(sel.t1, true)} Athens</span></div>
       <div class="lv"><span>Move</span><span class="${col(sel.change)}">${sel.change >= 0 ? "+" : ""}${sel.change.toFixed(2)}%</span></div>
       <div class="lv"><span>High / low</span><span>${fmt(sel.hi)} / ${fmt(sel.lo)} · ${r1(sel.rangeAtr)} ATR</span></div></div>` : "";
    const rec = r.record;
    const html = `
     ${past ? `<div class="warn in">You selected an older part of the chart, so this is the read <b>as of ${athens(a.lastBarT, true)} Athens</b>, compared with what really happened after. It is not logged in your calls.</div>` : ""}
     ${r.stale && r.stale.own ? `<div class="warn in">Your TradingView chart stopped updating: its last candle is ${athens(r.stale.since, true)} Athens, ${Math.round(r.stale.lagMin)} min ago${r.stale.delayMin ? ` (beyond its ${r.stale.delayMin} min delay)` : ""}, while the market is open. Reload the chart; no call on stale candles.</div>` : ""}
     ${r.stale && r.cached ? `<div class="warn in">${esc(r.cached.src)} did not answer just now (${esc(r.cached.why || "no candles")}, retried for ~8 s): this read is from the candles saved at ${athens(r.cached.at, true)} Athens, the last one ${athens(r.stale.since, true)} Athens. No call on saved candles; read again in a moment.</div>` : ""}
     ${r.stale && !r.stale.own && !r.cached ? `<div class="warn in">Candles are stale: the feed stops at ${athens(r.stale.since, true)} Athens${r.stale.chart ? `, your chart already shows ${athens(r.stale.liveAt, true)}` : r.stale.live ? `, live price ${fmt(r.stale.live)}` : ""}. The read below is of the last candles the source has.</div>` : ""}
     ${r.pxNote ? `<div class="warn in">${esc(r.pxNote)}</div>` : ""}
     ${topHTML}
     ${callHTML}
     <div class="mcard card glass in"><h3>Past charts that line up with yours</h3><div class="mslot"></div>${factsHTML}</div>
     ${levelsHTML}
     ${crtHTML}
     ${evalHTML}
     ${selHTML}
     <div class="card glass in"><div class="gauge">${gaugeSVG(a.score)}<div class="big ${a.score >= 60 ? "pos" : a.score <= 40 ? "neg" : "zero"}">${a.score}</div><div class="lbl">${a.label} ${a.score}</div></div>
       <div class="sum">${a.summary.map(s => `<p>${esc(s)}</p>`).join("")}</div></div>
     <div class="card glass in"><h3>Indicator score: each factor's points (50 = neutral)</h3>${a.factors.map(f => `<div class="f"><div><div class="n">${esc(f.name)}</div><div class="t">${esc(f.text)}</div></div>${bar(f.pts, f.max)}<div class="pts ${col(f.pts)}">${f.pts > 0 ? "+" : ""}${f.pts}</div></div>`).join("")}
       <div class="small">50 + ${a.factors.reduce((s, f) => s + f.pts, 0).toFixed(1)} points = ${a.score}. A description of the chart, not a call: no factor beat chance on its own.</div></div>
     <div class="rec glass">${rec.graded ? `Your calls: <b>${rec.tp} of ${rec.graded}</b> hit TP` : "Your calls: none graded yet"}${rec.open ? ` · ${rec.open} still open` : ""}.</div>`;
    const holder = doc.createElement("div"); holder.innerHTML = html;
    [...holder.children].forEach((el, k) => { el.style.animationDelay = (k * 0.06) + "s"; out.appendChild(el); });
    // the look-alike tiles the search just laid out move into their card (no new search, no flash)
    const slot = out.querySelector(".mslot");
    if (slot && tilesCard) { const ms = tilesCard.querySelector(".msg"), tl = tilesCard.querySelector(".matches"); if (ms) { const d = doc.createElement("div"); d.className = "small mmsg"; d.textContent = ms.textContent; slot.appendChild(d); } if (tl) slot.appendChild(tl); }
    requestAnimationFrame(() => requestAnimationFrame(() => { const nd = out.querySelector(".needle"); if (nd) nd.style.transform = `rotate(${nd.dataset.rot}deg)`; }));
  }
}

/* memory v3 (v2 + deep Nasdaq/gold): bundled with shell build 3+; older installs download it once from the chartread worker */
const MEM_BASE = "https://chartread.gardenbuddystore.workers.dev", MEM_V = 3;
let memCache = null;
async function loadMem(ctx) {
  if (ctx.mem && ctx.mem.meta && ctx.mem.meta.v >= MEM_V) return ctx.mem;
  if (!memCache) memCache = (async () => {
    const v = await (await fetch(MEM_BASE + "/version.json?ts=" + Date.now(), { cache: "no-store" })).json();
    const base = MEM_BASE + (v.mem || "/mem2/");
    const [bin, meta] = await Promise.all([fetch(base + "mem.bin").then(r => { if (!r.ok) throw new Error("memory " + r.status); return r.arrayBuffer(); }), fetch(base + "mem.json").then(r => r.json())]);
    return { bin, meta };
  })().catch(e => { memCache = null; throw e; });
  return memCache;
}

/* the same request again when the source says 429 (too many requests for a moment). Two retries (0.9 + 2.5 s) were not enough: the
   v6 inspector saw Hyperliquid answer 429 to every try for ~3.5 s and the whole XYZ100 read died. Backoff 0.5, 1, 2, 4 s, each plus
   0-250 ms of jitter so parallel requests do not retry in step: at most ~8.5 s of waiting. Other errors fail at once. */
const RETRY429 = { waits: [500, 1000, 2000, 4000], jitter: 250 };
const is429 = e => /429/.test(String(e && e.message || e));
async function fetch429(rpc, s, tf, limit) {
  for (let k = 0; ; k++) {
    try { return await fetchBars(rpc, s, tf, limit); }
    catch (e) { if (!is429(e) || k >= RETRY429.waits.length) throw e; await sleep(RETRY429.waits[k] + Math.random() * RETRY429.jitter); }
  }
}
/* the last good candles of each market and timeframe, kept by the shell (chrome.storage, newest 6) and in memory: when every source
   still refuses after the backoff, the read goes on from them, marked stale (NO TRADE, the saved time on screen), instead of no read */
const CANDLE_KEEP = 6, candleMem = new Map();
const candleId = (state, tf) => `${state.venue || "typed"}|${String(state.text || "").trim().toUpperCase()}|${tf}`;
async function saveCandles(rpc, id, spec, main) {
  if (main.cached || !main.bars || main.bars.length < 120) return;
  const at = Date.now(), entry = { at, spec, label: main.label, fallback: main.fallback || null, bars: main.bars.map(b => [b.t, b.o, b.h, b.l, b.c, b.v]) };
  candleMem.set(id, entry);
  try {
    const idx = [[id, at], ...((await rpc("get", { key: "cand.index" })) || []).filter(x => x[0] !== id)]; idx.sort((x, y) => y[1] - x[1]);   // stable: this one first among equal times
    await rpc("set", { key: "cand." + id, value: entry });
    for (const [old] of idx.slice(CANDLE_KEEP)) await rpc("set", { key: "cand." + old, value: null });
    await rpc("set", { key: "cand.index", value: idx.slice(0, CANDLE_KEEP) });
  } catch (_) { /* storage unavailable: the in-memory copy still serves re-reads in this panel */ }
}
async function cachedCandles(rpc, id, err) {
  let c = candleMem.get(id) || null;
  if (!c) try { c = await rpc("get", { key: "cand." + id }); } catch (_) { c = null; }
  if (!c || !Array.isArray(c.bars) || c.bars.length < 120) return null;
  const bars = c.bars.map(v => ({ t: v[0], o: v[1], h: v[2], l: v[3], c: v[4], v: v[5] })), why = String(err && err.message || err || "").replace(/^Could not find candles for "[^"]*"\. ?/, "").slice(0, 80);
  const src = c.label.replace(/ \(.*$/, "").replace(/, .*$/, "");
  return { spec: c.spec, main: { bars, label: `${c.label} (saved ${athens(c.at, true).replace(",", "")} Athens: ${src} did not answer now${why ? ", " + why : ""})`,
    fallback: c.fallback, cached: { at: c.at, why, src }, stale: { since: bars[bars.length - 1].t, live: null, liveAt: Date.now(), cached: true } } };
}
async function fetchFirst(ctx, text, venue, tf, limit = 1000) {
  const specs = candidates(text, venue === "typed" ? "" : venue), errs = [];
  for (let i = 0; i < specs.length; i++) {
    const s = specs[i]; let main;
    try { main = await fetch429(ctx.rpc, s, tf, limit); } catch (e) { errs.push(e.message); continue; }
    // Yahoo's futures candles can stop for hours while its quote stays live (26 Nov 2026: NQ=F candles ended 06:45 Athens, 160 points
    // away from the live price). Then the levels, sweep and trend would all be of a stale chart. The same market on Hyperliquid's xyz
    // (24/7, the cash index) is scaled to Yahoo's live futures quote (the basis, ~0.2%) and cut to CME hours so the candle slots match.
    const alt = specs[i + 1];
    if (main.stale && main.stale.live && s.src === "yahoo" && alt && alt.src === "hl") {
      try {
        const raw = await fetch429(ctx.rpc, alt, tf, limit), last = raw.bars[raw.bars.length - 1];
        if (Date.now() - last.t <= TF_MS[tf] + Math.max(2 * TF_MS[tf], 30 * 60e3)) {
          const sp = { ...alt, name: s.name, short: s.short, scale: main.stale.live / last.c, for: s.id };
          const m2 = await fetchBars(ctx.rpc, sp, tf, limit); m2.fallback = { from: s.id, why: `${s.id} candles stop ${athens(main.stale.since, true)} Athens` };
          return { spec: sp, main: m2 };
        }
      } catch (_) {}
    }
    // a later source because the first refused (Yahoo 429 seen 26-27 Nov): said in the label, kept for the record
    if (i > 0 && errs.length) { main.fallback = { from: specs[0].id, why: errs[0] }; main.label += ` (${specs[0].name} did not answer: ${errs[0].replace(/^Error: /, "").slice(0, 60)})`; }
    return { spec: s, main };
  }
  throw new Error(`Could not find candles for "${text}". ${errs[0] || ""}`);
}
/* the timeframe off the screen: each timeframe's real bars against the candles in his screenshot; the one that lines up wins */
async function tfFromPixels(ctx, state) {
  const P = await state.pxP; if (!P || !P.blobs || !P.blobs.length) return null;
  const tries = [];
  for (const tf of ["1m", "5m", "15m", "1h", "4h", "1d"]) {
    try { const { main, spec } = await fetchFirst(ctx, state.text, state.venue, tf, 1000); const fit = alignPixels(P, main.bars); if (fit && fit.ok) tries.push({ tf, fit, spec }); } catch (_) {}
  }
  tries.sort((a, b) => a.fit.r - b.fit.r);
  // a clear winner only: the next best must fit clearly worse
  if (!tries.length || (tries[1] && tries[1].fit.r - tries[0].fit.r < 0.004)) return null;
  return tries[0];
}

/* the chart's own candles first (build 5 shell, TradingView): the feed only for what is older than the chart's first candle.
   feed and own: oldest first. The result's candles from own[0].t on ARE the chart's, value for value. */
function spliceOwn(feed, own) {
  const t0 = own[0].t; return [...feed.filter(b => b.t < t0), ...own];
}
/* a higher timeframe from the chart's own candles on the venue's clock; the first bucket is dropped when the chart starts inside it */
function ownHigher(own, tfOwn, t, clock) {
  const ms = TF_MS[t]; if (!(ms > TF_MS[tfOwn]) || ms >= 864e5) return null;   // intraday only (days: the feed's own)
  const agg = aggregate(own, ms, clock); if (agg.length && agg[0].t < own[0].t) agg.shift();
  return agg.length ? agg : null;
}
/* is the market open now? TradingView says so itself (build 6 shell: marketStatus "market"); else 24/7 crypto, or the CME clock */
function marketOpenNow(sm, clock, spec, t = Date.now()) {
  if (sm && typeof sm.market === "string") return sm.market === "market";
  if (spec && (spec.src === "binance" || spec.src === "gecko" || (spec.src === "hl" && !/^xyz:/.test(spec.id || "")))) return true;
  if (clock === "cme") return cmeOpen(t);
  return null;
}
async function read(ctx, state, onSearch) {
  const tf = state.tf;
  const sm0 = state.sm || {};
  // TradingView: the chart's own candles at the timeframe it shows (not when he typed another symbol or tapped another timeframe)
  const own = state.venue === "tradingview" && sm0.own && sm0.own.tf === tf && TF_MS[tf] < 864e5 && sm0.own.bars.length >= 20 ? sm0.own.bars : null;
  let spec, main; const cid = candleId(state, tf);
  try { ({ spec, main } = await fetchFirst(ctx, state.text, state.venue, tf, 1000)); await saveCandles(ctx.rpc, cid, spec, main); }
  catch (e) { const c = await cachedCandles(ctx.rpc, cid, e); if (c) ({ spec, main } = c); else { if (!own) throw e; spec = { ...candidates(state.text, state.venue)[0], why: "own" }; main = { bars: [], label: "no older history (" + e.message.replace(/^Could not find candles for "[^"]*"\. ?/, "") + ")" }; } }
  // TradingView NQ1!/GC1! and Yahoo refused (429 seen 27 Nov): Hyperliquid's xyz market stands in, on CME hours and the CME clock,
  // priced to the chart's OWN last close (build 4 shell) so levels read in his chart's numbers
  if (state.venue === "tradingview" && spec.src === "hl" && /^(nq|gold|es|silver)$/.test(spec.kind || "") && !spec.scale && main.bars.length && !main.cached) {
    const at = sm0.lastBar ? main.bars.find(b => b.t === sm0.lastBar) : null, ref = at || main.bars[main.bars.length - 1];
    const k = sm0.lastClose > 0 && ref ? sm0.lastClose / ref.c : 1;
    spec = { ...spec, name: spec.name.replace(/ \(Hyperliquid, Yahoo did not answer\)/, ""), short: clean(state.text), scale: k, for: clean(state.text), why: sm0.lastClose > 0 ? "own last price; Yahoo did not answer" : "hours; Yahoo did not answer, price not adjusted" };
    main = await fetchBars(ctx.rpc, spec, tf, 1000);
  }
  const sm = state.sm || { mode: "whole" }, clock = cmeSpec(spec) || (own && /^(nq|gold|es|silver)$/.test(spec.kind || "")) ? "cme" : "utc";
  // standing in for a stale CME chart: keep only the candles the chart itself has (it knows the holidays: 26 Nov, CME shut 13:00-18:00 NY)
  if (spec.scale && sm.times && state.tfHow === "the chart's own setting") {
    const have = new Set(sm.times.filter(x => x[1] != null).map(x => x[1] * 1000)), lo = Math.min(...have), hi = sm.lastBar || Math.max(...have);
    main.bars = main.bars.filter(b => b.t < lo ? true : b.t <= hi && have.has(b.t)); main.cut = true;
  }
  if (own) {
    const feedLabel = main.label + (main.cut ? ", cut to the chart's own candles" : "");
    // a scaled stand-in's older part: re-priced on the candles both have (median close ratio), so the seam does not jump
    if (spec.scale) { const m = new Map(own.map(b => [b.t, b.c])), r = main.bars.filter(b => m.has(b.t)).map(b => m.get(b.t) / b.c).sort((x, y) => x - y);
      if (r.length >= 5) { const k = r[r.length >> 1]; main.bars = main.bars.map(b => ({ ...b, o: b.o * k, h: b.h * k, l: b.l * k, c: b.c * k })); } }
    main.bars = spliceOwn(main.bars, own); main.cut = false; main.stale = null;
    main.own = { n: own.length, t0: own[0].t, feed: feedLabel };
    main.label = `TradingView's own ${own.length} ${tf} candles${sm0.delay > 0 ? ` (its feed is ${Math.round(sm0.delay / 60)} min delayed)` : ""} from ${athens(own[0].t, true).replace(",", "")} Athens; older from ${feedLabel}`;
  }
  if (main.bars.length < 120) throw new Error(`Only ${main.bars.length} candles for ${spec.name} on ${tf}: too few to read.`);
  const bars = main.bars;
  // where his rectangle ends decides "now": the live edge, or an older moment he wants to study
  let endIdx = bars.length - 1, startIdx, pxNote = null;
  if (sm.mode === "pixels") {
    const P = await state.pxP, fit = P ? alignPixels(P, bars) : null;
    if (fit && fit.ok) {
      sm.fit = { r: fit.r, n: fit.n, colour: fit.colour };
      const i0 = clamp(pixelIndex(fit, sm.x0), 0, bars.length - 1), i1 = clamp(pixelIndex(fit, sm.x1), 0, bars.length - 1);
      startIdx = Math.min(i0, i1); endIdx = Math.max(i0, i1); sm.t0 = bars[startIdx].t; sm.t1 = bars[endIdx].t;
      if (sm.y0 != null) sm.price = { top: pixelPrice(fit, sm.y0), bottom: pixelPrice(fit, sm.y1) };
    } else {
      pxNote = `Could not line the candles on your screen up with ${spec.name} ${tf}${fit ? ` (best fit ${(-fit.r * 100).toFixed(1)}%)` : ""}: the selection below is the last candles, estimated from its width.`;
      sm.mode = sm.whole ? "whole" : "estimated"; sm.frac = (sm.x1 - sm.x0) / (sm.plot ? sm.plot.width : 1440);
    }
  }
  if (sm.mode === "mapped" && sm.times) {
    // the chart's own time under each edge of his rectangle (build 4 shell): nothing counted, nothing assumed
    sm.t0 = sm.whole ? (sm.times.find(x => x[1] != null) || [0, 0])[1] * 1000 : chartTimeAt(sm, sm.x0); sm.t1 = sm.whole ? null : chartTimeAt(sm, sm.x1); sm.how = "chart-times";
    if (sm.t1 != null) while (endIdx > 0 && bars[endIdx].t > sm.t1) endIdx--;
    startIdx = sm.t0 == null ? Math.max(0, endIdx - 20) : bars.findIndex(b => b.t >= sm.t0); if (startIdx < 0 || startIdx > endIdx) startIdx = Math.max(0, endIdx - 20);
  } else if (sm.mode === "mapped") {
    const st = slotTimes(sm, bars, tf);
    if (st) { sm.t0 = st.t0; sm.t1 = st.t1; while (endIdx > 0 && bars[endIdx].t > sm.t1) endIdx--; startIdx = bars.findIndex(b => b.t >= sm.t0); if (startIdx < 0 || startIdx > endIdx) startIdx = Math.max(0, endIdx - 20); }
    else startIdx = Math.max(0, endIdx - clamp(Math.round(100 * (sm.f1 - sm.f0)), 20, 150) + 1);
  } else if (sm.mode === "estimated") startIdx = Math.max(0, endIdx - clamp(Math.round(100 * sm.frac), 20, 150) + 1);
  else if (startIdx == null) startIdx = Math.max(0, endIdx - 99);
  if (endIdx < 230) throw new Error("Your selection is older than the candles this source gives. Select a more recent part of the chart.");
  const live = endIdx >= bars.length - 3;
  const used = live ? bars : bars.slice(0, endIdx + 1), after = live ? [] : bars.slice(endIdx + 1, endIdx + 21);
  // a delayed TradingView feed (CME logged out: 10 min) draws the market as it was 10 min ago: its last candle is still forming until
  // the feed's clock passes its end, so "closed" is judged on that clock (one NQ1! 1m candle was read 2.25 pts off as if closed)
  const delayMs = own && sm0.delay > 0 ? sm0.delay * 1000 : 0;
  const asOf = live ? Date.now() - delayMs : used[used.length - 1].t + TF_MS[tf];
  if (live && !main.stale && !own && spec.src !== "yahoo" && Date.now() - bars[bars.length - 1].t > Math.max(3 * TF_MS[tf], 2 * 36e5))
    main.stale = { since: bars[bars.length - 1].t, live: null, liveAt: Date.now() };
  // the chart on his screen has newer candles than the data: stale, whatever the source says (build 4 shell gives the chart's last candle)
  if (live && !main.stale && sm.lastBar && sm.lastBar - bars[bars.length - 1].t >= TF_MS[tf] && state.tfHow === "the chart's own setting")
    main.stale = { since: bars[bars.length - 1].t, live: null, liveAt: sm.lastBar, chart: true };
  // TradingView's own chart that stopped updating (lost connection, a sleeping tab): its last candle far behind the feed's clock while
  // the market is open = stale, no call. Allowance: 3 candles or 10 min (a quiet minute draws no 1m candle).
  if (live && own && !main.stale) {
    const lastT = own[own.length - 1].t, lag = Date.now() - delayMs - (lastT + TF_MS[tf]);
    if (marketOpenNow(sm0, clock, spec) === true && lag > Math.max(3 * TF_MS[tf], 10 * 60e3))
      main.stale = { since: lastT, live: null, liveAt: Date.now(), own: true, lagMin: (Date.now() - lastT) / 60e3, delayMin: delayMs / 60e3 };
  }
  if (!live) main.stale = null;
  // every timeframe from 5m to 1D: the higher ones feed the score, all of them the trend-agreement row
  const want = [...new Set(["5m", "15m", "1h", "4h", "1d", ...(HTF[tf] || [])])].filter(t => t !== tf);
  const got = {}; got[tf] = bars;
  const htfErr = {};
  // Hyperliquid answers 429 for a moment when many reads come at once (seen in the e2e: 2 of 5 trend chips went missing): a 429 gets
  // the same backoff as the main candles, other errors two retries (0.9 s, 2.5 s). Main candles from the saved copy (the source refused
  // through the whole backoff just now): one try each, no second wait
  const again = main.cached ? t => fetchBars(ctx.rpc, { ...spec }, t, 500) : t => fetch429(ctx.rpc, { ...spec }, t, 500).catch(e => is429(e) ? Promise.reject(e) : sleep(900).then(() => fetchBars(ctx.rpc, { ...spec }, t, 500)))
    .catch(e => is429(e) ? Promise.reject(e) : sleep(2500).then(() => fetchBars(ctx.rpc, { ...spec }, t, 500)));
  await Promise.all(want.map(t => again(t).then(x => { got[t] = x.bars.filter(b => b.t + TF_MS[t] <= asOf || live); }).catch(e => { htfErr[t] = String(e.message || e).slice(0, 80); })));
  // the higher timeframes up to 4h built from the chart's own candles on its clock (the feed only before the chart's first candle)
  const ownHtf = {};
  if (own) for (const t of want) { const h = ownHigher(own, tf, t, clock); if (h) { ownHtf[t] = h; got[t] = spliceOwn(got[t] || [], h).filter(b => b.t + TF_MS[t] <= asOf || live); } }
  const htf = [...new Set(HTF[tf] || [])].filter(t => t !== tf).map(t => ({ tf: t, bars: got[t] || null }));
  const closedUsed = closedBars(used, tf, asOf);
  const trends = ["5m", "15m", "1h", "4h", "1d"].filter(t => got[t]).map(t => { const b = t === tf ? closedUsed : closedBars(got[t], t, asOf); return { tf: t, ...htfBias(b) }; });
  // his selection, exactly: the closed candles inside the rectangle (capped at 200)
  const want0 = closedUsed.length - Math.min(startIdx, closedUsed.length - 20), selN = clamp(want0, 20, 200);
  if (onSearch) onSearch(selN);
  await sleep(30);
  let mem = null, memErr = null;
  try { mem = await loadMem(ctx); } catch (e) { memErr = "Pattern memory did not load: " + e.message; }
  const ix = mem ? memIndex(mem) : null;
  const instrument = { prop: spec.prop, kind: spec.kind || (/^(NQ|MNQ|XYZ100)/.test(clean(state.text)) ? "nq" : /^(GC|MGC|XAU|GOLD)/.test(clean(state.text)) ? "gold" : "") };
  const group = marketGroup(instrument, spec);
  // his account (settings, FundedNext MNQ unless he picked another); Hyperliquid's taker re-read live
  const set = await ctx.rpc("get", { key: "acct" }).catch(() => null);
  let acct = account(set);
  if (acct.id === "hyperliquid") { try { const lt = await liveHlTaker(ctx.rpc); acct = { ...acct, taker: { NQ: lt.NQ, GOLD: lt.GOLD, BTC: lt.BTC }, live: true }; } catch (_) { acct.live = false; } }
  // day levels on TradingView: its own daily candles (build 6 shell) and the chart's own first candle (nothing older is a day level)
  // endT: the chart's newest candle, so a past selection inside today's candle still names it as TradingView does (27 Nov, not 26 Nov)
  const day = own ? { daily: sm0.daily || null, ownT0: own[0].t, tz: sm0.tz || null, endT: bars[bars.length - 1].t } : null;
  const ev = evaluateChart({ bars: used, closed: closedUsed, tf, htf, ix, selN, instrument, now: asOf, g: group, clock, acct, day });
  const analysis = ev.analysis;
  if (main.stale && main.stale.own) analysis.call = { ...analysis.call, side: "NO TRADE", reason: `No call on stale candles: your TradingView chart stopped at ${athens(main.stale.since, true)} Athens while the market is open.` };
  else if (main.stale && main.cached) analysis.call = { ...analysis.call, side: "NO TRADE", reason: `No call on saved candles: ${main.cached.src} did not answer now; the saved copy ends ${athens(main.stale.since, true)} Athens.` };
  else if (main.stale) analysis.call = { ...analysis.call, side: "NO TRADE", reason: `No call on stale candles: ${main.label} stops at ${athens(main.stale.since, true)} Athens` + (main.stale.live ? ` while the market traded at ${athens(main.stale.liveAt)} (live ${fmt(main.stale.live)}).` : ".") };
  if (!ix && analysis.call.side !== "NO TRADE") analysis.call = { ...analysis.call, side: "NO TRADE", reason: memErr };
  // what he selected, as he sees it (the forming candle included when he dragged over it); the matching above uses closed candles only
  const selection = selectionStats(used, Math.max(Math.min(startIdx, used.length - 1), used.length - 200), used.length - 1, analysis.atr);
  // the chart's own symbol names the card: MNQ1! is MNQ, not the NQ its history is fetched as
  const ownSym = own && sm0.own && sm0.own.sym ? String(sm0.own.sym).replace(/^.*:/, "") : "";
  const name = /\d!$/.test(ownSym) ? ownSym.replace(/\d+!$/, "") : spec.short || spec.name;
  let backtest = null;
  if (!live && analysis.call.side !== "NO TRADE") backtest = gradeCall({ ...analysis.call, t: used[used.length - 1].t + TF_MS[tf] }, after, tf);
  // the call record: log live calls, grade the open ones with the candles that came after
  let calls = (await ctx.rpc("get", { key: "calls" }).catch(() => null)) || [];
  const key = spec.src + ":" + spec.id + ":" + tf;
  for (const c of calls) {
    if (c.result && c.result !== "open") continue;
    try {
      const b = c.key === key ? bars : (await fetchBars(ctx.rpc, c.spec, c.tf, 500)).bars;
      c.result = gradeCall(c, b, c.tf);
      if (c.result === "open" && b.length && b[0].t > c.t) c.result = "expired";
    } catch (e) { /* source down: grade next time */ }
  }
  if (live && analysis.call.side !== "NO TRADE" && !calls.some(c => c.key === key && c.side === analysis.call.side && (!c.result || c.result === "open"))) {
    const cl = analysis.call;
    calls.push({ key, spec: { src: spec.src, id: spec.id, name: spec.name, pool: spec.pool, prop: spec.prop, kind: spec.kind }, name, tf, side: cl.side, entry: cl.entry, entryNote: cl.entryNote, stop: cl.stop, tp1: cl.tp1, tp2: cl.tp2, score: analysis.score, rule: cl.rule, t: analysis.lastBarT + TF_MS[tf], made: Date.now(), result: "open" });
  }
  calls = calls.slice(-300);
  await ctx.rpc("set", { key: "calls", value: calls }).catch(() => {});
  // whose 4h the range is: name the source the candles REALLY came from (Kraken Pro's page is read from Binance's candles)
  const srcName = spec.src === "binance" ? "Binance" : spec.src === "hl" ? "Hyperliquid" : spec.src === "yahoo" ? "Yahoo" : "";
  const venueName = own ? "TradingView" : state.venue === "kraken-prop" && spec.src === "hl" ? "Kraken Prop (Hyperliquid xyz)" : state.venue === "hyperliquid" && spec.src === "hl" ? "Hyperliquid"
    : srcName;
  const own4 = clock === "utc" && SWEEP_REF[tf] === "4h" && got["4h"] && !own ? got["4h"] : null;
  const crt = crtState(closedUsed, tf, clock, own4, venueName, own ? `TradingView's own ${tf} candles (the chart's ${SWEEP_REF[tf]} candle, same high and low)` : "");
  if (crt && state.venue === "kraken" && srcName) { crt.clockName = `${srcName}'s own ${crt.ref} (UTC), standing in for Kraken's chart`; if (/own/.test(crt.src)) crt.src = `${srcName}'s own ${crt.ref} candle`; }
  const levels = keyLevels(closedUsed, tf, analysis, ev.ctx, instrument, clock, crt), facts = matchFacts(ev.found);
  return { analysis, ctx: ev.ctx, found: ev.found, votes: ev.votes, sel: ev.sel, N: ev.N, ix, memErr, spec, name, tf, label: main.label + (main.cut ? ", cut to the chart's own candles" : ""), stale: main.stale, record: record(calls),
    live, used, after, selection, sm, backtest, levels, crt, trends, facts, group, pxNote, truncated: want0 > 200 ? want0 : 0, acct, clock, lastT: bars[bars.length - 1].t, own: main.own || null, fallback: main.fallback || null, cached: main.cached || null, htfErr, asOf, delayMs, labelShort: shortSource(main, tf) };
}

const API = { ENGINE_BUILD, ema, emaFrom, atr, rsi, macd, pivots, structure, candles, analyze, makeCall, levelsFor, gradeCall, gradeR, record,
  memIndex, alignMatches, alignAll, memBars, matchOutcome, matchVotes, context, decide, evaluateChart, EVAL, RULES, marketGroup, HTF,
  mapSelection, spliceOwn, RETRY429, fetch429, saveCandles, cachedCandles, candleId, shortSource, lvName, marketOpenNow, dailyDates, ownHigher, slotTimes, chartTimeAt, bucketStart, bucketEnd, prevBucket, cmeSpec, ACCOUNTS, account, feeR, netR, feeText, judgeFor, liveHlTaker, CONTRACT, selectionStats, keyLevels, crtState, matchFacts, sessionOpen, overlaySVG, rgbClass, candlesFromRGBA, gridCandles, alignPixels, pixelIndex, pixelPrice, plotCandles, candidates, fetchBars, fetchFirst, cmeOpen, fromPage, normTf, snapTf, aggregate, fmt, mount, read, tfFromPixels, TF_MS };
root.ChartRead = API;
if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);

;
/* lens: the predicted path. What the past charts that line up with his candles (Pearson >= 0.9 on closed candles, chartread's memory
   search) did NEXT, candle by candle, put in today's price: each match's next H candles in units of ITS OWN ATR(14) from its last close,
   the median per step, scaled by today's ATR from today's close. No match, no path: never a made-up line. */
(function (root) {
  "use strict";
  const med = a => { const s = [...a].sort((x, y) => x - y), n = s.length; return n ? (n % 2 ? s[n >> 1] : (s[n / 2 - 1] + s[n / 2]) / 2) : NaN; };
  const q = (a, p) => { const s = [...a].sort((x, y) => x - y); if (!s.length) return NaN; const k = (s.length - 1) * p, i = Math.floor(k); return s[i] + (s[Math.min(i + 1, s.length - 1)] - s[i]) * (k - i); };
  /* one match's next H candles, in ATR units from its last close: [{o,h,l,c}] */
  function matchFuture(memBars, x, N, H) {
    const b = memBars(x.ix, x.s, N, H), e = N - 1; let tr = 0;
    for (let j = e - 13; j <= e; j++) tr += Math.max(b[j].h - b[j].l, Math.abs(b[j].h - b[j - 1].c), Math.abs(b[j].l - b[j - 1].c));
    const A = tr / 14, C = b[e].c, f = v => (v - C) / A, out = [];
    for (let j = e + 1; j < b.length && out.length < H; j++) out.push({ o: f(b[j].o), h: f(b[j].h), l: f(b[j].l), c: f(b[j].c) });
    return out;
  }
  /* matches: chartread alignAll result .matches (each carries ix, s); N: candles searched; H: candles to draw; P, A: today's close and ATR.
     Returns null when fewer than minN matches (no path), else { n, steps:[{o,h,l,c,lo,hi,up}] in price, end (median move at H in ATR) } */
  function predictPath(memBars, matches, N, H, P, A, minN = 8) {
    if (!matches || matches.length < minN || !(A > 0) || !(H > 0)) return null;
    const fut = matches.map(x => matchFuture(memBars, x, N, H)).filter(f => f.length >= H);
    if (fut.length < minN) return null;
    const steps = []; let prevC = 0;
    for (let k = 0; k < H; k++) {
      const cs = fut.map(f => f[k].c), c = med(cs);
      // the candle's body runs from the previous median close to this one; its wicks are the median wick lengths of the matches' candles
      const up = fut.map(f => f[k].h - Math.max(f[k].o, f[k].c)), dn = fut.map(f => Math.min(f[k].o, f[k].c) - f[k].l);
      const o = prevC, h = Math.max(o, c) + Math.max(0, med(up)), l = Math.min(o, c) - Math.max(0, med(dn));
      steps.push({ o: P + o * A, h: P + h * A, l: P + l * A, c: P + c * A, lo: P + q(cs, 0.25) * A, hi: P + q(cs, 0.75) * A, up: cs.filter(v => v > 0).length / cs.length });
      prevC = c;
    }
    return { n: fut.length, steps, end: prevC, upShare: steps[steps.length - 1].up };
  }
  /* the median move at horizon h (ATR units) only: what test/patheval.mjs grades */
  function pathEnd(memBars, matches, N, h, minN = 8) {
    if (!matches || matches.length < minN) return null;
    const ends = matches.map(x => { const f = matchFuture(memBars, x, N, h); return f.length >= h ? f[h - 1].c : null; }).filter(v => v != null);
    return ends.length >= minN ? { n: ends.length, med: med(ends), up: ends.filter(v => v > 0).length / ends.length } : null;
  }
  const API = { predictPath, pathEnd, matchFuture, med, q };
  root.LensPath = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);

;
/* lens: the two BTC short setups that survived Alex's bear-market test (edge-lab/bear-shorts-2026-11-28.md, hlscalp/bearshorts.py),
   coded exactly as tested (test/setups.parity.mjs runs them against bearshorts.py on the same cached candles, every signal equal).
   R1: 15m range breakdown + retest, wide stop, maker entry, 3R target, Alex's crypto windows, BTC regime (e).
       OOS (newest third of regime-e bear days, BTC+ETH+SOL book) n 71, +0.290R; all 190 trades +0.280R, 46% wins.
   R2: Mon-Fri 16:30 Athens, the first 5m candle's low broken by a 1m close within 60 min, short, out after 2 h, BTC regime (b).
       OOS n 46, +0.433R; all 155 trades +0.383R, 43% wins. Same rule with no regime: +0.003R (the regime is the edge).
   Short only (Alex: "short only, while the market is bearish"); no long setup passed, so lens never makes one up. */
(function (root) {
  "use strict";
  const MIN = 60e3, DAY = 864e5, B5 = 0.0005, MAKER = 0.00015, TAKER = 0.00045, SLIP = 0.0002, MINSTOP = 0.0025;
  const MAXSTOP = { 5: 0.012, 15: 0.02 }, HOLD = { 5: 120, 15: 360 }, RANGE = { 15: 16 };
  const TESTED = {
    R1: { name: "15m breakdown + retest", regime: "e", window: "alex", tf: 15, entry: "maker", target: 3, oos: { n: 71, r: 0.290 }, all: { n: 190, r: 0.280, win: 0.46 }, noRegime: 0.112, src: "edge-lab/bear-shorts-2026-11-28.md" },
    R2: { name: "16:30 Athens first 5m low broken", regime: "b", window: "24/7", tf: 5, entry: "taker", target: "time", oos: { n: 46, r: 0.433 }, all: { n: 155, r: 0.383, win: 0.43 }, noRegime: 0.003, src: "edge-lab/bear-shorts-2026-11-28.md" },
  };
  /* Athens wall clock of t (ms) */
  function athensParts(t) {
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", weekday: "short" }).formatToParts(new Date(t)).map(x => [x.type, x.value]));
    return { y: +p.year, mo: +p.month, d: +p.day, h: +p.hour, mi: +p.minute, wd: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].indexOf(p.weekday) };
  }
  /* Alex's crypto windows (tools/supercomputer/schedule.py CRYPTO): 22:00-01:00 full, 15:00-19:00 half, the session's start day Mon-Fri */
  const WINDOWS = [["22:00", "01:00", 1.0], ["15:00", "19:00", 0.5]];
  function alexWindow(t) {
    const p = athensParts(t), mins = p.h * 60 + p.mi, m = s => +s.slice(0, 2) * 60 + +s.slice(3);
    for (const [st, en, f] of WINDOWS) { const a = m(st), b = m(en); let inside, day;
      if (a < b) { inside = a <= mins && mins < b; day = p.wd; } else if (mins >= a) { inside = true; day = p.wd; } else { inside = mins < b; day = (p.wd + 6) % 7; }
      if (inside && day < 5) return { on: true, size: f }; }
    return { on: false, size: 0 };
  }
  /* the Athens time 16:30 on the UTC day of t, as ms */
  function athensAt(y, mo, d, h, mi) {
    let t = Date.UTC(y, mo - 1, d, h, mi);   // guess UTC, then correct by Athens' offset at that moment (2 or 3 h)
    for (let k = 0; k < 2; k++) { const p = athensParts(t); t += ((h - p.h) * 60 + (mi - p.mi)) * MIN + (d - p.d) * DAY; }
    return t;
  }
  /* bars: {t (open ms), o,h,l,c} oldest first. n-minute candles from 1m, UTC-aligned; strict keeps only full ones (bearshorts agg). */
  function agg(bars, n, strict = true) {
    const out = []; let cur = null, cnt = 0;
    for (const b of bars) { const g = b.t - (b.t % (n * MIN));
      if (!cur || cur.t !== g) { if (cur && (!strict || cnt === n)) out.push(cur); cur = { t: g, o: b.o, h: b.h, l: b.l, c: b.c }; cnt = 1; }
      else { cur.h = Math.max(cur.h, b.h); cur.l = Math.min(cur.l, b.l); cur.c = b.c; cnt++; } }
    if (cur && (!strict || cnt === n)) out.push(cur);
    return out;
  }
  const sma = (c, n, i) => { if (i + 1 < n) return NaN; let s = 0; for (let k = i - n + 1; k <= i; k++) s += c[k]; return s / n; };
  /* regime at time t, from DAILY candles {t,o,h,l,c} (UTC days): the state for day D uses closes up to D-1 (bearshorts Regime.daystate).
     a: close < SMA20. b: close < SMA50 and SMA20 < SMA50. e: price at t < this week's Monday 00:00 UTC open, and a. */
  function regime(daily, t, price, weekOpen) {
    const d = Math.floor(t / DAY) - 1, i = daily.findIndex(x => Math.floor(x.t / DAY) === d); if (i < 0) return null;
    const c = daily.map(x => x.c), s20 = sma(c, 20, i), s50 = sma(c, 50, i);
    const a = isFinite(s20) && c[i] < s20, b = isFinite(s50) && c[i] < s50 && s20 < s50;
    const e = weekOpen != null && price < weekOpen && a;
    return { a, b, e, day: daily[i].t, close: c[i], sma20: s20, sma50: s50, weekOpen };
  }
  const weekStart = t => { const day = Math.floor(t / DAY); return (day - ((day - 4) % 7 + 7) % 7) * DAY; };
  /* R1 signals on 15m candles (strict, UTC): range = previous 16 bars, height 0.4-3%, a close below its low; within 6 bars a red bar
     tags the low (>= low x (1-0.15%)) and closes below it (a close above the range high first cancels). Wide stop = low + half the range. */
  function r1Signals(k15) {
    const n = RANGE[15], out = [], used = new Set();
    for (let i = n; i < k15.length - 1; i++) {
      let hi = -Infinity, lo = Infinity; for (let j = i - n; j < i; j++) { if (k15[j].h > hi) hi = k15[j].h; if (k15[j].l < lo) lo = k15[j].l; }
      if (!((hi - lo) / lo >= 0.004 && (hi - lo) / lo <= 0.03) || !(k15[i].c < lo)) continue;
      for (let k = i + 1; k < Math.min(k15.length, i + 7); k++) {
        const x = k15[k]; if (x.c > hi) break;
        if (x.h >= lo * (1 - 0.0015) && x.c < lo && x.c < x.o) { if (!used.has(k)) { used.add(k); out.push({ t: x.t + 15 * MIN, e: x.c, stop: lo + 0.5 * (hi - lo), edge: lo, hi, lo, bar: k }); } break; }
      }
    }
    return out.sort((x, y) => x.t - y.t);   // bearshorts out_ orders by time (stable)
  }
  /* R2 signals: m1 = 1m candles, k5 = strict 5m. Mon-Fri, the 1m bar at 16:30 Athens must exist and 60 bars before it (bearshorts f_session) */
  function r2Signals(m1, k5, live = false) {
    const out = [], idx = new Map(m1.map((b, i) => [b.t, i])), k5i = new Map(k5.map((b, i) => [b.t, i]));
    if (!m1.length) return out;
    const days = new Set(); for (let t = m1[0].t - DAY; t <= m1[m1.length - 1].t + DAY; t += DAY) { const p = athensParts(t); days.add(`${p.y}-${p.mo}-${p.d}`); }
    for (const s of days) {
      const [y, mo, d] = s.split("-").map(Number), T0 = athensAt(y, mo, d, 16, 30), p = athensParts(T0); if (p.wd > 4) continue;
      const i0 = idx.get(T0); if (i0 == null || i0 < 60 || (!live && i0 >= m1.length - 120)) continue;   // the backtest needed 2 h after; live does not
      const j = k5i.get(T0); if (j == null) continue; const K = k5[j];
      const a = m1.findIndex(b => b.t >= T0 + 5 * MIN); if (a < 0) continue;
      for (let k = a; k < Math.min(m1.length, a + 60); k++) if (m1[k].c < K.l) { out.push({ t: m1[k].t + MIN, e: m1[k].c, stop: K.h * (1 + B5), edge: K.l, k5: K, bar: k }); break; }
    }
    return out.sort((x, y) => x.t - y.t);
  }
  /* the trade as tested: entry (R1 maker at the signal close; R2 taker at the next 1m open, here the signal close + the live price),
     stop clamped to 0.25% min, refused above the max stop; target 3R (R1) or time exit (R2); the reborn "not late" check and calc.plan gates */
  function plan(rule, sig, px) {
    const T = TESTED[rule], tf = T.tf; let e = T.entry === "taker" && px > 0 ? px : sig.e, stop = sig.stop;
    if (!(stop > e)) return { ok: false, why: "price is already above the stop" };
    if ((stop - e) / e < MINSTOP) stop = e * (1 + MINSTOP);
    if ((stop - e) / e > MAXSTOP[tf]) return { ok: false, why: `stop ${((stop - e) / e * 100).toFixed(2)}% away, over the tested ${MAXSTOP[tf] * 100}% cap` };
    const d = stop - e, R = T.target === "time" ? 1 : T.target, tgt = e - R * d;
    if (sig.edge != null && Math.abs(e - sig.edge) > 0.5 * Math.abs(tgt - sig.edge)) return { ok: false, why: "late: price ran more than halfway to the target from the level" };
    const fin = T.entry === "maker" ? MAKER : TAKER + SLIP, fees = e * fin + tgt * MAKER;
    if ((R * d - fees) / d < 0.5 || fees / (R * d) > 0.2) return { ok: false, why: "fees too big a share of the target (tested gate)" };
    return { ok: true, side: "SHORT", entry: e, stop, target: T.target === "time" ? null : tgt, exitAfterMin: HOLD[tf], entryHow: T.entry === "maker" ? "post-only limit at " + e.toFixed(1) + " (fills only if price trades through it within 2 min)" : "market", risk: d };
  }
  const API = { TESTED, alexWindow, athensParts, athensAt, agg, regime, weekStart, r1Signals, r2Signals, plan, MIN, DAY };
  root.LensSetups = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);

;
/* lens engine: reads the candles under the glass (chartread's core: the chart's own candles, feeds, 429 backoff, saved copies, pattern
   memory), names what is happening, draws the look-alikes' path as candles on his chart's own grid, reads the whales live, and calls
   LONG/SHORT only where a setup beat chance after fees on held-out data. Everything else: NO TRADE with the measured reason. */
(function (root) {
  "use strict";
  const LENS_BUILD = 3;
  /*PATHEVAL*/const PATHEVAL = {"method":"chartread alignAll (Pearson>=0.9, causal), the median path's direction vs the test set's majority direction, newest 20% of each series (Dukascopy NAS100 / XAUUSD, Binance BTCUSDT), Holm per window length","Ns":[30,60,100],"byN":{"30":{"built":"2026-11-30","cells":{"NQ 5m":{"series":"duka_NAS100_5m","test_from":1786538400000,"to":1795618200000,"windows":401,"h":{"10":{"n":272,"coverage":0.6783,"hit":0.5,"base":0.5237,"p":0.8004,"mae":1.9128,"mae0":1.892,"pass":false,"holm":1},"20":{"n":272,"coverage":0.6783,"hit":0.4743,"base":0.5062,"p":0.8676,"mae":2.8654,"mae0":2.7518,"pass":false,"holm":1}}},"NQ 15m":{"series":"duka_NAS100_15m","test_from":1783709100000,"to":1795582800000,"windows":174,"h":{"10":{"n":124,"coverage":0.7126,"hit":0.4677,"base":0.5,"p":0.7905,"mae":2.2183,"mae0":2.1845,"pass":false,"holm":1},"20":{"n":124,"coverage":0.7126,"hit":0.4274,"base":0.5115,"p":0.9753,"mae":3.035,"mae0":2.9743,"pass":false,"holm":1}}},"NQ 1h":{"series":"duka_NAS100_1h","test_from":1704978000000,"to":1793160000000,"windows":291,"h":{"10":{"n":212,"coverage":0.7285,"hit":0.4717,"base":0.5223,"p":0.9387,"mae":2.3005,"mae0":2.2786,"pass":false,"holm":1},"20":{"n":212,"coverage":0.7285,"hit":0.5613,"base":0.5155,"p":0.1024,"mae":3.1667,"mae0":3.1743,"pass":false,"holm":1}}},"NQ 4h":{"series":"duka_NAS100_4h","test_from":1701360000000,"to":1792008000000,"windows":82,"h":{"10":{"n":62,"coverage":0.7561,"hit":0.4677,"base":0.5488,"p":0.9204,"mae":2.4056,"mae0":2.3792,"pass":false,"holm":1},"20":{"n":62,"coverage":0.7561,"hit":0.4677,"base":0.5976,"p":0.9859,"mae":3.0225,"mae0":3.0332,"pass":false,"holm":1}}},"GOLD 5m":{"series":"duka_XAUUSD_5m","test_from":1786929900000,"to":1795620900000,"windows":401,"h":{"10":{"n":279,"coverage":0.6975,"hit":0.4982,"base":0.5075,"p":0.6445,"mae":1.6483,"mae0":1.5877,"pass":false,"holm":1},"20":{"n":279,"coverage":0.6958,"hit":0.5018,"base":0.5287,"p":0.8314,"mae":2.3828,"mae0":2.3221,"pass":false,"holm":1}}},"GOLD 15m":{"series":"duka_XAUUSD_15m","test_from":1783675800000,"to":1795597200000,"windows":181,"h":{"10":{"n":126,"coverage":0.6961,"hit":0.5238,"base":0.5028,"p":0.3508,"mae":2.1131,"mae0":2.0934,"pass":false,"holm":1},"20":{"n":126,"coverage":0.6961,"hit":0.5,"base":0.5249,"p":0.7417,"mae":2.8184,"mae0":2.8258,"pass":false,"holm":1}}},"GOLD 1h":{"series":"duka_XAUUSD_1h","test_from":1712311200000,"to":1793106000000,"windows":294,"h":{"10":{"n":202,"coverage":0.6871,"hit":0.5099,"base":0.5748,"p":0.9732,"mae":1.5513,"mae0":1.5331,"pass":false,"holm":1},"20":{"n":202,"coverage":0.6871,"hit":0.5149,"base":0.517,"p":0.5527,"mae":2.5094,"mae0":2.4961,"pass":false,"holm":1}}},"GOLD 4h":{"series":"duka_XAUUSD_4h","test_from":1712606400000,"to":1792036800000,"windows":79,"h":{"10":{"n":54,"coverage":0.6835,"hit":0.4444,"base":0.6076,"p":0.9948,"mae":1.573,"mae0":1.5712,"pass":false,"holm":0.9948},"20":{"n":54,"coverage":0.6835,"hit":0.5,"base":0.557,"p":0.8364,"mae":2.566,"mae0":2.4877,"pass":false,"holm":1}}},"BTC 5m":{"series":"binance_BTCUSDT_5m","test_from":1785561000000,"to":1795686600000,"windows":55,"h":{"10":{"n":43,"coverage":0.7818,"hit":0.4884,"base":0.5091,"p":0.6643,"mae":2.6375,"mae0":2.6022,"pass":false,"holm":1},"20":{"n":43,"coverage":0.7818,"hit":0.4186,"base":0.5636,"p":0.9805,"mae":2.9303,"mae0":2.8196,"pass":false,"holm":1}}},"BTC 15m":{"series":"binance_BTCUSDT_15m","test_from":1746570600000,"to":1795648500000,"windows":55,"h":{"10":{"n":35,"coverage":0.6364,"hit":0.4857,"base":0.5273,"p":0.7462,"mae":2.0266,"mae0":1.9856,"pass":false,"holm":1},"20":{"n":35,"coverage":0.6364,"hit":0.4571,"base":0.5273,"p":0.8414,"mae":3.3674,"mae0":3.3051,"pass":false,"holm":1}}},"BTC 1h":{"series":"binance_BTCUSDT_1h","test_from":1745301600000,"to":1795496400000,"windows":55,"h":{"10":{"n":31,"coverage":0.5636,"hit":0.5484,"base":0.6,"p":0.7806,"mae":1.9372,"mae0":1.9519,"pass":false,"holm":1},"20":{"n":31,"coverage":0.5636,"hit":0.6452,"base":0.5273,"p":0.1279,"mae":2.88,"mae0":2.9362,"pass":false,"holm":1}}},"BTC 4h":{"series":"binance_BTCUSDT_4h","test_from":1740211200000,"to":1794888000000,"windows":55,"h":{"10":{"n":36,"coverage":0.6545,"hit":0.5,"base":0.5091,"p":0.6088,"mae":1.9262,"mae0":1.8789,"pass":false,"holm":1},"20":{"n":35,"coverage":0.6364,"hit":0.5429,"base":0.5091,"p":0.4094,"mae":2.3139,"mae0":2.2257,"pass":false,"holm":1}}}},"passed":[]},"60":{"built":"2026-11-30","cells":{"NQ 5m":{"series":"duka_NAS100_5m","test_from":1786538400000,"to":1795618200000,"windows":251,"h":{"10":{"n":146,"coverage":0.5817,"hit":0.4726,"base":0.5418,"p":0.9607,"mae":1.7384,"mae0":1.7186,"holm":1,"pass":false},"20":{"n":146,"coverage":0.5817,"hit":0.4315,"base":0.506,"p":0.9702,"mae":2.3143,"mae0":2.2112,"holm":1,"pass":false}}},"NQ 15m":{"series":"duka_NAS100_15m","test_from":1783709100000,"to":1795495500000,"windows":108,"h":{"10":{"n":66,"coverage":0.6111,"hit":0.6061,"base":0.5,"p":0.0544,"mae":1.6184,"mae0":1.6283,"holm":1,"pass":false},"20":{"n":67,"coverage":0.6204,"hit":0.4179,"base":0.5278,"p":0.9728,"mae":2.4073,"mae0":2.3252,"holm":1,"pass":false}}},"NQ 1h":{"series":"duka_NAS100_1h","test_from":1704978000000,"to":1793084400000,"windows":182,"h":{"10":{"n":121,"coverage":0.6648,"hit":0.595,"base":0.5879,"p":0.4755,"mae":2.2924,"mae0":2.3193,"holm":1,"pass":false},"20":{"n":121,"coverage":0.6648,"hit":0.4793,"base":0.5495,"p":0.9493,"mae":2.8277,"mae0":2.7857,"holm":1,"pass":false}}},"NQ 4h":{"series":"duka_NAS100_4h","test_from":1701360000000,"to":1790971200000,"windows":51,"h":{"10":{"n":24,"coverage":0.4706,"hit":0.5,"base":0.5686,"p":0.8123,"mae":2.0672,"mae0":2.0455,"holm":1,"pass":false},"20":{"n":24,"coverage":0.4706,"hit":0.4583,"base":0.6078,"p":0.9547,"mae":3.0991,"mae0":3.0934,"holm":1,"pass":false}}},"GOLD 5m":{"series":"duka_XAUUSD_5m","test_from":1786929900000,"to":1795620900000,"windows":251,"h":{"10":{"n":141,"coverage":0.5618,"hit":0.4681,"base":0.51,"p":0.8597,"mae":1.6096,"mae0":1.5186,"holm":1,"pass":false},"20":{"n":140,"coverage":0.5578,"hit":0.5286,"base":0.5418,"p":0.656,"mae":2.3409,"mae0":2.2835,"holm":1,"pass":false}}},"GOLD 15m":{"series":"duka_XAUUSD_15m","test_from":1783675800000,"to":1795561200000,"windows":113,"h":{"10":{"n":65,"coverage":0.5752,"hit":0.5846,"base":0.5575,"p":0.3782,"mae":1.8644,"mae0":1.8414,"holm":1,"pass":false},"20":{"n":65,"coverage":0.5752,"hit":0.5538,"base":0.5221,"p":0.3498,"mae":2.5115,"mae0":2.5242,"holm":1,"pass":false}}},"GOLD 1h":{"series":"duka_XAUUSD_1h","test_from":1712311200000,"to":1793070000000,"windows":184,"h":{"10":{"n":116,"coverage":0.6304,"hit":0.5603,"base":0.5924,"p":0.7878,"mae":1.7812,"mae0":1.8309,"holm":1,"pass":false},"20":{"n":117,"coverage":0.6359,"hit":0.5897,"base":0.6196,"p":0.7772,"mae":2.3476,"mae0":2.3945,"holm":1,"pass":false}}},"GOLD 4h":{"series":"duka_XAUUSD_4h","test_from":1712606400000,"to":1790856000000,"windows":49,"h":{"10":{"n":36,"coverage":0.7347,"hit":0.4722,"base":0.5102,"p":0.7331,"mae":1.8416,"mae0":1.8463,"holm":1,"pass":false},"20":{"n":37,"coverage":0.7551,"hit":0.5676,"base":0.5306,"p":0.389,"mae":2.8178,"mae0":2.8922,"holm":1,"pass":false}}},"BTC 5m":{"series":"binance_BTCUSDT_5m","test_from":1785561000000,"to":1795677600000,"windows":34,"h":{"10":{"n":20,"coverage":0.5882,"hit":0.65,"base":0.5588,"p":0.2782,"mae":1.3156,"mae0":1.3596,"holm":1,"pass":false},"20":{"n":20,"coverage":0.5882,"hit":0.45,"base":0.6471,"p":0.979,"mae":2.1266,"mae0":2.1227,"holm":0.979,"pass":false}}},"BTC 15m":{"series":"binance_BTCUSDT_15m","test_from":1746570600000,"to":1795621500000,"windows":34,"h":{"10":{"n":17,"coverage":0.5,"hit":0.4118,"base":0.5294,"p":0.8878,"mae":3.1073,"mae0":3.0016,"pass":false,"holm":null},"20":{"n":17,"coverage":0.5,"hit":0.5294,"base":0.5588,"p":0.6893,"mae":3.5713,"mae0":3.5095,"pass":false,"holm":null}}},"BTC 1h":{"series":"binance_BTCUSDT_1h","test_from":1745301600000,"to":1795388400000,"windows":34,"h":{"10":{"n":15,"coverage":0.4412,"hit":0.4,"base":0.5294,"p":0.8968,"mae":1.322,"mae0":1.2286,"pass":false,"holm":null},"20":{"n":15,"coverage":0.4412,"hit":0.8,"base":0.5294,"p":0.03,"mae":2.28,"mae0":2.2816,"pass":false,"holm":null}}},"BTC 4h":{"series":"binance_BTCUSDT_4h","test_from":1740211200000,"to":1794456000000,"windows":34,"h":{"10":{"n":20,"coverage":0.5882,"hit":0.45,"base":0.5294,"p":0.8252,"mae":1.8249,"mae0":1.7335,"holm":1,"pass":false},"20":{"n":20,"coverage":0.5882,"hit":0.5,"base":0.5588,"p":0.7756,"mae":2.4954,"mae0":2.3432,"holm":1,"pass":false}}}},"passed":[]},"100":{"built":"2026-11-30","cells":{"NQ 5m":{"series":"duka_NAS100_5m","test_from":1786538400000,"to":1795594200000,"windows":167,"h":{"10":{"n":94,"coverage":0.5629,"hit":0.4894,"base":0.503,"p":0.6433,"mae":2.108,"mae0":2.0038,"pass":false,"holm":1},"20":{"n":93,"coverage":0.5569,"hit":0.4839,"base":0.503,"p":0.6817,"mae":3.1334,"mae0":2.9854,"pass":false,"holm":1}}},"NQ 15m":{"series":"duka_NAS100_15m","test_from":1783709100000,"to":1795453200000,"windows":72,"h":{"10":{"n":38,"coverage":0.5278,"hit":0.4211,"base":0.5139,"p":0.9046,"mae":1.7365,"mae0":1.7131,"pass":false,"holm":1},"20":{"n":38,"coverage":0.5278,"hit":0.4211,"base":0.5833,"p":0.9853,"mae":2.4293,"mae0":2.2811,"pass":false,"holm":1}}},"NQ 1h":{"series":"duka_NAS100_1h","test_from":1704978000000,"to":1792609200000,"windows":121,"h":{"10":{"n":78,"coverage":0.6446,"hit":0.5897,"base":0.5455,"p":0.2516,"mae":2.3409,"mae0":2.3772,"pass":false,"holm":1},"20":{"n":79,"coverage":0.6529,"hit":0.6456,"base":0.5455,"p":0.0461,"mae":3.2603,"mae0":3.3167,"pass":false,"holm":0.6456}}},"NQ 4h":{"series":"duka_NAS100_4h","test_from":1701360000000,"to":1790236800000,"windows":34,"h":{"10":{"n":22,"coverage":0.6471,"hit":0.4545,"base":0.5,"p":0.7383,"mae":2.8664,"mae0":2.7687,"pass":false,"holm":1},"20":{"n":22,"coverage":0.6471,"hit":0.5,"base":0.5,"p":0.5841,"mae":3.3123,"mae0":3.3155,"pass":false,"holm":1}}},"GOLD 5m":{"series":"duka_XAUUSD_5m","test_from":1786929900000,"to":1795596900000,"windows":167,"h":{"10":{"n":96,"coverage":0.5749,"hit":0.5208,"base":0.515,"p":0.4953,"mae":1.6772,"mae0":1.5825,"pass":false,"holm":1},"20":{"n":96,"coverage":0.5749,"hit":0.4792,"base":0.5269,"p":0.8508,"mae":2.4605,"mae0":2.3359,"pass":false,"holm":1}}},"GOLD 15m":{"series":"duka_XAUUSD_15m","test_from":1783675800000,"to":1795485600000,"windows":75,"h":{"10":{"n":48,"coverage":0.64,"hit":0.3542,"base":0.5733,"p":0.9993,"mae":1.9269,"mae0":1.7506,"pass":false,"holm":0.9993},"20":{"n":48,"coverage":0.64,"hit":0.4375,"base":0.52,"p":0.9012,"mae":2.5867,"mae0":2.413,"pass":false,"holm":1}}},"GOLD 1h":{"series":"duka_XAUUSD_1h","test_from":1712311200000,"to":1792447200000,"windows":122,"h":{"10":{"n":78,"coverage":0.6393,"hit":0.5256,"base":0.5492,"p":0.7033,"mae":1.7611,"mae0":1.7636,"pass":false,"holm":1},"20":{"n":78,"coverage":0.6393,"hit":0.5769,"base":0.541,"p":0.3013,"mae":2.2738,"mae0":2.2482,"pass":false,"holm":1}}},"GOLD 4h":{"series":"duka_XAUUSD_4h","test_from":1712606400000,"to":1790856000000,"windows":33,"h":{"10":{"n":18,"coverage":0.5455,"hit":0.4444,"base":0.5455,"p":0.8636,"mae":2.175,"mae0":1.9386,"pass":false,"holm":null},"20":{"n":18,"coverage":0.5455,"hit":0.3333,"base":0.6061,"p":0.9951,"mae":2.3951,"mae0":2.1595,"pass":false,"holm":null}}},"BTC 5m":{"series":"binance_BTCUSDT_5m","test_from":1785561000000,"to":1795641600000,"windows":21,"h":{"10":{"n":13,"coverage":0.619,"hit":0.7692,"base":0.8095,"p":0.776,"mae":1.3788,"mae0":1.524,"pass":false,"holm":null},"20":{"n":13,"coverage":0.619,"hit":0.4615,"base":0.8095,"p":0.9991,"mae":2.402,"mae0":2.3815,"pass":false,"holm":null}}},"BTC 15m":{"series":"binance_BTCUSDT_15m","test_from":1746570600000,"to":1795513500000,"windows":21,"h":{"10":{"n":11,"coverage":0.5238,"hit":0.4545,"base":0.5714,"p":0.8614,"mae":0.972,"mae0":0.8921,"pass":false,"holm":null},"20":{"n":11,"coverage":0.5238,"hit":0.6364,"base":0.5714,"p":0.4544,"mae":2.404,"mae0":2.3877,"pass":false,"holm":null}}},"BTC 1h":{"series":"binance_BTCUSDT_1h","test_from":1745301600000,"to":1794956400000,"windows":21,"h":{"10":{"n":11,"coverage":0.5238,"hit":0.4545,"base":0.619,"p":0.9222,"mae":1.9664,"mae0":1.884,"pass":false,"holm":null},"20":{"n":11,"coverage":0.5238,"hit":0.5455,"base":0.5238,"p":0.5642,"mae":2.5557,"mae0":2.2693,"pass":false,"holm":null}}},"BTC 4h":{"series":"binance_BTCUSDT_4h","test_from":1740211200000,"to":1792728000000,"windows":21,"h":{"10":{"n":10,"coverage":0.4762,"hit":0.3,"base":0.5714,"p":0.9803,"mae":1.1377,"mae0":0.9319,"pass":false,"holm":null},"20":{"n":10,"coverage":0.4762,"hit":0.8,"base":0.5714,"p":0.1255,"mae":1.2812,"mae0":1.4465,"pass":false,"holm":null}}}},"passed":[]}}};/*END*/
  const CR = () => root.ChartRead, LP = () => root.LensPath, LS = () => root.LensSetups;
  const EDGE = 16, MIN = 60e3;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const athens = (t, withDate) => new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", hour: "2-digit", minute: "2-digit", ...(withDate ? { day: "numeric", month: "short" } : {}) }).format(new Date(t));
  const fmt = x => CR().fmt(x);
  const money = x => x >= 1e9 ? `$${(x / 1e9).toFixed(2)}B` : x >= 1e6 ? `$${(x / 1e6).toFixed(1)}M` : x >= 1e3 ? `$${(x / 1e3).toFixed(0)}K` : `$${Math.round(x)}`;

  /* ------------------------------------------------------------------ his chart's grid, in the glass's own pixels */
  /* tv: the chart object's probe (pane, time runs, bar spacing, visible price range, last candle). Returns null when the page has none. */
  function grid(tv, rect) {
    if (!tv || tv.error || !tv.pane || !Array.isArray(tv.times) || tv.times.length < 4 || !(tv.barSpacing > 0) || !tv.price) return null;
    const P = tv.pane, bs = tv.barSpacing, runs = tv.times, centers = new Map();
    for (let k = 0; k < runs.length; k++) { const t = runs[k][1]; if (t == null) continue; const x1 = k + 1 < runs.length ? runs[k + 1][0] : runs[k][0] + bs; centers.set(t * 1000, P.left + (runs[k][0] + x1) / 2 - rect.x); }
    const yOf = p => P.top + (tv.price.to - p) / (tv.price.to - tv.price.from) * P.height - rect.y;
    const pOf = y => tv.price.to - (y + rect.y - P.top) / P.height * (tv.price.to - tv.price.from);
    const xOfT = t => centers.has(t) ? centers.get(t) : null;
    return { bs, xOfT, yOf, pOf, pane: { left: P.left - rect.x, top: P.top - rect.y, width: P.width, height: P.height }, centers, lastBar: tv.lastBar ? tv.lastBar * 1000 : null };
  }

  /* ------------------------------------------------------------------ what is happening, named (descriptions; none of these calls a trade) */
  function liquidation(bars, atr) {
    // a forced move: one of the last 6 closed candles 3x ATR or more on 3x the median volume of the 50 before it (volume where the feed has it)
    const n = bars.length; if (n < 60) return null;
    for (let i = n - 1; i >= n - 6; i--) { const b = bars[i], rng = b.h - b.l;
      const vols = bars.slice(i - 50, i).map(x => x.v || 0).filter(v => v > 0).sort((x, y) => x - y), mv = vols.length >= 30 ? vols[vols.length >> 1] : 0;
      if (rng >= 3 * atr && (mv ? (b.v || 0) >= 3 * mv : true)) return { t: b.t, x: rng / atr, vol: mv ? (b.v || 0) / mv : null, dir: b.c >= b.o ? 1 : -1 }; }
    return null;
  }
  function tags(res) {
    const out = [], c = res.ctx || {}, crt = res.crt, a = res.analysis, closed = res.used.slice(0, res.live ? -1 : undefined);
    const liq = liquidation(closed, a.atr);
    if (liq) out.push({ k: "liquidation", tone: liq.dir > 0 ? "up" : "down", t: `Liquidation cascade: a ${liq.x.toFixed(1)}× ATR ${liq.dir > 0 ? "up" : "down"} candle${liq.vol ? ` on ${liq.vol.toFixed(1)}× volume` : ""} at ${athens(liq.t)}` });
    if (crt && (crt.state === "swept-high" || crt.state === "swept-low")) out.push({ k: "sweep", tone: crt.state === "swept-high" ? "down" : "up", t: `Liquidity sweep (manipulation): took the ${crt.ref} ${crt.side === "high" ? "high" : "low"} ${fmt(crt.side === "high" ? crt.hi : crt.lo)} and came back inside` });
    else if (crt && crt.state === "both") out.push({ k: "sweep", tone: "flat", t: `Both sides of the ${crt.ref} range swept (stop hunt both ways)` });
    if (c.failed) out.push({ k: "failed", tone: c.failed > 0 ? "up" : "down", t: `Failed breakout ${c.failed > 0 ? "down" : "up"} (manipulation): price is back through the swing ${c.failed > 0 ? "low" : "high"}` });
    if (crt && (crt.state === "broke-high" || crt.state === "broke-low")) out.push({ k: "breakout", tone: crt.state === "broke-high" ? "up" : "down", t: `Breakout ${crt.state === "broke-high" ? "above the " + crt.ref + " high " + fmt(crt.hi) : "below the " + crt.ref + " low " + fmt(crt.lo)}, holding` });
    if (c.choch) out.push({ k: "choch", tone: c.choch > 0 ? "up" : "down", t: `Change of character: structure turned ${c.choch > 0 ? "up" : "down"}` });
    else if (c.bos) out.push({ k: "bos", tone: c.bos > 0 ? "up" : "down", t: `Break of structure ${c.bos > 0 ? "up" : "down"}` });
    if (crt && crt.state === "inside" && c.atrPct != null && c.atrPct < 0.35) out.push({ k: "range", tone: "flat", t: `Range: inside the ${crt.ref} candle, quiet (ATR in its bottom third)` });
    const tr = res.trends || [], up = tr.filter(x => x.dir > 0).length, dn = tr.filter(x => x.dir < 0).length;
    const trend = { up, dn, n: tr.length, dir: up >= dn + 2 ? 1 : dn >= up + 2 ? -1 : 0 };
    trend.t = trend.dir > 0 ? `Uptrend on ${up} of ${tr.length} timeframes` : trend.dir < 0 ? `Downtrend on ${dn} of ${tr.length} timeframes` : `No clear trend (${up} up, ${dn} down of ${tr.length})`;
    if (!out.length) out.push({ k: "trend", tone: trend.dir > 0 ? "up" : trend.dir < 0 ? "down" : "flat", t: trend.t });
    return { list: out, trend };
  }

  /* ------------------------------------------------------------------ the tested BTC short setups, live on Hyperliquid's candles */
  async function hlCandles(rpc, coin, iv, start) {
    const r = await rpc("fetch", { url: "https://api.hyperliquid.xyz/info", method: "POST", body: JSON.stringify({ type: "candleSnapshot", req: { coin, interval: iv, startTime: start } }) });
    return (r || []).map(x => ({ t: x.t, o: +x.o, h: +x.h, l: +x.l, c: +x.c, v: +x.v }));
  }
  async function btcSetups(rpc, now = Date.now()) {
    const S = LS(), DAY = S.DAY;
    const [daily, k15, k5, m1] = await Promise.all([hlCandles(rpc, "BTC", "1d", now - 120 * DAY), hlCandles(rpc, "BTC", "15m", now - 40 * 3600e3),
      hlCandles(rpc, "BTC", "5m", now - 6 * 3600e3), hlCandles(rpc, "BTC", "1m", now - 7 * 3600e3)]);
    if (daily.length < 55 || k15.length < 30 || !m1.length) throw new Error("Hyperliquid gave too few BTC candles");
    const price = m1[m1.length - 1].c, wk = daily.find(d => d.t === S.weekStart(now)), dClosed = daily.filter(d => d.t + DAY <= now);
    const reg = S.regime(dClosed, now, price, wk ? wk.o : null), win = S.alexWindow(now);
    const c15 = k15.filter(b => b.t + 15 * MIN <= now), c5 = k5.filter(b => b.t + 5 * MIN <= now), c1 = m1.filter(b => b.t + MIN <= now);
    const out = { at: now, price, regime: reg, window: win, fired: null, notes: [] };
    // R1: the newest signal, if its retest candle is the last closed one (or the trade it opened is still running)
    const s1 = S.r1Signals(c15).pop(), r2 = S.r2Signals(c1, c5, true).pop();
    const status = (sig, rule, holdMin) => {
      const p = S.plan(rule, sig, rule === "R2" ? (c1.find(b => b.t >= sig.t) || {}).o : null); if (!p.ok) return { rule, sig, plan: p, state: "refused" };
      const after = c1.filter(b => b.t >= sig.t);
      for (const b of after) { if (b.h >= p.stop) return { rule, sig, plan: p, state: "stopped", at: b.t }; if (p.target != null && b.l <= p.target) return { rule, sig, plan: p, state: "target", at: b.t }; }
      return { rule, sig, plan: p, state: now < sig.t + holdMin * MIN ? "open" : "timed out" };
    };
    if (s1 && now - s1.t <= 360 * MIN) {
      const r = S.regime(dClosed, s1.t, (c1.filter(b => b.t < s1.t).pop() || { c: price }).c, wk ? wk.o : null), w = S.alexWindow(s1.t);
      const st = status(s1, "R1", 360); st.gate = { regime: !!(r && r.e), window: w.on, size: w.size };
      if (st.gate.regime && st.gate.window && st.state === "open") out.fired = st; else out.notes.push(st);
    }
    if (r2 && now - r2.t <= 120 * MIN) {
      const st = status(r2, "R2", 120); st.gate = { regime: !!(reg && reg.b) };
      if (st.gate.regime && st.state === "open" && !out.fired) out.fired = st; else out.notes.push(st);
    }
    // what would trigger next (armed), in Hyperliquid prices
    const last16 = c15.slice(-16), hi = Math.max(...last16.map(b => b.h)), lo = Math.min(...last16.map(b => b.l)), hpct = (hi - lo) / lo * 100;
    out.armed = {
      R1: reg && reg.e ? (hpct >= 0.4 && hpct <= 3 ? `R1 armed: a 15m close under ${fmt(lo)}, then a red 15m retest that tags it and closes back under, inside 15:00-19:00 or 22:00-01:00 Athens (Mon-Fri)` : `R1: the last 4h range is ${hpct.toFixed(2)}% (tested 0.4-3%)`) : "R1 off: BTC is not under this week's open and its 20-day average (regime e)",
      R2: reg && reg.b ? `R2 armed: Mon-Fri 16:30 Athens, short the first 1m close under the 16:30 5m candle's low (out after 2 h)` : "R2 off: BTC daily is not under its 50-day average with the 20 under the 50 (regime b)",
    };
    return out;
  }

  /* ------------------------------------------------------------------ the read */
  /* the measured record of the path for this market, timeframe, path length (h 10 or 20) and window length (nearest N measured) */
  function evalCell(g, tf, H, N = 60) {
    if (!PATHEVAL || !PATHEVAL.byN) return null;
    const n = PATHEVAL.Ns.reduce((a, b) => Math.abs(b - N) < Math.abs(a - N) ? b : a), c = PATHEVAL.byN[n].cells[`${g} ${tf}`]; if (!c) return null;
    const h = H <= 14 ? 10 : 20, v = c.h[h]; return v ? { ...v, h, N: n, key: `${g} ${tf}`, windows: c.windows } : null;
  }
  function mount(ctx) {
    const doc = document, app = doc.getElementById("app");
    const st = doc.createElement("style"); st.textContent = CSS; doc.head.appendChild(st);
    // a clean glass: one slim bar at the bottom (market, call, what is happening); the details open from the ⓘ on the rim
    app.innerHTML = `<canvas class="cv"></canvas><div class="card"><div class="l1"><span class="nm">lens</span><span class="tf"></span><span class="callp"></span><span class="chips"></span></div><div class="tags"></div></div>
      <div class="det"><div class="call"></div><div class="tagsall"></div><div class="path"></div><div class="wh"></div><div class="su"></div><div class="foot"></div></div><div class="msg"></div>`;
    const cv = app.querySelector(".cv"), card = app.querySelector(".card"), det = app.querySelector(".det"), msg = app.querySelector(".msg");
    const S = { page: ctx.page, rect: ctx.rect, res: null, path: null, token: null, moving: false, setups: null, whales: null, err: null, reads: 0 };
    const page0 = CR().fromPage(ctx.page);
    S.text = page0.symbol || ""; S.venue = page0.venue; S.tf = page0.tf; S.tfHow = page0.tfHow;
    const api = { S, on, run, draw, get last() { return S.res ? { res: S.res, path: S.path, setups: S.setups, whales: S.whales, call: S.call, tags: S.tags, stat: S.stat, H: S.H, g: S.g, err: S.err, reads: S.reads, drawn: S.drawn } : S.err ? { err: S.err, reads: S.reads } : null; } };
    root.__lens = api;
    function on(d) {
      if (d.type === "rect") { S.rect = d.rect; draw(); if (!d.live) run(); }
      else if (d.type === "moving") { S.moving = d.on; app.classList.toggle("moving", d.on); }
      else if (d.type === "geom") { if (d.page && d.page.tv && S.page.tv && !d.page.tv.error) S.page = { ...S.page, tv: { ...S.page.tv, ...d.page.tv, bars: S.page.tv.bars, daily: S.page.tv.daily } }; if (d.rect) S.rect = d.rect; draw(); }
      else if (d.type === "page") { S.page = d.page; if (d.rect) S.rect = d.rect; run(); }
      else if (d.type === "details") { app.classList.toggle("open", !!d.on); }
    }
    async function run() {
      const my = Symbol(); S.token = my; S.err = null;
      if (!S.text) { S.err = "lens cannot tell which market this chart shows."; return paintErr(S.err); }
      if (!S.tf) { S.err = "lens cannot read this chart's timeframe, and it never guesses one."; return paintErr(S.err); }
      msg.textContent = `Reading ${S.text} ${S.tf}…`; msg.className = "msg on";
      try {
        const tv = S.page.tv && !S.page.tv.error ? S.page.tv : null, g0 = grid(tv, S.rect);
        // the candles under the glass: from its left rim to the last candle (at least 20, at most 200)
        let sel = { x: S.rect.x + EDGE, y: S.rect.y, w: S.rect.w - 2 * EDGE, h: S.rect.h, vw: 0, vh: 0 };
        if (g0 && g0.lastBar != null) { const lx = g0.xOfT(g0.lastBar); if (lx != null && sel.x - S.rect.x > lx - 20 * g0.bs) sel = { ...sel, x: S.rect.x + lx - 30 * g0.bs }; }
        const state = { text: S.text, venue: S.venue, tf: S.tf, tfHow: S.tfHow, sm: CR().mapSelection(tv, sel, null) };
        const rctx = { rpc: ctx.rpc, mem: ctx.mem, page: S.page };
        const res = await CR().read(rctx, state);
        if (S.token !== my) return;
        S.res = res; S.reads++;
        const closed = res.used.slice(0, res.live ? -1 : undefined), lastC = closed[closed.length - 1];
        // how many candles fit between the last closed one and the glass's right rim, on his chart's own spacing
        const g1 = grid(tv, S.rect); let H = 20;
        if (g1) { const lx = g1.xOfT(lastC.t); if (lx != null) H = Math.floor((S.rect.w - EDGE - 6 - lx) / g1.bs); }
        S.H = Math.max(0, Math.min(50, H));
        S.path = S.H >= 3 ? LP().predictPath(CR().memBars, res.found.matches, res.N, S.H, lastC.c, res.analysis.atr) : null;
        S.lastClosed = lastC; S.g = res.group; S.stat = res.group ? evalCell(res.group, res.tf, S.H, res.N) : null;
        S.tags = tags(res);
        S.call = { side: res.analysis.call.side, reason: res.analysis.call.reason, from: "chartread's tested rules" };
        draw(); paint();
        // the whales and the tested BTC setups (live, both): painted when they answer
        const coin = res.group === "BTC" ? "BTC" : res.group === "NQ" ? "xyz:XYZ100" : res.group === "GOLD" ? "xyz:GOLD" : null;
        const jobs = [];
        if (coin) jobs.push(ctx.rpc("whales", { coin }).then(w => { if (S.token === my) { S.whales = w; paint(); } }).catch(e => { if (S.token === my) { S.whales = { err: String(e.message || e) }; paint(); } }));
        if (res.group === "BTC" && res.live) jobs.push(btcSetups(ctx.rpc).then(x => { if (S.token !== my) return; S.setups = x;
          if (x.fired) { const k = lastC.c / x.price, p = x.fired.plan, T = LS().TESTED[x.fired.rule];
            S.call = { side: "SHORT", rule: x.fired.rule, entry: p.entry * k, stop: p.stop * k, target: p.target != null ? p.target * k : null, exitAt: x.fired.sig.t + p.exitAfterMin * MIN, k,
              reason: `${x.fired.rule} ${T.name} fired ${athens(x.fired.sig.t)} Athens. Tested: +${T.oos.r.toFixed(2)}R a trade on ${T.oos.n} unseen trades (all ${T.all.n}: +${T.all.r.toFixed(2)}R, ${Math.round(T.all.win * 100)}% wins).`, from: "edge-lab bear shorts" }; }
          draw(); paint(); }).catch(e => { if (S.token === my) { S.setups = { err: String(e.message || e) }; paint(); } }));
        await Promise.all(jobs);
        msg.className = "msg";
      } catch (e) { if (S.token === my) { S.err = String(e.message || e); paintErr(S.err); } }
    }
    function paintErr(t) { msg.className = "msg on err"; msg.textContent = t; card.style.display = "none"; }
    function paint() {
      const r = S.res; if (!r) return; card.style.display = ""; msg.className = "msg";
      const small = S.rect.w < 330, c = S.call, stale = r.stale ? " · stale candles" : "";
      card.querySelector(".nm").textContent = r.name || S.text; card.querySelector(".tf").textContent = r.tf;
      card.querySelector(".callp").innerHTML = `<b class="side ${c.side === "SHORT" ? "d" : c.side === "LONG" ? "u" : "n"}">${esc(c.side)}</b>${esc(stale)}`;
      card.querySelector(".chips").innerHTML = small ? "" : (r.trends || []).map(t => `<i class="${t.dir > 0 ? "u" : t.dir < 0 ? "d" : "f"}" title="${esc(t.tf + ": " + t.text)}">${esc(t.tf === "1d" ? "1D" : t.tf)}${t.dir > 0 ? "↑" : t.dir < 0 ? "↓" : "→"}</i>`).join("");
      const t0 = S.tags.list[0];
      // when no path is drawn, the bar says why in two words (the full reason is in the details)
      const nop = !S.path ? (S.H < 3 ? "no room for a path" : `no path: ${r.found.matches.length} look-alike${r.found.matches.length === 1 ? "" : "s"}`) : "";
      card.querySelector(".tags").innerHTML = `<span class="tag ${t0.tone}">${esc(t0.t)}</span>${S.tags.list.length > 1 ? `<span class="more">+${S.tags.list.length - 1}</span>` : ""}${nop ? `<span class="more">· ${esc(nop)}</span>` : ""}`;
      // the details (ⓘ on the rim)
      det.querySelector(".call").innerHTML = c.side === "SHORT" || c.side === "LONG"
        ? `<b class="side ${c.side === "SHORT" ? "d" : "u"}">${c.side}</b> ${fmt(c.entry)} · stop ${fmt(c.stop)}${c.target != null ? " · target " + fmt(c.target) : ""}${c.exitAt ? " · out by " + athens(c.exitAt) + " Athens" : ""}<div class="why">${esc(c.reason)}</div>`
        : `<b class="side n">NO TRADE</b><div class="why">${esc(c.reason)}</div>`;
      det.querySelector(".tagsall").innerHTML = [...S.tags.list, ...(S.tags.list[0].k === "trend" ? [] : [{ t: S.tags.trend.t, tone: S.tags.trend.dir > 0 ? "up" : S.tags.trend.dir < 0 ? "down" : "flat" }])].map(x => `<div class="tag ${x.tone}">${esc(x.t)}</div>`).join("");
      const p = S.path, s = S.stat; let ptxt;
      if (S.H < 3) ptxt = `Drag the glass right, over the empty space after the last candle, to see the path.`;
      else if (!p) ptxt = `No path: ${r.found.matches.length} past chart${r.found.matches.length === 1 ? "" : "s"} line up with these ${r.N} candles at 90%+ (needs 8). Choppy stretches rarely repeat.`;
      else { const mv = (p.steps[p.steps.length - 1].c / S.lastClosed.c - 1) * 100;
        ptxt = `Path: the median of ${p.n} past charts that line up with these ${r.N} candles (90%+), next ${S.H} candles ${mv >= 0 ? "+" : ""}${mv.toFixed(2)}%; ${Math.round(p.upShare * 100)}% of them ended up. The blue band is where the middle half went.`; }
      const stat = s ? ` Measured on ${s.n} unseen ${s.key} charts (${s.N}-candle windows, ${s.h} candles ahead): its direction was right ${(s.hit * 100).toFixed(0)}% vs ${(s.base * 100).toFixed(0)}% by chance${s.pass ? " — it beats chance." : " — not better than chance, so the path is a picture, not a call."}`
        : r.group ? "" : " This market is not tested: the path is a picture, not a call.";
      det.querySelector(".path").textContent = ptxt + (p ? stat : "");
      const w = S.whales;
      det.querySelector(".wh").innerHTML = !w ? (r.group ? "Whales: reading Hyperliquid…" : "")
        : w.err ? `Whales: Hyperliquid did not answer (${esc(w.err.slice(0, 60))})`
        : w.longUsd + w.shortUsd < 250e3 ? `Whales: the ${w.of} best wallets on Hyperliquid hold almost nothing in ${esc(w.coin.replace("xyz:", ""))} right now (${money(w.longUsd + w.shortUsd)} in total).`
        : `Whales — the ${w.of} best wallets on Hyperliquid (made money all-time, this month and this week; ${w.hft} market makers left out): <b class="d">short ${money(w.shortUsd)}</b> (${w.nShort}) vs <b class="u">long ${money(w.longUsd)}</b> (${w.nLong}) in ${esc(w.coin.replace("xyz:", ""))}${w.top && w.top[0] ? `; biggest ${w.top[0].a.slice(0, 8)}… ${w.top[0].size > 0 ? "long" : "short"} ${money(w.top[0].usd)} from ${fmt(w.top[0].entry)}` : ""}. Shown, not part of the call: no tested record yet.`;
      const su = S.setups;
      det.querySelector(".su").innerHTML = !su ? "" : su.err ? `BTC setups: ${esc(su.err)}` : su.fired ? "" : `BTC tested setups: ${esc(su.armed.R1)}. ${esc(su.armed.R2)}.`;
      const foot = [`lens build ${ctx.shell.build} · engine ${LENS_BUILD}`, `${athens(Date.now())} Athens`, esc(r.labelShort || "")];
      if (ctx.update && ctx.update.shell > ctx.shell.build) foot.unshift(`<a href="${esc(ctx.update.zip)}" target="_blank">new lens build ${ctx.update.shell}: download</a>`);
      det.querySelector(".foot").innerHTML = foot.filter(Boolean).join(" · ");
      card.classList.toggle("small", small);
    }
    function draw() {
      const W = Math.round(S.rect.w), Hh = Math.round(S.rect.h), dpr = devicePixelRatio || 1;
      cv.width = W * dpr; cv.height = Hh * dpr; cv.style.width = W + "px"; cv.style.height = Hh + "px";
      const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, Hh);
      S.drawn = null;
      const p = S.path, r = S.res; if (!r) return;
      if (!p) {   // withheld: said on the glass itself, on the empty side where the path would be (never a blank glass)
        const tv0 = S.page.tv && !S.page.tv.error ? S.page.tv : null, g0 = grid(tv0, S.rect), lx = g0 && S.lastClosed ? g0.xOfT(S.lastClosed.t) : null;
        const cb = card.getBoundingClientRect(), bot = cb.height ? cb.top - 8 : Hh - EDGE, L0 = lx != null ? Math.max(EDGE + 8, lx + 10) : W * 0.55, R0 = W - EDGE - 8;
        const n = r.found.matches.length, lines = S.H < 3 ? ["No room for a path:", "drag the glass right,", "over the empty space"] : [n ? `No path: only ${n} look-alike${n === 1 ? "" : "s"}` : "No path: no look-alikes", `(needs 8 at 90%+)`];
        g.font = "600 12px -apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif"; const tw = Math.max(...lines.map(t => g.measureText(t).width)), bw = Math.min(R0 - L0, tw + 20), bh = lines.length * 16 + 12;
        const bx = L0 + Math.max(0, (R0 - L0 - bw) / 2), by = Math.max(EDGE + 8, Math.min(bot - bh, (lx != null && g0 ? g0.yOf(S.lastClosed.c) : Hh / 2) - bh / 2));
        g.fillStyle = "rgba(255,255,255,.86)"; g.strokeStyle = "rgba(0,0,0,.12)"; g.beginPath(); g.roundRect ? g.roundRect(bx, by, bw, bh, 10) : g.rect(bx, by, bw, bh); g.fill(); g.stroke();
        g.fillStyle = "#3a3a3c"; lines.forEach((t, k) => { const w0 = g.measureText(t).width; g.fillText(t, bx + (bw - w0) / 2, by + 20 + k * 16, bw - 8); });
        S.drawn = { mode: "message", text: lines.join(" "), box: { x: bx, y: by, w: bw, h: bh } };
        return;
      }
      const tv = S.page.tv && !S.page.tv.error ? S.page.tv : null, gr = grid(tv, S.rect);
      let xOf, yOf, bs, mode;
      const x0 = gr ? gr.xOfT(S.lastClosed.t) : null;
      if (gr && x0 != null) { bs = gr.bs; xOf = k => x0 + k * bs; yOf = gr.yOf; mode = "chart"; }
      else {   // no chart object: drawn to its own scale in the right part of the glass, said on the card
        const steps = p.steps, lo = Math.min(...steps.map(s => Math.min(s.l, s.lo)), S.lastClosed.c), hi = Math.max(...steps.map(s => Math.max(s.h, s.hi)), S.lastClosed.c);
        const L = W * 0.45, Rr = W - EDGE - 10, T = Hh * 0.35, B = Hh - EDGE - 10; bs = (Rr - L) / (steps.length + 1);
        xOf = k => L + k * bs; yOf = v => B - (v - lo) / (hi - lo || 1) * (B - T); mode = "own scale";
      }
      // the spread of the look-alikes (middle half), then the median candles
      // the card goes to whichever end of the glass the path is not at (never over the drawn candles)
      const ys = p.steps.map(s => yOf(s.c)), midY = ys.slice().sort((a, b) => a - b)[ys.length >> 1], atTop = midY > Hh * 0.55;
      card.classList.toggle("top", atTop); det.classList.toggle("down", atTop);
      const cb = card.getBoundingClientRect(), bottom = atTop ? Hh - EDGE : cb.height ? cb.top - 4 : Hh - EDGE, topY = atTop && cb.height ? cb.bottom + 4 : EDGE - 2;
      g.save(); g.beginPath(); g.roundRect ? g.roundRect(EDGE - 2, topY, W - 2 * EDGE + 4, bottom - topY, 14) : g.rect(EDGE, topY, W - 2 * EDGE, bottom - topY); g.clip();
      const st = p.steps;
      g.beginPath(); g.moveTo(xOf(0), yOf(S.lastClosed.c)); st.forEach((s, k) => g.lineTo(xOf(k + 1), yOf(s.hi))); for (let k = st.length - 1; k >= 0; k--) g.lineTo(xOf(k + 1), yOf(st[k].lo)); g.closePath();
      const gb = g.createLinearGradient(xOf(0), 0, xOf(st.length), 0); gb.addColorStop(0, "rgba(10,132,255,.20)"); gb.addColorStop(1, "rgba(10,132,255,.06)"); g.fillStyle = gb; g.fill();
      const cw = Math.max(3, Math.min(16, bs * 0.7));
      st.forEach((s, k) => { const x = xOf(k + 1), up = s.c >= s.o, col = up ? [48, 209, 88] : [255, 69, 58], a = Math.max(0.35, 0.95 - k * 0.012);
        g.strokeStyle = `rgba(${col},${a})`; g.lineWidth = 1; g.beginPath(); g.moveTo(Math.round(x) + 0.5, yOf(s.h)); g.lineTo(Math.round(x) + 0.5, yOf(s.l)); g.stroke();
        const y1 = yOf(Math.max(s.o, s.c)), y2 = yOf(Math.min(s.o, s.c)), hgt = Math.max(1, y2 - y1);
        g.fillStyle = `rgba(${col},${a * 0.45})`; g.fillRect(x - cw / 2, y1, cw, hgt); g.strokeRect(Math.round(x - cw / 2) + 0.5, Math.round(y1) + 0.5, Math.round(cw), Math.round(hgt)); });
      // the median line through the closes, glowing
      g.shadowColor = "rgba(10,132,255,.55)"; g.shadowBlur = 6; g.strokeStyle = "rgba(10,132,255,.85)"; g.lineWidth = 1.4; g.setLineDash([4, 3]);
      g.beginPath(); g.moveTo(xOf(0), yOf(S.lastClosed.c)); st.forEach((s, k) => g.lineTo(xOf(k + 1), yOf(s.c))); g.stroke(); g.setLineDash([]); g.shadowBlur = 0;
      g.fillStyle = "#0a84ff"; g.beginPath(); g.arc(xOf(0), yOf(S.lastClosed.c), 3, 0, 7); g.fill();
      // the call's levels, when there is one
      const c = S.call;
      if (c && (c.side === "SHORT" || c.side === "LONG")) for (const [v, lab, col] of [[c.entry, "entry", "#0a84ff"], [c.stop, "stop", "#ff453a"], [c.target, "target", "#30d158"]]) {
        if (v == null) continue; const y = yOf(v); g.strokeStyle = col; g.setLineDash([6, 4]); g.beginPath(); g.moveTo(xOf(0), y); g.lineTo(W - EDGE, y); g.stroke(); g.setLineDash([]);
        g.font = "600 10px -apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif"; g.fillStyle = col; g.fillText(`${lab} ${fmt(v)}`, W - EDGE - 6 - g.measureText(`${lab} ${fmt(v)}`).width, y - 3); }
      // the end label
      const last = st[st.length - 1], mv = (last.c / S.lastClosed.c - 1) * 100, lx0 = xOf(st.length) + 6, ly = Math.max(topY + 14, Math.min(bottom - 6, yOf(last.c)));
      const label = `${mv >= 0 ? "+" : ""}${mv.toFixed(2)}% · ${st.length} candles${mode === "own scale" ? " · own scale" : ""}`;
      g.font = "600 10.5px -apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif"; const tw = g.measureText(label).width, lx = Math.max(EDGE + 6, Math.min(lx0, W - EDGE - 10 - tw));
      g.fillStyle = "rgba(255,255,255,.88)"; g.beginPath(); (g.roundRect ? g.roundRect(lx - 5, ly - 12, tw + 10, 17, 8.5) : g.rect(lx - 5, ly - 12, tw + 10, 17)); g.fill();
      g.fillStyle = mv >= 0 ? "#1f9a46" : "#d70015"; g.fillText(label, lx, ly);
      g.restore();
      S.drawn = { mode, n: st.length, x0: xOf(0), x1: xOf(st.length), bs, yLast: yOf(S.lastClosed.c), firstX: xOf(1) };
    }
    run();
    return api;
  }
  const CSS = `
    *{box-sizing:border-box}body{font:12px/1.35 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI Variable Text","Segoe UI",Inter,system-ui,sans-serif;color:#1d1d1f}
    .cv{position:absolute;left:0;top:0;transition:opacity .25s}.moving .cv{opacity:.25}
    .card{position:absolute;left:${EDGE + 4}px;right:${EDGE + 4}px;bottom:${EDGE + 4}px;padding:6px 9px 6px;border-radius:12px;
      background:rgba(255,255,255,.80);box-shadow:0 2px 10px rgba(0,0,0,.10),inset 0 1px 0 rgba(255,255,255,.9),0 0 0 .5px rgba(0,0,0,.10);animation:in .5s cubic-bezier(.22,1,.36,1) both}
    .card.top{bottom:auto;top:${EDGE + 4}px}.det.down{top:${EDGE + 64}px;bottom:${EDGE + 4}px}
    @keyframes in{from{opacity:0;transform:translateY(6px) scale(.98)}to{opacity:1;transform:none}}
    .l1{display:flex;align-items:center;gap:6px;white-space:nowrap;overflow:hidden}.nm{font-weight:700;font-size:13px}.tf{font-weight:600;color:#6e6e73}
    .callp .side{font-size:11px;padding:1px 6px;border-radius:6px;background:rgba(0,0,0,.06)}.callp .side.d{background:rgba(255,69,58,.14)}.callp .side.u{background:rgba(48,209,88,.15)}
    .chips{display:flex;gap:3px;margin-left:auto}.chips i{font-style:normal;font-size:10px;font-weight:600;padding:1px 4px;border-radius:5px;background:rgba(0,0,0,.05)}
    .chips .u,.u{color:#1f9a46}.chips .d,.d{color:#d70015}.chips .f{color:#6e6e73}
    .tags{margin-top:4px;display:flex;gap:5px;align-items:center;white-space:nowrap;overflow:hidden}.more{font-size:10.5px;color:#6e6e73;flex:none}
    .tag{font-size:11px;font-weight:600;padding:1px 7px;border-radius:7px;overflow:hidden;text-overflow:ellipsis;min-width:0;display:block}
    .tag.up{background:rgba(48,209,88,.15);color:#1a7f3c}.tag.down{background:rgba(255,69,58,.14);color:#c4001a}.tag.flat{background:rgba(0,0,0,.06);color:#3a3a3c}
    .side{font-size:13px;letter-spacing:.02em;font-weight:700}.side.n{color:#3a3a3c}.side.d{color:#d70015}.side.u{color:#1f9a46}
    .det{position:absolute;left:${EDGE + 4}px;right:${EDGE + 4}px;top:${EDGE + 4}px;bottom:${EDGE + 64}px;overflow:auto;padding:9px 11px;border-radius:13px;background:rgba(255,255,255,.93);
      box-shadow:0 6px 24px rgba(0,0,0,.16),0 0 0 .5px rgba(0,0,0,.10);opacity:0;transform:translateY(8px) scale(.98);transition:opacity .3s,transform .4s cubic-bezier(.22,1,.36,1);pointer-events:none}
    .open .det{opacity:1;transform:none}.det>div{margin-bottom:6px}.det .tagsall{display:flex;flex-direction:column;gap:3px}.det .tag{white-space:normal;width:fit-content}
    .why{font-size:11px;color:#48484a;margin-top:1px}.path,.wh,.su{font-size:11px;color:#3a3a3c}.wh b{font-weight:700}
    .foot{font-size:9.5px;color:#8e8e93}.foot a{color:#0a84ff}
    .msg{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);padding:7px 14px;border-radius:999px;background:rgba(28,28,30,.62);color:#fff;font-size:12px;font-weight:500;
      white-space:nowrap;opacity:0;transition:opacity .3s;pointer-events:none;max-width:calc(100% - 40px);overflow:hidden;text-overflow:ellipsis}
    .msg.on{opacity:1}.msg.err{white-space:normal;text-align:center;border-radius:14px;background:rgba(215,0,21,.78)}`;
  const API = { LENS_BUILD, PATHEVAL, mount, grid, tags, liquidation, btcSetups, evalCell };
  root.Lens = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);

;
