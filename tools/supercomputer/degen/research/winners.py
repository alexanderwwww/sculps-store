# Who wins on pump.fun, and what the chart looked like when they bought. Reads the pickles of winners_load.py.
#   python3 winners.py trips  REC.pkl OUT.json     every wallet's round trips, the net-profitable wallets
#   python3 winners.py feats  REC.pkl TRIPS.json OUT.pkl   features at winner buys, bot (tourney_dip) entries, random moments
# Library: coin_view(), feat_at(), sim() are imported by winners_rules.py.
import sys, json, pickle, heapq, random, bisect
from collections import defaultdict, deque
import numpy as np

COST_W = 0.02          # wallet round-trip cost estimate (pump fee ~1% a side)
LAUNCH_MC = 28.0       # settings.json launch_mc_sol
# columns of the trade table (winners_load.py)
T_, C_, B_, S_, K_, P_, M_, U_, A_ = range(9)

def by_coin(d):
    A = d["T"]; order = np.argsort(A[:, C_], kind="stable"); A2 = A[order]
    cuts = np.flatnonzero(np.diff(A2[:, C_])) + 1; out = {}
    for blk in np.split(A2, cuts):
        out[int(blk[0, C_])] = blk  # already time-sorted inside (stable sort of a time-sorted table)
    return out

# ---------------------------------------------------------------- round trips
def trips(d):
    A = d["T"]; t0, t1 = A[0, T_], A[-1, T_]; mid = (t0 + t1) / 2
    pos = {}  # (u, c) -> [tok, buy_sol, sell_sol, t_first_buy, nbuys, nsells, t_last]
    R = []
    for r in A:
        key = (int(r[U_]), int(r[C_])); p = pos.get(key)
        if r[B_] == 1:
            if p is None: p = pos[key] = [0.0, 0.0, 0.0, r[T_], 0, 0, r[T_], r[K_]]
            p[0] += r[K_]; p[1] += r[S_]; p[4] += 1; p[7] = max(p[7], p[0])
        else:
            if p is None: continue  # bought before the recording: not a round trip we can measure
            p[0] -= r[K_]; p[2] += r[S_]; p[5] += 1; p[6] = r[T_]
            if p[0] <= 0.1 * p[7]:  # closed (90%+ of what it bought is sold)
                R.append((key[0], key[1], p[3], p[6], p[1], p[2], p[4], p[5])); del pos[key]
    return R, mid

def wallet_table(d, R, mid, min_trips=15):
    W = defaultdict(list)
    for x in R: W[x[0]].append(x)
    rows = []
    for u, L in W.items():
        if len(L) < min_trips: continue
        net = [s - b - COST_W * b for (_, _, _, _, b, s, _, _) in L]
        h1 = sum(n for n, x in zip(net, L) if x[2] < mid); h2 = sum(n for n, x in zip(net, L) if x[2] >= mid)
        n1 = sum(1 for x in L if x[2] < mid); n2 = len(L) - n1
        holds = sorted(x[3] - x[2] for x in L)
        rows.append({"wallet": d["users"][u], "uid": u, "trips": len(L), "coins": len({x[1] for x in L}), "net_sol": round(sum(net), 3),
                     "invested_sol": round(sum(x[4] for x in L), 2), "win_rate": round(sum(1 for n in net if n > 0) / len(L), 3),
                     "h1_net": round(h1, 3), "h2_net": round(h2, 3), "n1": n1, "n2": n2,
                     "med_hold_s": round(holds[len(holds) // 2], 1), "med_size_sol": round(sorted(x[4] for x in L)[len(L) // 2], 3)})
    return rows

# ---------------------------------------------------------------- per-coin view and features
class CoinView:
    def __init__(s, blk, born):
        s.t = blk[:, T_]; s.b = blk[:, B_] == 1; s.sol = blk[:, S_]; s.tok = blk[:, K_]; s.px = blk[:, P_]; s.mc = blk[:, M_]
        s.u = blk[:, U_].astype(np.int64); s.born = born if np.isfinite(born) else np.nan; s.first = s.t[0]
        s.bsol = np.cumsum(np.where(s.b, s.sol, 0.0)); s.ssol = np.cumsum(np.where(~s.b, s.sol, 0.0))
    def idx(s, t):  # number of trades strictly before t
        return int(np.searchsorted(s.t, t, side="left"))
    def flows(s, i, t, w):
        j = int(np.searchsorted(s.t, t - w, side="left"))
        if i <= j: return 0.0, 0.0, j
        b = s.bsol[i - 1] - (s.bsol[j - 1] if j else 0.0); sl = s.ssol[i - 1] - (s.ssol[j - 1] if j else 0.0)
        return b, sl, j

def coin_views(d):
    bc = by_coin(d); return {c: CoinView(blk, d["born"][c]) for c, blk in bc.items()}

def holders_top10(v, times):
    """Top-10 net token balances / supply at each time in sorted `times` (all trades before the time; wallets only)."""
    bal = defaultdict(float); out = []; k = 0; n = len(v.t)
    for t in times:
        while k < n and v.t[k] < t:
            bal[v.u[k]] += v.tok[k] if v.b[k] else -v.tok[k]; k += 1
        top = heapq.nlargest(10, bal.values()); out.append(sum(x for x in top if x > 0) / 1e9)
    return out

def feat_at(v, t, self_u=None):
    i = v.idx(t)
    if i < 3: return None
    px = v.px[i - 1]; j5 = int(np.searchsorted(v.t, t - 300, side="left"))
    w = v.px[j5:i] if i > j5 else v.px[i - 1:i]
    hi5, lo5 = float(w.max()), float(w.min())
    f = {"px": px, "mc": float(v.mc[i - 1]), "run_launch": float(v.mc[i - 1]) / LAUNCH_MC,
         "age": (t - v.born) if np.isfinite(v.born) else np.nan, "age_seen": t - v.first,
         "dd5": px / hi5 - 1, "up_lo5": px / lo5 - 1, "pos5": (px - lo5) / (hi5 - lo5) if hi5 > lo5 else 0.5}
    for W in (30, 60, 300):
        b, s_, j = v.flows(i, t, W)
        f[f"buy{W}"] = b; f[f"sell{W}"] = s_; f[f"net{W}"] = b - s_; f[f"bshare{W}"] = b / (b + s_) if b + s_ > 0 else np.nan
        if W in (60, 300):
            m = v.b[j:i]; f[f"ubuy{W}"] = len(set(v.u[j:i][m].tolist())); f[f"n{W}"] = i - j
            if W == 300:
                bs = defaultdict(float)
                for uu, ss in zip(v.u[j:i][m].tolist(), v.sol[j:i][m].tolist()): bs[uu] += ss
                f["top_buyer_share300"] = max(bs.values()) / sum(bs.values()) if bs and sum(bs.values()) > 0 else np.nan
    # 15 s candles, the 4 closed ones before t (aligned to t)
    greens = []; last_c = None
    for k in range(4, 0, -1):
        a, z = int(np.searchsorted(v.t, t - 15 * k, side="left")), int(np.searchsorted(v.t, t - 15 * (k - 1), side="left"))
        if z > a:
            o = v.px[a - 1] if a > 0 else v.px[a]; c = v.px[z - 1]; greens.append(1 if c > o else (0 if c < o else 0.5)); last_c = c > o
        else: greens.append(0.5)
    f["green4"] = sum(1 for g in greens if g == 1); f["red4"] = sum(1 for g in greens if g == 0); f["last_green"] = greens[-1] == 1
    # structure: 3 windows of 40 s over the last 120 s
    lows, highs = [], []
    for k in range(3, 0, -1):
        a, z = int(np.searchsorted(v.t, t - 40 * k, side="left")), int(np.searchsorted(v.t, t - 40 * (k - 1), side="left"))
        if z > a: lows.append(v.px[a:z].min()); highs.append(v.px[a:z].max())
    f["higher_lows"] = len(lows) == 3 and lows[0] < lows[1] < lows[2]
    f["lower_highs"] = len(highs) == 3 and highs[0] > highs[1] > highs[2]
    # where the 5-min high is: seconds since it
    f["s_since_hi5"] = t - v.t[j5 + int(np.argmax(w))] if i > j5 else 0.0
    return f

def fwd(v, t, px0):
    """What happened next, from the first trade at/after t (for context only)."""
    i = v.idx(t); out = {}
    for W in (60, 300):
        j = int(np.searchsorted(v.t, t + W, side="right"))
        seg = v.px[i:j]
        out[f"maxup{W}"] = seg.max() / px0 - 1 if len(seg) else 0.0; out[f"maxdn{W}"] = seg.min() / px0 - 1 if len(seg) else 0.0
        out[f"ret{W}"] = (v.px[j - 1] / px0 - 1) if j > 0 else 0.0
    return out

# ---------------------------------------------------------------- the bot's entries (engine.py "tourney_dip" base filter)
def bot_signals(v, cool=300, age_min=60, launch_x=1.5, dmin=0.15, dmax=0.30, vol60=2.0):
    """engine.py lines 93-110 as of 25 Nov: age >= 60 s (born or first seen), mc >= 1.5 x 28, 15-30 % under the 5-min high,
    net buys in 60 s > 0, 60 s volume >= 2 SOL. Evaluated after every trade; one entry per coin per `cool` seconds."""
    out = []; dq = deque(); last = -1e18; n = len(v.t); born = v.born if np.isfinite(v.born) else v.first
    for k in range(n):
        t = v.t[k]
        while dq and v.px[dq[-1]] <= v.px[k]: dq.pop()
        dq.append(k)
        while v.t[dq[0]] < t - 300: dq.popleft()
        if t - last < cool or t - born < age_min or v.mc[k] < launch_x * LAUNCH_MC: continue
        dd = v.px[k] / v.px[dq[0]] - 1
        if not (-dmax <= dd <= -dmin): continue
        b, s_, _ = v.flows(k + 1, t + 1e-6, 60)
        if b - s_ > 0 and b + s_ >= vol60: out.append(t + 1e-6); last = t
    return out

# ---------------------------------------------------------------- the honest simulator
def sim(v, t_sig, tp, sl, tmax, delay=8.0, cost=0.07, size=0.1, max_wait=60):
    """Enter at the first trade price >= t_sig + delay; exit when TP/SL is touched or tmax passes, at the first trade price
    >= trigger + delay (or the last price if the coin never trades again). Net SOL on `size` after `cost` round trip."""
    i = int(np.searchsorted(v.t, t_sig + delay, side="left"))
    if i >= len(v.t) or v.t[i] > t_sig + delay + max_wait: return None
    te, pe = v.t[i], v.px[i]; trig = None
    k = i + 1
    while k < len(v.t):
        if v.t[k] > te + tmax: trig = te + tmax; break
        r = v.px[k] / pe - 1
        if r >= tp or r <= -sl: trig = v.t[k]; break
        k += 1
    if trig is None: trig = te + tmax
    j = int(np.searchsorted(v.t, trig + delay, side="left"))
    px_x = v.px[j] if j < len(v.t) else v.px[-1]
    g = px_x / pe - 1
    return {"t": te, "ret": g, "net": size * (g - cost), "hold": (v.t[j] if j < len(v.t) else trig + delay) - te}

if __name__ == "__main__":
    cmd = sys.argv[1]
    d = pickle.load(open(sys.argv[2], "rb"))
    if cmd == "trips":
        R, mid = trips(d); rows = wallet_table(d, R, mid)
        good = [r for r in rows if r["net_sol"] > 0 and r["h1_net"] > 0 and r["h2_net"] > 0 and r["n1"] >= 3 and r["n2"] >= 3]
        good.sort(key=lambda r: -r["net_sol"])
        allR = len(R); allw = len({x[0] for x in R})
        print(f"round trips {allR} by {allw} wallets; wallets with >=15 trips {len(rows)}; net-positive {sum(1 for r in rows if r['net_sol']>0)}; positive in both halves {len(good)}")
        json.dump({"mid": mid, "good": good, "all15": rows, "trips": [list(map(float, x)) for x in R]}, open(sys.argv[3], "w"))
        for r in good[:40]: print(r)
