"""NY-open Nasdaq engine. Day matrices of 1-minute RTH bars 09:30-15:59 NY (390 per day), indicators on finished bars only.
Trades are simulated minute by minute (stop first when stop and target share a minute). All trades flat by 15:59 close.
Account models A (Lucid 50K eval), B (Direct 50K), C (Direct 150K), D (150K eval) applied on the trade list with sizing."""
import sys, numpy as np, os, pickle
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars
HERE = os.path.dirname(os.path.abspath(__file__))
PT = 2.0; COST = 1.5   # MNQ $/pt per micro, round-trip cost pts per contract
N = 390

def build():
    cf = HERE + '/days.pkl'
    if os.path.exists(cf): return pickle.load(open(cf, 'rb'))
    b = bars.load('nq', '1m')
    m = b.ny_date >= np.datetime64('2024-06-01'); b = b.sel(m)
    dates = np.unique(b.ny_date)
    D = len(dates)
    O = np.full((D, N), np.nan); H = O.copy(); L = O.copy(); C = O.copy(); V = np.zeros((D, N))
    onh = np.full(D, np.nan); onl = onh.copy(); dc = onh.copy()   # overnight hi/lo (18:00-09:29), full-session close
    di = np.searchsorted(dates, b.ny_date)
    mins = (b.hour.astype(np.int64) * 60 + b.minute.astype(np.int64)) - 570
    rth = (mins >= 0) & (mins < N)
    O[di[rth], mins[rth]] = b.o[rth]; H[di[rth], mins[rth]] = b.h[rth]; L[di[rth], mins[rth]] = b.l[rth]; C[di[rth], mins[rth]] = b.c[rth]; V[di[rth], mins[rth]] = b.v[rth]
    pre = (b.hour >= 18) | (mins < 0)
    np.maximum.at(onh_ := np.full(D, -np.inf), di[pre], b.h[pre]); np.minimum.at(onl_ := np.full(D, np.inf), di[pre], b.l[pre])
    onh = np.where(np.isfinite(onh_), onh_, np.nan); onl = np.where(np.isfinite(onl_), onl_, np.nan)
    last = np.r_[np.where(np.diff(di) != 0)[0], len(di) - 1]; dc[di[last]] = b.c[last]
    # forward fill gaps
    for k in range(D):
        if np.isnan(C[k]).all(): continue
        for j in range(N):
            if np.isnan(C[k, j]):
                pc = C[k, j - 1] if j else O[k, ~np.isnan(O[k])][0]
                O[k, j] = H[k, j] = L[k, j] = C[k, j] = pc
    ok = ~np.isnan(C[:, 0]) & (np.sum(V > 0, 1) > 300)
    d = dict(dates=dates[ok], O=O[ok], H=H[ok], L=L[ok], C=C[ok], V=V[ok], onh=onh[ok], onl=onl[ok], dc=dc[ok])
    pickle.dump(d, open(cf, 'wb')); return d

def ema(x, n):
    a = 2 / (n + 1); out = np.empty_like(x); e = x[0]
    for i, v in enumerate(x): e = e + a * (v - e); out[i] = e
    return out

def agg(d, tf):
    """tf-minute bars per day: arrays [D, N//tf]; bar k covers minutes k*tf..k*tf+tf-1, known at minute (k+1)*tf."""
    O, H, L, C = d['O'], d['H'], d['L'], d['C']; D = len(O); K = N // tf
    o = O[:, ::tf][:, :K]; c = C[:, tf - 1::tf][:, :K]
    h = H[:, :K * tf].reshape(D, K, tf).max(2); l = L[:, :K * tf].reshape(D, K, tf).min(2)
    return o, h, l, c

def rsi(x, n=14):
    dlt = np.diff(x, prepend=x[0]); up = np.maximum(dlt, 0); dn = np.maximum(-dlt, 0)
    a = 1 / n; ru = np.empty_like(x); rd = np.empty_like(x); u = 0; w = 1e-9
    for i in range(len(x)): u = u + a * (up[i] - u); w = w + a * (dn[i] - w); ru[i] = u; rd[i] = w
    return 100 - 100 / (1 + ru / rd)

def prep(d):
    """Indicators. 5m continuous RTH series EMA9/21/50, MACD(12,26,9), RSI14; session VWAP per minute; daily EMA20 trend; ATR."""
    o5, h5, l5, c5 = agg(d, 5); D, K = c5.shape
    flat = c5.ravel()
    e9 = ema(flat, 9).reshape(D, K); e21 = ema(flat, 21).reshape(D, K); e50 = ema(flat, 50).reshape(D, K)
    m = ema(flat, 12) - ema(flat, 26); sg = ema(m, 9)
    macd = m.reshape(D, K); sig = sg.reshape(D, K); r = rsi(flat).reshape(D, K)
    tp = (d['H'] + d['L'] + d['C']) / 3; v = np.maximum(d['V'], 1e-6)
    vwap = np.cumsum(tp * v, 1) / np.cumsum(v, 1)
    rh = d['H'].max(1); rl = d['L'].min(1); rc = d['C'][:, -1]
    rng = rh - rl
    adr = np.full(D, np.nan)
    for k in range(10, D): adr[k] = rng[k - 10:k].mean()
    dce = ema(d['dc'], 20)
    # trend known at today's open: yesterday's full close vs yesterday's EMA20 and EMA20 slope
    tr = np.zeros(D)
    tr[1:] = np.where((d['dc'][:-1] > dce[:-1]) & (dce[:-1] > np.r_[dce[0], dce[:-2]]), 1, np.where((d['dc'][:-1] < dce[:-1]) & (dce[:-1] < np.r_[dce[0], dce[:-2]]), -1, 0))
    pdh = np.r_[np.nan, rh[:-1]]; pdl = np.r_[np.nan, rl[:-1]]; pdc = np.r_[np.nan, rc[:-1]]
    d.update(o5=o5, h5=h5, l5=l5, c5=c5, e9=e9, e21=e21, e50=e50, macd=macd, sig=sig, rsi=r, vwap=vwap, adr=adr, tr=tr,
             pdh=pdh, pdl=pdl, pdc=pdc, rng=rng)
    return d

def sim(d, k, j, side, stop, tgt=None, tend=N - 1, trail=None, be=None):
    """Enter at OPEN of minute j of day k. side +1/-1. stop/tgt prices. trail = pts (chandelier from best close),
    be = (trigger pts, lock pts) move stop. Exit at close of minute tend at latest. Returns (pnl_pts gross, mae_pts, exit_minute)."""
    O, H, L, C = d['O'][k], d['H'][k], d['L'][k], d['C'][k]
    e = O[j]; mae = 0.0; best = e
    for i in range(j, tend + 1):
        if side > 0:
            if L[i] <= stop:
                px = min(stop, O[i]); mae = max(mae, e - L[i]); return px - e, max(mae, e - px), i
            mae = max(mae, e - L[i])
            if tgt is not None and H[i] >= tgt: return tgt - e, mae, i
            if C[i] > best: best = C[i]
            if trail: stop = max(stop, best - trail)
            if be and best - e >= be[0]: stop = max(stop, e + be[1])
        else:
            if H[i] >= stop:
                px = max(stop, O[i]); mae = max(mae, H[i] - e); return e - px, max(mae, px - e), i
            mae = max(mae, H[i] - e)
            if tgt is not None and L[i] <= tgt: return e - tgt, mae, i
            if C[i] < best: best = C[i]
            if trail: stop = min(stop, best + trail)
            if be and e - best >= be[0]: stop = min(stop, e - be[1])
    return (C[tend] - e) * side, mae, tend

# ---------------------------------------------------------------- account models
MODELS = {
 'A_eval50':   dict(start=50000, room=2000, lockpk=2100, dll=1200, dll2=False, maxq=40, target=3000, cons=0.40),
 'B_direct50': dict(start=50000, room=2000, lockpk=2100, dll=1200, dll2=True,  maxq=40),
 'C_direct150':dict(start=150000, room=5000, lockpk=5100, dll=3000, dll2=True, maxq=100),
 'D_eval150':  dict(start=150000, room=4500, lockpk=4600, dll=3000, dll2=False, maxq=100, target=9000, cons=0.40),
 'D_eval150_nodll': dict(start=150000, room=4500, lockpk=4600, dll=None, dll2=False, maxq=100, target=9000, cons=0.40),
}
ALEX_DAY = 2000.0   # rule 42

def account(trades, ndays, model, sizer, rule42=True, guard=None, scale=False, fitstop=False, start=0):
    """trades: list of (day_idx, pnl_pts_gross, mae_pts, risk_pts) in time order. Days 0..ndays-1 of the window.
    sizer(room, risk_pts, maxq, cushion_state) -> micros. Returns stats. EOD model: intraday trades close by 15:59, so EOD = balance.
    Daily loss limits are soft: a trade whose MAE crosses the remaining allowance is closed at it (loss = allowance), no more trades that day.
    Burn: EOD balance <= floor -> counted, fresh account. Intraday dips below floor counted separately (flag)."""
    M = MODELS[model]
    bal = 0.0; peak = 0.0; locked = False; cum = 0.0
    burns = 0; dips = 0; daypnl = np.zeros(ndays); passes = []; acct_start_day = start; acct_days = []
    min_room = 1e9; maxq_used = 0
    by = {}
    for t in trades: by.setdefault(t[0], []).append(t)
    for k in range(start, ndays):
        floor = 100.0 if locked else peak - M['room']
        room = bal - floor
        if M['dll'] is None: dll = 1e12
        else: dll = M['dll']
        if M['dll2'] and peak >= M['lockpk']: dll = max(dll, 0.6 * peak)
        lim = min(dll, ALEX_DAY) if rule42 else dll
        lim_full = lim
        if guard is not None: lim = max(0.0, min(lim, room - guard))   # personal stop: never lose more today than the room above floor+guard
        sc = (lim / lim_full) if (scale and lim_full < 1e11) else 1.0
        dp = 0.0; stopped = False
        for (_, pg, mae, risk, *_r) in by.get(k, []):
            if stopped: break
            units = _r[1] if len(_r) > 1 else 1      # pyramids: q is per unit, total units x q must fit the max size
            q = int(sizer(room + dp, risk, M['maxq'] // units, bal, locked) * sc)
            q = max(0, min(q, M['maxq'] // units))
            if fitstop: q = min(q, int((lim + dp) / (risk * PT + COST * PT)))   # full stop always fits inside today's remaining limit
            if lim + dp <= 0: break
            if q == 0: continue
            maxq_used = max(maxq_used, q)
            allow = lim + dp            # remaining $ before the day limit
            if mae * q * PT >= allow:
                pnl = -allow - COST * q * PT   # closed at the limit level
                stopped = True
            else:
                pnl = (pg - COST) * q * PT
            if bal + dp - min(mae * q * PT, allow + COST * q * PT) <= floor: dips += 1
            dp += pnl
        bal += dp; daypnl[k] = dp; cum += dp
        if bal <= floor:          # burn at EOD
            burns += 1; cum += 0.0
            bal = 0.0; peak = 0.0; locked = False; acct_start_day = k + 1
            continue
        if bal > peak: peak = bal
        if peak >= M['lockpk']: locked = True
        min_room = min(min_room, bal - (100.0 if locked else peak - M['room']))
        if 'target' in M:
            # eval pass check on this account's days
            seg = daypnl[acct_start_day:k + 1]; tot = seg.sum()
            if tot >= M['target'] and seg.max() <= M['cons'] * tot:
                passes.append(k - acct_start_day + 1)
                bal = 0.0; peak = 0.0; locked = False; acct_start_day = k + 1   # start a new eval
    daypnl = daypnl[start:]; nd = max(1, ndays - start)
    tot = daypnl.sum()
    worst = daypnl.min() if ndays else 0
    srt = np.sort(daypnl)
    return dict(total=round(tot, 0), per_day=round(tot / nd, 1), per_day_ex1=round((tot - max(srt[-1], 0)) / nd, 1),
                per_day_ex3=round((tot - np.clip(srt[-3:], 0, None).sum()) / nd, 1), burns=burns, intraday_dips=dips, worst_day=round(worst, 0),
                best_day=round(daypnl.max(), 0), win_days=round(float((daypnl > 0).sum()) / max(1, (daypnl != 0).sum()), 3),
                passes=len(passes), pass_days=passes[:10], min_room=round(min_room, 0), maxq_used=maxq_used, daypnl=daypnl)

def fixed(n):
    return lambda room, risk, maxq, bal, locked=False: n

def ramp(q0, q1):
    """q0 micro until the floor locks, q1 after."""
    return lambda room, risk, maxq, bal, locked=False: q1 if locked else q0

def cushion(q0, step, qmax=100):
    """q0 + 1 micro per $step of balance above start (profit cushion), capped."""
    return lambda room, risk, maxq, bal, locked=False: min(qmax, q0 + max(0, int(bal // step)))

def roomsize(frac, cap=None, minq=1):
    """risk frac x room per trade (stop distance known at entry)."""
    def f(room, risk, maxq, bal, locked=False):
        q = int(frac * max(room, 0) / max(risk * PT + COST * PT, 1e-6))
        if cap: q = min(q, cap)
        return q if q >= minq else 0
    return f

def roomk(K, minq=1):
    """size so that K full stops in a row use the whole room above the floor; at least minq micro while room > one stop."""
    def f(room, risk, maxq, bal, locked=False):
        per = risk * PT + COST * PT
        q = int(max(room, 0) / (K * per))
        if q < minq and room > per * minq: q = minq
        return q
    return f
