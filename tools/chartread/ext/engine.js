/* chartread engine: the whole read (data, indicators, score, call, pattern memory) and the panel UI.
   Runs inside the sandboxed panel page. The bundled copy is the fallback; a newer copy published on the
   chartread worker replaces it at the next read (version.json), so fixes land without a re-install.
   Pure functions are exported for the Node tests (test/*.test.mjs). */
(function (root) {
"use strict";
const ENGINE_BUILD = 1;

/* ------------------------------------------------------------------ indicators (mirror memory/build.py) */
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
const LAGS = [1, 2, 3, 5, 8, 13, 21, 34];
/* the 25 raw shape features of the window ending at bar i (scale-free: ATR units) */
function shapeVector(bars, i, pre) {
  const o = bars.map(b => b.o), h = bars.map(b => b.h), l = bars.map(b => b.l), c = bars.map(b => b.c), v = bars.map(b => b.v);
  const P = pre || { A: atr(h, l, c), e20: ema(c, 20), e50: ema(c, 50), e200: ema(c, 200), R: rsi(c), M: macd(c).hist };
  const A = P.A[i], f = [];
  for (const k of LAGS) f.push((c[i] - c[i - k]) / A);
  let lo = Infinity, hi = -Infinity; for (let j = i - 49; j <= i; j++) { lo = Math.min(lo, l[j]); hi = Math.max(hi, h[j]); }
  f.push(hi - lo > 0 ? (c[i] - lo) / (hi - lo) : 0.5);
  f.push((c[i] - P.e20[i]) / A, (c[i] - P.e50[i]) / A, (c[i] - P.e200[i]) / A, (P.e20[i] - P.e20[i - 5]) / A, (P.R[i] - 50) / 50, P.M[i] / A);
  const x = v.map(q => Math.log1p(Math.max(q, 0))); let mu = 0; for (let j = i - 20; j < i; j++) mu += x[j]; mu /= 20;
  let sd = 0; for (let j = i - 20; j < i; j++) sd += (x[j] - mu) ** 2; sd = Math.sqrt(sd / 20);
  f.push(sd > 1e-9 ? Math.max(-4, Math.min(4, (x[i] - mu) / sd)) : 0);
  for (let j = 0; j < 3; j++) { const k = i - j; f.push((c[k] - o[k]) / A, (h[k] - Math.max(o[k], c[k])) / A, (Math.min(o[k], c[k]) - l[k]) / A); }
  return f.map(q => Math.max(-6, Math.min(6, q)));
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
function analyze({ bars, tf, htf = [], memory = null, now = Date.now(), instrument = {} }) {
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

  // 8. pattern memory: counted only as strongly as the honest test allows
  if (memory && memory.ok) {
    const rel = memory.reliability;
    add("memory", "Pattern memory", (memory.pUp - 0.5) * 2 * 3 * rel * 2, 3,
      `${Math.round(memory.pUp * 100)}% of the ${memory.k} closest past charts went up next ${memory.h} bars.` + (rel <= 0.01 ? " Not counted: no edge in the test." : rel < 1 ? " Counted lightly: weak in the test." : ""));
  } else add("memory", "Pattern memory", 0, 3, memory && memory.error ? memory.error : "Not loaded.");

  const sum = factors.reduce((s, f) => s + f.pts, 0);
  const score = Math.round(clamp(50 + sum, 0, 100));
  const label = score >= 80 ? "Strong bullish" : score >= 60 ? "Bullish" : score > 40 ? "Neutral" : score > 20 ? "Bearish" : "Strong bearish";
  const ctx = { price, atr: a, e20: e20[i], sup, res, htf: hb, hsum, st, rsi: r, tf, instrument };
  const call = makeCall(score, ctx);
  return { score, label, factors, price, atr: a, rsi: r, structure: st, support: sup.slice(0, 2), resistance: res.slice(0, 2), patterns: pats,
    htf: hb, call, summary: summary(score, ctx, call), lastBarT: all[i].t };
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
  if (inst.kind === "nq") out.dollar = { per: "1 MNQ", usd: R * 2, rate: "$2 per point" };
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
    if (!filled) { if (L ? b.l <= call.entry : b.h >= call.entry) filled = true; else { if (n >= 20) return "missed"; continue; } }
    const hitSL = L ? b.l <= call.stop : b.h >= call.stop, hitTP = L ? b.h >= call.tp1 : b.l <= call.tp1;
    if (hitSL) return "sl"; if (hitTP) return "tp";
  }
  return "open";
}
function record(calls) {
  const graded = calls.filter(c => c.result === "tp" || c.result === "sl");
  return { tp: graded.filter(c => c.result === "tp").length, graded: graded.length, open: calls.filter(c => !c.result || c.result === "open").length };
}

/* ------------------------------------------------------------------ pattern memory (kNN over the shipped windows) */
function memViews(mem) {
  const meta = mem.meta, n = meta.n, D = meta.dims, nh = meta.horizons.length;
  return { meta, n, D, nh, X: new Int8Array(mem.bin, 0, n * D), fwd: new Int8Array(mem.bin, n * D, nh * n), hit: new Int8Array(mem.bin, n * D + nh * n, n),
    ser: new Uint8Array(mem.bin, n * D + nh * n + n, n), tEnd: new Uint32Array(mem.bin, meta.offT, n) };
}
function memoryLookup(mem, bars, self) {
  const M = memViews(mem), { meta, n, D, nh, X, fwd, hit, ser, tEnd } = M;
  if (bars.length < meta.warm + 1) return { ok: false, error: "Not enough candles for the pattern memory." };
  const i = bars.length - 1, f = shapeVector(bars, i);
  if (f.some(v => !isFinite(v))) return { ok: false, error: "This chart has gaps the memory cannot read." };
  const q = new Int32Array(D);
  for (let d = 0; d < D; d++) { let s = 0; for (let j = 0; j < f.length; j++) s += (f[j] - meta.mu[j]) / meta.sd[j] * meta.V[j][d]; q[d] = clamp(Math.round(s / meta.q), -127, 127); }
  const dist = new Int32Array(n); let maxd = 0;
  for (let r = 0, o = 0; r < n; r++, o += D) { let s = 0; for (let d = 0; d < D; d++) { const z = X[o + d] - q[d]; s += z * z; } dist[r] = s; if (s > maxd) maxd = s; }
  // never match the chart against itself (same market, same moment)
  const selfSer = self ? meta.series.findIndex(s => s.src === self.src && s.id === self.id && s.tf === self.tf) : -1, selfT = self ? self.t / 1000 : 0, tfs = self ? TF_MS[self.tf] / 1000 : 0;
  if (selfSer >= 0) for (let r = 0; r < n; r++) if (ser[r] === selfSer && Math.abs(tEnd[r] - selfT) < 70 * tfs) dist[r] = maxd + 1;
  const hist = new Uint32Array(maxd + 3); for (let r = 0; r < n; r++) hist[dist[r]]++;
  const k = meta.k; let thr = 0, cum = 0; while (cum + hist[thr] < k) { cum += hist[thr]; thr++; }
  let idx = []; let eq = k - cum;
  for (let r = 0; r < n && idx.length < k; r++) { if (dist[r] < thr) idx.push(r); else if (dist[r] === thr && eq > 0) { idx.push(r); eq--; } }
  idx.sort((a, b) => dist[a] - dist[b]);
  const H = meta.horizons, i10 = H.indexOf(10), out = H.map((_, j) => idx.map(r => fwd[j * n + r] * meta.fwdScale).sort((a, b) => a - b));
  const qtl = (arr, p) => arr[Math.min(arr.length - 1, Math.floor(p * arr.length))];
  const h10 = out[i10], up = h10.filter(x => x > 0).length, dn = h10.filter(x => x < 0).length;
  const hits = idx.map(r => hit[r]), hu = hits.filter(x => x > 0).length, hd = hits.filter(x => x < 0).length;
  // the best distinct matches: one per market and moment
  const matches = [];
  for (const r of idx) {
    const s = meta.series[ser[r]], t = tEnd[r] * 1000;
    if (matches.some(m => m.ser === ser[r] && Math.abs(m.t - t) < 40 * TF_MS[s.tf])) continue;
    matches.push({ r, ser: ser[r], series: s, t, match: clamp(Math.round(100 * (1 - Math.sqrt(dist[r] / meta.dref))), 0, 99), fwd10: fwd[i10 * n + r] * meta.fwdScale });
    if (matches.length >= 6) break;
  }
  const rep = meta.holdout, edge = rep.edge_pts;
  return { ok: true, k: idx.length, n, h: 10, pUp: up / Math.max(up + dn, 1), meanAtr: h10.reduce((s, x) => s + x, 0) / h10.length,
    fan: H.map((h, j) => ({ h, p10: qtl(out[j], .1), p25: qtl(out[j], .25), p50: qtl(out[j], .5), p75: qtl(out[j], .75), p90: qtl(out[j], .9) })),
    atrFirst: hu / Math.max(hu + hd, 1), reliability: clamp(edge / 3, 0, 1), report: rep, matches };
}
/* the real candles of a matched window: 50 bars up to it, 20 after (what happened next) */
const HIST_BASE = "https://chartread.gardenbuddystore.workers.dev/hist/";
const histCache = {};
async function matchBars(rpc, m) {
  const s = m.series, tf = TF_MS[s.tf];
  if (s.src === "binance") {
    const j = await rpc("fetch", { url: `https://data-api.binance.vision/api/v3/klines?symbol=${s.id}&interval=${s.tf}&startTime=${m.t - 49 * tf}&limit=70` });
    const bars = j.map(r => ({ t: r[0], o: +r[1], h: +r[2], l: +r[3], c: +r[4] }));
    return { bars, split: bars.findIndex(b => b.t === m.t) };
  }
  if (!histCache[s.name]) histCache[s.name] = fetch(HIST_BASE + s.name + ".bin").then(r => { if (!r.ok) throw new Error("history " + r.status); return r.arrayBuffer(); });
  const dv = new DataView(await histCache[s.name]), N = dv.byteLength / 20, T = m.t / 1000;
  let lo = 0, hi = N - 1; while (lo < hi) { const mid = (lo + hi) >> 1; if (dv.getUint32(mid * 20, true) < T) lo = mid + 1; else hi = mid; }
  const bars = []; for (let k = Math.max(0, lo - 49); k <= Math.min(N - 1, lo + 20); k++) { const o = k * 20; bars.push({ t: dv.getUint32(o, true) * 1000, o: dv.getFloat32(o + 4, true), h: dv.getFloat32(o + 8, true), l: dv.getFloat32(o + 12, true), c: dv.getFloat32(o + 16, true) }); }
  return { bars, split: bars.findIndex(b => b.t === m.t) };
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
    out.venue = "kraken"; const m = path.match(/\/trade\/([a-z0-9-]+)/i); out.symbol = m ? m[1] : null; out.tf = normTf(tfs[0]);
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
/* the predicted chart: the last real candles, then the median path of the most similar past charts with its 25-75% band */
function projectionSVG(bars, fan, a, call, after) {
  const W = 396, H = 190, N = 40, F = 20, past = bars.slice(-N), p0 = past[past.length - 1].c;
  const pts = [{ h: 0, p25: 0, p50: 0, p75: 0, p10: 0, p90: 0 }, ...fan].map(f => ({ h: f.h, lo: p0 + f.p25 * a, md: p0 + f.p50 * a, hi: p0 + f.p75 * a, lo2: p0 + f.p10 * a, hi2: p0 + f.p90 * a }));
  const lines = call && call.side !== "NO TRADE" ? [[call.entry, "#0a84ff", "Entry"], [call.stop, "#e5484d", "SL"], [call.tp1, "#1fae5b", "TP1"], [call.tp2, "#1fae5b", "TP2"]] : [];
  const vals = [...past.flatMap(b => [b.h, b.l]), ...pts.flatMap(p => [p.lo2, p.hi2]), ...lines.map(l => l[0]), ...(after || []).flatMap(b => [b.h, b.l])];
  const lo = Math.min(...vals), hi = Math.max(...vals), padT = 10, padB = 18, right = 44;
  const slot = (W - right - 6) / (N + F), X = i => 6 + (i + 0.5) * slot, Y = v => padT + (hi - v) / (hi - lo || 1) * (H - padT - padB), bw = slot * 0.6;
  let s = `<rect x="${X(N - 0.5)}" y="0" width="${W - right - X(N - 0.5)}" height="${H - padB + 4}" fill="rgba(10,132,255,.05)" rx="6"/>`;
  past.forEach((b, i) => { const c = b.c >= b.o ? "#1fae5b" : "#e5484d"; s += `<line x1="${X(i)}" x2="${X(i)}" y1="${Y(b.h)}" y2="${Y(b.l)}" stroke="${c}" stroke-width=".9"/><rect x="${X(i) - bw / 2}" y="${Math.min(Y(b.o), Y(b.c))}" width="${bw}" height="${Math.max(.8, Math.abs(Y(b.o) - Y(b.c)))}" fill="${c}"/>`; });
  (after || []).slice(0, F).forEach((b, i) => { s += `<line x1="${X(N + i)}" x2="${X(N + i)}" y1="${Y(b.h)}" y2="${Y(b.l)}" stroke="rgba(60,60,67,.45)" stroke-width=".9"/><rect x="${X(N + i) - bw / 2}" y="${Math.min(Y(b.o), Y(b.c))}" width="${bw}" height="${Math.max(.8, Math.abs(Y(b.o) - Y(b.c)))}" fill="rgba(60,60,67,.38)"/>`; });
  const px = h => X(N - 1 + h);
  const band = (k1, k2) => `M${pts.map(p => `${px(p.h)},${Y(p[k1])}`).join(" L")} L${[...pts].reverse().map(p => `${px(p.h)},${Y(p[k2])}`).join(" L")}Z`;
  s += `<path class="band" d="${band("lo2", "hi2")}" fill="rgba(10,132,255,.10)"/><path class="band" d="${band("lo", "hi")}" fill="rgba(10,132,255,.22)"/>`;
  s += `<path class="draw" pathLength="1" d="M${pts.map(p => `${px(p.h)},${Y(p.md)}`).join(" L")}" fill="none" stroke="#0a84ff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>`;
  lines.forEach(([v, c, t], k) => { s += `<line class="lvl" style="animation-delay:${0.9 + k * 0.12}s" x1="6" x2="${W - right}" y1="${Y(v)}" y2="${Y(v)}" stroke="${c}" stroke-width="1.2" stroke-dasharray="${t === "Entry" ? "0" : "4 3"}"/><text class="lvl" style="animation-delay:${0.9 + k * 0.12}s" x="${W - right + 4}" y="${Y(v) + 3.5}" font-size="9.5" font-weight="600" fill="${c}">${t}</text>`; });
  const last = pts[pts.length - 1];
  s += `<text x="${X(N - 1)}" y="${H - 4}" font-size="9.5" fill="#86868b" text-anchor="middle">now</text><text x="${px(20)}" y="${H - 4}" font-size="9.5" fill="#86868b" text-anchor="middle">+20 bars</text>`;
  s += `<text class="lvl" style="animation-delay:1.3s" x="${px(20) - 4}" y="${Y(last.md) - 7}" font-size="10" font-weight="700" fill="#0a84ff" text-anchor="end">${fmt(last.md)}</text>`;
  return `<svg class="proj" width="100%" viewBox="0 0 ${W} ${H}">${s}</svg>`;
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
    const n = ctx.mem && ctx.mem.meta ? ctx.mem.meta.n.toLocaleString("en-US") : "";
    out.innerHTML = `<div class="card glass in"><div class="search-anim"><div class="scan"></div><span class="msg">Reading ${esc(state.text)} ${state.tf} from live candles…</span></div>
      <div class="matches">${Array.from({ length: 6 }, () => `<div class="m sk"></div>`).join("")}</div></div>`;
    const msg = out.querySelector(".msg");
    try {
      const res = await read(ctx, state, () => { if (n) msg.textContent = `Searching ${n} past charts for this shape…`; });
      if (state.token !== my) return;
      // the matches: real past windows from the memory, one by one, each with what happened after
      if (res.memory && res.memory.ok) {
        msg.textContent = `Found the closest of ${res.memory.n.toLocaleString("en-US")} past charts. Drawing them…`;
        const tiles = [...out.querySelectorAll(".m")];
        const loads = res.memory.matches.map(m => matchBars(ctx.rpc, m).then(x => (m.bars = x, x)).catch(() => null));
        for (let k = 0; k < tiles.length; k++) {
          const m = res.memory.matches[k], tile = tiles[k];
          if (!m) { tile.remove(); continue; }
          await Promise.race([loads[k], sleep(5000)]); await sleep(170);
          if (state.token !== my) return;
          tile.className = "m pop"; tile.innerHTML = matchTile(m);
          tile.onclick = () => showMatch(m);
        }
        msg.textContent = `${res.memory.matches.length} closest of ${res.memory.n.toLocaleString("en-US")} past charts (tap one to see it big)`;
        out.querySelector(".scan").style.display = "none";
        await sleep(250);
      } else out.querySelector(".card").remove();
      if (state.token !== my) return;
      render(res); state.last = res;
    } catch (e) {
      if (state.token !== my) return;
      state.last = { error: String(e.message || e) };
      out.innerHTML = `<div class="err">${esc(e.message || e)}</div><div class="card glass">Type the symbol in the box above (NQ, GOLD, BTC, SOL or a Solana mint) and press Enter.</div>`;
    }
  }
  function matchTile(m) {
    const s = m.series, b = m.bars;
    // "then up/down" is what the drawn candles did over the 20 bars shown (falls back to the stored 10-bar outcome)
    const aft = b && b.split >= 0 ? b.bars.slice(b.split + 1) : [];
    const wentUp = aft.length ? aft[aft.length - 1].c >= b.bars[b.split].c : m.fwd10 >= 0;
    const label = `<b>${esc(s.label)} ${s.tf}</b> · ${athensDay(m.t)}<br>${m.match}% match · then <span class="${wentUp ? "pos" : "neg"}">${wentUp ? "up" : "down"}</span>`;
    return (b && b.bars.length ? candlesSVG(b.bars, b.split, 180, 58) : `<div style="height:58px;display:grid;place-items:center;color:#86868b;font-size:11px">chart unavailable</div>`) + `<div class="l">${label}</div>`;
  }
  function showMatch(m) {
    const b = m.bars, s = m.series, md = doc.createElement("div"); md.className = "modal";
    const after = b && b.split >= 0 ? b.bars.slice(b.split + 1) : [], ch = after.length ? (after[after.length - 1].c / b.bars[b.split].c - 1) * 100 : null;
    md.innerHTML = `<div class="box glass"><h3>${esc(s.label)} ${s.tf} · ${athensDay(m.t)}</h3>${b ? candlesSVG(b.bars, b.split, 380, 200, { big: true }) : ""}
      <div class="small">${m.match}% shape match to your chart. Left of the line: the pattern. Right, faded: what happened next${ch != null ? ` (${ch >= 0 ? "+" : ""}${ch.toFixed(2)}% over ${after.length} bars)` : ""}. Data: ${esc(s.src === "binance" ? "Binance " + s.id : s.src === "yahoo" ? "Yahoo " + s.id : "Hyperliquid " + s.id)}.</div>
      <div class="small" style="text-align:center;margin-top:10px">tap anywhere to close</div></div>`;
    md.onclick = () => md.remove(); doc.body.appendChild(md);
  }

  function render(r) {
    const a = r.analysis, c = a.call, m = r.memory, atrPct = a.atr / a.price * 100;
    const col = v => v > 0.05 ? "pos" : v < -0.05 ? "neg" : "zero";
    const bar = f => { const w = Math.abs(f.pts) / f.max * 50; return `<div class="bar"><i style="left:${f.pts >= 0 ? 50 : 50 - w}%;width:${w}%;background:${f.pts >= 0 ? "var(--green)" : "var(--red)"}"></i></div>`; };
    root.querySelector(".cropw").innerHTML = cropLinesSVG(r.sm, c);
    const past = !r.live;
    const callHTML = c.side === "NO TRADE"
      ? `<div class="call none in"><div class="side">NO TRADE</div><div class="why">${esc(c.reason)}</div></div>`
      : `<div class="call ${c.side === "LONG" ? "long" : "short"} in"><div class="side">${c.side}${past ? `<span style="font-size:14px;font-weight:600;opacity:.9"> · back-test</span>` : ""}</div>
         <div class="why">${past ? `What it would have called at ${athens(a.lastBarT, true)} Athens. Result: <b>${r.backtest === "tp" ? "hit TP1" : r.backtest === "sl" ? "hit the stop" : r.backtest === "missed" ? "entry never filled" : "still open"}</b>.` : `Score ${a.score} with the higher timeframes. R:R ${c.rr.toFixed(1)} to TP2.`}</div>
         <div class="grid"><div><small>Entry</small><b>${fmt(c.entry)}</b><i>${esc(c.entryNote)}</i></div><div><small>Stop loss</small><b>${fmt(c.stop)}</b><i>${esc(c.stopNote)}</i></div>
         <div><small>TP1 · 1R</small><b>${fmt(c.tp1)}</b><i>${fmt(c.risk)} away</i></div><div><small>TP2 · ${esc(c.tp2Note)}</small><b>${fmt(c.tp2)}</b><i>R:R ${c.rr.toFixed(1)}</i></div>
         ${c.dollar ? `<div style="grid-column:1/3"><small>Risk per ${c.dollar.per}</small><b>$${c.dollar.usd.toFixed(0)}</b><i>${c.dollar.rate} · ${fmt(c.risk)} points to the stop</i></div>` : ""}</div></div>`;
    const rec = r.record, rep = m && m.ok ? m.report : null;
    const projHTML = m && m.ok ? `<div class="card glass in"><h3>Projected path · next 20 bars</h3>${projectionSVG(r.used, m.fan, a.atr, c, past ? r.after : null)}
       <div class="small">A projection from the ${m.k} most similar past charts, not a certainty: blue line = their middle outcome, dark band = middle half, light band = 80%.${past ? " Grey candles = what really happened." : ""}
       Honest test on unseen history: right <b>${(rep.acc_up10 * 100).toFixed(1)}%</b> of the time (coin flip 50%, "always ${rep.always_up >= .5 ? "up" : "down"}" ${(Math.max(rep.always_up, 1 - rep.always_up) * 100).toFixed(1)}%) <span class="badge ${rep.verdict}">${rep.verdict === "weak" ? "weak signal" : rep.verdict === "some" ? "small edge" : "tested edge"}</span></div></div>` : "";
    const sel = r.selection;
    const selHTML = sel ? `<div class="card glass in"><h3>Your selection${r.sm.mode === "estimated" ? " (time range estimated)" : r.sm.mode === "whole" ? " (whole screen: last 100 candles)" : ""}</h3>
       <div class="lv"><span>${sel.n} candles</span><span>${athens(sel.t0, true)} → ${athens(sel.t1, true)} Athens</span></div>
       <div class="lv"><span>Move</span><span class="${col(sel.change)}">${sel.change >= 0 ? "+" : ""}${sel.change.toFixed(2)}%</span></div>
       <div class="lv"><span>High / low</span><span>${fmt(sel.hi)} / ${fmt(sel.lo)} · ${r1(sel.rangeAtr)} ATR</span></div>
       <div class="lv"><span>Inside it</span><span>${sel.ups} green of ${sel.n} · ${sel.trend === "up" ? "higher highs and lows" : sel.trend === "down" ? "lower highs and lows" : "no clean trend"}</span></div></div>` : "";
    const html = `
     ${past ? `<div class="warn in">You selected an older part of the chart, so this is the read <b>as of ${athens(a.lastBarT, true)} Athens</b>, compared with what really happened after. It is not logged in your calls.</div>` : ""}
     ${r.stale ? `<div class="warn in">Candles are stale: the feed stops at ${athens(r.stale.since, true)} Athens${r.stale.live ? `, live price ${fmt(r.stale.live)}` : ""}. The read below is of the last candles the source has.</div>` : ""}
     <div class="meta glass in"><b>${esc(r.name)}</b> · ${fmt(a.price)} · ${r.tf}${state.tfGuessed ? " (timeframe not on the page: tap to change)" : ""}<br>Data: ${esc(r.label)} · last candle ${athens(a.lastBarT, true)} Athens</div>
     <div class="card glass in"><div class="gauge">${gaugeSVG(a.score)}<div class="big ${a.score >= 60 ? "pos" : a.score <= 40 ? "neg" : "zero"}">${a.score}</div><div class="lbl">${a.label} ${a.score}</div></div>
       <div class="sum">${a.summary.map(s => `<p>${esc(s)}</p>`).join("")}</div></div>
     ${callHTML}
     <div class="rec glass">${rec.graded ? `Your calls: <b>${rec.tp} of ${rec.graded}</b> hit TP` : "Your calls: none graded yet"}${rec.open ? ` · ${rec.open} still open` : ""}.</div>
     ${projHTML}
     <div class="card glass in"><h3>Why: each factor's points (50 = neutral)</h3>${a.factors.map(f => `<div class="f"><div><div class="n">${esc(f.name)}</div><div class="t">${esc(f.text)}</div></div>${bar(f)}<div class="pts ${col(f.pts)}">${f.pts > 0 ? "+" : ""}${f.pts}</div></div>`).join("")}
       <div class="small">50 + ${a.factors.reduce((s, f) => s + f.pts, 0).toFixed(1)} points = ${a.score}.</div></div>
     ${selHTML}
     <div class="card glass in"><h3>Timeframes</h3><div class="chips"><span class="chip ${a.structure.trend === "up" ? "up" : a.structure.trend === "down" ? "down" : ""}">${r.tf} ${a.structure.trend === "up" ? "▲ up" : a.structure.trend === "down" ? "▼ down" : "◆ range"}</span>${a.htf.map(h => `<span class="chip ${h.dir > 0 ? "up" : h.dir < 0 ? "down" : ""}">${h.tf} ${h.dir > 0 ? "▲ up" : h.dir < 0 ? "▼ down" : "◆ sideways"}</span>`).join("")}</div></div>
     <div class="card glass in"><h3>Levels</h3>
       ${a.resistance.map(x => `<div class="lv"><span>Resistance ${fmt(x)}</span><span>+${((x / a.price - 1) * 100).toFixed(2)}% · ${r1((x - a.price) / a.atr)} ATR</span></div>`).join("") || `<div class="lv"><span>No resistance in view</span><span></span></div>`}
       ${a.support.map(x => `<div class="lv"><span>Support ${fmt(x)}</span><span>${((x / a.price - 1) * 100).toFixed(2)}% · ${r1((a.price - x) / a.atr)} ATR</span></div>`).join("") || `<div class="lv"><span>No support in view</span><span></span></div>`}</div>
     <div class="card glass in"><h3>Candles</h3>${a.patterns.length ? a.patterns.map(p => `<div class="pat"><b class="${col(p.bias)}">${esc(p.name)}</b><div>${esc(p.text)}</div></div>`).join("") : `<div class="small" style="margin:0">Nothing notable on the last three candles.</div>`}</div>
     ${m && m.ok ? `<div class="card glass in"><h3>Pattern memory</h3><div style="font-size:13.5px;line-height:1.45">In <b>${m.n.toLocaleString("en-US")}</b> past charts, the <b>${m.k}</b> most similar went <b class="${m.pUp >= .5 ? "pos" : "neg"}">${m.pUp >= .5 ? "UP" : "DOWN"} ${Math.round((m.pUp >= .5 ? m.pUp : 1 - m.pUp) * 100)}%</b> of the time over the next ${m.h} bars (avg ${(m.meanAtr * atrPct >= 0 ? "+" : "") + (m.meanAtr * atrPct).toFixed(2)}%).</div>
       <div class="small">Tested on the newest 20% of history (after ${rep.cut_utc}), which the memory never saw: ${rep.scored.toLocaleString("en-US")} charts, right ${(rep.acc_up10 * 100).toFixed(1)}% vs 50% coin flip. ${rep.verdict === "weak" ? "That is no real edge, so it barely moves the score." : rep.verdict === "some" ? "A small edge: counted lightly." : ""}</div></div>`
      : `<div class="card glass"><h3>Pattern memory</h3><div class="small">${esc((m && m.error) || "Not available.")}</div></div>`}`;
    const holder = doc.createElement("div"); holder.innerHTML = html;
    [...holder.children].forEach((el, k) => { el.style.animationDelay = (k * 0.06) + "s"; out.appendChild(el); });
    requestAnimationFrame(() => requestAnimationFrame(() => { const nd = out.querySelector(".needle"); if (nd) nd.style.transform = `rotate(${nd.dataset.rot}deg)`; }));
  }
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
  if (onSearch) onSearch();
  await sleep(30);
  let memory = null;
  const closedUsed = closedBars(used, tf, asOf);
  try {
    if (ctx.mem && ctx.mem.bin) memory = memoryLookup(ctx.mem, closedUsed, { src: spec.src, id: spec.id, tf, t: closedUsed[closedUsed.length - 1].t });
    else memory = { ok: false, error: "Pattern memory not loaded." };
  } catch (e) { memory = { ok: false, error: "Pattern memory failed: " + e.message }; }
  const instrument = { kind: spec.kind || (/^(NQ|MNQ|XYZ100)/.test(clean(state.text)) ? "nq" : /^(GC|MGC|XAU|GOLD)/.test(clean(state.text)) ? "gold" : "") };
  const analysis = analyze({ bars: used, tf, htf, memory, instrument, now: asOf });
  if (main.stale) analysis.call = { side: "NO TRADE", reason: `No call on stale candles: ${main.label} stops at ${athens(main.stale.since, true)} Athens` + (main.stale.live ? ` while the market traded at ${athens(main.stale.liveAt)} (live ${fmt(main.stale.live)}).` : ".") };
  const selection = selectionStats(used, startIdx, used.length - 1, analysis.atr);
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
    calls.push({ key, spec: { src: spec.src, id: spec.id, name: spec.name, pool: spec.pool }, name, tf, side: cl.side, entry: cl.entry, entryNote: cl.entryNote, stop: cl.stop, tp1: cl.tp1, tp2: cl.tp2, score: analysis.score, t: analysis.lastBarT + TF_MS[tf], made: Date.now(), result: "open" });
  }
  calls = calls.slice(-300);
  await ctx.rpc("set", { key: "calls", value: calls }).catch(() => {});
  return { analysis, memory, spec, name, tf, label: main.label, stale: main.stale, record: record(calls), live, used, after, selection, sm, backtest };
}

const API = { ENGINE_BUILD, ema, emaFrom, atr, rsi, macd, shapeVector, pivots, structure, candles, analyze, makeCall, gradeCall, record,
  memoryLookup, memViews, matchBars, mapSelection, slotTimes, selectionStats, projectionSVG, candlesSVG, candidates, fetchBars, fromPage, normTf, snapTf, aggregate, fmt, mount, read, TF_MS };
root.ChartRead = API;
if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);
