"""Swing backtest on established Solana memes (5m candles from GeckoTerminal, cached by swing_fetch.py).
Signals on 5m/15m/1h closes; entry at the NEXT 5m open (covers the ~9 s fill lag many times over); exits checked on 5m
bars: SL first if a bar touches both, gap-through fills at the open. Cost = round-trip % taken off every trade.
Strict split: tune on the earlier part (TRAIN_FRAC of each token's timeline, same calendar cut for all), test once on the rest."""
import numpy as np, glob, os, sys, json, itertools
from zoneinfo import ZoneInfo
import datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import swing_gt as g
ATH = ZoneInfo("Europe/Athens")

def load_all():
    D = {}
    for p in sorted(glob.glob(g.CACHE + "/c5_*.json.gz")):
        sym = os.path.basename(p)[3:-8]
        a = np.array(g.load(os.path.basename(p)), dtype=float)
        if len(a) < 2000: continue
        # fill gaps to a regular 5m grid (no trades = flat candle at last close, volume 0)
        t0, t1 = int(a[0, 0]), int(a[-1, 0]); ts = np.arange(t0, t1 + 1, 300)
        idx = np.searchsorted(a[:, 0], ts); hit = (idx < len(a)) & (a[np.minimum(idx, len(a) - 1), 0] == ts)
        out = np.empty((len(ts), 6)); out[:, 0] = ts
        last = a[0, 4]; j = 0
        for i in range(len(ts)):
            if hit[i]: out[i, 1:] = a[idx[i], 1:6]; last = a[idx[i], 4]
            else: out[i, 1:5] = last; out[i, 5] = 0
        D[sym] = out
    return D

def ema(x, n):
    a = 2 / (n + 1); o = np.empty_like(x); o[0] = x[0]
    for i in range(1, len(x)): o[i] = a * x[i] + (1 - a) * o[i - 1]
    return o
def rsi(c, n=14):
    d = np.diff(c, prepend=c[0]); up = np.where(d > 0, d, 0.); dn = np.where(d < 0, -d, 0.)
    au = np.empty_like(c); ad = np.empty_like(c); au[0] = up[0]; ad[0] = dn[0]
    for i in range(1, len(c)): au[i] = (au[i-1] * (n-1) + up[i]) / n; ad[i] = (ad[i-1] * (n-1) + dn[i]) / n
    return 100 - 100 / (1 + au / np.maximum(ad, 1e-12))
def resample(a, k):
    """k 5m bars -> one bar, aligned to epoch multiples. returns bars and, for each bar, the index of its LAST 5m bar."""
    sec = 300 * k; b = (a[:, 0] // sec).astype(np.int64)
    starts = np.r_[0, np.nonzero(np.diff(b))[0] + 1]; ends = np.r_[starts[1:], len(a)] - 1
    o = a[starts, 1]; h = np.maximum.reduceat(a[:, 2], starts); l = np.minimum.reduceat(a[:, 3], starts)
    c = a[ends, 4]; v = np.add.reduceat(a[:, 5], starts)
    full = (ends - starts + 1) == k
    return np.c_[a[starts, 0], o, h, l, c, v][full], ends[full]

def features(a, k):
    bars, last5 = resample(a, k) if k > 1 else (a, np.arange(len(a)))
    c, h, l, v = bars[:, 4], bars[:, 2], bars[:, 3], bars[:, 5]
    per_day = 288 // k
    F = dict(t=bars[:, 0], c=c, h=h, l=l, v=v, last5=last5, e20=ema(c, 20), e50=ema(c, 50), e200=ema(c, 200), rsi=rsi(c))
    # rolling 24h high (excluding current), avg volume, VWAP
    from numpy.lib.stride_tricks import sliding_window_view as sw
    n = per_day
    hh = np.full(len(c), np.nan); va = np.full(len(c), np.nan); vw = np.full(len(c), np.nan)
    if len(c) > n + 1:
        hh[n:] = sw(h, n).max(axis=1)[:-1]
        va[n:] = sw(v, n).mean(axis=1)[:-1]
        tp = (h + l + c) / 3; pv = np.cumsum(tp * v); cv = np.cumsum(v)
        vw[n:] = (pv[n:] - pv[:-n]) / np.maximum(cv[n:] - cv[:-n], 1e-9)
    F.update(hh24=hh, vavg=va, vwap=vw)
    return F

def signals(F, system, p):
    c, e20, e50, e200 = F["c"], F["e20"], F["e50"], F["e200"]
    up = (e20 > e50) & (c > e50) if p.get("trend", "fast") == "fast" else (e50 > e200) & (c > e200)
    prev = lambda x: np.r_[np.nan, x[:-1]]
    if system == "ema_pullback":
        s = up & (F["l"] <= e20 * (1 + p.get("tol", 0))) & (c > e20)
    elif system == "breakout24":
        s = (c > F["hh24"]) & (F["v"] > p["vmult"] * F["vavg"]) & (prev(c) <= prev(F["hh24"]))
    elif system == "vwap_reclaim":
        s = (prev(c) < prev(F["vwap"])) & (c > F["vwap"]) & (up if p.get("vw_trend") else True)
    elif system == "rsi_bounce":
        r = F["rsi"]; s = (prev(r) < 30) & (r >= 30) & ((e50 > e200) if p.get("rtrend", 1) else True)
    elif system == "dip":   # close d% under the 4h high (first bar that crosses), optional slow uptrend
        from numpy.lib.stride_tricks import sliding_window_view as sw
        n = max(2, 48 // int(round((F["t"][1] - F["t"][0]) / 300)))   # bars in 4h
        hh = np.full(len(c), np.nan); hh[n - 1:] = sw(F["h"], n).max(axis=1)
        x = c <= hh * (1 - p["d"]); s = x & ~np.r_[False, x[:-1]] & ((e50 > e200) if p.get("rtrend") else True)
    else: raise ValueError(system)
    s = np.nan_to_num(s).astype(bool); s[:210] = False
    return np.nonzero(s)[0]

def athens_hour(ts): return np.array([dt.datetime.fromtimestamp(t, ATH).hour for t in ts])

def btc_ok(btc, ts):
    """BTC 1h trend at signal time: last COMPLETED 1h BTC bar has EMA20>EMA50 (from 5m candles)."""
    bars, _ = resample(btc, 12); e20, e50 = ema(bars[:, 4], 20), ema(bars[:, 4], 50)
    okv = e20 > e50; close_t = bars[:, 0] + 3600
    i = np.searchsorted(close_t, ts, side="right") - 1
    return np.where(i >= 0, okv[np.maximum(i, 0)], False)

def simulate(a, entries5, tp, sl, hold_h, cost):
    """entries5: 5m index of the entry bar (enter at its open). Returns list of (entry_i, exit_i, net_ret)."""
    out = []; busy = -1; H = int(hold_h * 12)
    o, h, l, c = a[:, 1], a[:, 2], a[:, 3], a[:, 4]
    for i in entries5:
        if i <= busy or i >= len(a) - 1: continue
        px = o[i]; tpx = px * (1 + tp); spx = px * (1 - sl); end = min(i + H, len(a)) - 1
        ex = end; r = c[end] / px - 1
        for j in range(i, end + 1):
            if l[j] <= spx: r = (min(o[j], spx) if j > i else spx) / px - 1; ex = j; break
            if h[j] >= tpx: r = (max(o[j], tpx) if j > i else tpx) / px - 1; ex = j; break
        out.append((i, ex, r - cost)); busy = ex
    return out

TPS = (0.03, 0.05, 0.08, 0.12, 0.2); SLS = (0.03, 0.05, 0.08, 0.12, 0.2); HOLDS = (1, 4, 12, 24)
def sim_grid(a, e5):
    """Vectorised simulate() for every (tp, sl, hold) at once, before the one-position rule.
    returns dict (tp,sl,h) -> (exit_index_array, gross_ret_array). Same fill rules as simulate()."""
    e5 = e5[e5 < len(a) - 1]
    if len(e5) == 0: return {}, e5
    W = 288; ix = np.minimum(e5[:, None] + np.arange(W)[None, :], len(a) - 1)
    o, hi, lo, c = a[ix, 1], a[ix, 2], a[ix, 3], a[ix, 4]; px = o[:, :1]
    valid = (e5[:, None] + np.arange(W)[None, :]) < len(a)
    out = {}
    first = lambda m: np.where(m.any(1), m.argmax(1), 10**6)
    fS = {sl: first((lo <= px * (1 - sl)) & valid) for sl in SLS}
    fT = {tp: first((hi >= px * (1 + tp)) & valid) for tp in TPS}
    rows = np.arange(len(e5)); p0 = px[:, 0]
    for h in HOLDS:
        H = np.minimum(h * 12, len(a) - e5) - 1
        for sl in SLS:
            for tp in TPS:
                s, t = fS[sl], fT[tp]
                j = np.minimum(np.minimum(s, t), H)
                r = c[rows, j] / p0 - 1
                isS = (s <= t) & (s <= H); isT = (t < s) & (t <= H)
                sp = p0 * (1 - sl); tq = p0 * (1 + tp)
                oj = o[rows, j]
                rS = np.where(j > 0, np.minimum(oj, sp), sp) / p0 - 1
                rT = np.where(j > 0, np.maximum(oj, tq), tq) / p0 - 1
                r = np.where(isS, rS, np.where(isT, rT, r))
                out[(tp, sl, h)] = (e5 + j, r)
    return out, e5
def one_at_a_time(e5, ex, r):
    keep = []; busy = -1
    for k in range(len(e5)):
        if e5[k] <= busy: continue
        keep.append(k); busy = ex[k]
    return np.array(keep, dtype=int)
