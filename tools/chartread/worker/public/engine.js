/* chartread engine: the whole read (data, indicators, score, call, pattern memory) and the panel UI.
   Runs inside the sandboxed panel page. The bundled copy is the fallback; a newer copy published on the
   chartread worker replaces it at the next read (version.json), so fixes land without a re-install.
   Pure functions are exported for the Node tests (test/*.test.mjs). */
(function (root) {
"use strict";
const ENGINE_BUILD = 3;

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
  ix.meta.blocks.forEach(([, st, len], bi) => {
    for (let s = st; s <= st + len - N - H; s++) {
      if (t[s + N - 1 + H] >= tqs) break;   // causal: the match and what came after it are history at the moment he selected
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
    out.push(x);
    if (out.length >= K) break;
  }
  return { matches: out, scanned: cnt, N, qmu: mu, qsd: sd };
}
/* the candles of a match in price, from the memory: N bars, plus `after` bars that followed */
function memBars(ix, s, N, after = 0) {
  const out = [], sc = 1 / ix.sc;
  for (let j = s; j < s + N + after; j++) { const c = ix.c[j]; out.push({ t: ix.t[j] * 1000, o: Math.exp(c + ix.o[j] * sc), h: Math.exp(c + ix.h[j] * sc), l: Math.exp(c + ix.l[j] * sc), c: Math.exp(c) }); }
  return out;
}
/* what each match did next for a call of `side` whose stop is rAtr of its own ATR away: TP1 (1R) first = 1, stop first = -1 */
function matchOutcome(ix, x, N, rAtr, H = 50) {
  const b = memBars(ix, x.s, N, H), e = N - 1; let tr = 0;
  for (let j = e - 13; j <= e; j++) tr += Math.max(b[j].h - b[j].l, Math.abs(b[j].h - b[j - 1].c), Math.abs(b[j].l - b[j - 1].c));
  const A = tr / 14, C = b[e].c, R = rAtr * A, res = {};
  for (const d of [1, -1]) {
    let r = 0;
    for (let j = e + 1; j < b.length; j++) { const sl = d > 0 ? b[j].l <= C - R : b[j].h >= C + R, tp = d > 0 ? b[j].h >= C + R : b[j].l <= C - R;
      if (sl) { r = -1; break; } if (tp) { r = 1; break; } }
    res[d > 0 ? "long" : "short"] = r;
  }
  res.fwd10 = (b[Math.min(e + 10, b.length - 1)].c - C) / A;
  return res;
}
function matchVotes(ix, res, N, rLong, rShort) {
  let lt = 0, ls = 0, st = 0, ss = 0, f = 0;
  for (const x of res.matches) {
    const o1 = matchOutcome(ix, x, N, rLong), o2 = rShort === rLong ? o1 : matchOutcome(ix, x, N, rShort);
    x.out = { long: o1.long, short: o2.short, fwd10: o1.fwd10 };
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
    out.range = { hi: ph, lo: pl, tf: SWEEP_REF[tf] };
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

/* The call model: measured on history (test/evaluate.mjs -> memory/fit.py), tuned on the older 80%, judged on the newest 20%.
   Each factor is aligned with the side (+ = helps that side). Only factors that earned their place are in it. */
/*MODEL*/const MODEL = {"edge":false,"bias":-0.04627030408961685,"weights":[["bos",-0.03644237998901863,-0.09230578230236816,0.8330945030178306]],"gate":{"p":1.01,"trend":false,"minMatches":0.0,"agree":0.0},"lift":{"htf":[0.5051,0.4754,13739],"trend":[0.4797,0.4936,9209],"bos":[0.4638,0.4988,11177],"choch":[0.4525,0.4925,3039],"prevDay":[0.5021,0.4764,12587],"dayOpen":[0.4976,0.4825,12024],"vwap":[0.4949,0.4835,9462],"levels":[0.4981,0.4769,7629],"sweep":[0.4659,0.515,4224],"failed":[0.4926,0.4663,3580],"score":[0.4918,0.4868,12900],"rsi":[0.4676,0.4979,10368],"macd":[0.4771,0.497,15675],"match":[0.4934,0.4644,5501],"matchFwd":[0.5041,0.4634,6089],"volPct":[0.4848,0.494,12787],"asia":[0.4904,null,3479],"london":[0.5018,null,3041],"ny":[0.4834,null,8144]},"dropped":["htf","trend","choch","prevDay","dayOpen","vwap","levels","sweep","failed","score","rsi","macd","match","matchFwd","volPct","asia","london","ny"],"test":{"hit":0,"calls":0,"ev":0,"rate":0.0,"coin":0.48834354404529845,"long":0.4680451127819549,"v1":0.4829672078955747,"v1_ev":-0.031200254695956702,"charts":8788},"built":"evaluate.mjs + fit.py"};/*/MODEL*/
function modelFeatures(x, side) {
  const d = side === "LONG" ? 1 : -1, c = x.ctx, v = x.votes || { n: 0, pLong: .5, pShort: .5, fwd: 0 };
  const okm = v.n >= 8;
  return {
    htf: d * x.hsum / Math.max(1, x.htfN), trend: d * c.trend, bos: d * c.bos, choch: d * c.choch,
    prevDay: d * c.pdPos / 2, dayOpen: d * c.openDist / 4, vwap: d * c.vwapDist / 4, levels: d * x.locPts / 5,
    sweep: d * c.sweep, failed: d * c.failed, score: d * (x.score - 50) / 50, rsi: d * (x.rsi - 50) / 50, macd: d * x.macdDir,
    match: okm ? ((d > 0 ? v.pLong : v.pShort) - 0.5) * 2 : 0, matchFwd: okm ? clamp(d * v.fwd / 2, -1, 1) : 0,
    volPct: c.atrPct - 0.5, asia: c.session === "asia" ? 1 : 0, london: c.session === "london" ? 1 : 0, ny: c.session === "ny" ? 1 : 0,
  };
}
const sigmoid = z => 1 / (1 + Math.exp(-z));
function modelP(model, f) {
  let z = model.bias; const parts = [];
  for (const [k, w, mu, sdv] of model.weights) { const q = ((f[k] || 0) - mu) / sdv * w; z += q; parts.push({ k, w, pts: q }); }
  return { p: sigmoid(z), parts };
}

/* ------------------------------------------------------------------ one chart, end to end (the panel and test/evaluate.mjs both run this) */
function decide(a, c, votes, model) {
  const x = { ctx: c, votes, hsum: a.hsum, htfN: Math.max(1, a.htf.length), locPts: a.locPts, score: a.score, rsi: a.rsi, macdDir: a.macdDir };
  if (!model) return { side: "NO TRADE", reason: "This engine has no tested call model." };
  if (model.edge === false) {   // measured: nothing beat a coin flip on unseen charts, so no call is made (the lean is still shown)
    const lean = votes.n >= 8 ? (votes.pLong >= votes.pShort ? "LONG" : "SHORT") : sgn(a.hsum) >= 0 ? "LONG" : "SHORT";
    return { side: "NO TRADE", lean, agree: lean === "LONG" ? votes.pLong : votes.pShort, noEdge: true,
      reason: `No call. Tested on ${model.test.charts.toLocaleString("en-US")} unseen charts, no factor and no pattern beat a coin flip at hitting TP1 before the stop (coin flip ${(model.test.coin * 100).toFixed(1)}%, v1's calls ${(model.test.v1 * 100).toFixed(1)}%).` };
  }
  const L = modelP(model, modelFeatures(x, "LONG")), S = modelP(model, modelFeatures(x, "SHORT"));
  const side = L.p >= S.p ? "LONG" : "SHORT", best = side === "LONG" ? L : S, d = side === "LONG" ? 1 : -1, g = model.gate || {}, why = [];
  const agree = d > 0 ? votes.pLong : votes.pShort;
  if (best.p < g.p) why.push(`the tested odds for a ${side.toLowerCase()} are ${Math.round(best.p * 100)}%, a call needs ${Math.round(g.p * 100)}%`);
  if (g.trend && sgn(a.hsum) !== d) why.push(`the higher timeframes do not point ${d > 0 ? "up" : "down"}`);
  if (g.minMatches && votes.n < g.minMatches) why.push(`only ${votes.n} past charts align with yours (needs ${g.minMatches})`);
  if (g.agree && agree < g.agree) why.push(`only ${Math.round(agree * 100)}% of the aligned charts hit a ${side.toLowerCase()} target first (needs ${Math.round(g.agree * 100)}%)`);
  const base = { pL: L.p, pS: S.p, p: best.p, lean: side, parts: best.parts, agree };
  if (why.length) return { ...base, side: "NO TRADE", reason: why[0].charAt(0).toUpperCase() + why[0].slice(1) + "." };
  return { ...base, ...levelsFor(side, a.lx) };
}
/* bars: the candles up to his selection's end (the forming one last when live); closed: only finished candles.
   sel: how many of the last closed candles he selected. */
function evaluateChart({ bars, closed, tf, htf, ix, selN = 60, instrument = {}, now, model = MODEL }) {
  const analysis = analyze({ bars, tf, htf, now, instrument });
  const ctxA = context(closed, tf, analysis);
  const N = clamp(Math.min(selN, closed.length - 20), 20, 200), sel = closed.slice(-N);
  const rLong = levelsFor("LONG", analysis.lx).risk / analysis.atr, rShort = levelsFor("SHORT", analysis.lx).risk / analysis.atr;
  let found = { matches: [], scanned: 0 }, votes = { n: 0, pLong: .5, pShort: .5, fwd: 0 };
  if (ix) { found = alignMatches(ix, sel, { tq: sel[sel.length - 1].t }); votes = matchVotes(ix, found, N, rLong, rShort); }
  analysis.call = decide(analysis, ctxA, votes, model);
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
  for (const [re, y, kind, name] of FUT) if (re.test(s)) return [{ src: "yahoo", id: y, name, kind, short: y.replace("=F", "") }];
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
    return { bars: j.map(c => ({ t: c.t, o: +c.o, h: +c.h, l: +c.l, c: +c.c, v: +c.v })), label: "Hyperliquid " + spec.id };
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
  const t = u.startsWith("m") && u !== "m" ? `${n}m` : u === "m" ? (m[2] === "M" ? "1w" : `${n}m`) : u === "h" ? `${n}h` : u === "d" ? `${n}d` : u === "w" ? "1w" : null;
  return t;
}
function snapTf(tf) {
  if (TF_MS[tf]) return tf;
  const ms = { m: 6e4, h: 36e5, d: 864e5, w: 6048e5 }, m = String(tf || "").match(/^(\d+)([mhdw])$/);
  if (!m) return "15m";
  const want = +m[1] * ms[m[2]]; let best = "15m", bd = Infinity;
  for (const [k, v] of Object.entries(TF_MS)) { const d = Math.abs(Math.log(v / want)); if (d < bd) { bd = d; best = k; } }
  return best;
}
function fromPage(p) {
  const url = new URL(p.url), host = url.hostname, path = decodeURIComponent(url.pathname), out = { venue: "page", symbol: null, tf: null };
  const tfs = (p.hints || []).map(h => h.tf).filter(Boolean);
  const tvOk = p.tv && p.tv.symbol && !p.tv.error;
  if (tvOk && /tradingview\.com$/.test(host)) {   // TradingView's own chart object: exact symbol and timeframe
    out.venue = "tradingview"; out.symbol = p.tv.symbol; out.tf = normTf(p.tv.resolution);
  } else if (/tradingview\.com$/.test(host)) {
    out.venue = "tradingview";
    out.symbol = url.searchParams.get("symbol") || (p.hints || []).map(h => h.symbol).find(Boolean) || (p.title || "").split(/\s/)[0];
    out.tf = normTf(url.searchParams.get("interval")) || normTf(tfs[0]);
  } else if (/hyperliquid\.xyz$/.test(host)) {
    out.venue = "hyperliquid"; const m = path.match(/\/trade\/([^/?#]+)/); out.symbol = m ? m[1] : "BTC"; out.tf = normTf(tfs[0]);
  } else if (/gmgn\.ai$/.test(host)) {
    out.venue = "gmgn"; const m = path.match(/\/token\/(?:[a-z]+_)?([1-9A-HJ-NP-Za-km-z]{32,44})/); out.symbol = m ? m[1] : null; out.tf = normTf(tfs[0]);
  } else if (/binance\.com$/.test(host)) {
    out.venue = "binance"; const m = path.match(/\/(?:trade|futures)\/([A-Z0-9_]+)/i); out.symbol = m ? m[1] : null; out.tf = normTf(tfs[0]);
  } else if (/kraken\.com$/.test(host)) {
    // Kraken Pro spot: /app/trade/btc-usd. Kraken Prop: /prop/account/<id>/trade/<market>, title "26,018 | XYZ100 Kraken Prop".
    // Prop indices and commodities (XYZ100, S&P500, GOLD, SILVER, CL...) are priced from Hyperliquid's xyz markets (Kraken support, "xyz100").
    const prop = /\/prop\//.test(path) || /Kraken Prop/i.test(p.title || "");
    out.venue = prop ? "kraken-prop" : "kraken"; const m = path.match(/\/trade\/([^/?#]+)/i); out.symbol = m ? m[1] : null; out.tf = normTf(tfs[0]);
    const tm = String(p.title || "").match(/\|\s*([A-Za-z0-9&.\/ -]+?)\s+Kraken Prop/i);
    if (!out.symbol && tm) out.symbol = tm[1];
  } else if (/dexscreener\.com$/.test(host)) {
    out.venue = "dexscreener"; const m = path.match(/\/solana\/([1-9A-HJ-NP-Za-km-z]{32,44})/); out.symbol = m ? m[1] : null;
  }
  if (tvOk && !out.tf) out.tf = normTf(p.tv.resolution);
  if (!out.symbol) {
    // NinjaTrader web and anything else: scan the title for a known instrument
    if (/ninjatrader/.test(host)) out.venue = "ninjatrader";
    const words = String(p.title || "").split(/[\s|,·()\-–]+/);
    for (const w of words) { const c = clean(w); if (FUT.some(([re]) => re.test(c)) || /^(BTC|ETH|SOL|XRP|DOGE|BNB)(USDT?|USD)?$/.test(c)) { out.symbol = w; break; } }
  }
  out.tf = out.tf ? snapTf(out.tf) : null;
  return out;
}

/* ------------------------------------------------------------------ formatting */
function fmt(x) {
  if (x == null || !isFinite(x)) return "–"; const a = Math.abs(x);
  const d = a >= 100 ? 2 : a >= 1 ? 4 : a >= 0.01 ? 5 : 8;
  return x.toLocaleString("en-US", { minimumFractionDigits: a >= 1000 ? 2 : Math.min(d, 2), maximumFractionDigits: d });
}
const athens = (t, withDate) => new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", hour: "2-digit", minute: "2-digit", ...(withDate ? { day: "numeric", month: "short" } : {}) }).format(new Date(t));
const athensDay = t => new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", day: "numeric", month: "short", year: "numeric" }).format(new Date(t));
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const sleep = ms => new Promise(r => setTimeout(r, ms));

/* ------------------------------------------------------------------ the selection: screen rectangle -> time range */
function mapSelection(tv, sel) {
  if (!sel || sel.whole) return { mode: "whole" };
  if (tv && tv.range && tv.pane && tv.pane.width > 0) {
    // TradingView spaces candles evenly and skips closed hours, so x maps to a candle slot, not to clock time (see slotTimes)
    const f = x => clamp((x - tv.pane.left) / tv.pane.width, 0, 1);
    const out = { mode: "mapped", f0: f(sel.x), f1: f(sel.x + sel.w), from: tv.range.from * 1000, to: tv.range.to * 1000 };
    if (tv.price && tv.pane.height > 0) { const g = y => tv.price.to - (y - tv.pane.top) / tv.pane.height * (tv.price.to - tv.price.from); out.price = { top: g(sel.y), bottom: g(sel.y + sel.h) }; }
    return out;
  }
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
  const margin = Math.max(0, Math.round((sm.to - vis[vis.length - 1].t) / TF_MS[tf]));   // empty space right of the last candle
  const slots = vis.length + margin, pick = fr => { const k = Math.floor(fr * slots); return k >= vis.length ? Infinity : vis[clamp(k, 0, vis.length - 1)].t; };
  return { t0: pick(sm.f0), t1: pick(sm.f1) };
}

/* ------------------------------------------------------------------ drawings */
function candlesSVG(bars, split, W, H, opts = {}) {
  if (!bars.length) return "";
  const lo = Math.min(...bars.map(b => b.l)), hi = Math.max(...bars.map(b => b.h)), pad = 4;
  const X = i => pad + (i + 0.5) * (W - 2 * pad) / bars.length, Y = v => pad + (hi - v) / (hi - lo || 1) * (H - 2 * pad), bw = Math.max(1, (W - 2 * pad) / bars.length * 0.62);
  const after = split >= 0 ? bars.slice(split + 1) : [], up = after.length ? after[after.length - 1].c >= bars[split].c : true;
  const fade = up ? "rgba(31,174,91,.42)" : "rgba(229,72,77,.42)";
  let s = split >= 0 ? `<rect x="${X(split) + bw}" y="0" width="${W - X(split) - bw}" height="${H}" fill="${up ? "rgba(31,174,91,.07)" : "rgba(229,72,77,.07)"}"/><line x1="${X(split) + bw / 2 + 1}" x2="${X(split) + bw / 2 + 1}" y1="2" y2="${H - 2}" stroke="rgba(0,0,0,.25)" stroke-dasharray="2 2"/>` : "";
  bars.forEach((b, i) => {
    const late = split >= 0 && i > split, col = late ? fade : b.c >= b.o ? "#1fae5b" : "#e5484d";
    s += `<line x1="${X(i)}" x2="${X(i)}" y1="${Y(b.h)}" y2="${Y(b.l)}" stroke="${col}" stroke-width="${opts.big ? 1.2 : .8}"/><rect x="${X(i) - bw / 2}" y="${Math.min(Y(b.o), Y(b.c))}" width="${bw}" height="${Math.max(.8, Math.abs(Y(b.o) - Y(b.c)))}" fill="${col}" rx=".4"/>`;
  });
  return `<svg width="100%" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${s}</svg>`;
}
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
.glass{background:linear-gradient(180deg,rgba(255,255,255,.8),rgba(255,255,255,.68));border-radius:20px;box-shadow:inset 0 1px 0 rgba(255,255,255,.9),inset 0 -1px 0 rgba(255,255,255,.35),0 1px 2px rgba(0,0,0,.05),0 10px 30px rgba(0,0,0,.08);border:.5px solid rgba(255,255,255,.55)}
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
.m.sk{background:linear-gradient(90deg,rgba(255,255,255,.35),rgba(255,255,255,.7),rgba(255,255,255,.35));background-size:200% 100%;animation:shim 1.2s linear infinite}
@keyframes shim{to{background-position:-200% 0}}
.pop{animation:pop .6s var(--spring) both}@keyframes pop{from{opacity:0;transform:scale(.86) translateY(8px)}to{opacity:1;transform:none}}
.in{animation:in .7s var(--spring) both}@keyframes in{from{opacity:0;transform:translateY(12px) scale(.985)}to{opacity:1;transform:none}}
.proj .draw{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 1.4s cubic-bezier(.45,0,.55,1) .25s forwards}
@keyframes draw{to{stroke-dashoffset:0}}
.proj .band{opacity:0;animation:fade .9s ease .9s forwards}.lvl{opacity:0;animation:fade .5s ease forwards}
@keyframes fade{to{opacity:1}}
.modal{position:fixed;inset:0;background:rgba(240,240,245,.35);backdrop-filter:blur(10px);display:grid;place-items:center;z-index:9;animation:fade .25s ease forwards;opacity:0}
.modal .box{width:calc(100% - 24px);padding:14px;animation:pop .5s var(--spring) both}
.upd{display:block;text-align:center;background:var(--blue);color:#fff;border-radius:12px;padding:8px;font-weight:600;text-decoration:none;margin-bottom:10px}
`;

function mount(ctx) {
  const doc = ctx.document || document, root = doc.getElementById("app");
  const st = doc.createElement("style"); st.textContent = CSS; doc.head.appendChild(st);
  const page = fromPage(ctx.page);
  const state = { text: page.symbol || "", venue: page.venue, tf: page.tf || "15m", tfGuessed: !page.tf, busy: false, last: null, sm: mapSelection(ctx.page.tv, ctx.sel) };
  const shellNote = ctx.update && ctx.update.shell > ctx.shell.build ? `<a class="upd" href="${esc(ctx.update.zip)}" target="_blank">New chartread build ${ctx.update.shell}: download</a>` : "";
  root.innerHTML = `<div class="wrap">
   <div class="top glass"><div class="logo"><svg width="16" height="16" viewBox="0 0 16 16"><path d="M2 12 L6 7 L9 9.5 L14 3" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="14" cy="3" r="1.7" fill="#30d158"/></svg></div>
   <div class="brand">chartread<small>build ${ctx.shell.build} · engine ${ENGINE_BUILD}</small></div><button class="x" title="Close (Esc)">✕</button></div>
   ${shellNote}
   <div class="shot">${ctx.shot ? `<img src="${ctx.shot}">` : ""}<div class="cropw"></div><span class="tag">Captured ${athens(ctx.shotAt || Date.now())} Athens</span></div>
   <div class="ctl glass"><form class="search"><input placeholder="Symbol: NQ, GOLD, BTC, SOL or a mint" value="${esc(state.text)}" spellcheck="false"></form>
   <div class="seg">${["5m", "15m", "1h", "4h", "1d"].map(t => `<button data-tf="${t}">${t === "1d" ? "1D" : t}</button>`).join("")}</div></div>
   <div id="out"></div>
   <div class="foot glass">read, not advice · build ${ctx.shell.build} · engine ${ENGINE_BUILD}</div></div>`;
  const out = root.querySelector("#out"), input = root.querySelector("input");
  root.querySelector(".x").onclick = () => ctx.rpc("close");
  doc.addEventListener("keydown", e => { if (e.key === "Escape") { const m = doc.querySelector(".modal"); if (m) m.remove(); else ctx.rpc("close"); } });
  const segs = [...root.querySelectorAll(".seg button")];
  const paintSeg = () => segs.forEach(b => b.classList.toggle("on", b.dataset.tf === state.tf));
  segs.forEach(b => b.onclick = () => { state.tf = b.dataset.tf; state.tfGuessed = false; state.sm = { mode: "whole" }; paintSeg(); run(); });
  root.querySelector("form").onsubmit = e => { e.preventDefault(); state.text = input.value.trim(); state.venue = "typed"; state.sm = { mode: "whole" }; run(); };
  paintSeg();
  const api = { state, run, get last() { return state.last; } };
  root.__chartread = api; (ctx.window || window).__chartread = api;
  run();

  async function run() {
    if (!state.text) { out.innerHTML = `<div class="card glass">Type a symbol above to read its chart.</div>`; state.last = { empty: true }; return; }
    const my = Symbol(); state.token = my; state.last = null;
    out.innerHTML = `<div class="card glass in"><div class="search-anim"><div class="scan"></div><span class="msg">Reading ${esc(state.text)} ${state.tf} from live candles…</span></div>
      <div class="matches">${Array.from({ length: 6 }, () => `<div class="m sk"></div>`).join("")}</div></div>`;
    const msg = out.querySelector(".msg");
    try {
      const res = await read(ctx, state, n => { msg.textContent = `Sliding your ${n} candles over every past chart in the memory…`; });
      if (state.token !== my) return;
      const ms = res.found.matches.slice(0, 6), tiles = [...out.querySelectorAll(".m")];
      msg.textContent = ms.length ? `Laying the closest past charts over yours…` : `No past chart lines up with yours at 90% or better.`;
      for (let k = 0; k < tiles.length; k++) {
        const m = ms[k], tile = tiles[k]; if (!m) { tile.remove(); continue; }
        await sleep(150); if (state.token !== my) return;
        tile.className = "m pop"; tile.innerHTML = matchTile(res, m); tile.onclick = () => showMatch(res, m);
      }
      msg.textContent = ms.length ? `${res.votes.n} past charts line up with your ${res.N} candles (90%+). The closest ${ms.length}, laid over yours:` : msg.textContent;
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
  function matchTile(res, m) {
    const s = m.series, mb = memBars(res.ix, m.s, res.N);
    return overlaySVG(res.sel, mb, 180, 64) + `<div class="l"><b>${esc(s.label)} ${s.tf}</b> · ${athensDay(m.tEnd)}<br><b>${Math.round(m.corr * 100)}%</b> aligned · ${outcomeWord(m, res.analysis.call.lean || res.analysis.call.side)}</div>`;
  }
  function showMatch(res, m) {
    const s = m.series, mb = memBars(res.ix, m.s, res.N), md = doc.createElement("div"); md.className = "modal";
    md.innerHTML = `<div class="box glass"><h3>${esc(s.label)} ${s.tf} · ${athensDay(m.tEnd)} · ${Math.round(m.corr * 100)}% aligned</h3>${overlaySVG(res.sel, mb, 380, 210, { big: true })}
      <div class="small">Your ${res.N} candles underneath; the blue line and band are this past chart's closes and high-low range, laid on the same scale.
      Close-path correlation ${m.corr.toFixed(3)}. After it: long ${m.out.long > 0 ? "hit TP1 first" : m.out.long < 0 ? "hit the stop first" : "neither"}, short ${m.out.short > 0 ? "hit TP1 first" : m.out.short < 0 ? "hit the stop first" : "neither"} (same stop distance in ATR as your call).</div>
      <div class="small" style="text-align:center;margin-top:10px">tap anywhere to close</div></div>`;
    md.onclick = () => md.remove(); doc.body.appendChild(md);
  }

  function render(r) {
    const a = r.analysis, c = a.call, v = r.votes, M = MODEL;
    const col = v => v > 0.05 ? "pos" : v < -0.05 ? "neg" : "zero";
    const bar = (pts, max) => { const w = Math.min(50, Math.abs(pts) / max * 50); return `<div class="bar"><i style="left:${pts >= 0 ? 50 : 50 - w}%;width:${w}%;background:${pts >= 0 ? "var(--green)" : "var(--red)"}"></i></div>`; };
    root.querySelector(".cropw").innerHTML = cropLinesSVG(r.sm, c);
    const past = !r.live, T = M && M.test;
    const tested = T ? `Tested on unseen history (newest 20%): calls like this hit TP1 before the stop <b>${(T.hit * 100).toFixed(1)}%</b> of ${T.calls.toLocaleString("en-US")} times, ${T.ev >= 0 ? "+" : ""}${T.ev.toFixed(2)}R each (coin flip ${(T.coin * 100).toFixed(1)}%, always long ${(T.long * 100).toFixed(1)}%).` : "";
    const callHTML = c.side === "NO TRADE"
      ? `<div class="call none in"><div class="side">NO TRADE</div><div class="why">${esc(c.reason)}</div>${c.p != null ? `<div class="why" style="opacity:.85;margin-top:6px">Leaning ${c.lean.toLowerCase()}: ${Math.round(c.p * 100)}% tested odds. Charts pass only ${T ? (T.rate * 100).toFixed(1) + "% of the time" : "rarely"}.</div>` : c.noEdge && v.n >= 8 ? `<div class="why" style="opacity:.85;margin-top:6px">Lean only: ${Math.round(c.agree * 100)}% of ${v.n} aligned past charts went ${c.lean === "LONG" ? "up to a long TP1" : "down to a short TP1"} first.</div>` : ""}</div>`
      : `<div class="call ${c.side === "LONG" ? "long" : "short"} in"><div class="side">${c.side}${past ? `<span style="font-size:14px;font-weight:600;opacity:.9"> · back-test</span>` : ""}</div>
         <div class="why">${past ? `What it would have called at ${athens(a.lastBarT, true)} Athens. Result: <b>${r.backtest === "tp" ? "hit TP1" : r.backtest === "sl" ? "hit the stop" : r.backtest === "missed" ? "entry never filled" : "still open"}</b>.` : `${Math.round(c.p * 100)}% tested odds of TP1 before the stop · ${Math.round(c.agree * 100)}% of ${v.n} aligned past charts agree.`}</div>
         <div class="grid"><div><small>Entry</small><b>${fmt(c.entry)}</b><i>${esc(c.entryNote)}</i></div><div><small>Stop loss</small><b>${fmt(c.stop)}</b><i>${esc(c.stopNote)}</i></div>
         <div><small>TP1 · 1R</small><b>${fmt(c.tp1)}</b><i>${fmt(c.risk)} away</i></div><div><small>TP2 · ${esc(c.tp2Note)}</small><b>${fmt(c.tp2)}</b><i>R:R ${c.rr.toFixed(1)}</i></div>
         ${c.dollar ? `<div style="grid-column:1/3"><small>Risk per ${c.dollar.per}</small><b>$${c.dollar.usd.toFixed(0)}</b><i>${c.dollar.rate} · ${fmt(c.risk)} points to the stop</i></div>` : ""}</div>
         ${tested ? `<div class="why" style="margin-top:10px;font-size:12px">${tested}</div>` : ""}</div>`;
    const rec = r.record;
    // the call's own factors: each one's measured weight, and what it adds for this chart (toward the side it leans)
    const parts = (c.parts || []).filter(p => p.w !== 0).sort((x, y) => Math.abs(y.pts) - Math.abs(x.pts));
    const NAMES = { htf: "Higher timeframes", trend: "Structure (HH/HL)", bos: "Break of structure", choch: "Change of character", prevDay: "Prior day high/low", dayOpen: "Day open", vwap: "VWAP",
      levels: "Swing support/resistance", sweep: "Range sweep (CRT)", failed: "Failed breakout", score: "Indicator score", rsi: "RSI", macd: "MACD", match: "Aligned past charts", matchFwd: "Aligned charts' move",
      volPct: "Volatility (ATR percentile)", asia: "Asia session", london: "London session", ny: "New York session" };
    const liftHTML = M && M.lift ? `<div class="card glass in"><h3>Measured on unseen charts: TP1 before the stop</h3>
       <div class="small" style="margin:0 0 6px">When each factor favours the trade vs when it is against it (${M.test.charts.toLocaleString("en-US")} charts, newest 20% of each market). Coin flip ${(M.test.coin * 100).toFixed(1)}%.</div>
       ${Object.entries(M.lift).filter(([, v]) => v[0] != null && v[1] != null).sort((x, y) => Math.abs(y[1][0] - y[1][1]) - Math.abs(x[1][0] - x[1][1])).map(([k, v]) => `<div class="lv"><span>${esc(NAMES[k] || k)}</span><span><b class="${v[0] - v[1] > 0.02 ? "pos" : v[0] - v[1] < -0.02 ? "neg" : ""}">${(v[0] * 100).toFixed(1)}%</b> with · ${(v[1] * 100).toFixed(1)}% against</span></div>`).join("")}
       <div class="small">No row moves the hit rate enough to trade on, so chartread makes no call. It will call again only when a factor beats chance on unseen data.</div></div>` : "";
    const modelHTML = M && M.edge !== false ? `<div class="card glass in"><h3>The call: measured factors (toward ${esc((c.lean || c.side).toLowerCase())})</h3>
       ${parts.map(p => `<div class="f"><div><div class="n">${esc(NAMES[p.k] || p.k)}</div><div class="t">weight ${p.w >= 0 ? "+" : ""}${p.w.toFixed(2)} per spread, learned on old data</div></div>${bar(p.pts, 0.5)}<div class="pts ${col(p.pts)}">${p.pts > 0 ? "+" : ""}${p.pts.toFixed(2)}</div></div>`).join("")}
       <div class="small">Only factors that raised the hit rate on held-out history are kept${M.dropped && M.dropped.length ? ` (dropped: ${esc(M.dropped.map(k => NAMES[k] || k).join(", "))})` : ""}. Odds ${Math.round((c.p || 0) * 100)}% = sum of these on the log-odds scale.</div></div>` : "";
    const ctxc = r.ctx;
    const lvHTML = `<div class="card glass in"><h3>Levels</h3>
       ${ctxc.pdh ? `<div class="lv"><span>Prior day high / low</span><span>${fmt(ctxc.pdh)} / ${fmt(ctxc.pdl)}</span></div><div class="lv"><span>Day open · VWAP</span><span>${fmt(ctxc.dayOpen)} · ${fmt(ctxc.vwap)}</span></div>` : ""}
       ${ctxc.range ? `<div class="lv"><span>Previous ${ctxc.range.tf} range</span><span>${fmt(ctxc.range.hi)} / ${fmt(ctxc.range.lo)}${ctxc.sweep ? ` · <b class="${ctxc.sweep > 0 ? "pos" : "neg"}">swept ${ctxc.sweep > 0 ? "low" : "high"}, back inside</b>` : ""}</span></div>` : ""}
       ${a.resistance.map(x => `<div class="lv"><span>Resistance ${fmt(x)}</span><span>+${((x / a.price - 1) * 100).toFixed(2)}% · ${r1((x - a.price) / a.atr)} ATR</span></div>`).join("")}
       ${a.support.map(x => `<div class="lv"><span>Support ${fmt(x)}</span><span>${((x / a.price - 1) * 100).toFixed(2)}% · ${r1((a.price - x) / a.atr)} ATR</span></div>`).join("")}
       <div class="lv"><span>Volatility</span><span>ATR at the ${Math.round(ctxc.atrPct * 100)}th percentile · ${ctxc.session} session</span></div></div>`;
    const sel = r.selection;
    const selHTML = sel ? `<div class="card glass in"><h3>Your selection${r.sm.mode === "estimated" ? " (time range estimated)" : r.sm.mode === "whole" ? " (whole screen: last 100 candles)" : ""}</h3>
       <div class="lv"><span>${sel.n} candles</span><span>${athens(sel.t0, true)} → ${athens(sel.t1, true)} Athens</span></div>
       <div class="lv"><span>Move</span><span class="${col(sel.change)}">${sel.change >= 0 ? "+" : ""}${sel.change.toFixed(2)}%</span></div>
       <div class="lv"><span>High / low</span><span>${fmt(sel.hi)} / ${fmt(sel.lo)} · ${r1(sel.rangeAtr)} ATR</span></div></div>` : "";
    const memHTML = `<div class="card glass in"><h3>Aligned past charts</h3><div style="font-size:13.5px;line-height:1.45">${v.n ? `<b>${v.n}</b> past charts line up with your ${r.N} candles at 90%+ correlation (searched ${r.found.scanned.toLocaleString("en-US")} positions). After them, a long hit TP1 first <b>${Math.round(v.pLong * 100)}%</b>, a short <b>${Math.round(v.pShort * 100)}%</b> (stop at your call's distance).` : `No past chart lines up with your ${r.N} candles at 90% or better, so the call has no pattern evidence.`}</div></div>`;
    const html = `
     ${past ? `<div class="warn in">You selected an older part of the chart, so this is the read <b>as of ${athens(a.lastBarT, true)} Athens</b>, compared with what really happened after. It is not logged in your calls.</div>` : ""}
     ${r.stale ? `<div class="warn in">Candles are stale: the feed stops at ${athens(r.stale.since, true)} Athens${r.stale.live ? `, live price ${fmt(r.stale.live)}` : ""}. The read below is of the last candles the source has.</div>` : ""}
     <div class="meta glass in"><b>${esc(r.name)}</b> · ${fmt(a.price)} · ${r.tf}${state.tfGuessed ? " (timeframe not on the page: tap to change)" : ""}<br>Data: ${esc(r.label)} · last candle ${athens(a.lastBarT, true)} Athens</div>
     <div class="card glass in"><div class="gauge">${gaugeSVG(a.score)}<div class="big ${a.score >= 60 ? "pos" : a.score <= 40 ? "neg" : "zero"}">${a.score}</div><div class="lbl">${a.label} ${a.score}</div></div>
       <div class="sum">${a.summary.map(s => `<p>${esc(s)}</p>`).join("")}</div></div>
     ${callHTML}
     <div class="rec glass">${rec.graded ? `Your calls: <b>${rec.tp} of ${rec.graded}</b> hit TP` : "Your calls: none graded yet"}${rec.open ? ` · ${rec.open} still open` : ""}.</div>
     ${modelHTML}${liftHTML}
     ${memHTML}
     <div class="card glass in"><h3>Indicator score: each factor's points (50 = neutral)</h3>${a.factors.map(f => `<div class="f"><div><div class="n">${esc(f.name)}</div><div class="t">${esc(f.text)}</div></div>${bar(f.pts, f.max)}<div class="pts ${col(f.pts)}">${f.pts > 0 ? "+" : ""}${f.pts}</div></div>`).join("")}
       <div class="small">50 + ${a.factors.reduce((s, f) => s + f.pts, 0).toFixed(1)} points = ${a.score}.</div></div>
     ${selHTML}
     <div class="card glass in"><h3>Timeframes</h3><div class="chips"><span class="chip ${a.structure.trend === "up" ? "up" : a.structure.trend === "down" ? "down" : ""}">${r.tf} ${a.structure.trend === "up" ? "▲ up" : a.structure.trend === "down" ? "▼ down" : "◆ range"}</span>${a.htf.map(h => `<span class="chip ${h.dir > 0 ? "up" : h.dir < 0 ? "down" : ""}">${h.tf} ${h.dir > 0 ? "▲ up" : h.dir < 0 ? "▼ down" : "◆ sideways"}</span>`).join("")}</div></div>
     ${lvHTML}
     <div class="card glass in"><h3>Candles</h3>${a.patterns.length ? a.patterns.map(p => `<div class="pat"><b class="${col(p.bias)}">${esc(p.name)}</b><div>${esc(p.text)}</div></div>`).join("") : `<div class="small" style="margin:0">Nothing notable on the last three candles.</div>`}</div>`;
    const holder = doc.createElement("div"); holder.innerHTML = html;
    [...holder.children].forEach((el, k) => { el.style.animationDelay = (k * 0.06) + "s"; out.appendChild(el); });
    requestAnimationFrame(() => requestAnimationFrame(() => { const nd = out.querySelector(".needle"); if (nd) nd.style.transform = `rotate(${nd.dataset.rot}deg)`; }));
  }
}

/* memory v2: bundled with shell build 2+; older installs (v1 memory inside) download it once from the chartread worker */
const MEM_BASE = "https://chartread.gardenbuddystore.workers.dev";
let memCache = null;
async function loadMem(ctx) {
  if (ctx.mem && ctx.mem.meta && ctx.mem.meta.v === 2) return ctx.mem;
  if (!memCache) memCache = (async () => {
    const v = await (await fetch(MEM_BASE + "/version.json?ts=" + Date.now(), { cache: "no-store" })).json();
    const base = MEM_BASE + (v.mem || "/mem2/");
    const [bin, meta] = await Promise.all([fetch(base + "mem.bin").then(r => { if (!r.ok) throw new Error("memory " + r.status); return r.arrayBuffer(); }), fetch(base + "mem.json").then(r => r.json())]);
    return { bin, meta };
  })().catch(e => { memCache = null; throw e; });
  return memCache;
}

async function read(ctx, state, onSearch) {
  const tf = state.tf, specs = candidates(state.text, state.venue === "typed" ? "" : state.venue);
  let spec, main, errs = [];
  for (const s of specs) { try { main = await fetchBars(ctx.rpc, s, tf, 1000); spec = s; break; } catch (e) { errs.push(e.message); } }
  if (!main) throw new Error(`Could not find candles for "${state.text}". ${errs[0] || ""}`);
  if (main.bars.length < 120) throw new Error(`Only ${main.bars.length} candles for ${spec.name} on ${tf}: too few to read.`);
  const bars = main.bars, sm = state.sm || { mode: "whole" };
  // where his rectangle ends decides "now": the live edge, or an older moment he wants to study
  let endIdx = bars.length - 1, startIdx;
  const st = sm.mode === "mapped" ? slotTimes(sm, bars, tf) : null;
  if (sm.mode === "mapped" && st) {
    sm.t0 = st.t0; sm.t1 = st.t1;
    while (endIdx > 0 && bars[endIdx].t > sm.t1) endIdx--;
    startIdx = bars.findIndex(b => b.t >= sm.t0); if (startIdx < 0 || startIdx > endIdx) startIdx = Math.max(0, endIdx - 20);
  } else if (sm.mode === "estimated" || sm.mode === "mapped") startIdx = Math.max(0, endIdx - clamp(Math.round(100 * (sm.frac || (sm.f1 - sm.f0))), 20, 150) + 1);
  else startIdx = Math.max(0, endIdx - 99);
  if (endIdx < 230) throw new Error("Your selection is older than the candles this source gives. Select a more recent part of the chart.");
  const live = endIdx >= bars.length - 3;
  const used = live ? bars : bars.slice(0, endIdx + 1), after = live ? [] : bars.slice(endIdx + 1, endIdx + 21);
  const asOf = live ? Date.now() : used[used.length - 1].t + TF_MS[tf];
  if (live && !main.stale && spec.src !== "yahoo" && Date.now() - bars[bars.length - 1].t > Math.max(3 * TF_MS[tf], 2 * 36e5))
    main.stale = { since: bars[bars.length - 1].t, live: null, liveAt: Date.now() };
  if (!live) main.stale = null;
  const htfTfs = [...new Set(HTF[tf] || [])].filter(t => t !== tf);
  const htf = await Promise.all(htfTfs.map(t => fetchBars(ctx.rpc, { ...spec }, t, 500).then(x => ({ tf: t, bars: x.bars.filter(b => b.t + TF_MS[t] <= asOf || live) })).catch(() => ({ tf: t, bars: null }))));
  const closedUsed = closedBars(used, tf, asOf);
  // his selection, exactly: the closed candles inside the rectangle (TradingView time mapping, else the last N visible bars)
  const selN = clamp(closedUsed.length - Math.min(startIdx, closedUsed.length - 20), 20, 200);
  if (onSearch) onSearch(selN);
  await sleep(30);
  let mem = null, memErr = null;
  try { mem = await loadMem(ctx); } catch (e) { memErr = "Pattern memory did not load: " + e.message; }
  const ix = mem ? memIndex(mem) : null;
  const instrument = { prop: spec.prop, kind: spec.kind || (/^(NQ|MNQ|XYZ100)/.test(clean(state.text)) ? "nq" : /^(GC|MGC|XAU|GOLD)/.test(clean(state.text)) ? "gold" : "") };
  const ev = evaluateChart({ bars: used, closed: closedUsed, tf, htf, ix, selN, instrument, now: asOf });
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
    calls.push({ key, spec: { src: spec.src, id: spec.id, name: spec.name, pool: spec.pool, prop: spec.prop, kind: spec.kind }, name, tf, side: cl.side, entry: cl.entry, entryNote: cl.entryNote, stop: cl.stop, tp1: cl.tp1, tp2: cl.tp2, score: analysis.score, p: cl.p, t: analysis.lastBarT + TF_MS[tf], made: Date.now(), result: "open" });
  }
  calls = calls.slice(-300);
  await ctx.rpc("set", { key: "calls", value: calls }).catch(() => {});
  return { analysis, ctx: ev.ctx, found: ev.found, votes: ev.votes, sel: ev.sel, N: ev.N, ix, memErr, spec, name, tf, label: main.label, stale: main.stale, record: record(calls), live, used, after, selection, sm, backtest };
}

const API = { ENGINE_BUILD, ema, emaFrom, atr, rsi, macd, pivots, structure, candles, analyze, makeCall, levelsFor, gradeCall, record,
  memIndex, alignMatches, memBars, matchOutcome, matchVotes, context, modelFeatures, modelP, decide, evaluateChart, MODEL, HTF,
  mapSelection, slotTimes, selectionStats, candlesSVG, overlaySVG, candidates, fetchBars, fromPage, normTf, snapTf, aggregate, fmt, mount, read, TF_MS };
root.ChartRead = API;
if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);
