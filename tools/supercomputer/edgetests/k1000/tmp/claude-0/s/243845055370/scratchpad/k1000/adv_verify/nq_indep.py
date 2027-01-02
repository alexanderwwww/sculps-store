"""Adversarial independent re-implementation (NQ): onb_pyr and power_hour, from the rules text, own day building,
own indicators, own minute-by-minute account (EOD trailing floor + lock, soft DLL / rule 42 on intraday marks, costs per contract
including pyramid adds). Variants flag sensitivity: EMA on RTH-only vs 24h 5m bars."""
import sys, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars
OUT = '/tmp/claude-0/s/243845055370/scratchpad/k1000/adv_verify/'
PT, COST = 2.0, 1.5
b = bars.load('nq', '1m'); b = b.sel(b.ny_date >= np.datetime64('2024-10-01'))
mins = b.hour.astype(int) * 60 + b.minute.astype(int)
# group
bounds = np.r_[0, np.where(np.diff(b.ny_date.astype('int64')) != 0)[0] + 1, len(b)]
days = []
for a, z in zip(bounds[:-1], bounds[1:]):
    mm = mins[a:z]; hr = b.hour[a:z]
    on = (hr >= 18) | (mm < 570); rth = (mm >= 570) & (mm < 960)
    if rth.sum() < 300: continue      # half days / missing data
    I = np.arange(a, z)
    days.append(dict(date=str(b.ny_date[a]), on=I[on], rth=I[rth], last=z - 1))
print('days', len(days))
# 5m bars: RTH-only series and 24h series (bar = 5 consecutive clock minutes, closes known at bar end)
def ema_update(state, x):
    for n in state:
        a = 2 / (n + 1); state[n] = x if state[n] is None else state[n] + a * (x - state[n])
def build_ema(mode):
    """returns per day dict minute_of_rth(0..389) -> (e9,e21,e50) of last finished 5m bar at that minute's open"""
    st = {9: None, 21: None, 50: None}; res = []
    for dd in days:
        idx = dd['rth'] if mode == 'rth' else np.r_[dd['on'], dd['rth']]
        idx = np.sort(idx)
        m = mins[idx]; ab = (m - 1080) % 1440   # minutes since 18:00
        snap = {}
        cur = None; lastc = None
        rth_m = m - 570
        # iterate minutes; snapshot state at each rth minute open BEFORE processing that minute
        for ii, i in enumerate(idx):
            bk = ab[ii] // 5
            if cur is not None and bk != cur:
                ema_update(st, lastc)
            cur = bk; lastc = b.c[i]
            if 0 <= rth_m[ii] < 390: snap[int(rth_m[ii])] = (st[9], st[21], st[50])
        # the last bar of the day closes at session end -> finalize
        # (for rth mode the last 5m bar 15:55 closes at 16:00; update now so next day sees it)
        ema_update(st, lastc); cur = None
        res.append(snap)
    return res
EMA = {m: build_ema(m) for m in ('rth', '24h')}

def day_arrays(dd):
    I = dd['rth']; return b.o[I], b.h[I], b.l[I], b.c[I], np.maximum(b.v[I], 1e-9), mins[I] - 570

def pyr_trade(o, h, l, c, j, side, stop=15, step=60, adds=1, lock=40):
    """returns worst-mark array per minute (pts per q, summed units), final pnl pts per q, contracts per q"""
    fills = [o[j]]; st = o[j] - side * stop; pend = False; W = []
    for i in range(j, len(o)):
        if pend:
            fills.append(o[i]); pend = False
            st = max(st, o[i] - lock) if side > 0 else min(st, o[i] + lock)
        hit = (l[i] <= st) if side > 0 else (h[i] >= st)
        if hit:
            px = min(st, o[i]) if side > 0 else max(st, o[i])
            p = sum((px - f) * side for f in fills); W.append(p); return np.array(W), p, len(fills)
        adv = l[i] if side > 0 else h[i]
        W.append(sum((adv - f) * side for f in fills))
        if len(fills) <= adds and (c[i] - fills[-1]) * side >= step and i < len(o) - 1: pend = True
    return np.array(W), sum((c[-1] - f) * side for f in fills), len(fills)

def onb(ema_mode):
    T = {}
    for k, dd in enumerate(days):
        if len(dd['on']) == 0: continue
        hi = b.h[dd['on']].max(); lo = b.l[dd['on']].min()
        o, h, l, c, v, rm = day_arrays(dd)
        vw = np.cumsum((h + l + c) / 3 * v) / np.cumsum(v)
        up_ok = o[0] < hi; dn_ok = o[0] > lo
        for t in range(len(o) - 1):
            if rm[t] >= 30: break
            s = 1 if (up_ok and c[t] > hi) else (-1 if (dn_ok and c[t] < lo) else 0)
            if not s: continue
            e = EMA[ema_mode][k].get(int(rm[t + 1]))
            ok = e and e[0] is not None and (c[t] - vw[t]) * s > 0 and ((s > 0 and e[0] > e[1] > e[2]) or (s < 0 and e[0] < e[1] < e[2]))
            if ok:
                W, p, nc = pyr_trade(o, h, l, c, t + 1, s)
                T[k] = dict(W=W, pnl=p, nc=nc, risk=15.0, units=2, side=s)
            break
    return T

# daily trend: session close (last bar of day) vs EMA20 of session closes, rising/falling
dcl = np.array([b.c[dd['last']] for dd in days])
def ema_arr(x, n):
    a = 2 / (n + 1); out = np.empty_like(x); e = x[0]
    for i, y in enumerate(x): e = e + a * (y - e); out[i] = e
    return out
e20 = ema_arr(dcl, 20)
rrange = np.array([b.h[dd['rth']].max() - b.l[dd['rth']].min() for dd in days])

def power_hour(T0=330, x=0.2, stop=20, trail=30):
    T = {}
    for k, dd in enumerate(days):
        if k < 21: continue
        o, h, l, c, v, rm = day_arrays(dd)
        pos = np.where(rm == T0)[0]
        if not len(pos): continue
        j = pos[0]
        adr = rrange[k - 10:k].mean()
        mv = c[j - 1] - o[0]
        if abs(mv) < x * adr: continue
        s = 1 if mv > 0 else -1
        vw = np.cumsum((h + l + c) / 3 * v) / np.cumsum(v)
        if (c[j - 1] - vw[j - 1]) * s <= 0: continue
        trd = 1 if (dcl[k - 1] > e20[k - 1] and e20[k - 1] > e20[k - 2]) else (-1 if (dcl[k - 1] < e20[k - 1] and e20[k - 1] < e20[k - 2]) else 0)
        if trd != s: continue
        e = o[j]; st = e - s * stop; best = e; W = []; p = None
        for i in range(j, len(o)):
            hit = (l[i] <= st) if s > 0 else (h[i] >= st)
            if hit:
                px = min(st, o[i]) if s > 0 else max(st, o[i]); p = (px - e) * s; W.append(p); break
            W.append(((l[i] if s > 0 else h[i]) - e) * s)
            best = max(best, c[i]) if s > 0 else min(best, c[i])
            st = max(st, best - trail) if s > 0 else min(st, best + trail)
        if p is None: p = (c[-1] - e) * s
        T[k] = dict(W=np.array(W), pnl=p, nc=1, risk=float(stop), units=1, side=s)
    return T

MODELS = {
 'A_eval50': dict(start=50000, room=2000, lock=50100, dll=1200, direct=None, maxq=40, target=3000),
 'B_direct50': dict(start=50000, room=2000, lock=50100, dll=1200, direct=52100, maxq=40),
 'C_direct150': dict(start=150000, room=5000, lock=150100, dll=3000, direct=155100, maxq=100),
 'D_eval150': dict(start=150000, room=4500, lock=150100, dll=3000, direct=None, maxq=100, target=9000),
 'D_eval150_nodll': dict(start=150000, room=4500, lock=150100, dll=None, direct=None, maxq=100, target=9000),
}
def account(T, ks, model, sizer, rule42=2000.0, fitstop=True):
    M = MODELS[model]; bal = M['start']; peak = bal; burns = 0; dips = 0; passes = []; seg = []; dp_all = []; qmax = 0
    for k in ks:
        floor = min(peak - M['room'], M['lock'])
        lim = 1e12 if M['dll'] is None else M['dll']
        if M['direct'] and peak > M['direct']: lim = max(lim, 0.6 * (peak - M['start']))
        if rule42: lim = min(lim, rule42)
        day = 0.0
        t = T.get(k)
        if t is not None:
            q = sizer(bal - M['start'], peak - M['room'] >= M['lock'])
            q = min(q, M['maxq'] // t['units'])
            if fitstop: q = min(q, int(lim // (t['risk'] * PT + COST * PT)))
            if q > 0:
                qmax = max(qmax, q * t['nc'])
                Wd = t['W'] * q * PT
                cost = COST * PT * q * t['nc']
                hit = np.where(Wd <= -lim)[0]
                if len(hit): day = -lim - cost
                else: day = t['pnl'] * q * PT - cost
                if bal + max(Wd.min(), -lim) <= floor: dips += 1
        bal += day; dp_all.append(day); seg.append(day)
        if bal <= floor:
            burns += 1; bal = M['start']; peak = bal; seg = []; continue
        peak = max(peak, bal)
        if 'target' in M:
            prof = bal - M['start']
            if prof >= M['target'] and max(seg) <= 0.4 * prof:
                passes.append(len(seg)); bal = M['start']; peak = bal; seg = []
    dp = np.array(dp_all); n = len(ks); tot = dp.sum()
    return dict(per_day=round(tot / n, 1), total=round(tot), days=n, trades=int(sum(1 for k in ks if k in T)), burns=burns, dips=dips,
                worst=round(dp.min()), best=round(dp.max()), ex_best=round((tot - max(dp.max(), 0)) / n, 1), passes=passes, qmax=qmax)

dates = np.array([dd['date'] for dd in days])
W = {'tune': ('2026-01-01', '2026-06-11'), 'test': ('2026-06-12', '2026-12-11'), 'full': ('2026-01-01', '2026-12-11'), 'y2025': ('2025-01-01', '2025-12-31')}
KS = {w: [k for k in range(len(days)) if a <= dates[k] <= z] for w, (a, z) in W.items()}
fix = lambda n: (lambda prof, locked: n)
cush = lambda q0, step, qm: (lambda prof, locked: min(qm, q0 + max(0, int(prof // step))))
ramp = lambda a, c: (lambda prof, locked: c if locked else a)
res = {}
for nm, T, sizing in [
    ('onb_pyr_emaRTH', onb('rth'), {'A_eval50': fix(5), 'B_direct50': fix(5), 'C_direct150': cush(10, 500, 50), 'D_eval150': cush(10, 500, 50), 'D_eval150_nodll': cush(10, 500, 50)}),
    ('onb_pyr_ema24h', onb('24h'), {'A_eval50': fix(5), 'B_direct50': fix(5), 'C_direct150': cush(10, 500, 50), 'D_eval150': cush(10, 500, 50), 'D_eval150_nodll': cush(10, 500, 50)}),
    ('power_hour', power_hour(), {'A_eval50': ramp(10, 40), 'B_direct50': ramp(10, 40), 'C_direct150': ramp(20, 60), 'D_eval150': ramp(20, 60), 'D_eval150_nodll': ramp(20, 60)})]:
    res[nm] = {}
    tl = [T[k] for k in KS['test'] if k in T]
    print(f'== {nm}: test trades {len(tl)} win {np.mean([t["pnl"] - COST * t["nc"] > 0 for t in tl]):.3f}  test pts/day/unit {sum(t["pnl"] - COST * t["nc"] for t in tl) / len(KS["test"]):.2f}')
    for m in MODELS:
        res[nm][m] = {w: account(T, KS[w], m, sizing[m]) for w in W}
        r = res[nm][m]
        print(f"  {m:16s} " + ' | '.join(f"{w} {r[w]['per_day']:7.0f} b{r[w]['burns']} wd{r[w]['worst']} best{r[w]['best']} ex1 {r[w]['ex_best']:.0f} q{r[w]['qmax']} n{r[w]['trades']} p{len(r[w]['passes'])}" for w in W))
    # biggest days
    big = sorted(((T[k]['pnl'], dates[k]) for k in KS['full'] if k in T), reverse=True)[:3]
    print('  top trades pts/q:', [(round(p), d) for p, d in big])
json.dump(res, open(OUT + 'nq_results.json', 'w'), indent=1, default=float)
