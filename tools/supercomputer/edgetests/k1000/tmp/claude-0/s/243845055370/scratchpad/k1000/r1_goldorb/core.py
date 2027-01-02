"""Gold (MGC) session engine. Day matrices of 1-minute bars, minute index = minutes since 18:00 NY (0..1379, 17:00 close).
Decisions on finished candles only; entries at next-minute open or a resting order level. Every trade managed minute by minute,
stop first when stop and target share a minute; a resting limit fill minute only checks the stop (take from the next minute).
Account models A/B/C/D are applied on daily trade lists with sizing (account.py)."""
import sys, os, pickle, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars
HERE = os.path.dirname(os.path.abspath(__file__))
PT = 10.0; COST = 0.71; N = 1380

def T(h, m=0):
    return ((h - 18) % 24) * 60 + m

def build():
    cf = HERE + '/days.pkl'
    if os.path.exists(cf): return pickle.load(open(cf, 'rb'))
    b = bars.load('gold', '1m'); b = b.sel(b.ny_date >= np.datetime64('2024-09-01'))
    dates = np.unique(b.ny_date); D = len(dates)
    O = np.full((D, N), np.nan); H = O.copy(); L = O.copy(); C = O.copy()
    di = np.searchsorted(dates, b.ny_date)
    mi = ((b.hour.astype(np.int64) - 18) % 24) * 60 + b.minute.astype(np.int64)
    ok = mi < N
    O[di[ok], mi[ok]] = b.o[ok]; H[di[ok], mi[ok]] = b.h[ok]; L[di[ok], mi[ok]] = b.l[ok]; C[di[ok], mi[ok]] = b.c[ok]
    cnt = np.sum(~np.isnan(C), 1)
    for k in range(D):   # forward fill (flat bars) inside a session
        r = C[k]
        if np.isnan(r).all(): continue
        f = np.where(~np.isnan(r))[0][0]
        for j in range(N):
            if np.isnan(C[k, j]):
                pc = C[k, j - 1] if j > f else O[k, f]
                O[k, j] = H[k, j] = L[k, j] = C[k, j] = pc
    keep = cnt > 900
    d = dict(dates=dates[keep], O=O[keep], H=H[keep], L=L[keep], C=C[keep])
    pickle.dump(d, open(cf, 'wb')); return d

def ema(x, n):
    a = 2 / (n + 1); out = np.empty_like(x); e = x[0]
    for i, v in enumerate(x): e = e + a * (v - e); out[i] = e
    return out

def prep(d):
    O, H, L, C = d['O'], d['H'], d['L'], d['C']; D = len(O)
    # 1h bars per day (23 per session) -> continuous EMA50 of 1h closes; ema1h[k, h] = EMA after hour h closed
    c1 = C[:, 59::60][:, :23]; flat = c1.ravel(); e = ema(flat, 50).reshape(D, 23)
    d['c1h'] = c1; d['e50h'] = e
    dc = C[:, -1]; do = O[:, 0]; dh = H.max(1); dl = L.min(1)
    d['dc'] = dc; d['do'] = do; d['dh'] = dh; d['dl'] = dl
    sma = np.full(D, np.nan)
    for k in range(50, D): sma[k] = dc[k - 50:k].mean()      # SMA50 of closes up to yesterday (known at today's open)
    d['sma50'] = sma
    e20 = ema(dc, 20); d['e20d'] = np.r_[np.nan, e20[:-1]]    # yesterday's EMA20
    d['pdc'] = np.r_[np.nan, dc[:-1]]; d['pdh'] = np.r_[np.nan, dh[:-1]]; d['pdl'] = np.r_[np.nan, dl[:-1]]
    rng = dh - dl; adr = np.full(D, np.nan)
    for k in range(10, D): adr[k] = rng[k - 10:k].mean()
    d['adr'] = adr
    return d

def htrend(d, k, j):
    """1h EMA50 trend known at minute j of day k: last closed 1h bar close vs its EMA50."""
    hh = j // 60 - 1
    if hh < 0:
        if k == 0: return 0
        c, e = d['c1h'][k - 1, -1], d['e50h'][k - 1, -1]
    else:
        c, e = d['c1h'][k, hh], d['e50h'][k, hh]
    return 1 if c > e else -1

def sim(d, k, j, side, entry, stop, tgt, tend, fill_bar=False, be_r=None, trail=None):
    """Position opened during minute j at price entry. Manage minutes j..tend. Returns (pnl_pts, mae_pts, exit_minute, why).
    fill_bar=True: minute j is a resting-order fill minute -> only stop checked in j. be_r: move stop to entry after +be_r*risk.
    trail: chandelier trail in pts from best high/low (on finished minute closes, applied from next minute)."""
    O, H, L, C = d['O'][k], d['H'][k], d['L'][k], d['C'][k]
    risk = abs(entry - stop); mae = 0.0; best = entry; st = stop
    for m in range(j, tend + 1):
        o, h, l, c = O[m], H[m], L[m], C[m]
        if side > 0:
            if m > j and o <= st: return st - entry if o >= st else o - entry, min(mae, o - entry), m, 'stop'
            mae = min(mae, max(l, st) - entry)
            if l <= st: return st - entry, mae, m, 'stop'
            if tgt is not None and h >= tgt and not (fill_bar and m == j): return tgt - entry, mae, m, 'take'
            best = max(best, h)
            if be_r and best - entry >= be_r * risk: st = max(st, entry)
            if trail: st = max(st, best - trail)
        else:
            if m > j and o >= st: return entry - st if o <= st else entry - o, min(mae, entry - o), m, 'stop'
            mae = min(mae, entry - min(h, st))
            if h >= st: return entry - st, mae, m, 'stop'
            if tgt is not None and l <= tgt and not (fill_bar and m == j): return entry - tgt, mae, m, 'take'
            best = min(best, l)
            if be_r and entry - best >= be_r * risk: st = min(st, entry)
            if trail: st = min(st, best + trail)
    return (C[tend] - entry) * side, mae, tend, 'time'

def limit_fill(d, k, side, px, j0, j1, cancel=None):
    """First minute in [j0, j1] where a resting buy (side>0) limit at px fills. Fill price = min(open, px) for buys.
    cancel: price that, if traded before the fill, cancels the order (e.g. target reached first). Returns (minute, price) or None."""
    O, H, L = d['O'][k], d['H'][k], d['L'][k]
    for m in range(j0, j1 + 1):
        if side > 0:
            if L[m] <= px: return m, min(O[m], px)
            if cancel is not None and H[m] >= cancel: return None
        else:
            if H[m] >= px: return m, max(O[m], px)
            if cancel is not None and L[m] <= cancel: return None
    return None

def stop_fill(d, k, side, px, j0, j1):
    """Stop-entry: buy when price trades at/above px. Fill = max(open, px)."""
    O, H, L = d['O'][k], d['H'][k], d['L'][k]
    for m in range(j0, j1 + 1):
        if side > 0 and H[m] >= px: return m, max(O[m], px)
        if side < 0 and L[m] <= px: return m, min(O[m], px)
    return None
