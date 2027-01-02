"""Independent re-check of candidate onb_pyr from raw 1-minute bars (bars.load), no day matrices, own VWAP/EMA code."""
import sys, numpy as np, pickle, json
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars
b = bars.load('nq', '1m'); m = b.ny_date >= np.datetime64('2024-06-01'); b = b.sel(m)
mins = b.hour.astype(int) * 60 + b.minute.astype(int)
P = dict(stop=15, step=60, adds=1, lock=40)
# 5m RTH closes continuous for EMA (bars at 09:30..15:55 starts)
rth = (mins >= 570) & (mins < 960)
dates = np.unique(b.ny_date)
res = {}
ema = {9: None, 21: None, 50: None}; closes5 = []
def upd(c):
    for n in ema:
        a = 2 / (n + 1); ema[n] = c if ema[n] is None else ema[n] + a * (c - ema[n])
idx_by_day = {}
for i, dd in enumerate(b.ny_date): idx_by_day.setdefault(dd, []).append(i)
for dd in dates:
    I = np.array(idx_by_day[dd]); mm = mins[I]
    pre = I[(b.hour[I] >= 18) | (mm < 570)]
    R = I[(mm >= 570) & (mm < 960)]
    if len(R) < 300 or len(pre) == 0:
        continue
    onh, onl = b.h[pre].max(), b.l[pre].min()
    o, h, l, c, v = b.o[R], b.h[R], b.l[R], b.c[R], np.maximum(b.v[R], 1e-6); rm = mins[R] - 570
    tp = (h + l + c) / 3; vw = np.cumsum(tp * v) / np.cumsum(v)
    e_at = {}   # ema state known at minute boundary of 5m bar end
    snap = (ema[9], ema[21], ema[50])   # last finished 5m bar of previous day
    states = {}
    # iterate minutes; enter rule
    trade = None
    last5 = None
    for t in range(len(R)):
        mn = rm[t]
        # 5m bar completes at minute mn if (mn+1)%5==0 -> update ema after the minute closes
        if trade is None and mn < 30 and t + 1 < len(R):
            side = 1 if (o[0] < onh and c[t] > onh) else (-1 if (o[0] > onl and c[t] < onl) else 0)
            if side:
                e9, e21, e50 = ema[9], ema[21], ema[50]
                okf = e9 is not None and ((c[t] - vw[t]) * side > 0) and ((side > 0 and e9 > e21 > e50) or (side < 0 and e9 < e21 < e50))
                trade = 'skip' if not okf else (side, t + 1)
        if (mn + 1) % 5 == 0: upd(c[t])
    if trade and trade != 'skip':
        side, j = trade; fills = [o[j]]; st = o[j] - side * P['stop']; pend = False; pnl = None
        for i in range(j, len(R)):
            if pend: fills.append(o[i]); pend = False; st = max(st, o[i] - P['lock']) if side > 0 else min(st, o[i] + P['lock'])
            if (side > 0 and l[i] <= st) or (side < 0 and h[i] >= st):
                px = min(st, o[i]) if side > 0 else max(st, o[i]); pnl = sum((px - f) * side for f in fills); break
            if len(fills) <= P['adds'] and (c[i] - fills[-1]) * side >= P['step']: pend = True
        if pnl is None: pnl = sum((c[-1] - f) * side for f in fills)
        res[str(dd)] = (round(pnl - 1.5 * (len(fills) - 1), 2), len(fills))
S = pickle.load(open('s4_s5.pkl', 'rb'))
p = {'start': 0, 'lastentry': 30, 'stop': 15, 'step': 60, 'adds': 1, 'lock': 40, 'filt': 'vw+ema'}
k = [k for k in S['trades'] if json.dumps(p, sort_keys=True) in k][0]; tr = S['trades'][k]
sys.path.insert(0, '.'); import core
d = core.build()
eng = {str(d['dates'][t[0]]): round(t[1], 2) for t in tr}
both = sorted(set(eng) | set(res)); diff = [(x, eng.get(x), res.get(x)) for x in both if x >= '2025-01-01' and (eng.get(x) is None or res.get(x) is None or abs(eng[x] - res[x][0]) > 0.5)]
print('engine trades', len([x for x in eng if x >= '2025-01-01']), 'independent', len([x for x in res if x >= '2025-01-01']), 'mismatches', len(diff))
for x in diff[:15]: print('  ', x)
for x in ('2026-11-05', '2026-06-05', '2026-08-04'): print(x, eng.get(x), res.get(x))
