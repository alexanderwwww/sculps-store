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
// opt.retest (default off: 2-year test below did not prove it): each signal gets retest {state, i, price, deadlineI}.
//   "pending" until a pullback to the level (retestLevel "atr" = flip close -/+ retestK (0.3) x ATR14; "open" = signal candle's
//   open; "band" = the supertrend line at the flip) is followed by a candle closing back in the signal's direction within
//   retestN (5) bars -> "confirmed" (i, price = that close = the entry). "failed": a close beyond the line at the flip (the
//   stop) or the opposite flip first. "none": the window ran out without a confirmation (runaway; measured: chasing it loses).
//   Uses only bars that exist: a confirmed/failed/none state never changes when bars are added.
// opt.vote (default off): the voting super-tool. Seven voters per timeframe, each long/short and held until it changes:
//   X Scalper, X Scalper major, Range Filter (100/3), Chandelier Exit (22/3), HalfTrend (2), Swing Failure Pattern (5) and the
//   Nadaraya-Watson kernel slope. A tag prints when the vote (rule "super" = at least 2/3, "majority" = more than half) flips and
//   every timeframe in tfs agrees. tfs default: [5, 15] on charts up to 15m (votes on 5m and 15m closes, never 1m), the chart's
//   own candles above that; [5, 15, 60] is the slow version. d4h: "none" | "voter" (Daily+4H trend as an 8th vote) |
//   "gate" (tag only with the Daily+4H trend). bars: {5:[...], 15:[...], 240:[...], 1440:[...]} if the chart alone cannot make
//   them (resampled from the chart's bars otherwise). Each tag carries vote.strength, e.g. "6/7 5/7" (agreeing/voters per tf);
//   rows[].vote = the agreed side now (0 = no agreement). A higher timeframe only counts once its candle has closed.
export function xscalper(bars, opt) {
  const o = Object.assign({ vote: false, retest: false, retestN: 5, retestLevel: "atr", retestK: 0.3, major: false, majorFactor: 3.5, factor: 2, stAtr: 7, g1: 0.9, g2: 0.005, atrLen: 14, cloudLen: 14, obMult: 2, osMult: 2 }, opt || {});
  const hasVol = bars.some((b) => b.v != null && +b.v > 0), vol = (b) => (hasVol ? +(b.v || 0) : 1);
  const rows = [], signals = [], marks = [];
  let kf = null, velo = 0, atr = null, up = null, dn = null, dir = 1, mup = null, mdn = null, mdir = 1, prevKal = null, last = null, prevInOB = false, prevInOS = false;
  const hh = [], ll = [], trs = [], trc = [], atr14 = [];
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
    atr14.push(atrC);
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
    if (flipped) { const side = sdir === 1 ? "BUY" : "SELL"; signals.push({ i, t: b.t, side, entry: c }); last = { side, entry: c };
      if (o.retest) signals[signals.length - 1].retest = { line: sdir === 1 ? (o.major ? mup : up) : (o.major ? mdn : dn) }; }
    prevKal = kal;
  }
  if (o.vote) voteSignals();
  if (o.retest) signals.forEach((s, k) => { s.retest = retestState(bars, s, s.retest ? s.retest.line : null, atr14[s.i], signals[k + 1] ? signals[k + 1].i : Infinity, o); });
  return { rows, signals, marks, last };

  // The retest state of one signal from the bars that exist now. line = the stop (supertrend line at the flip; for a signal
  // without one, close -/+ 2 ATR); nextI = the bar of the next (opposite) signal.
    function retestState(bars, s, line, a, nextI, o) {
    const N = o.retestN, deadlineI = s.i + N, d = s.side === "BUY" ? 1 : -1, b0 = bars[s.i], c0 = +b0.c;
    if (a == null) return { state: "none", i: null, price: null, deadlineI };
    const stop = line == null ? c0 - d * 2 * a : line;
    const L = o.retestLevel === "band" ? stop : o.retestLevel === "open" ? +b0.o : c0 - d * o.retestK * a;
    let touched = false;
    for (let j = s.i + 1; j <= Math.min(deadlineI, bars.length - 1); j++) {
      const b = bars[j], c = +b.c;
      if (j >= nextI || d * (c - stop) < 0) return { state: "failed", i: j, price: c, deadlineI };
      if (d === 1 ? +b.l <= L : +b.h >= L) touched = true;
      if (touched && d * (c - L) > 0 && d * (c - +b.o) > 0) return { state: "confirmed", i: j, price: c, deadlineI };
    }
    return deadlineI <= bars.length - 1 ? { state: "none", i: null, price: null, deadlineI } : { state: "pending", i: null, price: null, deadlineI };
  }

  // ---- opt.vote: the voting super-tool (see the header) ----
  function voteSignals() {
    const V = Object.assign({ tfs: null, rule: "super", d4h: "none", bars: {} }, o.vote === true ? {} : o.vote);
    const n = bars.length, ts = bars.map((b) => +b.t), C = chartTf(ts);
    const tfs = V.tfs || (C > 15 ? [C] : [5, 15].filter((x) => x >= C));
    const get = (tf) => V.bars[tf] || (tf === C ? bars : resample(bars, tf));
    const mapTo = (src, tf, arr) => { const out = new Array(n).fill(0); let j = -1;
      for (let i = 0; i < n; i++) { while (j + 1 < src.length && +src[j + 1].t + tf * 60000 <= ts[i] + C * 60000) j++; out[i] = j >= 0 ? arr[j] : 0; } return out; };
    let g = new Array(n).fill(0);
    if (V.d4h !== "none") {
      const b4 = get(240), bD = get(1440), d4 = mapTo(b4, 240, xscalper(b4).rows.map((r) => r.dir)), dD = mapTo(bD, 1440, xscalper(bD).rows.map((r) => r.dir));
      g = d4.map((x, i) => (x === dD[i] ? x : 0));
    }
    const per = tfs.map((tf) => { const tb = get(tf), st = toolStates(tb); return Object.values(st).map((arr) => mapTo(tb, tf, arr)); });
    if (V.d4h === "voter") per.forEach((vs) => vs.push(g));
    const theta = V.rule === "super" ? 1 / 3 : 0;
    signals.length = 0; last = null; let lastSide = 0;
    for (let i = 0; i < n; i++) {
      let side = 0, ok = true; const tally = [];
      for (const vs of per) {
        let sc = 0, cnt = 0, agree = 0; for (const a of vs) if (a[i] !== 0) { sc += a[i]; cnt++; }
        const x = cnt ? sc / cnt : 0, sd = !cnt ? 0 : x > theta + 1e-12 ? 1 : x < -theta - 1e-12 ? -1 : 0;
        if (sd === 0 || (side !== 0 && sd !== side)) { ok = false; break; }
        side = sd; for (const a of vs) if (a[i] === sd) agree++; tally.push(agree + "/" + vs.length);
      }
      if (!ok) side = 0;
      rows[i].vote = side;
      if (i < 200 || side === 0 || side === lastSide) continue;
      lastSide = side;
      if (V.d4h === "gate" && g[i] !== side) continue; // the trend gate: tag only with the Daily+4H trend (exit still on the next vote flip)
      const sideS = side === 1 ? "BUY" : "SELL", c = +bars[i].c;
      signals.push({ i, t: bars[i].t, side: sideS, entry: c, vote: { strength: tally.join(" "), tfs: tfs.slice(), rule: V.rule } }); last = { side: sideS, entry: c };
    }
  }
  function chartTf(ts) { const d = []; for (let i = 1; i < ts.length; i++) d.push(ts[i] - ts[i - 1]); d.sort((a, b) => a - b); return d.length ? Math.round(d[d.length >> 1] / 60000) : 1; }
  function resample(src, tf) { const ms = tf * 60000, out = [];
    for (const b of src) { const k = Math.floor(+b.t / ms) * ms, z = out[out.length - 1];
      if (z && z.t === k) { z.h = Math.max(z.h, +b.h); z.l = Math.min(z.l, +b.l); z.c = +b.c; z.v += +(b.v || 0); }
      else out.push({ t: k, o: +b.o, h: +b.h, l: +b.l, c: +b.c, v: +(b.v || 0) }); }
    return out; }
  // seven voters on one timeframe's bars: +1 long / -1 short / 0 none, held until they change (first 150 bars: 0)
  function toolStates(B) {
    const N = B.length, o_ = B.map((b) => +b.o), h = B.map((b) => +b.h), l = B.map((b) => +b.l), c = B.map((b) => +b.c);
    const TR = c.map((x, i) => (i === 0 ? h[0] - l[0] : Math.max(h[i] - l[i], Math.abs(h[i] - c[i - 1]), Math.abs(l[i] - c[i - 1]))));
    const rma = (x, len) => { const out = new Array(N).fill(NaN); let s0 = 0; for (let i = 0; i < N; i++) { if (i < len - 1) s0 += x[i]; else if (i === len - 1) { s0 += x[i]; out[i] = s0 / len; } else out[i] = (out[i - 1] * (len - 1) + x[i]) / len; } return out; };
    const ema = (x, len) => { const a = 2 / (len + 1), out = [x[0]]; for (let i = 1; i < N; i++) out.push(a * x[i] + (1 - a) * out[i - 1]); return out; };
    const hold = (sig) => { let cur = 0; return sig.map((x) => (cur = x !== 0 ? x : cur)); };
    const S = { xs: xscalper(B).rows.map((r) => r.dir), major: xscalper(B, { major: true }).rows.map((r) => r.dir) };
    { // Range Filter (guikroth, 100 / 3 on close)
      const d = c.map((x, i) => (i ? Math.abs(x - c[i - 1]) : 0)), sm = ema(ema(d, 100), 199).map((x) => x * 3), sig = new Array(N).fill(0);
      let fp = 0, f = 0, pf = 0, upw = 0, dnw = 0, ci = 0;
      for (let i = 0; i < N; i++) { const x = c[i], r = sm[i]; f = x > fp ? (x - r < fp ? fp : x - r) : (x + r > fp ? fp : x + r);
        if (i > 0) { if (f > pf) { upw++; dnw = 0; } else if (f < pf) { dnw++; upw = 0; } }
        const lc = i > 0 && x > f && upw > 0, sc = i > 0 && x < f && dnw > 0, pci = ci; if (lc) ci = 1; else if (sc) ci = -1;
        if (lc && pci === -1) sig[i] = 1; if (sc && pci === 1) sig[i] = -1; pf = f; fp = f; }
      S.rangef = hold(sig); }
    { // Chandelier Exit (everget, 22 / 3, close)
      const a = rma(TR, 22).map((x) => 3 * x), sig = new Array(N).fill(0); let ls = NaN, ss = NaN, d = 1;
      for (let i = 0; i < N; i++) { if (Number.isNaN(a[i])) continue; let mx = -Infinity, mn = Infinity; for (let j = Math.max(0, i - 21); j <= i; j++) { mx = Math.max(mx, c[j]); mn = Math.min(mn, c[j]); }
        const l0 = mx - a[i], s0 = mn + a[i], lp = Number.isNaN(ls) ? l0 : ls, sp = Number.isNaN(ss) ? s0 : ss;
        ls = c[i - 1] > lp ? Math.max(l0, lp) : l0; ss = c[i - 1] < sp ? Math.min(s0, sp) : s0;
        const pd = d; d = c[i] > sp ? 1 : c[i] < lp ? -1 : d; if (d !== pd) sig[i] = d; }
      S.chand = hold(sig); }
    { // HalfTrend (everget, amplitude 2)
      const a2 = rma(TR, 100), sig = new Array(N).fill(0); let trend = 0, nxt = 0, maxLow = l[0], minHigh = h[0], up = 0, down = 0, upP = 0, downP = 0;
      for (let i = 1; i < N; i++) { const j0 = Math.max(0, i - 1), hp = Math.max(h[j0], h[i]), lp = Math.min(l[j0], l[i]);
        const hma = (h[j0] + h[i]) / 2, lma = (l[j0] + l[i]) / 2; // SMA(2) and highest/lowest of 2 bars
        const pt = trend;
        if (nxt === 1) { maxLow = Math.max(lp, maxLow); if (hma < maxLow && c[i] < l[i - 1]) { trend = 1; nxt = 0; minHigh = hp; } }
        else { minHigh = Math.min(hp, minHigh); if (lma > minHigh && c[i] > h[i - 1]) { trend = 0; nxt = 1; maxLow = lp; } }
        if (trend === 0) { if (pt !== 0) { up = downP; if (!Number.isNaN(a2[i])) sig[i] = 1; } else up = Math.max(maxLow, upP); }
        else { if (pt !== 1) { down = upP; if (!Number.isNaN(a2[i])) sig[i] = -1; } else down = Math.min(minHigh, downP); }
        upP = up; downP = down; }
      S.halftr = hold(sig); }
    { // Swing Failure Pattern (LuxAlgo, swings 5: pivot 5/1, wick through, close back, then a close past the opposite extreme)
      const sig = new Array(N).fill(0); let swH = NaN, bxH = -1, swL = NaN, bxL = -1, aH = false, cH = true, pH = 0, oH = 0, sbH = 0, aL = false, cL = true, pL = 0, oL = 0, sbL = 0;
      for (let i = 6; i < N; i++) { const p = i - 1; let ph = h[i] < h[p], pl = l[i] > l[p];
        for (let j = p - 5; j < p; j++) { if (h[j] >= h[p]) ph = false; if (l[j] <= l[p]) pl = false; }
        if (ph) { swH = h[p]; bxH = p; }
        if (bxH >= 0 && h[i] > swH && o_[i] < swH && c[i] < swH) { let op = swH; for (let k = bxH + 1; k < i; k++) if (l[k] < op) op = l[k]; aH = true; cH = false; pH = swH; oH = op; sbH = bxH; }
        if (aH && !cH && c[i] < oH) { cH = true; sig[i] = -1; }
        if (aH && (i - sbH > 500 || c[i] > pH)) aH = false;
        if (pl) { swL = l[p]; bxL = p; }
        if (bxL >= 0 && l[i] < swL && o_[i] > swL && c[i] > swL) { let op = swL; for (let k = bxL + 1; k < i; k++) if (h[k] > op) op = h[k]; aL = true; cL = false; pL = swL; oL = op; sbL = bxL; }
        if (aL && !cL && c[i] > oL) { cL = true; sig[i] = 1; }
        if (aL && (i - sbL > 500 || c[i] < pL)) aL = false; }
      S.sfp = hold(sig); }
    { // Nadaraya-Watson (jdehorty rational quadratic, h 8, alpha 8, from bar 25): the kernel line's slope
      const w = []; for (let k = 0; k < 27; k++) w.push(Math.pow(1 + (k * k) / (8 * 8 * 2 * 8), -8));
      const ws = w.reduce((x, y) => x + y, 0), y = c.map((_, i) => { if (i < 26) return NaN; let s0 = 0; for (let k = 0; k < 27; k++) s0 += c[i - k] * w[k]; return s0 / ws; });
      S.nw = hold(y.map((v, i) => (i > 0 && !Number.isNaN(v) && !Number.isNaN(y[i - 1]) ? Math.sign(v - y[i - 1]) : 0))); }
    for (const k in S) for (let i = 0; i < Math.min(150, N); i++) S[k][i] = 0;
    return S;
  }
}

