import sys, numpy as np, collections
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars
COST = 0.5
M = bars.load('nq', '1m')
mt = M.t; mh = M.h; ml = M.l; mo = M.o; mc = M.c
mtod = M.hour.astype(np.int32) * 60 + M.minute.astype(np.int32)
mdate = M.ny_date

def exit_sim(t_entry, d, entry, stop, target, flat=960):
    """walk 1m bars from first bar starting >= t_entry, same NY date, flat at 16:00 NY (bar start >= 16:00 -> exit at its open)."""
    k = np.searchsorted(mt, t_entry)
    if k >= len(mt): return None
    day = mdate[k - 1] if k > 0 else mdate[k]
    mae = 0.0
    while k < len(mt) and mdate[k] == day:
        if mtod[k] >= flat:
            return (mo[k] - entry) * d - COST, mae, k
        if d > 0:
            mae = max(mae, entry - ml[k])
            if ml[k] <= stop: return stop - entry - COST, max(mae, entry - stop), k
            if mh[k] >= target: return target - entry - COST, mae, k
        else:
            mae = max(mae, mh[k] - entry)
            if mh[k] >= stop: return entry - stop - COST, max(mae, stop - entry), k
            if ml[k] <= target: return entry - target - COST, mae, k
        k += 1
    k -= 1
    return (mc[k] - entry) * d - COST, mae, k

def atr(B, n=14):
    pc = np.r_[B.c[0], B.c[:-1]]
    tr = np.maximum(B.h - B.l, np.maximum(abs(B.h - pc), abs(B.l - pc)))
    a = np.convolve(tr, np.ones(n) / n)[:len(tr)]
    a[:n] = np.nan
    return a

# ---------------- system 1: break + retest ----------------
F = bars.load('nq', '15m')
ftod_close = (F.hour.astype(np.int32) * 60 + F.minute.astype(np.int32) + 15)
A15 = atr(F)
hi48 = np.full(len(F), np.nan); lo48 = np.full(len(F), np.nan)
from numpy.lib.stride_tricks import sliding_window_view as swv
hi48[48:] = swv(F.h, 48).max(1)[:-1]; lo48[48:] = swv(F.l, 48).min(1)[:-1]

def retest(win, stopmode, R):
    lo_w, hi_w = win
    out = []; busy_until = 0
    n = len(F)
    for i in range(49, n - 9):
        for d in (1, -1):
            edge = hi48[i] if d > 0 else lo48[i]
            pedge = hi48[i - 1] if d > 0 else lo48[i - 1]
            if not ((F.c[i] - edge) * d > 0 and (F.c[i - 1] - pedge) * d <= 0): continue
            for j in range(i + 1, i + 9):
                if F.ny_date[j] != F.ny_date[i]: break
                if (F.c[j] - edge) * d <= 0: break          # closed back inside -> failed break
                touched = (F.l[j] <= edge) if d > 0 else (F.h[j] >= edge)
                if not touched: continue
                tc = ftod_close[j]
                if not (lo_w <= tc <= hi_w): break
                te = F.t[j] + 900
                if te < busy_until: break
                e = F.c[j]
                if stopmode == 'candle':
                    s = (F.l[j] - 1) if d > 0 else (F.h[j] + 1)
                else:
                    s = e - d * stopmode * A15[j]
                r = (e - s) * d
                if not r > 0: break
                res = exit_sim(te, d, e, s, e + d * R * r)
                if res:
                    out.append((str(F.ny_date[j]), res[0], res[1])); busy_until = mt[res[2]] + 60
                break
    return out

# ---------------- system 2: CRT ----------------
def resample(tfm):
    g = mt // (tfm * 60)
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    end = np.r_[idx[1:], len(mt)]
    return dict(t=mt[idx], o=mo[idx], h=np.maximum.reduceat(mh, idx), l=np.minimum.reduceat(ml, idx),
                c=mc[end - 1], date=mdate[idx], tod=mtod[idx])

def crt(tfm, trig, tgt):
    X = resample(tfm)
    out = []
    # per day: 4h UTC candle = last full UTC-aligned 4h ending <= 09:30 NY
    days = collections.OrderedDict()
    for k in np.flatnonzero((mtod == 570)):
        days[str(mdate[k])] = k
    for ds, k930 in days.items():
        t930 = mt[k930]
        end4 = (t930 // 14400) * 14400; st4 = end4 - 14400
        a = np.searchsorted(mt, st4); b = np.searchsorted(mt, end4)
        if b - a < 200: continue
        H = mh[a:b].max(); L = ml[a:b].min()
        # bars of tf from end4 to 11:30 NY
        xa = np.searchsorted(X['t'], end4); xb = np.searchsorted(X['t'], t930 + 120 * 60)
        upx = None; dnx = None; prev_out = 0
        for x in range(xa, xb):
            if X['date'][x] != mdate[k930]: continue
            h, l, c = X['h'][x], X['l'][x], X['c'][x]
            if h > H: upx = max(upx or h, h)
            if l < L: dnx = min(dnx or l, l)
            if upx is not None and dnx is not None: break          # both sides swept -> no trade
            tclose = X['t'][x] + tfm * 60
            inside = L < c < H
            fresh = (h > H or l < L) or prev_out
            prev_out = 1 if (c >= H or c <= L) else 0
            if tclose < t930 or tclose > t930 + 120 * 60: continue
            if not inside or (upx is None and dnx is None): continue
            if trig == 'strict' and not fresh: continue
            d = -1 if upx is not None else 1
            e = c; s = (upx + 1) if d < 0 else (dnx - 1)
            r = (e - s) * d
            if r <= 0: break
            T = (L if d < 0 else H) if tgt == 'far' else e + d * 2 * r
            if (T - e) * d <= 0: break
            res = exit_sim(tclose, d, e, s, T)
            if res: out.append((ds, res[0], res[1]))
            break
    return out

def stats(tr, label):
    y = collections.defaultdict(list)
    for dte, p, m in tr: y[dte[:4]].append(p)
    isp = [p for dte, p, m in tr if dte < '2025']
    s = '  '.join(f"{k}:{sum(v):+7.0f}({len(v)})" for k, v in sorted(y.items()))
    print(f"{label:34s} IS n{len(isp)} {sum(isp):+7.0f} pts avg {np.mean(isp) if isp else 0:+.2f} | {s}", flush=True)
    return sum(isp)

def write(tr, name):
    with open(f'/tmp/claude-0/s/243845055370/scratchpad/evalteam/trades_{name}.csv', 'w') as f:
        f.write('date,pnl_pts,mae_pts\n')
        for dte, p, m in tr: f.write(f"{dte},{p:.2f},{max(0,m):.2f}\n")

if __name__ == '__main__':
    best = None
    for win in [(480, 720), (570, 900)]:
        for sm in ['candle', 1.0, 1.5]:
            for R in [2, 3]:
                tr = retest(win, sm, R); v = stats(tr, f"RT win{win} stop{sm} {R}R")
                if best is None or v > best[0]: best = (v, tr, (win, sm, R))
    print('BEST retest', best[2]); write(best[1], 'retest')
    best = None
    for tfm in [5, 15]:
        for trig in ['strict', 'loose']:
            for tgt in ['far', '2R']:
                tr = crt(tfm, trig, tgt); v = stats(tr, f"CRT {tfm}m {trig} {tgt}")
                if best is None or v > best[0]: best = (v, tr, (tfm, trig, tgt))
    print('BEST crt', best[2]); write(best[1], 'crt')
