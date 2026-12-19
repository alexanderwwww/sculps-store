# Meme port of CRT / ORB / X Scalper on migrated (PumpSwap) coins, 1m and 5m GeckoTerminal candles.
# Fills: signal on a bar close -> buy 8 s later, exit decision -> sell 9 s later; intrabar stop-before-target; costs per side.
import json, os, glob, sys, math, pickle
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from xs import xscalper
SOL_USD = 140.0; SIZE = 0.1
def clean(a):
    """GT prints: drop single-bar spikes that a +-10 bar median does not confirm; cap wicks at 1.5x the body."""
    c = a[:, 4]; keep = np.ones(len(a), bool)
    for i in range(len(a)):
        L_, R_ = c[max(0, i - 10):i], c[i + 1:i + 11]
        if len(L_) >= 3 and len(R_) >= 3:  # a spike that reverts on both sides is a bad print
            ref = np.median(np.r_[L_, R_])
            if c[i] / ref > 2.5 or c[i] / ref < 0.4: keep[i] = False
        elif len(L_) >= 3 and c[i] / np.median(L_) > 2.5: keep[i] = False  # a last print far ABOVE into an emptied pool cannot be sold; a crash at the end is kept
    a = a[keep].copy()
    if len(a) > 1: a[1:, 1] = a[:-1, 4]  # open = previous close (continuity)
    top = np.maximum(a[:, 1], a[:, 4]); bot = np.minimum(a[:, 1], a[:, 4])
    a[:, 2] = np.clip(np.maximum(a[:, 2], top), None, top * 1.5); a[:, 3] = np.clip(np.minimum(a[:, 3], bot), bot / 1.5, None)
    return a
def load(minbars=600):
    P = {}
    for fn in [f for f in glob.glob(os.environ.get("DATA", "data") + "/*.json") if not f.endswith("pools.json")]:
        d = json.load(open(fn)); L = d["ohlcv"]
        if len(L) < 12: continue  # keep the 30-minute coins (rugs): dropping them is survivorship bias
        a = np.array(L, dtype=float); a = a[np.argsort(a[:, 0])]
        if os.path.getmtime(fn) - a[-1, 0] < 300: a = a[:-1]  # the live minute is unfinished
        a = clean(a)
        t0, t1 = int(a[0, 0]), int(a[-1, 0]); n = (t1 - t0) // 60 + 1
        if n < minbars: continue
        idx = ((a[:, 0] - t0) // 60).astype(int)
        O = np.full(n, np.nan); H = O.copy(); Lo = O.copy(); C = O.copy(); V = np.zeros(n)
        O[idx], H[idx], Lo[idx], C[idx], V[idx] = a[:, 1], a[:, 2], a[:, 3], a[:, 4], a[:, 5]
        for i in range(n):  # flat bar at the last close where nothing traded
            if np.isnan(C[i]): O[i] = H[i] = Lo[i] = C[i] = C[i - 1]
        info = d["info"]; addr = os.path.basename(fn)[:-5]
        pnow = C[-1]; fdv = float(info.get("fdv") or 0); liq = float(info.get("liq") or 0)
        P[addr] = dict(t=t0 + 60 * np.arange(n), o=O, h=H, l=Lo, c=C, v=V, name=info["name"], created=info["created"],
                       supply=1e9,  # pump.fun mints are 1B tokens (fdv at list time / last price is wrong for pools that died hours earlier)
                        solres_now=liq / 2 / SOL_USD, pnow=pnow, first_ts=int(a[0, 0]))
    return P
def resample(p, k):
    n = len(p["c"]) // k * k
    if n == 0: return None
    r = lambda x: x[:n].reshape(-1, k)
    return dict(t=p["t"][:n:k], o=r(p["o"])[:, 0], h=r(p["h"]).max(1), l=r(p["l"]).min(1), c=r(p["c"])[:, -1], v=r(p["v"]).sum(1))

# ---- costs ----
COLS = {"gmgn": dict(platform=0.01, lat_in=8, lat_out=9), "jup": dict(platform=0.001, lat_in=8, lat_out=9)}
POOL_FEE = os.environ.get("POOL_FEE", "measured")
PRIO = 0.0003 / SIZE  # priority + network per side (GMGN auto 0.000244 + base), as a share of 0.1 SOL
# Pump AMM fee + 0.1 SOL impact per side by market cap (SOL), measured 24 Nov from Jupiter buy->sell round-trip quotes
# (0.1 SOL, direct Pump.fun Amm route): <1k SOL 3.0-3.5% rt, 2.7-4.1k 2.15-2.35%, 15.8k 1.83%, 52k 1.11%, 198-328k 0.61%.
FEE_TAB = [(1000, 0.0165), (10000, 0.0115), (30000, 0.0092), (100000, 0.0056), (1e18, 0.0031)]
def pool_side(mc_sol):
    if os.environ.get("POOL_FEE"): return float(os.environ["POOL_FEE"])
    for lim, f in FEE_TAB:
        if mc_sol < lim: return f
def side_cost(p, i, col):
    mc_sol = p["c"][i] * p["supply"] / SOL_USD
    return COLS[col]["platform"] + pool_side(mc_sol) + PRIO
def rt_cost(p, i, col): return 2 * side_cost(p, i, col)

def sim(b, p, i, stop, target, maxhold, col, exit_sig=None, B=60, m1idx=None):
    """b: bar dict (tf), entry at bar i close +lat. Returns (net, j_exit, reason) or None."""
    n = len(b["c"]);
    if i + 1 >= n: return None
    li, lo = COLS[col]["lat_in"] / B, COLS[col]["lat_out"] / B
    o1, c1 = b["o"][i + 1], b["c"][i + 1]
    ent = (o1 + li * (c1 - o1)) * 1.0015  # +0.15%: the real tape 8 s after these signals ran 0.15% further than the candle model (latcal.py, 153 signals)
    pi = m1idx(i) if m1idx else i
    cin = side_cost(p, pi, col)
    if stop is not None and ent <= stop: return None  # already through the stop when we fill: the check at the click refuses it
    ex = None; why = "time"
    for j in range(i + 1, min(n, i + 1 + maxhold)):
        h, l, o = b["h"][j], b["l"][j], b["o"][j]; rg = h - l
        if stop is not None and l <= stop:
            lvl = min(o, stop); ex = max(l, lvl - lo * rg); why = "stop"; break
        if target is not None and h >= target:
            ex = max(l, target - lo * rg); why = "tp"; break
        if exit_sig is not None and exit_sig[j]:
            if j + 1 < n: ex = b["o"][j + 1] + lo * (b["c"][j + 1] - b["o"][j + 1])
            else: ex = b["c"][j]
            why = "sig"; break
    else:
        j = min(n - 1, i + maxhold)
        if j + 1 < n: ex = b["o"][j + 1] + lo * (b["c"][j + 1] - b["o"][j + 1])
        else: ex = b["c"][j]
    if ex is None:
        j = min(n - 1, i + maxhold); ex = b["c"][j]
    pj = m1idx(j) if m1idx else j
    cout = side_cost(p, min(pj, len(p["c"]) - 1), col)
    return (ex / ent) * (1 - cin) * (1 - cout) - 1, j, why, b["t"][i], b["t"][min(j, n - 1)] + B, ex / ent - 1

def alive(p, i, usd_min=3000, lookback=10):  # real trading around the signal (GT fills empty minutes with nothing)
    return p["v"][max(0, i - lookback + 1):i + 1].sum() >= usd_min
def mcap(p, i): return p["c"][i] * p["supply"]
