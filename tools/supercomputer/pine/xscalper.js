// X Scalper in JS: a bar-by-bar port of x-scalper.pine (the one source of the logic for the chart overlay; the Python port
// must give the same signals on the same candles: pine/compare.mjs). Pine semantics kept exactly:
//   ta.variance(close,20) = population variance of the last 20 closes (na before 20 bars) · ta.atr = RMA of the true range
//   (first TR = high-low, RMA seeded with the SMA of the first n) · ta.ema seeded with the SMA of the first n (na before) ·
//   `var` state carried bar to bar, x[1] = the previous bar's value, any comparison with na is false.
// Self-contained (no imports, no outer names): the daytrader worker sends this function's source into the chart pages.
//   ta.vwma(close,50) = sum(close*volume)/sum(volume) over 50 bars; ta.highest/ta.lowest over 50 (na before 50 bars).
//   A chart with NO volume at all (some pages give none) counts every bar as volume 1 (= the plain average): the Python
//   port does the same.
// bars: [{t, o, h, l, c, v?}] oldest first ->
//   {rows: [{t, kal, atr, up, dn, dir, fast, slow, mid, obTop, obBot, osTop, osBot}],
//    signals: [{i, t, side, entry, sl, tp, end}], marks: [{i, t, kind: "R" | "TP", side: "up" | "down", price}],
//    last: {side, entry} | null}
export function xscalper(bars, opt) {
  const o = Object.assign({ q: 0.05, atrLen: 14, mult: 2.0, slAtr: 1.5, rr: 2.0, boxLen: 40, bandLen: 50, bandMul: 0.236 }, opt || {});
  const hasVol = bars.some((b) => b.v != null && +b.v > 0), vol = (b) => (hasVol ? +(b.v || 0) : 1);
  const marks = []; let last = null, prevOB = false, prevOS = false;
  const isNa = (x) => x === null || x === undefined || Number.isNaN(x);
  const rows = [], signals = [];
  let kEst = null, kErr = 1.0, trSum = 0, atr = null, up = null, dn = null, dir = 1, prevKal = null;
  let fast = null, slow = null; const fastSeed = [], slowSeed = [];
  const ema = (prev, seed, x, n) => { if (prev === null) { seed.push(x); return seed.length >= n ? seed.slice(-n).reduce((a, b) => a + b, 0) / n : null; } const a = 2 / (n + 1); return a * x + (1 - a) * prev; };
  for (let i = 0; i < bars.length; i++) {
    const b = bars[i], c = +b.c, h = +b.h, l = +b.l;
    // Kalman
    let r = null;
    if (i >= 19) { let m = 0; for (let j = i - 19; j <= i; j++) m += +bars[j].c; m /= 20; let v = 0; for (let j = i - 19; j <= i; j++) v += (+bars[j].c - m) ** 2; r = v / 20; }
    if (isNa(r) || r === 0) r = 1.0;
    if (kEst === null) kEst = c;
    else { const p = kErr + o.q * r, gain = p / (p + r); kEst = kEst + gain * (c - kEst); kErr = (1 - gain) * p; }
    const kal = kEst;
    // ATR (RMA of TR)
    const tr = i === 0 ? h - l : Math.max(h - l, Math.abs(h - +bars[i - 1].c), Math.abs(l - +bars[i - 1].c));
    if (i < o.atrLen) { trSum += tr; atr = i === o.atrLen - 1 ? trSum / o.atrLen : null; } else atr = (atr * (o.atrLen - 1) + tr) / o.atrLen;
    // Supertrend on the Kalman line
    const up0 = atr === null ? null : kal - o.mult * atr, dn0 = atr === null ? null : kal + o.mult * atr;
    const upPrev = up, dnPrev = dn;
    up = upPrev === null ? up0 : (up0 === null ? null : (prevKal !== null && prevKal > upPrev ? Math.max(up0, upPrev) : up0));
    dn = dnPrev === null ? dn0 : (dn0 === null ? null : (prevKal !== null && prevKal < dnPrev ? Math.min(dn0, dnPrev) : dn0));
    const before = dir;
    dir = dnPrev !== null && kal > dnPrev ? 1 : upPrev !== null && kal < upPrev ? -1 : dir;
    const flipUp = dir === 1 && before === -1, flipDn = dir === -1 && before === 1;
    // ribbon
    fast = ema(fast, fastSeed, kal, 8); slow = ema(slow, slowSeed, kal, 34);
    // VWMA bands: overbought / oversold zones
    let mid = null, obTop = null, obBot = null, osTop = null, osBot = null;
    if (i >= o.bandLen - 1) {
      let pv = 0, vv = 0, hi = -Infinity, lo = Infinity;
      for (let j = i - o.bandLen + 1; j <= i; j++) { const x = bars[j]; pv += +x.c * vol(x); vv += vol(x); hi = Math.max(hi, +x.h); lo = Math.min(lo, +x.l); }
      if (vv > 0) { mid = pv / vv; const rng = hi - lo; obTop = mid + rng * (0.5 + o.bandMul); obBot = mid + rng * 0.5; osTop = mid - rng * 0.5; osBot = mid - rng * (0.5 + o.bandMul); }
    }
    const inOB = obBot !== null && h >= obBot, inOS = osTop !== null && l <= osTop;
    if (prevOB && !inOB && dir === 1) marks.push({ i, t: b.t, kind: "R", side: "down", price: h });
    if (prevOS && !inOS && dir === -1) marks.push({ i, t: b.t, kind: "R", side: "up", price: l });
    if (dir === 1 && inOB && !prevOB) marks.push({ i, t: b.t, kind: "TP", side: "down", price: h });
    if (dir === -1 && inOS && !prevOS) marks.push({ i, t: b.t, kind: "TP", side: "up", price: l });
    prevOB = inOB; prevOS = inOS;
    if (flipUp) last = { side: "BUY", entry: c }; if (flipDn) last = { side: "SELL", entry: c };
    rows.push({ t: b.t, kal, atr, up, dn, dir, fast, slow, mid, obTop, obBot, osTop, osBot });
    if ((flipUp || flipDn) && atr !== null) {
      const e = c, sl = flipUp ? e - o.slAtr * atr : e + o.slAtr * atr, tp = flipUp ? e + o.rr * (e - sl) : e - o.rr * (sl - e);
      signals.push({ i, t: b.t, side: flipUp ? "BUY" : "SELL", entry: e, sl, tp, end: i + o.boxLen });
    }
    prevKal = kal;
  }
  return { rows, signals, marks, last };
}
