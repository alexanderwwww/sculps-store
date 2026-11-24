# X Scalper v2 signals, line for line from tools/supercomputer/pine/xscalper.js (the calibrated Pro Scalper logic: Kalman of hl2
# with gains 0.9 / 0.005, ATR = SMA(TR, 7), bands at 2 ATR ratcheted like ta.supertrend, a flip on the close), plus the
# overbought/oversold clouds and the TP marks. Ported so the degen engine can score every coin every second without starting
# node; test/test_degen.py proves it gives the same rows, signals and marks as the JS on random and real candles.
# bars: [{t,o,h,l,c,v}] oldest first -> {"dir": [...], "signals": [{i,t,side,entry}], "marks": [{i,t,kind,side,price}], "ob": [...], "os": [...]}
def xscalper(bars, factor=2.0, stAtr=7, g1=0.9, g2=0.005, atrLen=14, cloudLen=14, obMult=2.0, osMult=2.0):
    has_vol = any((b.get("v") or 0) > 0 for b in bars)
    vol = (lambda b: float(b.get("v") or 0)) if has_vol else (lambda b: 1.0)
    kf = None; velo = 0.0; up = dn = None; d = 1
    trs, trc, hh, ll = [], [], [], []
    dirs, signals, marks, obs, oss = [], [], [], [], []
    for i, b in enumerate(bars):
        c, h, l = float(b["c"]), float(b["h"]), float(b["l"]); hl2 = (h + l) / 2
        if kf is None: kf = hl2
        else: dd = hl2 - kf; velo = velo + dd * g2; kf = kf + dd * g1 + velo
        kal = kf
        tr = h - l if i == 0 else max(h - l, abs(h - float(bars[i - 1]["c"])), abs(l - float(bars[i - 1]["c"])))
        trs.append(tr); trs = trs[-stAtr:]
        atr = sum(trs) / stAtr if len(trs) >= stAtr else None
        trc.append(tr); trc = trc[-atrLen:]
        atrC = sum(trc) / atrLen if len(trc) >= atrLen else None
        upP, dnP = up, dn; pc = float(bars[i - 1]["c"]) if i > 0 else None
        if atr is not None:
            up0, dn0 = kal - factor * atr, kal + factor * atr
            up = max(up0, upP) if (upP is not None and pc is not None and pc > upP) else up0
            dn = min(dn0, dnP) if (dnP is not None and pc is not None and pc < dnP) else dn0
        before = d
        if upP is not None and dnP is not None and up is not None:
            d = (1 if c > dn else -1) if d == -1 else (-1 if c < up else 1)
        hiN = max(float(x["h"]) for x in bars[max(0, i - cloudLen + 1):i + 1]); loN = min(float(x["l"]) for x in bars[max(0, i - cloudLen + 1):i + 1])
        hh.append((hiN, vol(b))); ll.append((loN, vol(b)))
        ob = os_ = None
        if i >= 2 * cloudLen - 2 and atrC is not None:
            def vw(arr):
                s = w = 0.0
                for x, v in arr[-cloudLen:]: s += x * v; w += v
                return s / w if w > 0 else None
            H, L = vw(hh), vw(ll); sOB, sOS = obMult * atrC * 0.2, osMult * atrC * 0.2
            if H is not None and L is not None:
                ob = [H + atrC * 0.25 + k * sOB for k in range(4)]; os_ = [L - atrC * 0.25 - k * sOS for k in range(4)]
        inOB = ob is not None and h >= ob[3]; inOS = os_ is not None and l <= os_[3]
        if d == -1 and inOS and i > 0 and h >= float(bars[i - 1]["h"]): marks.append({"i": i, "t": b["t"], "kind": "TP", "side": "down", "price": l})
        if d == 1 and inOB and i > 0 and l <= float(bars[i - 1]["l"]): marks.append({"i": i, "t": b["t"], "kind": "TP", "side": "up", "price": h})
        pOB = obs[-1] if obs else None; pOS = oss[-1] if oss else None
        ph = (float(bars[i - 1]["h"]) + float(bars[i - 1]["l"])) / 2 if i > 0 else None
        if os_ and pOS and ph is not None and ph <= pOS[3] and hl2 > os_[3]: marks.append({"i": i, "t": b["t"], "kind": "REV", "side": "up", "price": l})
        if ob and pOB and ph is not None and ph >= pOB[3] and hl2 < ob[3]: marks.append({"i": i, "t": b["t"], "kind": "REV", "side": "down", "price": h})
        dirs.append(d); obs.append(ob); oss.append(os_)
        if atr is not None and before != d and i > stAtr + 1:
            signals.append({"i": i, "t": b["t"], "side": "BUY" if d == 1 else "SELL", "entry": c})
    return {"dir": dirs, "signals": signals, "marks": marks, "ob": obs, "os": oss}
