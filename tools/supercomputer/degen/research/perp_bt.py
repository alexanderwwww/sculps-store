#!/usr/bin/env python3
"""Hyperliquid meme-perp backtest core (25 Nov 2026). Shared by perp_study.py and ../perp_paper.py so paper = backtest.
Bars: rows [t_ms_open, o, h, l, c, v]. Signals are read at a bar close, entry at the NEXT bar open (exec bars).
Exits on exec bars: TP / SL / time. A bar that touches both counts SL first; a gap through a level fills at the bar open.
Cost per round trip: taker 0.045% x2 (read from the live userFees feeSchedule "cross") + 0.05% slippage x2 = 0.19%.
Funding: summed hourly rate over the hold; a short receives a positive rate, a long pays it."""
import datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
from numba import njit

FEE = 0.00045; SLIP = 0.0005; COST = 2 * (FEE + SLIP)
ATH = ZoneInfo("Europe/Athens")
H = 3600000

def ema(x, n):
    a = 2.0 / (n + 1); out = np.empty_like(x); m = x[0]
    for i, v in enumerate(x):
        m = v if i == 0 else a * v + (1 - a) * m; out[i] = m
    return out

def rsi(c, n=14):
    d = np.diff(c, prepend=c[0]); up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = np.empty_like(c); ad = np.empty_like(c); u = dn_ = 0.0
    for i in range(len(c)):
        if i < n: u = up[:i + 1].mean(); dn_ = dn[:i + 1].mean()
        else: u = (u * (n - 1) + up[i]) / n; dn_ = (dn_ * (n - 1) + dn[i]) / n
        au[i] = u; ad[i] = dn_
    rs = au / np.maximum(ad, 1e-12); return 100 - 100 / (1 + rs)

def roll_max_prev(x, n):   # max of the n bars BEFORE i (not including i)
    out = np.full(len(x), np.nan)
    for i in range(n, len(x)): out[i] = x[i - n:i].max()
    return out
def roll_min_prev(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n, len(x)): out[i] = x[i - n:i].min()
    return out

def resample(a, ms):
    """Group rows by floor(t/ms); keep only complete groups."""
    g = a[:, 0] // ms; out = []; step = a[1, 0] - a[0, 0]; need = ms // step
    for k in np.unique(g):
        r = a[g == k]
        if len(r) != need: continue
        out.append([k * ms, r[0, 1], r[:, 2].max(), r[:, 3].min(), r[-1, 4], r[:, 5].sum()])
    return np.array(out)

def tf_feats(a, bars_per_day):
    c = a[:, 4]
    return {"t": a[:, 0], "h": a[:, 2], "l": a[:, 3], "c": c, "ema20": ema(c, 20), "ema50": ema(c, 50), "rsi": rsi(c),
            "hi24": roll_max_prev(a[:, 2], bars_per_day), "lo24": roll_min_prev(a[:, 3], bars_per_day)}

def context(h1):
    """Per 1h bar (indexed by 1h open time): EMA50 1h, EMA20 of 4h (last completed 4h bar), lower-highs flag, 1h return."""
    c = h1[:, 4]; e50 = ema(c, 50); e20 = ema(c, 20)
    h4 = resample(h1, 4 * H); e4 = ema(h4[:, 4], 20)
    close_t = h1[:, 0] + H
    k = np.searchsorted(h4[:, 0] + 4 * H, close_t, side="right") - 1      # last 4h bar closed by this 1h close
    e4m = np.where(k >= 0, e4[np.maximum(k, 0)], np.nan)
    hi = h1[:, 2]; lh = np.zeros(len(h1), bool); hl = np.zeros(len(h1), bool)
    for i in range(48, len(h1)):
        lh[i] = hi[i - 23:i + 1].max() < hi[i - 47:i - 23].max()
        hl[i] = h1[i - 23:i + 1, 3].min() > h1[i - 47:i - 23, 3].min()
    return {"close_t": close_t, "c": c, "e50": e50, "e20": e20, "e4": e4m, "lh": lh, "hl": hl}

def ctx_at(ctx, times_close):
    """Index of the last 1h bar completed at each signal close time (-1 if none)."""
    return np.searchsorted(ctx["close_t"], times_close, side="right") - 1

def athens_hour(ms):
    return np.array([dt.datetime.fromtimestamp(x / 1000, ATH).hour for x in ms])

def cum_funding(exec_t, fund):
    """cumF[i] = sum of funding rates with time <= exec bar i open."""
    if len(fund) == 0: return np.zeros(len(exec_t))
    f = np.array(fund); cs = np.cumsum(f[:, 1]); k = np.searchsorted(f[:, 0], exec_t, side="right") - 1
    return np.where(k >= 0, cs[np.maximum(k, 0)], 0.0)

SIGS = ["reject", "reject_lh", "failbo", "rsi_x", "rsi_hot", "pump3", "pump5", "pump8", "fund3", "fund6"]

def signal_mask(name, F, d, ctxi, ctx, fundrate, bars_1h):
    """d=+1 short, -1 long (mirror). F = tf features. Returns bool array over TF bars."""
    h, l, c, e20, e50, r = F["h"], F["l"], F["c"], F["ema20"], F["ema50"], F["rsi"]
    n = len(c); m = np.zeros(n, bool); rp = np.r_[np.nan, r[:-1]]
    ok = ctxi >= 0; ci = np.maximum(ctxi, 0)
    if name in ("reject", "reject_lh"):
        m = (h >= e20) & (c < e20) & (c < e50) if d == 1 else (l <= e20) & (c > e20) & (c > e50)
        if name == "reject_lh": m &= ok & (ctx["lh"][ci] if d == 1 else ctx["hl"][ci])
    elif name == "failbo":
        m = (h > F["hi24"]) & (c < F["hi24"]) if d == 1 else (l < F["lo24"]) & (c > F["lo24"])
    elif name == "rsi_x":
        m = (rp >= 70) & (r < 70) if d == 1 else (rp <= 30) & (r > 30)
    elif name == "rsi_hot":
        m = (r >= 75) & (rp < 75) if d == 1 else (r <= 25) & (rp > 25)
    elif name.startswith("pump"):
        k = int(name[4:]) / 100; c0 = np.r_[np.full(bars_1h, np.nan), c[:-bars_1h]]; ret = c / c0 - 1
        m = (ret >= k) if d == 1 else (ret <= -k)
        m &= ~np.r_[False, m[:-1]]                     # first bar of the move only
    elif name.startswith("fund"):
        k = int(name[4:]) * 1e-5
        m = (fundrate >= k) if d == 1 else (fundrate <= -k)
        m &= ~np.r_[False, m[:-1]]
    return np.nan_to_num(m, nan=0).astype(bool)

def filter_masks(d, ctxi, ctx, btc_ctxi, btc_ctx, ath_hour):
    ci = np.maximum(ctxi, 0); bi = np.maximum(btc_ctxi, 0); ok = (ctxi >= 0) & (btc_ctxi >= 0)
    c = ctx["c"][ci]
    trend = (c < ctx["e50"][ci]) & (c < ctx["e4"][ci]) if d == 1 else (c > ctx["e50"][ci]) & (c > ctx["e4"][ci])
    btc = (btc_ctx["e20"][bi] < btc_ctx["e50"][bi]) if d == 1 else (btc_ctx["e20"][bi] > btc_ctx["e50"][bi])
    win = (ath_hour >= 15) & (ath_hour < 19)
    return {"trend": trend & ok, "btc": btc & ok, "win": win}

@njit(cache=True)
def sim(o, h, l, c, cumF, ent, end, d, tp, sl, hold, cost):
    """ent: exec-bar index of entry (sorted per coin, concatenated arrays), end: last valid index for that coin.
    One position per coin: an entry before the previous exit (same coin) is skipped. Returns (taken, exit_idx, net)."""
    n = len(ent); taken = np.zeros(n, np.bool_); xi = np.zeros(n, np.int64); net = np.zeros(n)
    busy = -1; last_end = -1
    for k in range(n):
        i = ent[k]
        if end[k] != last_end: busy = -1; last_end = end[k]
        if i <= busy or i > end[k]: continue
        p = o[i]; tpp = p * (1 - d * tp); slp = p * (1 + d * sl); px = 0.0; j = i
        last = min(i + hold - 1, end[k]); done = False
        while j <= last:
            if d == 1:
                if o[j] >= slp and j > i: px = o[j]; done = True; break
                if h[j] >= slp: px = slp; done = True; break
                if o[j] <= tpp and j > i: px = o[j]; done = True; break
                if l[j] <= tpp: px = tpp; done = True; break
            else:
                if o[j] <= slp and j > i: px = o[j]; done = True; break
                if l[j] <= slp: px = slp; done = True; break
                if o[j] >= tpp and j > i: px = o[j]; done = True; break
                if h[j] >= tpp: px = tpp; done = True; break
            j += 1
        if not done:
            j = last; px = c[j]
            if i + hold - 1 > end[k]: continue            # data ran out before the time exit: not a trade
        fe = cumF[min(j + 1, end[k])] - cumF[i]
        taken[k] = True; xi[k] = j; busy = j
        net[k] = d * (p - px) / p - cost + d * fe
    return taken, xi, net

def stats(net, xt):
    if len(net) == 0: return {"n": 0, "win": 0.0, "avg": 0.0, "net": 0.0, "dd": 0.0}
    o = np.argsort(xt, kind="stable"); eq = np.cumsum(net[o] * 100)   # $100 notional per trade
    dd = float((np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]).max())
    return {"n": int(len(net)), "win": float((net > 0).mean()), "avg": float(net.mean()), "net": float(net.sum() * 100), "dd": dd}
