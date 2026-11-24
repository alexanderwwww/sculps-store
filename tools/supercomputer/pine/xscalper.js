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
// opt.major (default off, 24 Nov 2026): BUY/SELL only at the major turns. Same Kalman, but the bands sit at majorFactor (3.5)
//   x ATR = SMA(TR, 14) instead of 2 x SMA(TR, 7). Tested on 2 years of BTC/ETH/SOL and gold, 15m-4h (scratchpad xmajor/):
//   55% fewer signals, 97-98% of the swings >= 6 ATR still get one, but each one is on average ~4.7 ATR (~44% of the swing)
//   after the true top/bottom, ~16 bars late. Still non-repainting: bar-close data only, a printed signal never moves.
//   Then rows[].dir (bar colour, TP marks) follows the major trend and rows[].minorDir keeps the calibrated one.
export function xscalper(bars, opt) {
  const o = Object.assign({ major: false, majorFactor: 3.5, factor: 2, stAtr: 7, g1: 0.9, g2: 0.005, atrLen: 14, cloudLen: 14, obMult: 2, osMult: 2 }, opt || {});
  const hasVol = bars.some((b) => b.v != null && +b.v > 0), vol = (b) => (hasVol ? +(b.v || 0) : 1);
  const rows = [], signals = [], marks = [];
  let kf = null, velo = 0, atr = null, up = null, dn = null, dir = 1, mup = null, mdn = null, mdir = 1, prevKal = null, last = null, prevInOB = false, prevInOS = false;
  const hh = [], ll = [], trs = [], trc = [];
  for (let i = 0; i < bars.length; i++) {
    const b = bars[i], c = +b.c, h = +b.h, l = +b.l;
    // SIGNALS, calibrated 24 Nov on the official Pro Scalper chart (OANDA gold 1m, 6 Aug 2025): 164 of 164 bars and all 5
    // flips match with a Kalman of hl2 (gains 0.9 / 0.005), ATR = SMA(TR, 7), bands at 2 ATR ratcheted like
    // ta.supertrend, and the CLOSE crossing the previous bar's band. (Published Factor 3 never got past 4 of 5 flips.)
    const hl2 = (h + l) / 2;
    if (kf === null) kf = hl2; else { const d = hl2 - kf; velo = velo + d * o.g2; kf = kf + d * o.g1 + velo; }
    const kal = kf;
    const tr = i === 0 ? h - l : Math.max(h - l, Math.abs(h - +bars[i - 1].c), Math.abs(l - +bars[i - 1].c));
    trs.push(tr); if (trs.length > o.stAtr) trs.shift();
    atr = trs.length >= o.stAtr ? trs.reduce((x, y) => x + y, 0) / o.stAtr : null;
    trc.push(tr); if (trc.length > o.atrLen) trc.shift(); const atrC = trc.length >= o.atrLen ? trc.reduce((x, y) => x + y, 0) / o.atrLen : null;
    const upPrev = up, dnPrev = dn, pc = i > 0 ? +bars[i - 1].c : null;
    if (atr !== null) {
      const up0 = kal - o.factor * atr, dn0 = kal + o.factor * atr;
      up = upPrev !== null && pc !== null && pc > upPrev ? Math.max(up0, upPrev) : up0;
      dn = dnPrev !== null && pc !== null && pc < dnPrev ? Math.min(dn0, dnPrev) : dn0;
    }
    const before = dir;
    if (upPrev !== null && dnPrev !== null && up !== null) dir = dir === -1 ? (c > dn ? 1 : -1) : (c < up ? -1 : 1); // ta.supertrend: this bar's bands
    const mBefore = mdir;
    if (o.major && atrC !== null) { // same ratchet, wider bands on the 14-bar ATR
      const mupP = mup, mdnP = mdn, u0 = kal - o.majorFactor * atrC, d0 = kal + o.majorFactor * atrC;
      mup = mupP !== null && pc !== null && pc > mupP ? Math.max(u0, mupP) : u0;
      mdn = mdnP !== null && pc !== null && pc < mdnP ? Math.min(d0, mdnP) : d0;
      if (mupP !== null && mdnP !== null) mdir = mdir === -1 ? (c > mdn ? 1 : -1) : (c < mup ? -1 : 1);
    }
    const sdir = o.major ? mdir : dir;
    // clouds: VWMA of the rolling highest high / lowest low, then ATR steps outwards
    let hiN = -Infinity, loN = Infinity; for (let j = Math.max(0, i - o.cloudLen + 1); j <= i; j++) { hiN = Math.max(hiN, +bars[j].h); loN = Math.min(loN, +bars[j].l); }
    hh.push({ x: hiN, v: vol(b) }); ll.push({ x: loN, v: vol(b) });
    let ob = null, os = null;
    if (i >= 2 * o.cloudLen - 2 && atrC !== null) {
      const vw = (arr) => { let s = 0, w = 0; for (let j = arr.length - o.cloudLen; j < arr.length; j++) { s += arr[j].x * arr[j].v; w += arr[j].v; } return w > 0 ? s / w : null; };
      const H = vw(hh), L = vw(ll), sOB = o.obMult * atrC * 0.2, sOS = o.osMult * atrC * 0.2;
      if (H !== null && L !== null) { ob = [0, 1, 2, 3].map((k) => H + atrC * 0.25 + k * sOB); os = [0, 1, 2, 3].map((k) => L - atrC * 0.25 - k * sOS); }
    }
    // TP (calibrated 5/5): a short's when the trend is down, the low reaches the outer oversold line and the bar bounces
    // (high >= previous high); a long's mirrored. Reversal: hl2 crosses back over the outer line.
    const inOB = ob !== null && h >= ob[3], inOS = os !== null && l <= os[3];
    if (sdir === -1 && inOS && i > 0 && h >= +bars[i - 1].h) marks.push({ i, t: b.t, kind: "TP", side: "down", price: l });
    if (sdir === 1 && inOB && i > 0 && l <= +bars[i - 1].l) marks.push({ i, t: b.t, kind: "TP", side: "up", price: h });
    const pRow = rows[rows.length - 1], ph = i > 0 ? (+bars[i - 1].h + +bars[i - 1].l) / 2 : null;
    if (os && pRow && pRow.os && ph !== null && ph <= pRow.os[3] && hl2 > os[3]) marks.push({ i, t: b.t, kind: "REV", side: "up", price: l });
    if (ob && pRow && pRow.ob && ph !== null && ph >= pRow.ob[3] && hl2 < ob[3]) marks.push({ i, t: b.t, kind: "REV", side: "down", price: h });
    prevInOB = inOB; prevInOS = inOS;
    rows.push(o.major ? { t: b.t, kal, atr, dir: mdir, minorDir: dir, ob, os } : { t: b.t, kal, atr, dir, ob, os });
    const flipped = o.major ? atrC !== null && mBefore !== mdir && i > o.atrLen + 1 : atr !== null && before !== dir && i > o.stAtr + 1;
    if (flipped) { const side = sdir === 1 ? "BUY" : "SELL"; signals.push({ i, t: b.t, side, entry: c }); last = { side, entry: c }; }
    prevKal = kal;
  }
  return { rows, signals, marks, last };
}
