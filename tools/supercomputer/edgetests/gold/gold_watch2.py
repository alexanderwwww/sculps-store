# Watched no-stop version with Alex's direction (12 Dec 2026, "why the fuck would you long that ... the market didn't close bullish").
# direction: reverse_ny (old rule) | follow_close (NY close vs price at 15:00 NY = 22:00 Athens) | follow_session (NY close vs NY open)
# tmode: pivot (old: last NY pivot, skip if already passed) | next (nearest untaken NY pivot beyond the entry, else NY low/high, else ride)
#        | ride (no target: held until the watch says wrong, trade 2 starts, or 16:40 NY)
import os
import sys, bisect, datetime as dt, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gold_two_v2 as G
from gold_two_v2 import thirty, tday, m_of, pivots, close_beyond, walk, pnl, SPREAD, USD_PT, NY, HIS

def run_watch2(a, d0, d1, action="reverse", direction="reverse_ny", tmode="pivot", t1_delay=0, side_cfg=None, C=None):
    cfg = side_cfg or HIS
    C = C if C is not None else thirty(a); t1m = a[:, 0].astype(np.int64); days = sorted({tday(c[0]) for c in C}); out = []
    idx_day = {}
    for i, c in enumerate(C): idx_day.setdefault(tday(c[0]), []).append(i)
    def leg_trade(side, t_in, e, tgt, level, cut, i_from, until_ms):
        brk = close_beyond(C, i_from, min(cut, until_ms or cut), side, level, after_ms=t_in - 1799999)
        w = walk(a, t1m, t_in, side, None, tgt, brk or cut, until_ms=until_ms)
        if not w: return []
        if not (brk and w[2] == "time" and w[0] >= brk - 60000): return [(side, t_in, e, w[0], w[1], w[2])]
        legs = [(side, t_in, e, w[0], w[1], "watched: out")]
        if action == "reverse":
            k = bisect.bisect_left(t1m, w[0]); s2_ = "sell" if side == "buy" else "buy"
            if k < len(t1m):
                e2 = float(a[k, 1]) + (SPREAD if s2_ == "buy" else 0.0)
                back = close_beyond(C, i_from, min(cut, until_ms or cut), s2_, level, after_ms=int(t1m[k]))
                w2 = walk(a, t1m, int(t1m[k]), s2_, None, None, back or cut, until_ms=until_ms)
                if w2: legs.append((s2_, int(t1m[k]), e2, w2[0], w2[1], "watched: reversed, " + ("level taken back" if back and w2[0] >= back - 60000 and w2[2] == "time" else w2[2])))
        return legs
    for n, d in enumerate(days):
        if not (d0 <= d <= d1) or n == 0: continue
        nd = days[n - 1]
        nyi = [i for i in idx_day[nd] if 480 <= m_of(C[i][0]) < 1020]
        asia = [i for i in idx_day[d] if m_of(C[i][0]) >= 1080 or m_of(C[i][0]) < 180]
        if len(nyi) < 14 or not asia: continue
        H = max(C[i][2] for i in nyi); L = min(C[i][3] for i in nyi)
        if direction == "reverse_ny":
            tH = max(C[i][0] for i in nyi if C[i][2] == H); tL = max(C[i][0] for i in nyi if C[i][3] == L)
            s1 = "sell" if tH > tL else "buy"; lvl1 = H if s1 == "sell" else L
        else:
            late = [i for i in nyi if m_of(C[i][0]) >= 900]
            if not late: continue
            c_close = C[nyi[-1]][4]; ref = C[late[0]][1] if direction == "follow_close" else C[nyi[0]][1]
            if c_close == ref: continue
            s1 = "sell" if c_close < ref else "buy"
            lvl1 = max(C[i][2] for i in late) if s1 == "sell" else min(C[i][3] for i in late)
        s2 = "buy" if s1 == "sell" else "sell"
        pl = pivots(C, nyi[0], nyi[-1], "low" if s1 == "sell" else "high")
        if tmode == "pivot" and not pl: continue
        lv = [float(C[j][3] if s1 == "sell" else C[j][2]) for j in pl]
        cut = dt.datetime.combine(d, dt.time(16, 40), NY).timestamp() * 1000
        i0 = asia[0]; t_in1, o1 = int(C[i0][0]), float(C[i0][1])
        if t1_delay:
            k = bisect.bisect_left(t1m, t_in1 + t1_delay * 60000)
            if k >= len(t1m): continue
            t_in1, o1 = int(t1m[k]), float(a[k, 1])
        X = float(L if s1 == "sell" else H)
        beyond = (lambda v: v < o1) if s1 == "sell" else (lambda v: v > o1)
        if tmode == "pivot": liq = lv[-1]
        elif tmode == "next":
            cand = [v for v in lv + [X] if beyond(v)]
            liq = (max(cand) if s1 == "sell" else min(cand)) if cand else None
        else: liq = None
        sw = liq if liq is not None else X
        swept = False; trig = None; ext = None
        for i in asia:
            c = C[i]
            ext = (c[3] if ext is None else min(ext, c[3])) if s1 == "sell" else (c[2] if ext is None else max(ext, c[2]))
            if not swept and ((s1 == "sell" and c[3] < sw) or (s1 == "buy" and c[2] > sw)): swept = True
            if not swept: continue
            if not (m_of(c[0]) >= 1080 or m_of(c[0]) < 180): break
            pv = [j for j in pivots(C, i - 40, i, "high" if s2 == "buy" else "low") if j + 1 < i]
            if not pv: continue
            lvl = C[pv[-1]][2] if s2 == "buy" else C[pv[-1]][3]
            if (s2 == "buy" and c[4] > lvl) or (s2 == "sell" and c[4] < lvl):
                trig = (i, c[0] + 1800000, c[4], lvl, ext); break
        rec = dict(day=str(d), s1=s1, liq=None if liq is None else round(liq, 2), lvl1=round(float(lvl1), 2), legs=[])
        if (trig is None or t_in1 < trig[1]) and (liq is None or beyond(liq)):
            e1 = o1 + (SPREAD if s1 == "buy" else 0.0)
            rec["legs"] += [("t1",) + x for x in leg_trade(s1, t_in1, e1, liq, lvl1, cut, i0, trig[1] if trig else None)]
        if trig:
            i, t_in, px, lvl, ext_ = trig
            pct2, rr = cfg[s2]; e2 = px + (SPREAD if s2 == "buy" else 0.0)
            tg2 = e2 + rr * e2 * pct2 if s2 == "buy" else e2 - rr * e2 * pct2
            rec["legs"] += [("t2",) + x for x in leg_trade(s2, int(t_in), e2, tg2, ext_, cut, i + 1, None)]
        rec["legs"] = [dict(trade=x[0], side=x[1], t_in=int(x[2]), e=round(float(x[3]), 2), t_out=int(x[4]), x=round(float(x[5]), 2), how=x[6],
                            usd=round(float(pnl(x[1], x[3], x[5]) * USD_PT), 2)) for x in rec["legs"]]
        if rec["legs"]: out.append(rec)
    return out
