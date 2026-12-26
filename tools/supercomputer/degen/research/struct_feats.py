# Structures study, step 1 (25 Nov 2026): every 10 s checkpoint of every coin -> its features (universe filters) and the
# honest outcome of every exit STRUCTURE bought there. Real execution: entry at the first trade price >= signal + 8 s (no fill
# within 60 s = no trade), exit at the first trade price >= trigger + 8 s; a coin that never trades again exits at its last price;
# a trade the recording cuts before its exit is dropped (NaN). Gross capped at +100% (bad prints, see winners-25nov.md).
#   python3 struct_feats.py IN.pkl (struct_load.py) OUT.npz
import sys, pickle, math
import numpy as np
from numba import njit
from struct_load import T_, C_, B_, S_, K_, P_, M_, U_, A_, Y_, D_

DELAY = 8.0
TPS = np.array([0.10, 0.15, 0.19, 0.25, 0.35, 0.50, 1.00])          # gross targets (TP 0.15 = +8% net after 7%)
SLS = np.array([0.10, 0.20, 0.35, 0.50, 0.99])                       # 0.99 = no stop
TMX = np.array([120.0, 600.0, 1800.0, 3600.0])
# scale-out: half at tp1, the rest at tp2 / stop after tp1 (0 = break-even, 0.35 = keep the original -35%) / time 1800
SO = [(0.15, 0.50, 0.0), (0.15, 0.50, 0.35), (0.15, 1.00, 0.0), (0.25, 1.00, 0.0), (0.25, 0.50, 0.0), (0.10, 0.35, 0.0)]
SO_SL0, SO_TMAX = 0.35, 1800.0

def struct_names():
    n = [f"tp{tp:.2f}_sl{sl:.2f}_t{int(tm)}" for tp in TPS for sl in SLS for tm in TMX]
    n += [f"so{a:.2f}/{b:.2f}_be{c:.2f}_sl{SO_SL0}_t{int(SO_TMAX)}" for a, b, c in SO]
    return n

@njit(cache=True)
def coin_feats(t, b, sol, px, ul, isdev, g, nu):
    m = len(g); n = len(t)
    F = np.full((m, 16), np.nan)
    cnt = np.zeros(nu, np.int64); distinct = 0; lo_ptr = 0; hi_ptr = 0
    first_dev_sell = np.inf; last_dev = -np.inf
    for q in range(m):
        gq = g[q]
        # add trades up to gq into the 600 s buyer window
        while hi_ptr < n and t[hi_ptr] <= gq:
            if b[hi_ptr]:
                if cnt[ul[hi_ptr]] == 0: distinct += 1
                cnt[ul[hi_ptr]] += 1
            if isdev[hi_ptr]:
                last_dev = t[hi_ptr]
                if not b[hi_ptr] and t[hi_ptr] < first_dev_sell: first_dev_sell = t[hi_ptr]
            hi_ptr += 1
        while lo_ptr < hi_ptr and t[lo_ptr] < gq - 600:
            if b[lo_ptr]:
                cnt[ul[lo_ptr]] -= 1
                if cnt[ul[lo_ptr]] == 0: distinct -= 1
            lo_ptr += 1
        i = hi_ptr  # trades <= gq
        p = px[i - 1]
        F[q, 0] = distinct
        # volumes / buy share
        for wi, W in enumerate((60.0, 300.0, 900.0)):
            bs = 0.0; ss = 0.0; k = i - 1
            while k >= 0 and t[k] > gq - W:
                if b[k]: bs += sol[k]
                else: ss += sol[k]
                k -= 1
            F[q, 1 + wi * 2] = bs + ss; F[q, 2 + wi * 2] = bs / (bs + ss) if bs + ss > 0 else np.nan
        # returns over 60/300/1800 s (price at the last trade at or before gq - W)
        for wi, W in enumerate((60.0, 300.0, 1800.0)):
            k = i - 1
            while k >= 0 and t[k] > gq - W: k -= 1
            F[q, 7 + wi] = p / px[k] - 1 if k >= 0 else np.nan
        # 30-min high/low, base (gq-1800 .. gq-120) high/low
        hi = p; lo = p; bhi = -1.0; blo = 1e300; k = i - 1; span_ok = t[0] <= gq - 1500
        while k >= 0 and t[k] > gq - 1800:
            if px[k] > hi: hi = px[k]
            if px[k] < lo: lo = px[k]
            if t[k] <= gq - 120:
                if px[k] > bhi: bhi = px[k]
                if px[k] < blo: blo = px[k]
            k -= 1
        F[q, 10] = p / hi - 1; F[q, 11] = p / lo - 1
        F[q, 12] = bhi / blo - 1 if (bhi > 0 and span_ok) else np.nan   # base range, only with 25+ min of tape
        F[q, 13] = p / blo - 1 if (bhi > 0 and span_ok) else np.nan     # price vs the base low
        F[q, 14] = gq - first_dev_sell if first_dev_sell < np.inf else np.nan
        F[q, 15] = gq - last_dev if last_dev > -np.inf else np.nan
    return F

@njit(cache=True)
def coin_outcomes(t, px, g, tend, TPS, SLS, TMX, SO, so_sl0, so_tmax, delay):
    m = len(g); n = len(t); nt = len(TPS); ns = len(SLS); nm = len(TMX); nso = SO.shape[0]
    G = np.full((m, nt * ns * nm + nso), np.nan)
    EX = np.full(m, np.nan)  # exit time of the reference structure (tp 0.19, sl 0.35, 1800 s) and whether it won
    WIN = np.zeros(m, np.bool_)
    for q in range(m):
        e = np.searchsorted(t, g[q] + delay)
        if e >= n or t[e] > g[q] + delay + 60: continue
        te = t[e]; pe = px[e]
        # first hit times
        ttp = np.full(nt, np.inf); tsl = np.full(ns, np.inf)
        k = e + 1; hor = te + 3600.0
        mx = 0.0; mn = 0.0
        while k < n and t[k] <= hor:
            r = px[k] / pe - 1
            if r > mx:
                mx = r
                for a in range(nt):
                    if ttp[a] == np.inf and r >= TPS[a]: ttp[a] = t[k]
            if r < mn:
                mn = r
                for a in range(ns):
                    if tsl[a] == np.inf and r <= -SLS[a]: tsl[a] = t[k]
            k += 1
        col = 0
        for a in range(nt):
            for s_ in range(ns):
                for c in range(nm):
                    trig = min(ttp[a], tsl[s_], te + TMX[c])
                    # drop by the planned horizon, never by the outcome (else quick winners survive the recording end and losers do not)
                    if te + TMX[c] + delay > tend: col += 1; continue
                    j = np.searchsorted(t, trig + delay)
                    px_x = px[j] if j < n else px[n - 1]
                    G[q, col] = min(px_x / pe - 1, 1.0)
                    if TPS[a] == 0.19 and SLS[s_] == 0.35 and TMX[c] == 1800.0:
                        EX[q] = trig + delay; WIN[q] = G[q, col] > 0.07
                    col += 1
        # scale-outs
        for z in range(nso):
            tp1 = SO[z, 0]; tp2 = SO[z, 1]; be = SO[z, 2]
            if te + so_tmax + delay > tend: continue
            # leg 1: tp1 / sl0 / tmax
            t1 = np.inf; tsl0 = np.inf; k = e + 1
            while k < n and t[k] <= te + so_tmax:
                r = px[k] / pe - 1
                if r >= tp1: t1 = t[k]; break
                if r <= -so_sl0: tsl0 = t[k]; break
                k += 1
            if t1 == np.inf:
                trig = min(tsl0, te + so_tmax)
                j = np.searchsorted(t, trig + delay); px_x = px[j] if j < n else px[n - 1]
                G[q, nt * ns * nm + z] = min(px_x / pe - 1, 1.0); continue
            j = np.searchsorted(t, t1 + delay); p1 = px[j] if j < n else px[n - 1]
            # leg 2 from after the tp1 touch
            k2 = k + 1; trig2 = te + so_tmax
            while k2 < n and t[k2] <= te + so_tmax:
                r = px[k2] / pe - 1
                if r >= tp2 or r <= -be: trig2 = t[k2]; break
                k2 += 1
            j = np.searchsorted(t, trig2 + delay); p2 = px[j] if j < n else px[n - 1]
            G[q, nt * ns * nm + z] = min(0.5 * (p1 / pe - 1) + 0.5 * (p2 / pe - 1), 1.0)
    return G, EX, WIN

def main(src, out):
    d = pickle.load(open(src, "rb")); A = d["T"]
    tend = A[-1, T_]; t0 = A[0, T_]
    # global regime: net SOL flow and volume of every pump.fun trade over 15 min, on a 10 s grid
    grid = np.arange(math.ceil(t0 / 10) * 10, tend + 10, 10.0)
    sgn = np.where(A[:, B_] == 1, A[:, S_], -A[:, S_]); cs = np.concatenate([[0], np.cumsum(sgn)]); cv = np.concatenate([[0], np.cumsum(A[:, S_])])
    ia = np.searchsorted(A[:, T_], grid, side="right"); ib = np.searchsorted(A[:, T_], grid - 900, side="right")
    reg_net = dict(zip(grid.tolist(), (cs[ia] - cs[ib]).tolist())); reg_vol = dict(zip(grid.tolist(), (cv[ia] - cv[ib]).tolist()))
    order = np.argsort(A[:, C_], kind="stable"); A2 = A[order]
    cuts = np.flatnonzero(np.diff(A2[:, C_])) + 1
    so = np.array(SO, dtype=np.float64)
    rows = []; Gs = []
    for blk in np.split(A2, cuts):
        if len(blk) < 20: continue
        c = int(blk[0, C_]); t = blk[:, T_].copy(); px = blk[:, P_].copy()
        g = np.unique(np.ceil(t / 10.0) * 10.0)
        ntr = np.searchsorted(t, g, side="right"); g = g[ntr >= 20]
        if len(g) == 0: continue
        ntr = np.searchsorted(t, g, side="right")
        uu, ul = np.unique(blk[:, U_].astype(np.int64), return_inverse=True)
        F = coin_feats(t, blk[:, B_] == 1, blk[:, S_].copy(), px, ul.astype(np.int64), blk[:, D_] == 1, g, len(uu))
        G, EX, WIN = coin_outcomes(t, px, g, tend, TPS, SLS, TMX, so, SO_SL0, SO_TMAX, DELAY)
        # prior winner on this coin: the reference trade (tp .19 / sl .35 / 1800 s) bought at an earlier checkpoint closed a win before g
        wex = np.where(WIN, EX, np.inf); first_win_exit = np.minimum.accumulate(wex)
        prior_win = np.concatenate([[False], first_win_exit[:-1] < g[1:]]) if len(g) > 1 else np.zeros(1, bool)
        # (min over earlier checkpoints' win exits; a later checkpoint's exit is always later, so the running min is exact enough)
        born = d["born"][c]; first = t[0]; grad = d["grad"][c]
        amm_first = t[blk[:, A_] == 1][0] if (blk[:, A_] == 1).any() else np.nan
        gt = np.nanmin([grad, amm_first]) if np.isfinite(grad) or np.isfinite(amm_first) else np.nan
        li = ntr - 1
        R = np.column_stack([np.full(len(g), c), g, px[li], blk[li, M_], blk[li, A_], np.full(len(g), blk[:, Y_].max()),
                             g - (born if np.isfinite(born) else first), np.full(len(g), float(np.isfinite(born))),
                             g - gt if np.isfinite(gt) else np.full(len(g), np.nan), ntr.astype(float),
                             np.array([reg_net.get(x, np.nan) for x in g]), np.array([reg_vol.get(x, np.nan) for x in g]),
                             prior_win.astype(float), F])
        rows.append(R); Gs.append(G.astype(np.float32))
    R = np.vstack(rows); G = np.vstack(Gs)
    cols = ["coin", "g", "px", "mc", "amm", "mayhem", "age", "born_seen", "since_grad", "ntr", "reg_net15", "reg_vol15", "prior_win",
            "ubuy600", "vol60", "bs60", "vol300", "bs300", "vol900", "bs900", "ret60", "ret300", "ret1800", "dd30", "up30",
            "base_rng", "vs_base_lo", "since_dev_sell", "since_dev_trade"]
    # rank by 5-min volume among the coins with a checkpoint at the same grid time
    o = np.lexsort((-R[:, cols.index("vol300")], R[:, 1])); rank = np.empty(len(R)); gg = R[o, 1]
    starts = np.r_[0, np.flatnonzero(np.diff(gg)) + 1]; pos = np.arange(len(o)) - np.repeat(starts, np.diff(np.r_[starts, len(o)]))
    rank[o] = pos + 1
    R = np.column_stack([R, rank]); cols.append("rank300")
    np.savez_compressed(out, R=R, G=G, cols=np.array(cols), structs=np.array(struct_names()), tend=tend, t0=t0,
                        solusd=np.mean([x[1] for x in d["solusd"]]) if d["solusd"] else 70.0)
    print(src, "checkpoints", len(R), "structs", G.shape[1], "filled", int(np.isfinite(G[:, 0]).sum()))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
