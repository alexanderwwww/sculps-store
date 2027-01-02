# Signal families for round 1 (NASDAQ swing/trend). Every state is computed on FINISHED candles and is known at the
# candle's close te; eng.state_on_1m maps it to the 1m grid (acts at the next 1m open).
import numpy as np, bars
from eng import data, state_on_1m

_B = {}
def B(inst, tf):
    if (inst, tf) not in _B: _B[(inst, tf)] = bars.load(inst, tf)
    return _B[(inst, tf)]

def ema(x, n):
    a = 2.0 / (n + 1); out = np.empty(len(x)); e = x[0]
    for i, v in enumerate(x): e = a * v + (1 - a) * e; out[i] = e
    return out

def atr(Bx, n=14):
    h = Bx.h.astype(float); l = Bx.l.astype(float); c = Bx.c.astype(float)
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return ema(tr, 2 * n - 1)  # Wilder

def pivots(Bx, s=2):
    h = Bx.h.astype(float); l = Bx.l.astype(float); n = len(h)
    sh = np.full(n, np.nan); sl = np.full(n, np.nan); ch = cl = np.nan
    for i in range(2 * s, n):
        j = i - s
        if h[j] > h[j - s:j].max() and h[j] > h[j + 1:i + 1].max(): ch = h[j]
        if l[j] < l[j - s:j].min() and l[j] < l[j + 1:i + 1].min(): cl = l[j]
        sh[i] = ch; sl[i] = cl
    return sh, sl

def persist(up, dn):
    s = np.zeros(len(up), np.int64); cur = 0
    for i in range(len(up)):
        if up[i] and not dn[i]: cur = 1
        elif dn[i] and not up[i]: cur = -1
        s[i] = cur
    return s

def pulse1m(inst, Bx, up, dn):
    X = data(inst); te = np.asarray(Bx.te); p = np.zeros(len(X['t']), np.int64)
    k = np.searchsorted(X['t'], te, side='left'); r = np.where(up & ~dn, 1, np.where(dn & ~up, -1, 0))
    ok = (k < len(p)) & (r != 0); p[k[ok]] = r[ok]
    return p

def to1m(inst, Bx, s, up=None, dn=None):
    st = state_on_1m(data(inst), np.asarray(Bx.te), s)
    if up is None: return st, np.zeros(len(st), np.int64)
    return st, pulse1m(inst, Bx, up, dn)

# ---------------------------------------------------------------- families
def f_piv_break(inst, trig='1h', piv='4h', s=2, hours=None):
    T = B(inst, trig); P = B(inst, piv); sh, sl = pivots(P, s); j = bars.htf_index(T, P)
    c = T.c.astype(float); ok = j >= 0
    hs = np.where(ok, sh[np.maximum(j, 0)], np.nan); ls = np.where(ok, sl[np.maximum(j, 0)], np.nan)
    up = c > hs; dn = c < ls
    if hours is not None:
        cm = (T.hour.astype(int) * 60 + T.minute.astype(int) + {'1h': 60, '2h': 120, '4h': 240, '15m': 15, '30m': 30}[trig])
        g = (cm >= hours[0]) & (cm <= hours[1]); up &= g; dn &= g
    return to1m(inst, T, persist(up, dn), up, dn)

def f_pdhl(inst, trig='1h'):
    T = B(inst, trig); D = B(inst, '1d'); j = bars.htf_index(T, D); c = T.c.astype(float)
    ok = j >= 0; dh = np.where(ok, D.h.astype(float)[np.maximum(j, 0)], np.nan); dl = np.where(ok, D.l.astype(float)[np.maximum(j, 0)], np.nan)
    return to1m(inst, T, persist(c > dh, c < dl), c > dh, c < dl)

def f_donch(inst, tf='4h', N=20):
    T = B(inst, tf); h = T.h.astype(float); l = T.l.astype(float); c = T.c.astype(float)
    hh = np.full(len(c), np.nan); ll = np.full(len(c), np.nan)
    for i in range(N, len(c)): hh[i] = h[i - N:i].max(); ll[i] = l[i - N:i].min()
    return to1m(inst, T, persist(c > hh, c < ll), c > hh, c < ll)

def f_ema(inst, tf='4h', f=9, s=21):
    T = B(inst, tf); c = T.c.astype(float); d = ema(c, f) - ema(c, s)
    z = np.sign(d).astype(np.int64); return to1m(inst, T, z, z > 0, z < 0)

def f_supertrend(inst, tf='4h', n=10, m=3.0):
    T = B(inst, tf); h = T.h.astype(float); l = T.l.astype(float); c = T.c.astype(float); a = atr(T, n)
    hl2 = (h + l) / 2; ub = hl2 + m * a; lb = hl2 - m * a; s = np.zeros(len(c), np.int64)
    fu, fl, d = ub[0], lb[0], 1
    for i in range(1, len(c)):
        fu = ub[i] if (ub[i] < fu or c[i - 1] > fu) else fu
        fl = lb[i] if (lb[i] > fl or c[i - 1] < fl) else fl
        if d == 1 and c[i] < fl: d = -1
        elif d == -1 and c[i] > fu: d = 1
        s[i] = d
    return to1m(inst, T, s, s > 0, s < 0)

def f_tsmom(inst, tf='4h', N=12, thr=0.0):
    T = B(inst, tf); c = T.c.astype(float); a = atr(T, 14); s = np.zeros(len(c), np.int64)
    r = np.r_[np.zeros(N), c[N:] - c[:-N]]
    up = r > thr * a; dn = r < -thr * a
    z = persist(up, dn) if thr > 0 else np.sign(r).astype(np.int64); return to1m(inst, T, z, z > 0, z < 0)

def f_keltner(inst, tf='2h', n=20, m=1.5):
    T = B(inst, tf); c = T.c.astype(float); e = ema(c, n); a = atr(T, n)
    return to1m(inst, T, persist(c > e + m * a, c < e - m * a), c > e + m * a, c < e - m * a)

def f_daily_struct(inst, s=1):
    D = B(inst, '1d'); sh, sl = pivots(D, s); c = D.c.astype(float)
    return to1m(inst, D, persist(c > sh, c < sl), c > sh, c < sl)

def f_filter(st, flt, mode='agree'):
    """keep st only where it agrees with flt (else flat 0)."""
    return np.where(st == flt, st, 0)

def daily_ema_state(inst, n=20):
    D = B(inst, '1d'); c = D.c.astype(float); e = ema(c, n)
    return to1m(inst, D, np.where(c > e, 1, -1).astype(np.int64))[0]

def stop_pts(inst, mode, v, tf='1d'):
    X = data(inst)
    if mode == 'fix': return np.full(len(X['t']), float(v))
    T = B(inst, tf); a = atr(T, 14)
    idx = np.searchsorted(np.asarray(T.te), X['t'], side='right') - 1
    return (v * a[np.maximum(idx, 0)]).astype(np.float64)
