/* chartread engine: the whole read (data, indicators, score, call, pattern memory) and the panel UI.
   Runs inside the sandboxed panel page. The bundled copy is the fallback; a newer copy published on the
   chartread worker replaces it at the next read (version.json), so fixes land without a re-install.
   Pure functions are exported for the Node tests (test/*.test.mjs). */
(function (root) {
"use strict";
const ENGINE_BUILD = 4;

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
const SWEEP_REF = { "1m": "1h", "3m": "1h", "5m": "4h", "15m": "4h", "30m": "4h", "1h": "4h", "2h": "1d", "4h": "1d", "1d": "1w", "1w": "1w" };
function context(bars, tf, a) {
  // bars: closed bars (oldest first), a = the analysis of them. Everything is measured, nothing is drawn.
  const n = bars.length, last = bars[n - 1], p = last.c, A = a.atr, tfm = TF_MS[tf], day = 864e5;
  const out = {};
  // prior day high/low and today's open + VWAP (UTC day; Kraken/Hyperliquid days start 02:00 Athens)
  const d0 = Math.floor(last.t / day) * day, today = bars.filter(b => b.t >= d0), prev = bars.filter(b => b.t >= d0 - day && b.t < d0);
  if (tfm < day && prev.length && today.length) {
    const pdh = Math.max(...prev.map(b => b.h)), pdl = Math.min(...prev.map(b => b.l)), mid = (pdh + pdl) / 2, half = (pdh - pdl) / 2 || A;
    out.pdh = pdh; out.pdl = pdl; out.pdPos = clamp((p - mid) / half, -2, 2);
    out.dayOpen = today[0].o; out.openDist = clamp((p - today[0].o) / A, -4, 4);
    let pv = 0, vv = 0; for (const b of today) { const ty = (b.h + b.l + b.c) / 3, v = b.v > 0 ? b.v : 1; pv += ty * v; vv += v; }
    out.vwap = pv / vv; out.vwapDist = clamp((p - out.vwap) / A, -4, 4);
  } else { out.pdPos = 0; out.openDist = 0; out.vwapDist = 0; }
  // CRT: the previous range candle was swept, then price closed back inside it
  const rms = TF_MS[SWEEP_REF[tf]], r0 = Math.floor(last.t / rms) * rms;
  const prevR = bars.filter(b => b.t >= r0 - rms && b.t < r0), curR = bars.filter(b => b.t >= r0);
  out.sweep = 0;
  if (prevR.length && curR.length && rms > tfm) {
    const ph = Math.max(...prevR.map(b => b.h)), pl = Math.min(...prevR.map(b => b.l)), ch = Math.max(...curR.map(b => b.h)), cl = Math.min(...curR.map(b => b.l));
    const inside = p < ph && p > pl, up = ch > ph, dn = cl < pl;
    if (inside && up && !dn) out.sweep = -1; else if (inside && dn && !up) out.sweep = 1;
    out.range = { hi: ph, lo: pl, tf: SWEEP_REF[tf], t0: r0 - rms, t1: r0 };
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
/*EVAL*/const EVAL = {"fees":{"NQ":0.0012000000000000001,"GOLD":0.0012000000000000001,"BTC":0.0011},"enabled":[],"tested":1,"built":"2026-11-26","cells":{"NQ 5m":{"feed":"duka_NAS100","charts":{"old":520,"test":265},"from_":1759433400000,"test_from":1783581300000,"to":1795596300000,"verdict":"no rule beat the same-side base rate on old data (best: failed breakout, 54% vs 49% base, p = 0.21, -1.71R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.5021,"net":-1.3108,"n":239},"SHORT":{"hit":0.5,"net":-1.3106,"n":242}},"rules":{"v1 score rules":{"old":{"n":202,"hit":0.4752,"base":0.4662,"p":0.4255,"net":-1.6438,"base_net":-1.745,"longs":135},"test":{"n":111,"hit":0.5135,"base":0.5008,"p":0.4317,"net":-1.2149,"base_net":-1.3107,"longs":45},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":87,"hit":0.4828,"base":0.4806,"p":0.5269,"net":-1.6823,"base_net":-1.7259,"longs":44},"test":{"n":48,"hit":0.6667,"base":0.5011,"p":0.0158,"net":-1.0833,"base_net":-1.3107,"longs":26},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":237,"hit":0.4557,"base":0.4667,"p":0.6579,"net":-1.8948,"base_net":-1.7443,"longs":157},"test":{"n":113,"hit":0.5575,"base":0.5008,"p":0.1329,"net":-1.142,"base_net":-1.3107,"longs":41},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":132,"hit":0.4773,"base":0.4825,"p":0.582,"net":-1.8001,"base_net":-1.7235,"longs":64},"test":{"n":66,"hit":0.5606,"base":0.5011,"p":0.1993,"net":-1.2271,"base_net":-1.3107,"longs":34},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":24,"hit":0.375,"base":0.4553,"p":0.8407,"net":-2.2872,"base_net":-1.7595,"longs":19},"test":{"n":4,"hit":0.75,"base":0.501,"p":0.31,"net":-1.3523,"base_net":-1.3107,"longs":2},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":108,"hit":0.537,"base":0.4942,"p":0.213,"net":-1.7119,"base_net":-1.7079,"longs":38},"test":{"n":68,"hit":0.4853,"base":0.5011,"p":0.6486,"net":-1.4984,"base_net":-1.3107,"longs":35},"passed_old":false,"adj":1,"on":false}}},"NQ 15m":{"feed":"duka_NAS100","charts":{"old":174,"test":87},"from_":1759433400000,"test_from":1783645200000,"to":1795461300000,"verdict":"no rule beat the same-side base rate on old data (best: trend on both higher timeframes, 57% vs 49% base, p = 0.10, -0.77R after fees)","best":"trend on both higher timeframes","base":{"LONG":{"hit":0.3836,"net":-0.9602,"n":73},"SHORT":{"hit":0.5195,"net":-0.6951,"n":77}},"rules":{"v1 score rules":{"old":{"n":46,"hit":0.4565,"base":0.4927,"p":0.7385,"net":-0.8237,"base_net":-0.8578,"longs":31},"test":{"n":24,"hit":0.5,"base":0.4459,"p":0.3702,"net":-0.7708,"base_net":-0.8387,"longs":13},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":34,"hit":0.4412,"base":0.5018,"p":0.8103,"net":-0.9429,"base_net":-0.8448,"longs":15},"test":{"n":9,"hit":0.5556,"base":0.444,"p":0.3664,"net":-0.8689,"base_net":-0.8423,"longs":5},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":81,"hit":0.5679,"base":0.492,"p":0.1047,"net":-0.7686,"base_net":-0.8587,"longs":56},"test":{"n":38,"hit":0.4211,"base":0.4801,"p":0.8155,"net":-0.8119,"base_net":-0.7718,"longs":11},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":56,"hit":0.4464,"base":0.4995,"p":0.8234,"net":-1.0136,"base_net":-0.8481,"longs":28},"test":{"n":21,"hit":0.5238,"base":0.4418,"p":0.2939,"net":-0.7127,"base_net":-0.8465,"longs":12},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":12,"hit":0.4167,"base":0.4897,"p":0.7869,"net":-1.4291,"base_net":-0.862,"longs":9},"test":{"n":6,"hit":0.5,"base":0.4742,"p":0.612,"net":-0.7687,"base_net":-0.7834,"longs":2},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":32,"hit":0.3438,"base":0.4958,"p":0.9712,"net":-1.242,"base_net":-0.8533,"longs":19},"test":{"n":19,"hit":0.4737,"base":0.4408,"p":0.4768,"net":-0.9351,"base_net":-0.8485,"longs":11},"passed_old":false,"adj":1,"on":false}}},"NQ 1h":{"feed":"duka_NAS100","charts":{"old":342,"test":154},"from_":1513580400000,"test_from":1700211600000,"to":1792987200000,"verdict":"no rule beat the same-side base rate on old data (best: CRT sweep with the trend, 62% vs 49% base, p = 0.13, -0.23R after fees)","best":"CRT sweep with the trend","base":{"LONG":{"hit":0.4222,"net":-0.5916,"n":135},"SHORT":{"hit":0.4571,"net":-0.5384,"n":140}},"rules":{"v1 score rules":{"old":{"n":127,"hit":0.5197,"base":0.4891,"p":0.2738,"net":-0.384,"base_net":-0.4052,"longs":95},"test":{"n":57,"hit":0.4386,"base":0.4296,"p":0.4985,"net":-0.5635,"base_net":-0.5804,"longs":45},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":61,"hit":0.4426,"base":0.49,"p":0.8075,"net":-0.4956,"base_net":-0.4047,"longs":40},"test":{"n":45,"hit":0.3778,"base":0.4385,"p":0.8345,"net":-0.6849,"base_net":-0.5668,"longs":24},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":177,"hit":0.5141,"base":0.489,"p":0.2768,"net":-0.3945,"base_net":-0.4052,"longs":133},"test":{"n":79,"hit":0.4051,"base":0.4289,"p":0.7058,"net":-0.6619,"base_net":-0.5815,"longs":64},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":85,"hit":0.5412,"base":0.4925,"p":0.2152,"net":-0.3105,"base_net":-0.4035,"longs":35},"test":{"n":45,"hit":0.5111,"base":0.4393,"p":0.2058,"net":-0.4568,"base_net":-0.5656,"longs":23},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":24,"hit":0.625,"base":0.4899,"p":0.1314,"net":-0.2335,"base_net":-0.4048,"longs":16},"test":{"n":10,"hit":0.5,"base":0.4257,"p":0.4383,"net":-0.4824,"base_net":-0.5863,"longs":9},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":74,"hit":0.4324,"base":0.4929,"p":0.8762,"net":-0.5257,"base_net":-0.4034,"longs":28},"test":{"n":37,"hit":0.4865,"base":0.4439,"p":0.361,"net":-0.4268,"base_net":-0.5585,"longs":14},"passed_old":false,"adj":1,"on":false}}},"NQ 4h":{"feed":"duka_NAS100","charts":{"old":94,"test":41},"from_":1513670400000,"test_from":1701460800000,"to":1791230400000,"verdict":"no rule beat the same-side base rate on old data (best: CRT range sweep, 68% vs 43% base, p = 0.02, +0.15R after fees)","best":"CRT range sweep","base":{"LONG":{"hit":0.359,"net":-0.4834,"n":39},"SHORT":{"hit":0.4324,"net":-0.3631,"n":37}},"rules":{"v1 score rules":{"old":{"n":34,"hit":0.4118,"base":0.4036,"p":0.531,"net":-0.3997,"base_net":-0.3809,"longs":28},"test":{"n":20,"hit":0.25,"base":0.3626,"p":0.8999,"net":-0.7092,"base_net":-0.4774,"longs":19},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":13,"hit":0.6923,"base":0.4252,"p":0.0472,"net":0.1809,"base_net":-0.3416,"longs":7},"test":{"n":9,"hit":0.3333,"base":0.3998,"p":0.7732,"net":-0.546,"base_net":-0.4166,"longs":4},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":51,"hit":0.4118,"base":0.4006,"p":0.4922,"net":-0.3872,"base_net":-0.3863,"longs":44},"test":{"n":29,"hit":0.2759,"base":0.359,"p":0.87,"net":-0.6703,"base_net":-0.4834,"longs":29},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":22,"hit":0.6818,"base":0.4315,"p":0.0153,"net":0.1479,"base_net":-0.33,"longs":10},"test":{"n":8,"hit":0.625,"base":0.4233,"p":0.2124,"net":0.0482,"base_net":-0.3781,"longs":1},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":7,"hit":0.7143,"base":0.3902,"p":0.0853,"net":0.1425,"base_net":-0.4052,"longs":7},"test":{"n":1,"hit":1.0,"base":0.359,"p":0.3844,"net":0.7331,"base_net":-0.4834,"longs":1},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":22,"hit":0.5,"base":0.4246,"p":0.3082,"net":-0.1984,"base_net":-0.3425,"longs":12},"test":{"n":8,"hit":0.375,"base":0.4141,"p":0.7205,"net":-0.4728,"base_net":-0.3932,"longs":2},"passed_old":false,"adj":1,"on":false}}},"GOLD 5m":{"feed":"duka_XAUUSD","charts":{"old":540,"test":274},"from_":1759428600000,"test_from":1783598700000,"to":1795613700000,"verdict":"no rule beat the same-side base rate on old data (best: failed breakout, 54% vs 50% base, p = 0.22, -1.03R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.4549,"net":-1.2651,"n":244},"SHORT":{"hit":0.5547,"net":-1.0237,"n":247}},"rules":{"v1 score rules":{"old":{"n":199,"hit":0.5276,"base":0.5017,"p":0.2546,"net":-0.9181,"base_net":-1.0004,"longs":115},"test":{"n":85,"hit":0.5412,"base":0.5206,"p":0.3929,"net":-0.9986,"base_net":-1.1061,"longs":29},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":81,"hit":0.4321,"base":0.5037,"p":0.9192,"net":-1.0423,"base_net":-0.997,"longs":37},"test":{"n":41,"hit":0.6098,"base":0.5036,"p":0.1132,"net":-0.9468,"base_net":-1.1474,"longs":21},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":280,"hit":0.5214,"base":0.5019,"p":0.2768,"net":-0.9671,"base_net":-1.0,"longs":158},"test":{"n":122,"hit":0.541,"base":0.526,"p":0.4048,"net":-1.0326,"base_net":-1.093,"longs":35},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":150,"hit":0.5,"base":0.5035,"p":0.5667,"net":-1.0871,"base_net":-0.9973,"longs":70},"test":{"n":64,"hit":0.5469,"base":0.5001,"p":0.2656,"net":-1.1139,"base_net":-1.1557,"longs":35},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":16,"hit":0.5625,"base":0.505,"p":0.4168,"net":-0.8942,"base_net":-0.9946,"longs":6},"test":{"n":6,"hit":0.8333,"base":0.5214,"p":0.1301,"net":-0.6576,"base_net":-1.1042,"longs":2},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":118,"hit":0.5424,"base":0.503,"p":0.2225,"net":-1.0319,"base_net":-0.9982,"longs":59},"test":{"n":55,"hit":0.5091,"base":0.5057,"p":0.5338,"net":-1.2487,"base_net":-1.1422,"longs":27},"passed_old":false,"adj":1,"on":false}}},"GOLD 15m":{"feed":"duka_XAUUSD","charts":{"old":180,"test":90},"from_":1759491000000,"test_from":1783659600000,"to":1795487400000,"verdict":"no rule beat the same-side base rate on old data (best: failed breakout, 55% vs 51% base, p = 0.38, -0.52R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.4875,"net":-0.6478,"n":80},"SHORT":{"hit":0.4568,"net":-0.7327,"n":81}},"rules":{"v1 score rules":{"old":{"n":66,"hit":0.4242,"base":0.5126,"p":0.9406,"net":-0.6803,"base_net":-0.5294,"longs":31},"test":{"n":32,"hit":0.4062,"base":0.4635,"p":0.7959,"net":-0.8558,"base_net":-0.7141,"longs":7},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":26,"hit":0.4615,"base":0.511,"p":0.7583,"net":-0.5264,"base_net":-0.5329,"longs":14},"test":{"n":11,"hit":0.4545,"base":0.4847,"p":0.6921,"net":-0.6897,"base_net":-0.6555,"longs":10},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":90,"hit":0.4667,"base":0.5111,"p":0.8287,"net":-0.616,"base_net":-0.5327,"longs":48},"test":{"n":57,"hit":0.3684,"base":0.4627,"p":0.9407,"net":-0.8818,"base_net":-0.7163,"longs":11},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":48,"hit":0.4375,"base":0.5129,"p":0.8829,"net":-0.6892,"base_net":-0.5289,"longs":22},"test":{"n":24,"hit":0.625,"base":0.4734,"p":0.0997,"net":-0.4143,"base_net":-0.6867,"longs":13},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":8,"hit":0.625,"base":0.5149,"p":0.3937,"net":-0.293,"base_net":-0.5246,"longs":3},"test":{"n":8,"hit":0.375,"base":0.4645,"p":0.8057,"net":-0.8776,"base_net":-0.7114,"longs":2},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":40,"hit":0.55,"base":0.5131,"p":0.3787,"net":-0.5242,"base_net":-0.5284,"longs":18},"test":{"n":21,"hit":0.4762,"base":0.467,"p":0.5535,"net":-0.7175,"base_net":-0.7044,"longs":7},"passed_old":false,"adj":1,"on":false}}},"GOLD 1h":{"feed":"duka_XAUUSD","charts":{"old":299,"test":146},"from_":1550692800000,"test_from":1712862000000,"to":1792749600000,"verdict":"no rule beat the same-side base rate on old data (best: aligned matches 60%+, 57% vs 49% base, p = 0.16, -0.34R after fees)","best":"aligned matches 60%+","base":{"LONG":{"hit":0.4741,"net":-0.3976,"n":116},"SHORT":{"hit":0.4234,"net":-0.5174,"n":137}},"rules":{"v1 score rules":{"old":{"n":111,"hit":0.4865,"base":0.4855,"p":0.5294,"net":-0.4706,"base_net":-0.5319,"longs":67},"test":{"n":41,"hit":0.4634,"base":0.463,"p":0.5601,"net":-0.3971,"base_net":-0.4239,"longs":32},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":51,"hit":0.5686,"base":0.4902,"p":0.1631,"net":-0.3362,"base_net":-0.5225,"longs":27},"test":{"n":24,"hit":0.2917,"base":0.4466,"p":0.9586,"net":-0.764,"base_net":-0.4625,"longs":11},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":145,"hit":0.4828,"base":0.4848,"p":0.553,"net":-0.5006,"base_net":-0.5332,"longs":89},"test":{"n":64,"hit":0.4219,"base":0.463,"p":0.7842,"net":-0.4999,"base_net":-0.4238,"longs":50},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":92,"hit":0.413,"base":0.4956,"p":0.9546,"net":-0.6767,"base_net":-0.5119,"longs":41},"test":{"n":40,"hit":0.525,"base":0.4424,"p":0.1857,"net":-0.3193,"base_net":-0.4725,"longs":15},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":22,"hit":0.3636,"base":0.4805,"p":0.9053,"net":-0.7436,"base_net":-0.5418,"longs":15},"test":{"n":7,"hit":0.5714,"base":0.4451,"p":0.3849,"net":-0.0985,"base_net":-0.4661,"longs":3},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":72,"hit":0.4306,"base":0.4948,"p":0.887,"net":-0.6974,"base_net":-0.5135,"longs":33},"test":{"n":23,"hit":0.4783,"base":0.4454,"p":0.4574,"net":-0.3993,"base_net":-0.4653,"longs":10},"passed_old":false,"adj":1,"on":false}}},"GOLD 4h":{"feed":"duka_XAUUSD","charts":{"old":80,"test":39},"from_":1552406400000,"test_from":1712836800000,"to":1787760000000,"verdict":"no rule beat the same-side base rate on old data (best: CRT range sweep, 62% vs 46% base, p = 0.20, -0.01R after fees)","best":"CRT range sweep","base":{"LONG":{"hit":0.697,"net":0.2175,"n":33},"SHORT":{"hit":0.3333,"net":-0.5294,"n":36}},"rules":{"v1 score rules":{"old":{"n":26,"hit":0.5,"base":0.4586,"p":0.4103,"net":-0.2317,"base_net":-0.3341,"longs":22},"test":{"n":15,"hit":0.8,"base":0.6727,"p":0.2147,"net":0.3871,"base_net":0.1677,"longs":14},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":10,"hit":0.3,"base":0.4648,"p":0.9134,"net":-0.6431,"base_net":-0.3233,"longs":5},"test":{"n":5,"hit":0.4,"base":0.4788,"p":0.8042,"net":-0.3726,"base_net":-0.2306,"longs":2},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":36,"hit":0.4444,"base":0.4584,"p":0.6311,"net":-0.3236,"base_net":-0.3346,"longs":31},"test":{"n":26,"hit":0.7308,"base":0.697,"p":0.4358,"net":0.2668,"base_net":0.2175,"longs":26},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":13,"hit":0.6154,"base":0.4627,"p":0.2044,"net":-0.0093,"base_net":-0.3269,"longs":8},"test":{"n":6,"hit":0.3333,"base":0.5758,"p":0.9574,"net":-0.5765,"base_net":-0.0314,"longs":4},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":5,"hit":0.6,"base":0.4594,"p":0.4278,"net":0.0201,"base_net":-0.3327,"longs":4},"test":{"n":4,"hit":0.5,"base":0.697,"p":0.9194,"net":-0.2509,"base_net":0.2175,"longs":4},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":17,"hit":0.4706,"base":0.4643,"p":0.5757,"net":-0.3137,"base_net":-0.3242,"longs":9},"test":{"n":4,"hit":0.5,"base":0.6061,"p":0.8411,"net":-0.2571,"base_net":0.0308,"longs":3},"passed_old":false,"adj":1,"on":false}}},"BTC 5m":{"feed":"binance_BTCUSDT","charts":{"old":800,"test":399},"from_":1759719600000,"test_from":1783719600000,"to":1795659600000,"verdict":"no rule beat the same-side base rate on old data (best: failed breakout, 52% vs 48% base, p = 0.14, -0.94R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.4571,"net":-1.3273,"n":361},"SHORT":{"hit":0.4846,"net":-1.2637,"n":357}},"rules":{"v1 score rules":{"old":{"n":284,"hit":0.4507,"base":0.4788,"p":0.8428,"net":-0.8754,"base_net":-0.8878,"longs":142},"test":{"n":135,"hit":0.4148,"base":0.4709,"p":0.9182,"net":-1.0829,"base_net":-1.2953,"longs":67},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":118,"hit":0.5085,"base":0.4792,"p":0.2927,"net":-0.6513,"base_net":-0.8869,"longs":68},"test":{"n":54,"hit":0.537,"base":0.4703,"p":0.1987,"net":-1.1562,"base_net":-1.2967,"longs":28},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":408,"hit":0.4534,"base":0.4786,"p":0.8575,"net":-0.9062,"base_net":-0.888,"longs":195},"test":{"n":196,"hit":0.4235,"base":0.4717,"p":0.9228,"net":-1.2754,"base_net":-1.2936,"longs":92},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":199,"hit":0.4975,"base":0.4783,"p":0.3192,"net":-0.957,"base_net":-0.8886,"longs":83},"test":{"n":101,"hit":0.4851,"base":0.4704,"p":0.4219,"net":-1.2255,"base_net":-1.2965,"longs":52},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":34,"hit":0.4412,"base":0.4786,"p":0.7286,"net":-1.1115,"base_net":-0.8881,"longs":16},"test":{"n":17,"hit":0.5294,"base":0.4733,"p":0.4126,"net":-1.4841,"base_net":-1.2899,"longs":7},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":164,"hit":0.5244,"base":0.4786,"p":0.1366,"net":-0.9371,"base_net":-0.8881,"longs":77},"test":{"n":89,"hit":0.5281,"base":0.4722,"p":0.1711,"net":-1.1378,"base_net":-1.2923,"longs":40},"passed_old":false,"adj":1,"on":false}}},"BTC 15m":{"feed":"binance_BTCUSDT","charts":{"old":1301,"test":650},"from_":1620063000000,"test_from":1737180900000,"to":1795590900000,"verdict":"no rule beat the same-side base rate on old data (best: aligned matches 60%+, 57% vs 50% base, p = 0.04, -0.18R after fees)","best":"aligned matches 60%+","base":{"LONG":{"hit":0.4966,"net":-0.4761,"n":582},"SHORT":{"hit":0.4837,"net":-0.5065,"n":583}},"rules":{"v1 score rules":{"old":{"n":445,"hit":0.5348,"base":0.5006,"p":0.0809,"net":-0.2704,"base_net":-0.3808,"longs":219},"test":{"n":221,"hit":0.5068,"base":0.4899,"p":0.3321,"net":-0.3844,"base_net":-0.4918,"longs":107},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":179,"hit":0.5698,"base":0.502,"p":0.0409,"net":-0.1774,"base_net":-0.3785,"longs":105},"test":{"n":88,"hit":0.5568,"base":0.4904,"p":0.1273,"net":-0.3231,"base_net":-0.4906,"longs":46},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":687,"hit":0.4964,"base":0.501,"p":0.6118,"net":-0.3746,"base_net":-0.38,"longs":360},"test":{"n":335,"hit":0.4955,"base":0.4896,"p":0.4352,"net":-0.4447,"base_net":-0.4926,"longs":153},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":376,"hit":0.5027,"base":0.5013,"p":0.4995,"net":-0.3922,"base_net":-0.3796,"longs":203},"test":{"n":156,"hit":0.4744,"base":0.4896,"p":0.6772,"net":-0.56,"base_net":-0.4927,"longs":71},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":96,"hit":0.5208,"base":0.5021,"p":0.3957,"net":-0.407,"base_net":-0.3783,"longs":57},"test":{"n":46,"hit":0.5,"base":0.4885,"p":0.4964,"net":-0.4998,"base_net":-0.4953,"longs":17},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":299,"hit":0.5184,"base":0.5013,"p":0.2972,"net":-0.4025,"base_net":-0.3796,"longs":162},"test":{"n":148,"hit":0.527,"base":0.4893,"p":0.2013,"net":-0.4182,"base_net":-0.4934,"longs":64},"passed_old":false,"adj":1,"on":false}}},"BTC 1h":{"feed":"binance_BTCUSDT","charts":{"old":325,"test":161},"from_":1620378000000,"test_from":1737403200000,"to":1795003200000,"verdict":"failed breakout looked good on old data but did not hold on unseen data (51% vs 52% base, p = 0.58 after Holm, -0.22R after fees)","best":"failed breakout","base":{"LONG":{"hit":0.5102,"net":-0.1949,"n":147},"SHORT":{"hit":0.5205,"net":-0.1729,"n":146}},"rules":{"v1 score rules":{"old":{"n":100,"hit":0.51,"base":0.4986,"p":0.4493,"net":-0.1248,"base_net":-0.1656,"longs":50},"test":{"n":56,"hit":0.625,"base":0.5159,"p":0.0669,"net":0.0418,"base_net":-0.1827,"longs":25},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":45,"hit":0.6222,"base":0.5004,"p":0.0684,"net":0.0944,"base_net":-0.1623,"longs":24},"test":{"n":28,"hit":0.6071,"base":0.5169,"p":0.2215,"net":-0.024,"base_net":-0.1807,"longs":10},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":160,"hit":0.5188,"base":0.4996,"p":0.3424,"net":-0.1215,"base_net":-0.1638,"longs":83},"test":{"n":76,"hit":0.5921,"base":0.5158,"p":0.1119,"net":-0.0171,"base_net":-0.183,"longs":35},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":95,"hit":0.5263,"base":0.4989,"p":0.3328,"net":-0.1148,"base_net":-0.1651,"longs":48},"test":{"n":26,"hit":0.5769,"base":0.5162,"p":0.3359,"net":-0.0593,"base_net":-0.1822,"longs":11},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":30,"hit":0.6,"base":0.5072,"p":0.2018,"net":0.0308,"base_net":-0.1489,"longs":20},"test":{"n":6,"hit":0.5,"base":0.5171,"p":0.6888,"net":-0.2292,"base_net":-0.1802,"longs":2},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":81,"hit":0.6049,"base":0.4996,"p":0.0369,"net":0.0398,"base_net":-0.1638,"longs":42},"test":{"n":39,"hit":0.5128,"base":0.5152,"p":0.5755,"net":-0.2185,"base_net":-0.1841,"longs":20},"passed_old":true,"adj":0.5755,"on":false}}},"BTC 4h":{"feed":"binance_BTCUSDT","charts":{"old":81,"test":40},"from_":1621252800000,"test_from":1737892800000,"to":1794052800000,"verdict":"no rule beat the same-side base rate on old data (best: trend on both higher timeframes, 52% vs 51% base, p = 0.54, -0.04R after fees)","best":"trend on both higher timeframes","base":{"LONG":{"hit":0.5278,"net":-0.0443,"n":36},"SHORT":{"hit":0.4324,"net":-0.2362,"n":37}},"rules":{"v1 score rules":{"old":{"n":19,"hit":0.3684,"base":0.5021,"p":0.9188,"net":-0.3338,"base_net":-0.0692,"longs":14},"test":{"n":12,"hit":0.3333,"base":0.4881,"p":0.9142,"net":-0.4537,"base_net":-0.1243,"longs":7},"passed_old":false,"adj":1,"on":false},"aligned matches 60%+":{"old":{"n":8,"hit":0.375,"base":0.5253,"p":0.8864,"net":-0.3357,"base_net":-0.0235,"longs":3},"test":{"n":4,"hit":0.0,"base":0.5039,"p":0.9942,"net":-1.1275,"base_net":-0.0923,"longs":3},"passed_old":false,"adj":1,"on":false},"trend on both higher timeframes":{"old":{"n":33,"hit":0.5152,"base":0.5086,"p":0.5393,"net":-0.044,"base_net":-0.0565,"longs":21},"test":{"n":16,"hit":0.375,"base":0.4741,"p":0.853,"net":-0.3616,"base_net":-0.1522,"longs":7},"passed_old":false,"adj":1,"on":false},"CRT range sweep":{"old":{"n":28,"hit":0.4286,"base":0.5196,"p":0.876,"net":-0.2091,"base_net":-0.0348,"longs":13},"test":{"n":17,"hit":0.5882,"base":0.4717,"p":0.2349,"net":0.0771,"base_net":-0.1572,"longs":7},"passed_old":false,"adj":1,"on":false},"CRT sweep with the trend":{"old":{"n":8,"hit":0.5,"base":0.5093,"p":0.658,"net":-0.0626,"base_net":-0.0551,"longs":5},"test":{"n":3,"hit":0.6667,"base":0.4642,"p":0.4503,"net":0.2179,"base_net":-0.1722,"longs":1},"passed_old":false,"adj":1,"on":false},"failed breakout":{"old":{"n":15,"hit":0.3333,"base":0.5194,"p":0.9559,"net":-0.4051,"base_net":-0.0351,"longs":7},"test":{"n":11,"hit":0.5455,"base":0.4671,"p":0.4131,"net":-0.0094,"base_net":-0.1664,"longs":4},"passed_old":false,"adj":1,"on":false}}}}};/*/EVAL*/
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

/* ------------------------------------------------------------------ one chart, end to end (the panel and test/evaluate.mjs both run this) */
function decide(a, c, votes, ev, where = {}) {
  const x = { ctx: c, votes, hsum: a.hsum, htfN: Math.max(1, a.htf.length), v1: makeCall(a.score, a.lx).side };
  const lean = votes.n >= 8 ? (votes.pLong >= votes.pShort ? "LONG" : "SHORT") : sgn(a.hsum) >= 0 ? "LONG" : "SHORT";
  const base = { lean, agree: lean === "LONG" ? votes.pLong : votes.pShort };
  if (!ev) return { ...base, side: "NO TRADE", noEdge: true, reason: "No call: this engine carries no tested results." };
  const key = `${where.g} ${where.tf}`, cell = where.g ? ev.cells[key] : null;
  const on = (ev.enabled || []).find(e => e.g === where.g && e.tf === where.tf);
  if (on) {
    const side = RULES[on.rule] ? RULES[on.rule](x) : null;
    if (!side) return { ...base, side: "NO TRADE", cell, rule: on.rule, reason: `No signal: ${on.rule} (the rule that passed the test on ${key}) is not set up on this chart.` };
    return { ...base, cell, rule: on.rule, ...levelsFor(side, a.lx) };
  }
  return { ...base, side: "NO TRADE", noEdge: true, cell, reason: cell ? `No call: on ${key}, ${cell.verdict}.`
    : `No call: only NQ, gold and BTC on 5m-4h are tested; ${where.g ? where.g + " " + where.tf : "this market"} has no test, so chartread does not call it.` };
}
/* bars: the candles up to his selection's end (the forming one last when live); closed: only finished candles.
   sel: how many of the last closed candles he selected. */
function evaluateChart({ bars, closed, tf, htf, ix, selN = 60, instrument = {}, now, ev = EVAL, g = null }) {
  const analysis = analyze({ bars, tf, htf, now, instrument });
  const ctxA = context(closed, tf, analysis);
  const N = clamp(Math.min(selN, closed.length - 20), 20, 200), sel = closed.slice(-N);
  const rLong = levelsFor("LONG", analysis.lx).risk / analysis.atr, rShort = levelsFor("SHORT", analysis.lx).risk / analysis.atr;
  let found = { matches: [], scanned: 0 }, votes = { n: 0, pLong: .5, pShort: .5, fwd: 0 };
  if (ix && (!Array.isArray(ix) || ix.length)) {
    found = alignAll(ix, sel, { tq: sel[sel.length - 1].t }); votes = matchVotes(null, found, N, rLong, rShort);
    // none at 90%: a choppy window is mostly noise and rarely repeats. Show the closest ones, labelled, never counted.
    if (!found.matches.length) { found.closest = alignAll(ix, sel, { tq: sel[sel.length - 1].t, minCorr: 0.7, K: 4 }).matches; matchVotes(null, { matches: found.closest }, N, rLong, rShort); }
  }
  analysis.call = decide(analysis, ctxA, votes, ev, { g, tf });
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

const YAHOO = { "1m": ["1m", "5d"], "3m": ["2m", "5d"], "5m": ["5m", "30d"], "15m": ["15m", "60d"], "30m": ["30m", "60d"], "1h": ["60m", "90d"], "2h": ["60m", "180d", 2], "4h": ["60m", "1y", 4], "1d": ["1d", "3y"], "1w": ["1wk", "10y"] };
const GECKO = { "1m": ["minute", 1], "3m": ["minute", 1], "5m": ["minute", 5], "15m": ["minute", 15], "30m": ["minute", 15], "1h": ["hour", 1], "2h": ["hour", 1], "4h": ["hour", 4], "1d": ["day", 1], "1w": ["day", 1] };
function aggregate(bars, ms) {
  const out = []; for (const b of bars) { const t = Math.floor(b.t / ms) * ms, last = out[out.length - 1];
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
    const j = await rpc("fetch", { url: "https://api.hyperliquid.xyz/info", method: "POST", body: JSON.stringify({ type: "candleSnapshot", req: { coin: spec.id, interval: tf, startTime: now - limit * TF_MS[tf] } }) });
    if (!Array.isArray(j) || j.length < 30) throw new Error("Hyperliquid has no " + spec.id);
    let bars = j.map(c => ({ t: c.t, o: +c.o, h: +c.h, l: +c.l, c: +c.c, v: +c.v }));
    if (spec.scale) {   // standing in for a stale CME future (see fetchFirst): its price level, and only the hours CME trades
      const k = spec.scale; bars = bars.map(b => ({ ...b, o: b.o * k, h: b.h * k, l: b.l * k, c: b.c * k }));
      if (TF_MS[tf] <= 36e5) bars = bars.filter(b => cmeOpen(b.t));
    }
    return { bars, label: "Hyperliquid " + spec.id + (spec.scale ? ` ×${spec.scale.toFixed(4)} (to ${spec.for}'s live price; its own candles are stale)` : "") };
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
    if (agg) bars = aggregate(bars, TF_MS[tf]);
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
function keyLevels(bars, tf, a, c, inst = {}) {
  // bars: closed candles up to the read; a: analyze(); c: context()
  const p = a.price, A = a.atr, out = [], add = (name, price, note) => { if (price != null && isFinite(price)) out.push({ name, price, note }); };
  if (TF_MS[tf] < 864e5) {
    add("Prior day high", c.pdh, "yesterday's top (UTC day)"); add("Prior day low", c.pdl, "yesterday's bottom (UTC day)");
    add("Day open", c.dayOpen, "02:00 Athens (00:00 UTC)"); add("VWAP", c.vwap, "volume-weighted average since the day open");
    if (TF_MS[tf] <= 36e5) {
      const ny = sessionOpen(bars, "America/New_York", 9, 30); if (ny) add("New York open", ny.o, `09:30 New York = ${athens(ny.t)} Athens`);
      const ld = sessionOpen(bars, "Europe/London", 8, 0); if (ld) add("London open", ld.o, `08:00 London = ${athens(ld.t)} Athens`);
    }
  } else if (bars.length > 2) { const pb = bars[bars.length - 2]; add("Prior candle high", pb.h, "the last finished candle"); add("Prior candle low", pb.l, "the last finished candle"); }
  if (c.range) { add(`Previous ${c.range.tf} high`, c.range.hi, `${athens(c.range.t0)}-${athens(c.range.t1)} Athens range`); add(`Previous ${c.range.tf} low`, c.range.lo, `${athens(c.range.t0)}-${athens(c.range.t1)} Athens range`); }
  a.resistance.forEach((x, k) => add(k ? "Swing high 2" : "Swing high", x, "last swing top above price"));
  a.support.forEach((x, k) => add(k ? "Swing low 2" : "Swing low", x, "last swing bottom below price"));
  // the same price twice (a swing that is also the prior day high) is one line: keep the first name
  const seen = []; const uniq = out.filter(l => { if (seen.some(x => Math.abs(x - l.price) < 0.05 * A)) return false; seen.push(l.price); return true; });
  return uniq.map(l => ({ ...l, dist: l.price - p, pct: (l.price / p - 1) * 100, atr: (l.price - p) / A })).sort((x, y) => y.price - x.price);
}
/* CRT: the previous range candle (4h for 5m-1h charts, as Kraken/Hyperliquid cut it: UTC), and what price did to it since */
function crtState(bars, tf) {
  const ref = SWEEP_REF[tf], rms = TF_MS[ref]; if (!rms || rms <= TF_MS[tf] || bars.length < 3) return null;
  const last = bars[bars.length - 1], r0 = Math.floor(last.t / rms) * rms;
  const prev = bars.filter(b => b.t >= r0 - rms && b.t < r0), cur = bars.filter(b => b.t >= r0);
  if (!prev.length || !cur.length) return null;
  const hi = Math.max(...prev.map(b => b.h)), lo = Math.min(...prev.map(b => b.l)), p = last.c;
  const up = cur.filter(b => b.h > hi), dn = cur.filter(b => b.l < lo);
  const fmtR = `${athens(r0 - rms)}-${athens(r0)}`;
  let state, text;
  const peak = up.length ? up.reduce((m, b) => b.h > m.h ? b : m) : null, low = dn.length ? dn.reduce((m, b) => b.l < m.l ? b : m) : null;
  if (up.length && dn.length) { state = "both"; text = `Swept both sides of the ${fmtR} range (high ${fmt(peak.h)} at ${athens(peak.t)}, low ${fmt(low.l)} at ${athens(low.t)}); now ${p > hi ? "above it" : p < lo ? "below it" : "back inside"}.`; }
  else if (up.length) { state = p < hi ? "swept-high" : "broke-high"; text = p < hi ? `Swept above the ${fmtR} range high ${fmt(hi)} (to ${fmt(peak.h)} at ${athens(peak.t)}), back inside now.` : `Broke above the ${fmtR} range high ${fmt(hi)} and is holding above it.`; }
  else if (dn.length) { state = p > lo ? "swept-low" : "broke-low"; text = p > lo ? `Swept below the ${fmtR} range low ${fmt(lo)} (to ${fmt(low.l)} at ${athens(low.t)}), back inside now.` : `Broke below the ${fmtR} range low ${fmt(lo)} and is holding below it.`; }
  else { state = "inside"; text = `Inside the ${fmtR} range (${fmt(lo)} - ${fmt(hi)}): neither side swept yet.`; }
  return { ref, hi, lo, t0: r0 - rms, t1: r0, state, text, pos: (p - lo) / (hi - lo || 1) };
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
   <div class="shot">${ctx.shot ? `<img src="${ctx.shot}">` : ""}<div class="cropw"></div><span class="tag">Captured ${athens(ctx.shotAt || Date.now())} Athens</span></div>
   <div class="ctl glass"><form class="search"><input placeholder="Symbol: NQ, GOLD, BTC, SOL or a mint" value="${esc(state.text)}" spellcheck="false"></form>
   <div class="seg">${["1m", "5m", "15m", "1h", "4h", "1d"].map(t => `<button data-tf="${t}">${t === "1d" ? "1D" : t}</button>`).join("")}</div></div>
   <div id="out"></div>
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
  const api = { state, run, get last() { return state.last; } };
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
    const my = Symbol(); state.token = my; state.last = null;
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
      render(res); state.last = res;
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

  function render(r) {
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
    // 1. the levels to watch, highest first, with the price in between
    const lv = r.levels || [];
    const above = lv.filter(l => l.dist > 0), below = lv.filter(l => l.dist <= 0);
    const row = l => `<div class="lv2"><span><b>${esc(l.name)}</b><i>${esc(l.note)}</i></span><span><b>${fmt(l.price)}</b><i class="${l.dist > 0 ? "pos" : "neg"}">${l.dist > 0 ? "+" : ""}${fmtLike(l.dist, a.price)} · ${l.pct >= 0 ? "+" : ""}${l.pct.toFixed(2)}% · ${r1(Math.abs(l.atr))} ATR</i></span></div>`;
    const levelsHTML = `<div class="card glass in"><h3>Levels to watch</h3>${above.map(row).join("")}
       <div class="now"><span>Price now</span><b>${fmt(a.price)}</b></div>${below.map(row).join("")}
       <div class="small">Distances from ${fmt(a.price)}. ATR ${fmt(a.atr)} (${r.tf}). Days are UTC days (02:00 Athens), as Kraken and Hyperliquid cut them.</div></div>`;
    // 2. CRT sweep state
    const crt = r.crt;
    const crtHTML = crt ? `<div class="card glass in"><h3>Range sweep (CRT, previous ${crt.ref} candle)</h3><div class="crt ${/swept/.test(crt.state) ? "hot" : ""}">${esc(crt.text)}</div>
       <div class="rangebar"><i style="left:${clamp(crt.pos, -0.15, 1.15) * 100 / 1.3 + 11.5}%"></i><span style="left:11.5%">${fmt(crt.lo)}</span><span style="left:88.5%">${fmt(crt.hi)}</span></div></div>` : "";
    // 3. trend agreement across timeframes
    const tr = r.trends || [], ups = tr.filter(t => t.dir > 0).length, dns = tr.filter(t => t.dir < 0).length;
    const trendHTML = tr.length ? `<div class="card glass in"><h3>Trend across timeframes</h3><div class="agree">${ups === tr.length ? `All ${tr.length} up` : dns === tr.length ? `All ${tr.length} down` : `${ups} up · ${dns} down · ${tr.length - ups - dns} sideways`}</div>
       <div class="chips">${tr.map(t => `<span class="chip ${t.dir > 0 ? "up" : t.dir < 0 ? "down" : ""}${t.tf === r.tf ? " me" : ""}">${t.tf === "1d" ? "1D" : t.tf} ${t.dir > 0 ? "▲ up" : t.dir < 0 ? "▼ down" : "◆ side"}</span>`).join("")}</div>
       <div class="small">Up = price above a rising 20/50 EMA stack on finished candles of that timeframe.</div></div>` : "";
    // 4. what the aligned past charts did, as facts
    const f = r.facts;
    const factsHTML = `<div class="card glass in"><h3>What the aligned past charts did next</h3>${f ? `
       <div class="facts">${f.after.map((x, k) => `<div><small>${[10, 20, 50][k]} candles later</small><b>${x.up} of ${x.n} up</b><i>median ${x.med >= 0 ? "+" : ""}${x.med.toFixed(2)}% · ${x.worst.toFixed(1)}% to +${x.best.toFixed(1)}%</i></div>`).join("")}</div>
       <div class="lv"><span>A long (your stop distance)</span><span>TP1 first <b>${f.long.tp}</b> · stop first <b>${f.long.sl}</b></span></div>
       <div class="lv"><span>A short</span><span>TP1 first <b>${f.short.tp}</b> · stop first <b>${f.short.sl}</b></span></div>
       <div class="small">${f.n} past charts at 90%+ correlation with your ${r.N} candles${f.deep ? `, ${f.deep} from the deep Nasdaq/gold history` : ""} (${esc(f.markets.join(", "))}). Searched ${r.found.scanned.toLocaleString("en-US")} positions. Counts, not a forecast.</div>`
       : `<div style="font-size:13.5px">No past chart lines up with your ${r.N} candles at 90% or better (searched ${r.found.scanned.toLocaleString("en-US")} positions).</div>`}</div>`;
    // 5. the tested numbers for his market
    const ev = EVAL, g = r.group;
    const cells = ev && g ? Object.entries(ev.cells).filter(([k]) => k.startsWith(g + " ")) : [];
    const evalHTML = cells.length ? `<div class="card glass in"><h3>Tested on unseen ${esc(g)} charts</h3>
       <div class="tbl"><div class="th"><span>TF</span><span>charts</span><span>base L / S</span><span>best rule (test)</span><span>p</span><span>net</span></div>
       ${cells.map(([k, cc]) => { const b = cc.rules[cc.best], t = b.test; return `<div class="${k === g + " " + r.tf ? "me" : ""}"><span>${esc(k.split(" ")[1])}</span><span>${cc.charts.test}</span><span>${pct(cc.base.LONG.hit)} / ${pct(cc.base.SHORT.hit)}</span><span>${t.n ? `${pct(t.hit)} vs ${pct(t.base)}` : "no calls"}</span><span>${t.n ? t.p.toFixed(2) : "–"}</span><span class="${t.net > 0 ? "pos" : "neg"}">${t.n ? sgnR(t.net) : "–"}</span></div>`; }).join("")}</div>
       <div class="small">Each row: newest 20% of that market's history, one chart per 100 candles, one feed (${esc(cells.map(([, cc]) => cc.feed).filter((x, k, A) => A.indexOf(x) === k).join(", "))}). "base" = how often ANY long / short hit TP1 before the stop there; a rule counts only above the base of its own side. p &lt; 0.05 and net R &gt; 0 after fees, on old AND unseen data, or no call.</div></div>` : "";
    const sel = r.selection;
    const how = { mapped: "mapped on the chart's own time axis", pixels: `matched candle by candle to your screen${r.sm.fit ? ` (fit ${(-r.sm.fit.r * 100).toFixed(1)}%)` : ""}`, estimated: "time range estimated", whole: "whole screen" }[r.sm.mode] || "";
    const selHTML = sel ? `<div class="card glass in"><h3>Your selection · ${esc(how)}</h3>
       <div class="lv"><span>${sel.n} candles${r.truncated ? ` (the last 200 of ${r.truncated})` : ""}</span><span>${athens(sel.t0, true)} → ${athens(sel.t1, true)} Athens</span></div>
       <div class="lv"><span>Move</span><span class="${col(sel.change)}">${sel.change >= 0 ? "+" : ""}${sel.change.toFixed(2)}%</span></div>
       <div class="lv"><span>High / low</span><span>${fmt(sel.hi)} / ${fmt(sel.lo)} · ${r1(sel.rangeAtr)} ATR</span></div></div>` : "";
    const rec = r.record;
    const html = `
     ${past ? `<div class="warn in">You selected an older part of the chart, so this is the read <b>as of ${athens(a.lastBarT, true)} Athens</b>, compared with what really happened after. It is not logged in your calls.</div>` : ""}
     ${r.stale ? `<div class="warn in">Candles are stale: the feed stops at ${athens(r.stale.since, true)} Athens${r.stale.live ? `, live price ${fmt(r.stale.live)}` : ""}. The read below is of the last candles the source has.</div>` : ""}
     ${r.pxNote ? `<div class="warn in">${esc(r.pxNote)}</div>` : ""}
     <div class="meta glass in"><b>${esc(r.name)}</b> · ${fmt(a.price)} · <b>${r.tf === "1d" ? "1D" : r.tf}</b> <span class="how">(${esc(state.tfHow || "")})</span><br>Data: ${esc(r.label)} · last candle ${athens(a.lastBarT, true)} Athens</div>
     ${callHTML}
     ${levelsHTML}
     ${crtHTML}
     ${trendHTML}
     ${factsHTML}
     ${evalHTML}
     ${selHTML}
     <div class="card glass in"><div class="gauge">${gaugeSVG(a.score)}<div class="big ${a.score >= 60 ? "pos" : a.score <= 40 ? "neg" : "zero"}">${a.score}</div><div class="lbl">${a.label} ${a.score}</div></div>
       <div class="sum">${a.summary.map(s => `<p>${esc(s)}</p>`).join("")}</div></div>
     <div class="card glass in"><h3>Indicator score: each factor's points (50 = neutral)</h3>${a.factors.map(f => `<div class="f"><div><div class="n">${esc(f.name)}</div><div class="t">${esc(f.text)}</div></div>${bar(f.pts, f.max)}<div class="pts ${col(f.pts)}">${f.pts > 0 ? "+" : ""}${f.pts}</div></div>`).join("")}
       <div class="small">50 + ${a.factors.reduce((s, f) => s + f.pts, 0).toFixed(1)} points = ${a.score}. A description of the chart, not a call: no factor beat chance on its own.</div></div>
     <div class="rec glass">${rec.graded ? `Your calls: <b>${rec.tp} of ${rec.graded}</b> hit TP` : "Your calls: none graded yet"}${rec.open ? ` · ${rec.open} still open` : ""}.</div>`;
    const holder = doc.createElement("div"); holder.innerHTML = html;
    [...holder.children].forEach((el, k) => { el.style.animationDelay = (k * 0.06) + "s"; out.appendChild(el); });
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

async function fetchFirst(ctx, text, venue, tf, limit = 1000) {
  const specs = candidates(text, venue === "typed" ? "" : venue), errs = [];
  for (let i = 0; i < specs.length; i++) {
    const s = specs[i]; let main;
    try { main = await fetchBars(ctx.rpc, s, tf, limit); } catch (e) { errs.push(e.message); continue; }
    // Yahoo's futures candles can stop for hours while its quote stays live (26 Nov 2026: NQ=F candles ended 06:45 Athens, 160 points
    // away from the live price). Then the levels, sweep and trend would all be of a stale chart. The same market on Hyperliquid's xyz
    // (24/7, the cash index) is scaled to Yahoo's live futures quote (the basis, ~0.2%) and cut to CME hours so the candle slots match.
    const alt = specs[i + 1];
    if (main.stale && main.stale.live && s.src === "yahoo" && alt && alt.src === "hl") {
      try {
        const raw = await fetchBars(ctx.rpc, alt, tf, limit), last = raw.bars[raw.bars.length - 1];
        if (Date.now() - last.t <= TF_MS[tf] + Math.max(2 * TF_MS[tf], 30 * 60e3)) {
          const sp = { ...alt, name: s.name, short: s.short, scale: main.stale.live / last.c, for: s.id };
          return { spec: sp, main: await fetchBars(ctx.rpc, sp, tf, limit) };
        }
      } catch (_) {}
    }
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

async function read(ctx, state, onSearch) {
  const tf = state.tf;
  const { spec, main } = await fetchFirst(ctx, state.text, state.venue, tf, 1000);
  if (main.bars.length < 120) throw new Error(`Only ${main.bars.length} candles for ${spec.name} on ${tf}: too few to read.`);
  const bars = main.bars, sm = state.sm || { mode: "whole" };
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
  if (sm.mode === "mapped") {
    const st = slotTimes(sm, bars, tf);
    if (st) { sm.t0 = st.t0; sm.t1 = st.t1; while (endIdx > 0 && bars[endIdx].t > sm.t1) endIdx--; startIdx = bars.findIndex(b => b.t >= sm.t0); if (startIdx < 0 || startIdx > endIdx) startIdx = Math.max(0, endIdx - 20); }
    else startIdx = Math.max(0, endIdx - clamp(Math.round(100 * (sm.f1 - sm.f0)), 20, 150) + 1);
  } else if (sm.mode === "estimated") startIdx = Math.max(0, endIdx - clamp(Math.round(100 * sm.frac), 20, 150) + 1);
  else if (startIdx == null) startIdx = Math.max(0, endIdx - 99);
  if (endIdx < 230) throw new Error("Your selection is older than the candles this source gives. Select a more recent part of the chart.");
  const live = endIdx >= bars.length - 3;
  const used = live ? bars : bars.slice(0, endIdx + 1), after = live ? [] : bars.slice(endIdx + 1, endIdx + 21);
  const asOf = live ? Date.now() : used[used.length - 1].t + TF_MS[tf];
  if (live && !main.stale && spec.src !== "yahoo" && Date.now() - bars[bars.length - 1].t > Math.max(3 * TF_MS[tf], 2 * 36e5))
    main.stale = { since: bars[bars.length - 1].t, live: null, liveAt: Date.now() };
  if (!live) main.stale = null;
  // every timeframe from 5m to 1D: the higher ones feed the score, all of them the trend-agreement row
  const want = [...new Set(["5m", "15m", "1h", "4h", "1d", ...(HTF[tf] || [])])].filter(t => t !== tf);
  const got = {}; got[tf] = bars;
  await Promise.all(want.map(t => fetchBars(ctx.rpc, { ...spec }, t, 500).then(x => { got[t] = x.bars.filter(b => b.t + TF_MS[t] <= asOf || live); }).catch(() => {})));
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
  const ev = evaluateChart({ bars: used, closed: closedUsed, tf, htf, ix, selN, instrument, now: asOf, g: group });
  const analysis = ev.analysis;
  if (main.stale) analysis.call = { ...analysis.call, side: "NO TRADE", reason: `No call on stale candles: ${main.label} stops at ${athens(main.stale.since, true)} Athens` + (main.stale.live ? ` while the market traded at ${athens(main.stale.liveAt)} (live ${fmt(main.stale.live)}).` : ".") };
  if (!ix && analysis.call.side !== "NO TRADE") analysis.call = { ...analysis.call, side: "NO TRADE", reason: memErr };
  const selection = selectionStats(used, used.length - ev.N, used.length - 1, analysis.atr);
  const name = spec.short || spec.name;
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
  const levels = keyLevels(closedUsed, tf, analysis, ev.ctx, instrument), crt = crtState(closedUsed, tf), facts = matchFacts(ev.found);
  return { analysis, ctx: ev.ctx, found: ev.found, votes: ev.votes, sel: ev.sel, N: ev.N, ix, memErr, spec, name, tf, label: main.label, stale: main.stale, record: record(calls),
    live, used, after, selection, sm, backtest, levels, crt, trends, facts, group, pxNote, truncated: want0 > 200 ? want0 : 0 };
}

const API = { ENGINE_BUILD, ema, emaFrom, atr, rsi, macd, pivots, structure, candles, analyze, makeCall, levelsFor, gradeCall, gradeR, record,
  memIndex, alignMatches, alignAll, memBars, matchOutcome, matchVotes, context, decide, evaluateChart, EVAL, RULES, marketGroup, HTF,
  mapSelection, slotTimes, selectionStats, keyLevels, crtState, matchFacts, sessionOpen, overlaySVG, rgbClass, candlesFromRGBA, gridCandles, alignPixels, pixelIndex, pixelPrice, plotCandles, candidates, fetchBars, fetchFirst, cmeOpen, fromPage, normTf, snapTf, aggregate, fmt, mount, read, tfFromPixels, TF_MS };
root.ChartRead = API;
if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);
