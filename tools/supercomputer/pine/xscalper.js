// X Scalper v2 (24 Nov 2026): rebuilt to look and behave like profitprotrading's "Pro Scalper", from what its published
// style data and page say (its code is protected; nothing copied). Research: TradingView's settings/styles for the script,
// its release notes, the author's open Kalman script (Loxx Kalman, sharpness 25, K 1).
//   - signals: a Supertrend (factor 3, ATR 14) run on a Kalman-filtered close (price gain 0.5, velocity gain 0.01); a flip is
//     BUY (below the bar) or SELL (above the bar), on the candle close, never repainted.
//   - clouds: overbought above price = VWMA of the highest highs plus ATR steps, oversold below = VWMA of the lowest lows
//     minus ATR steps; each cloud is 4 edges with 3 fills fading outwards; both always shown.
//   - TP: a long's take-profit when the high reaches the overbought cloud with a higher high; a short's when the low reaches
//     the oversold cloud with a lower low (can repeat on following bars).
//   - reversal stripes: a one-bar tint when price pushes into the opposite cloud against the trend.
// Self-contained (no imports): the daytrader worker sends this function's source into the chart pages.
// bars [{t,o,h,l,c,v?}] oldest first -> {rows:[{t,kal,atr,dir,ob:[4],os:[4]}], signals:[{i,t,side,entry}],
//   marks:[{i,t,kind:"TP"|"REV",side:"up"|"down",price}], last:{side,entry}|null}
export function xscalper(bars, opt) {
  const o = Object.assign({ factor: 3, atrLen: 14, cloudLen: 14, obMult: 2, osMult: 2, sharp: 25, K: 1 }, opt || {});
  const hasVol = bars.some((b) => b.v != null && +b.v > 0), vol = (b) => (hasVol ? +(b.v || 0) : 1);
  const g1 = Math.sqrt(o.sharp * o.K / 100), g2 = o.K / 100;
  const rows = [], signals = [], marks = [];
  let kf = null, velo = 0, atr = null, trSum = 0, up = null, dn = null, dir = 1, prevKal = null, last = null, prevInOB = false, prevInOS = false;
  const hh = [], ll = [];
  for (let i = 0; i < bars.length; i++) {
    const b = bars[i], c = +b.c, h = +b.h, l = +b.l;
    // Kalman (position + velocity), leads price a little
    if (kf === null) kf = c; else { const d = c - kf; velo = velo + d * g2; kf = kf + d * g1 + velo; }
    const kal = kf;
    // ATR: RMA of the true range
    const tr = i === 0 ? h - l : Math.max(h - l, Math.abs(h - +bars[i - 1].c), Math.abs(l - +bars[i - 1].c));
    if (i < o.atrLen) { trSum += tr; atr = i === o.atrLen - 1 ? trSum / o.atrLen : null; } else atr = (atr * (o.atrLen - 1) + tr) / o.atrLen;
    // Supertrend on the Kalman line
    const up0 = atr === null ? null : kal - o.factor * atr, dn0 = atr === null ? null : kal + o.factor * atr;
    const upPrev = up, dnPrev = dn;
    up = up0 === null ? null : upPrev === null ? up0 : (prevKal !== null && prevKal > upPrev ? Math.max(up0, upPrev) : up0);
    dn = dn0 === null ? null : dnPrev === null ? dn0 : (prevKal !== null && prevKal < dnPrev ? Math.min(dn0, dnPrev) : dn0);
    const before = dir;
    dir = dnPrev !== null && kal > dnPrev ? 1 : upPrev !== null && kal < upPrev ? -1 : dir;
    // clouds: VWMA of the rolling highest high / lowest low, then ATR steps outwards
    let hiN = -Infinity, loN = Infinity; for (let j = Math.max(0, i - o.cloudLen + 1); j <= i; j++) { hiN = Math.max(hiN, +bars[j].h); loN = Math.min(loN, +bars[j].l); }
    hh.push({ x: hiN, v: vol(b) }); ll.push({ x: loN, v: vol(b) });
    let ob = null, os = null;
    if (i >= 2 * o.cloudLen - 2 && atr !== null) {
      const vw = (arr) => { let s = 0, w = 0; for (let j = arr.length - o.cloudLen; j < arr.length; j++) { s += arr[j].x * arr[j].v; w += arr[j].v; } return w > 0 ? s / w : null; };
      const H = vw(hh), L = vw(ll), sOB = o.obMult * atr * 0.2, sOS = o.osMult * atr * 0.2;
      if (H !== null && L !== null) { ob = [0, 1, 2, 3].map((k) => H + atr * 0.25 + k * sOB); os = [0, 1, 2, 3].map((k) => L - atr * 0.25 - k * sOS); }
    }
    const inOB = ob !== null && h >= ob[0], inOS = os !== null && l <= os[0];
    if (dir === 1 && inOB && i > 0 && h > +bars[i - 1].h) marks.push({ i, t: b.t, kind: "TP", side: "up", price: h });
    if (dir === -1 && inOS && i > 0 && l < +bars[i - 1].l) marks.push({ i, t: b.t, kind: "TP", side: "down", price: l });
    if (dir === -1 && inOS && !prevInOS) marks.push({ i, t: b.t, kind: "REV", side: "up", price: l });
    if (dir === 1 && inOB && !prevInOB) marks.push({ i, t: b.t, kind: "REV", side: "down", price: h });
    prevInOB = inOB; prevInOS = inOS;
    rows.push({ t: b.t, kal, atr, dir, ob, os });
    if (atr !== null && before !== dir && i > o.atrLen) { const side = dir === 1 ? "BUY" : "SELL"; signals.push({ i, t: b.t, side, entry: c }); last = { side, entry: c }; }
    prevKal = kal;
  }
  return { rows, signals, marks, last };
}
