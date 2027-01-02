"""Adversarial independent re-implementation (gold): Asia range break stop-at-mid, and London follow at 08:20.
Own day building (present bars only, no forward fill), own fills, own minute-path account."""
import sys, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars
OUT = '/tmp/claude-0/s/243845055370/scratchpad/k1000/adv_verify/'
PT, COST = 10.0, 0.71
b = bars.load('gold', '1m'); b = b.sel(b.ny_date >= np.datetime64('2024-10-01'))
ms = ((b.hour.astype(int) - 18) % 24) * 60 + b.minute.astype(int)   # minutes since 18:00
bounds = np.r_[0, np.where(np.diff(b.ny_date.astype('int64')) != 0)[0] + 1, len(b)]
days = []
for a, z in zip(bounds[:-1], bounds[1:]):
    if z - a < 900: continue
    days.append(dict(date=str(b.ny_date[a]), a=a, z=z))
dates = np.array([d['date'] for d in days])
rng_full = np.array([b.h[d['a']:d['z']].max() - b.l[d['a']:d['z']].min() for d in days])
def M(h, m=0): return ((h - 18) % 24) * 60 + m
FLAT = M(16, 55)

def manage(o, h, l, c, m, j, side, entry, stop, tgt, fill_bar):
    """minute by minute from index j; returns worst-mark list (pts), pnl pts"""
    W = []
    for i in range(j, len(o)):
        if m[i] > FLAT: return W, (c[i - 1] - entry) * side    # flat at the 16:55 close
        first = fill_bar and i == j
        if side > 0:
            if not first and o[i] <= stop: W.append(o[i] - entry); return W, o[i] - entry
            if l[i] <= stop: W.append(stop - entry); return W, stop - entry
            W.append(l[i] - entry)
            if tgt is not None and not first and h[i] >= tgt: return W, tgt - entry
        else:
            if not first and o[i] >= stop: W.append(entry - o[i]); return W, entry - o[i]
            if h[i] >= stop: W.append(entry - stop); return W, entry - stop
            W.append(entry - h[i])
            if tgt is not None and not first and l[i] <= tgt: return W, entry - tgt
        if m[i] == FLAT: return W, (c[i] - entry) * side
    return W, (c[-1] - entry) * side

def asia():
    T = {}
    for k, d in enumerate(days):
        a, z = d['a'], d['z']; o, h, l, c, m = b.o[a:z], b.h[a:z], b.l[a:z], b.c[a:z], ms[a:z]
        R = m < M(2);
        if R.sum() < 200: continue
        hi, lo = h[R].max(), l[R].min(); mid = (hi + lo) / 2; rg = hi - lo
        up, dn = hi + 0.2, lo - 0.2
        for i in np.where((m >= M(2)) & (m < M(11)))[0]:
            u = h[i] >= up; dd = l[i] <= dn
            if u and dd: break                      # both sides in one minute: ambiguous -> skip the day
            if u or dd:
                s = 1 if u else -1
                px = max(o[i], up) if s > 0 else min(o[i], dn)
                st = mid - 0.2 if s > 0 else mid + 0.2
                tg = hi + 0.5 * rg if s > 0 else lo - 0.5 * rg
                if (px - st) * s <= 0: break
                W, p = manage(o, h, l, c, m, i, s, px, st, tg, True)
                T[k] = dict(W=np.array(W), pnl=p, risk=abs(px - st)); break
    return T

def follow():
    T = {}
    for k, d in enumerate(days):
        if k < 10: continue
        adr = rng_full[k - 10:k].mean()
        a, z = d['a'], d['z']; o, h, l, c, m = b.o[a:z], b.h[a:z], b.l[a:z], b.c[a:z], ms[a:z]
        i0 = np.where(m >= M(2))[0]; ie = np.where(m >= M(8, 20))[0]
        if not len(i0) or not len(ie) or m[ie[0]] > M(8, 25): continue
        j = ie[0]; mv = c[j - 1] - o[i0[0]]
        if abs(mv) < 0.2 * adr: continue
        s = 1 if mv > 0 else -1; e = o[j]
        W, p = manage(o, h, l, c, m, j, s, e, e - s * 0.25 * adr, e + s * 0.5 * adr, False)
        T[k] = dict(W=np.array(W), pnl=p, risk=0.25 * adr)
    return T

MODELS = {
 'A_eval50': dict(start=50000, room=2000, lock=50100, dll=1200, direct=None, maxq=40, target=3000),
 'B_direct50': dict(start=50000, room=2000, lock=50100, dll=1200, direct=52100, maxq=40),
 'C_direct150': dict(start=150000, room=5000, lock=150100, dll=3000, direct=155100, maxq=100),
 'D_eval150': dict(start=150000, room=4500, lock=150100, dll=3000, direct=None, maxq=100, target=9000),
 'D_eval150_nodll': dict(start=150000, room=4500, lock=150100, dll=None, direct=None, maxq=100, target=9000),
}
def account(T, ks, model, size, cap=None):
    Mo = MODELS[model]; bal = Mo['start']; peak = bal; burns = 0; dips = 0; passes = []; seg = []; dpl = []; nt = 0; wins = 0
    for k in ks:
        floor = min(peak - Mo['room'], Mo['lock'])
        lim = 1e12 if Mo['dll'] is None else Mo['dll']
        if Mo['direct'] and peak > Mo['direct']: lim = max(lim, 0.6 * (peak - Mo['start']))
        mx = Mo['maxq']
        if cap: lim = min(lim, cap[0]); mx = min(mx, cap[1])
        day = 0.0; t = T.get(k)
        if t is not None:
            q = size if isinstance(size, int) else int(size[1] // ((t['risk'] + COST) * PT))
            q = min(q, mx)
            if q > 0:
                Wd = t['W'] * q * PT; cost = COST * PT * q
                day = (-lim - cost) if (Wd <= -lim).any() else t['pnl'] * q * PT - cost
                if bal + max(Wd.min(), -lim) <= floor: dips += 1
                nt += 1; wins += day > 0
        bal += day; dpl.append(day); seg.append(day)
        if bal <= floor: burns += 1; bal = Mo['start']; peak = bal; seg = []; continue
        peak = max(peak, bal)
        if 'target' in Mo:
            prof = bal - Mo['start']
            if prof >= Mo['target'] and max(seg) <= 0.4 * prof: passes.append(len(seg)); bal = Mo['start']; peak = bal; seg = []
    dp = np.array(dpl); n = len(ks)
    return dict(per_day=round(dp.sum() / n, 1), days=n, trades=nt, win=round(100 * wins / max(nt, 1), 1), burns=burns, dips=dips,
                worst=round(dp.min()), best=round(dp.max()), passes=passes)

W = {'tune': ('2026-01-01', '2026-06-11'), 'test': ('2026-06-12', '2026-12-11'), 'full': ('2026-01-01', '2026-12-11'), 'y2025': ('2025-01-01', '2025-12-31')}
KS = {w: [k for k in range(len(days)) if a <= dates[k] <= z] for w, (a, z) in W.items()}
A, F = asia(), follow()
rows = [('asia', A, 'A_eval50', 1, None), ('asia', A, 'B_direct50', 2, None), ('asia', A, 'C_direct150', 5, None), ('asia', A, 'D_eval150', 4, None),
        ('asia', A, 'D_eval150_nodll', 3, None), ('asia r41', A, 'B_direct50', 1, (500, 15)), ('asia r41', A, 'C_direct150', 2, (500, 15)),
        ('follow', F, 'A_eval50', 1, None), ('follow', F, 'B_direct50', 1, None), ('follow', F, 'C_direct150', ('risk', 1500), None),
        ('follow', F, 'D_eval150', 3, None), ('follow', F, 'D_eval150_nodll', 3, None), ('follow r41', F, 'C_direct150', ('risk', 1500), (500, 15))]
res = []
for nm, T, m, sz, cap in rows:
    r = {w: account(T, KS[w], m, sz, cap) for w in W}
    res.append(dict(name=nm, model=m, size=str(sz), cap=cap, r=r))
    print(f"{nm:10s} {m:16s} {str(sz):14s} " + ' | '.join(f"{w} {r[w]['per_day']:6.1f} b{r[w]['burns']} d{r[w]['dips']} wd{r[w]['worst']} win{r[w]['win']} n{r[w]['trades']} p{r[w]['passes'][:4]}" for w in W))
print('days per window', {w: len(v) for w, v in KS.items()})
json.dump(res, open(OUT + 'gold_results.json', 'w'), indent=1, default=float)
