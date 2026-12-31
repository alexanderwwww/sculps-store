import sys, csv, collections
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars, numpy as np
D = '/tmp/claude-0/s/243845055370/scratchpad/evalteam/'
B = bars.load('nq', '1m')
O, H, L, C, V = B.o, B.h, B.l, B.c, B.v
M = B.hour.astype(np.int32) * 60 + B.minute.astype(np.int32)
dates = B.ny_date.astype(str)
COST = 0.5
# 24h SMA of 1m closes (1380 bars ~ one session), value at index i = mean of C[i-1379..i]
cs = np.concatenate([[0], np.cumsum(C)])
def sma(i, n=1380):
    return None if i < n - 1 else (cs[i + 1] - cs[i + 1 - n]) / n
# group RTH per day: index of each minute 570..959
days = collections.OrderedDict()
rth = np.where((M >= 570) & (M < 960))[0]
for i in rth:
    days.setdefault(dates[i], {})[int(M[i])] = int(i)
days = collections.OrderedDict((d, v) for d, v in days.items() if 570 in v and 959 in v and len(v) >= 380)

def walk(idx, side, e, stop, tgt):
    """walk 1m bars idx list; stop before target; exit at last bar close. returns exit, mae"""
    mae = 0.0
    for i in idx:
        if side > 0:
            if L[i] <= stop:
                x = min(O[i], stop); mae = max(mae, e - min(L[i], x)); return x, max(mae, e - x)
            mae = max(mae, e - L[i])
            if tgt is not None and H[i] >= tgt: return max(O[i], tgt), mae
        else:
            if H[i] >= stop:
                x = max(O[i], stop); mae = max(mae, max(H[i], x) - e); return x, max(mae, x - e)
            mae = max(mae, H[i] - e)
            if tgt is not None and L[i] <= tgt: return min(O[i], tgt), mae
    return C[idx[-1]], mae

def orb(R, trend):
    out = []
    for d, mm in days.items():
        if not all(k in mm for k in range(570, 575)) or 575 not in mm: continue
        f = [mm[k] for k in range(570, 575)]
        o, c = O[f[0]], C[f[-1]]; h, l = H[f].max(), L[f].min()
        if c == o: continue
        side = 1 if c > o else -1
        if trend:
            s = sma(f[-1])
            if s is None or (side > 0 and c <= s) or (side < 0 and c >= s): continue
        e = O[mm[575]]; stop = l if side > 0 else h; risk = (e - stop) * side
        if risk <= 0: continue
        tgt = e + side * R * risk
        idx = [mm[k] for k in range(575, 960) if k in mm]
        x, mae = walk(idx, side, e, stop, tgt)
        out.append((d, (x - e) * side - COST, mae))
    return out

def noise():
    out = []; dl = list(days.keys())
    for k in range(15, len(dl)):
        d = dl[k]; mm = days[d]; pc = C[days[dl[k - 1]][959]]; o = O[mm[570]]
        P = [days[dl[q]] for q in range(k - 14, k)]
        idx = [mm[m] for m in range(570, 960) if m in mm]
        tp = (H[idx] + L[idx] + C[idx]) / 3; vv = V[idx]
        cv = np.cumsum(tp * vv) / np.maximum(np.cumsum(vv), 1e-12)
        pos = 0; e = None; mae = 0.0; last = None
        for T in range(600, 961, 30):
            bi = T - 1  # bar ending at T
            if bi not in mm: continue
            j = mm[bi]; p = C[j]
            pos_in_idx = idx.index(j)
            sig = np.mean([abs(C[q[bi]] / O[q[570]] - 1) for q in P if bi in q])
            UB, LB = max(o, pc) * (1 + sig), min(o, pc) * (1 - sig); v = cv[pos_in_idx]
            if pos:  # update mae over bars since last check
                seg = idx[last + 1:pos_in_idx + 1]
                if seg:
                    mae = max(mae, (e - L[seg].min()) if pos > 0 else (H[seg].max() - e))
            ex = T == 960 or (pos > 0 and p < max(UB, v)) or (pos < 0 and p > min(LB, v))
            if pos and ex:
                out.append((d, (p - e) * pos - COST, max(mae, 0.0))); pos = 0
            if T == 960: break
            if not pos:
                if p > max(UB, v): pos = 1
                elif p < min(LB, v): pos = -1
                if pos: e = p; mae = 0.0
            last = pos_in_idx
    return out

def write(name, rows):
    with open(D + f'trades_{name}.csv', 'w') as f:
        w = csv.writer(f); w.writerow(['date', 'pnl_pts', 'mae_pts'])
        for d, p, m in rows: w.writerow([d, f'{p:.2f}', f'{m:.2f}'])

def peryear(rows):
    y = collections.defaultdict(lambda: [0, 0.0])
    for d, p, m in rows: y[d[:4]][0] += 1; y[d[:4]][1] += p
    return '  '.join(f"{k}:{v[1]:+.0f}({v[0]})" for k, v in sorted(y.items()))

if __name__ == '__main__':
    res = {}
    for trend in (False, True):
        for R in (2, 3, 5, 10):
            rows = orb(R, trend); nm = f'orb_R{R}_{"trend" if trend else "all"}'
            res[nm] = rows; write(nm, rows)
            isr = [p for d, p, m in rows if d < '2025']
            print(f'{nm:18s} n {len(rows)} IS mean {np.mean(isr):+.2f} IS tot {sum(isr):+.0f} | {peryear(rows)}')
    nz = noise(); write('noise', nz)
    print('noise', len(nz), peryear(nz))
