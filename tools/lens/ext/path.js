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
