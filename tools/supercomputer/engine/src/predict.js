// The ONE-LINE prediction: predictPath(candles, timeframe) -> N future points at the chart's own timeframe.
// Rule (Alex): Fibonacci as the rule. The latest swing (zigzag on the chart's own candles) gives retracement and
// extension levels; the build-1 model gives the direction and how sure it is; the line eases toward the nearest
// Fibonacci level in that direction, pulled only as far as the model's conviction allows. No conviction = flat line.
import { columns, features, LOOKBACK } from "../../src/lib/features.js";
import { read } from "../../src/lib/model.js";

export const TF_SEC = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600 };
export const RETRACE = [0.236, 0.382, 0.5, 0.618, 0.786];
export const EXTEND = [1.272, 1.618, 2.618];

export function atr(c, n = 14) {
  if (c.length < 2) return 0;
  let s = 0, k = 0;
  for (let i = Math.max(1, c.length - n); i < c.length; i++) { s += Math.max(c[i].h - c[i].l, Math.abs(c[i].h - c[i - 1].c), Math.abs(c[i].l - c[i - 1].c)); k++; }
  return s / k;
}

// Zigzag: a new pivot is confirmed when price reverses by at least k x ATR from the running extreme.
export function zigzag(c, k = 3, n = 14) {
  const a = atr(c, n) || 1e-12, th = k * a, piv = [];
  if (c.length < 3) return piv;
  let dir = 0, ext = { i: 0, p: c[0].c };
  let hi = { i: 0, p: c[0].h }, lo = { i: 0, p: c[0].l };
  for (let i = 1; i < c.length; i++) {
    if (dir >= 0 && c[i].h > (dir === 0 ? hi.p : ext.p)) { if (dir === 0) hi = { i, p: c[i].h }; else ext = { i, p: c[i].h }; }
    if (dir <= 0 && c[i].l < (dir === 0 ? lo.p : ext.p)) { if (dir === 0) lo = { i, p: c[i].l }; else ext = { i, p: c[i].l }; }
    if (dir === 0) {
      if (hi.p - c[i].l >= th && hi.i < i) { piv.push({ i: hi.i, p: hi.p, type: "H" }); dir = -1; ext = { i, p: c[i].l }; }
      else if (c[i].h - lo.p >= th && lo.i < i) { piv.push({ i: lo.i, p: lo.p, type: "L" }); dir = 1; ext = { i, p: c[i].h }; }
    } else if (dir === 1 && ext.p - c[i].l >= th) { piv.push({ i: ext.i, p: ext.p, type: "H" }); dir = -1; ext = { i, p: c[i].l }; }
    else if (dir === -1 && c[i].h - ext.p >= th) { piv.push({ i: ext.i, p: ext.p, type: "L" }); dir = 1; ext = { i, p: c[i].h }; }
  }
  return piv;
}

// Fibonacci levels of the leg A -> B (A older). Retracements sit between B and A, extensions beyond B.
export function fibLevels(A, B) {
  const d = B - A;
  return [
    ...RETRACE.map((r) => ({ kind: "retrace", r, price: B - r * d })),
    ...EXTEND.map((e) => ({ kind: "extend", r: e, price: A + e * d })),
    { kind: "anchor", r: 0, price: B }, { kind: "anchor", r: 1, price: A },
  ];
}

// Nearest level strictly beyond minGap in direction dir (+1 up, -1 down); null when none.
export function nearestLevel(levels, price, dir, minGap = 0) {
  const c = levels.filter((l) => (dir > 0 ? l.price > price + minGap : l.price < price - minGap));
  if (!c.length) return null;
  return c.reduce((a, l) => (Math.abs(l.price - price) < Math.abs(a.price - price) ? l : a));
}

// Build-1 model direction from 1-minute bars: P(up). 1m/5m charts read the 5-minute head, 15m/1h the 15-minute head
// (the longest the model has; using it for 1h is a stretch and is reported as such).
export function modelDirection(model, bars1m, timeframe) {
  if (!model || !bars1m || bars1m.length < LOOKBACK + 1) return null;
  const f = features(columns(bars1m), bars1m.length - 1); if (!f) return null;
  return read(model, f, timeframe === "1m" || timeframe === "5m" ? "5" : "15").p;
}

// candles: [{t (sec, open time), o, h, l, c, v}] at `timeframe`, oldest first.
// opts: pUp (0..1) OR {model, bars1m}; steps (N points); gain (how far conviction pulls toward the level; 0 = flat);
//       zigK (swing size in ATRs); tau (fraction of N by which ~63% of the move is done).
export function predictPath(candles, timeframe, opts = {}) {
  const tf = TF_SEC[timeframe]; if (!tf) throw new Error(`timeframe must be one of ${Object.keys(TF_SEC)}`);
  const { steps = 12, gain = 1, zigK = 3, tau = 0.33 } = opts;
  if (!candles || candles.length < 20) throw new Error("need at least 20 candles");
  const last = candles[candles.length - 1], P = last.c, a = atr(candles);
  const p = opts.pUp != null ? opts.pUp : modelDirection(opts.model, opts.bars1m, timeframe) ?? 0.5;
  const piv = zigzag(candles, zigK);
  let swing = null, levels = [], target = null;
  if (piv.length >= 2) {
    const A = piv[piv.length - 2], B = piv[piv.length - 1];
    swing = { from: { t: candles[A.i].t, price: A.p, type: A.type }, to: { t: candles[B.i].t, price: B.p, type: B.type } };
    levels = fibLevels(A.p, B.p);
  } else if (piv.length === 1) {
    // only one pivot: the leg runs from it to the running extreme since
    const A = piv[0], seg = candles.slice(A.i), Bp = A.type === "L" ? Math.max(...seg.map((x) => x.h)) : Math.min(...seg.map((x) => x.l));
    swing = { from: { t: candles[A.i].t, price: A.p, type: A.type }, to: { t: last.t, price: Bp, type: A.type === "L" ? "H" : "L" } };
    levels = fibLevels(A.p, Bp);
  }
  const dir = p > 0.5 ? 1 : p < 0.5 ? -1 : 0;
  const strength = Math.abs(p - 0.5) * 2; // 0..1
  if (dir && levels.length) target = nearestLevel(levels, P, dir, 0.1 * a);
  const T = target ? target.price : P;
  const w = Math.min(1, gain * strength);
  const end = P + w * (T - P);
  const tauN = Math.max(1e-6, tau * steps);
  const points = [];
  // point k is the close of the k-th future candle; the curve is normalized so the last point equals `end` exactly
  for (let k = 1; k <= steps; k++) points.push({ t: last.t + tf * (k + 1), price: P + ((end - P) * (1 - Math.exp(-k / tauN))) / (1 - Math.exp(-steps / tauN)) });
  return { timeframe, from: { t: last.t + tf, price: P }, points, pUp: p, direction: dir, strength, target, swing, levels, atr: a, pull: w };
}
