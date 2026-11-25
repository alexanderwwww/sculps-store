# win70 study (25 Nov 2026): candidate moments + past-only features + gross outcomes at TWO execution delays.
# Input: a pickle of research/winners_load.py (stream.py format ["T", t, mint, buy, sol, tok, px, mc_sol, user, creator, amm,
# prog, mayhem, slot], cleaned there). Output: npz with X (features), G2/G8 (gross per exit shape at 2 s and 8 s delay, float16),
# E2/E8 (exit fill time - entry fill time), C (coin id), T (candidate time), mints.
#   python3 win70_build.py REC.pkl OUT.npz [STEP_S=3]
# Cost is NOT in the labels: net = gross - cost (W1 8 s/7%, W2 8 s/3%, W3 2 s/3%), applied in win70_search.py.
# Execution (same as winners/ml studies): entry = first trade price >= t + D; exit trigger = first trade after the entry fill that
# touches TP or SL, or entry + time limit; exit fill = first trade price >= trigger + D (coin silent until the recording end - 30 s:
# last price stands; recording ends first: unknown = NaN). Gross capped at +100% (bad prints, see winners-25nov.md).
import sys, pickle
import numpy as np
from numba import njit

T_, C_, B_, S_, K_, P_, M_, U_, A_ = range(9)
CAP = 1.0
TPS = np.array([0.04, 0.06, 0.09, 0.13, 0.20, 0.35, 0.60])
SLS = np.array([0.10, 0.17, 0.25, 0.35, 0.50, 1.00])   # 1.00 = no stop
TLS = np.array([30.0, 60.0, 120.0, 240.0])
SHAPES = np.array([(tp, sl, tl) for tp in TPS for sl in SLS for tl in TLS])
FEATS = ["ret10", "ret30", "ret60", "ret300", "dd_hi5", "up_lo5", "pos5", "s_hi5", "s_lo5", "dd_hi1", "s_hi1",
         "buy10", "sell10", "buy30", "sell30", "buy60", "sell60", "buy300", "sell300", "net60", "net300",
         "n10", "n60", "n300", "bshare60", "bshare300", "ub60", "us60", "ub300", "ub_prev60", "top_buyer300", "new_w60",
         "max_buy60", "avg_buy60", "age", "mc_sol", "run_launch", "amm", "accel",
         "g_net60", "g_vol60", "g_net900", "g_vol900", "g_n60", "g_rel_vol", "hour"]
NF = len(FEATS)
FI = {f: k for k, f in enumerate(FEATS)}


@njit(cache=True)
def coin_feats(t, b, sol, px, mc, amm, u, ufirst, gs, i_end, born, out, mark, acc):
    # gs: candidate times; i_end[q] = trades strictly <= gs[q] ; out: (len(gs), NF) filled for the per-coin part
    n = len(t)
    for q in range(len(gs)):
        g = gs[q]; i = i_end[q]
        p0 = px[i - 1]
        # window starts
        j10 = np.searchsorted(t, g - 10.0, 'right'); j30 = np.searchsorted(t, g - 30.0, 'right')
        j60 = np.searchsorted(t, g - 60.0, 'right'); j120 = np.searchsorted(t, g - 120.0, 'right')
        j300 = np.searchsorted(t, g - 300.0, 'right')
        for k, jj in ((0, j10), (1, j30), (2, j60), (3, j300)):
            pw = px[jj - 1] if jj > 0 else px[0]
            out[q, k] = p0 / pw - 1.0
        hi = -1.0; lo = 1e30; thi = g; tlo = g; hi1 = -1.0; thi1 = g
        bs = np.zeros(4); ss = np.zeros(4); nn = np.zeros(3)
        ub60 = 0; us60 = 0; ub300 = 0; ubp = 0; mx = 0.0; sb60 = 0.0; cb60 = 0; neww = 0
        stamp = q * 4 + 1
        ntouch = 0
        for k in range(j300, i):
            pk = px[k]
            if pk >= hi: hi = pk; thi = t[k]
            if pk <= lo: lo = pk; tlo = t[k]
            if k >= j60 and pk >= hi1: hi1 = pk; thi1 = t[k]
            uk = u[k]
            if b[k]:
                bs[3] += sol[k]
                if k >= j60: bs[2] += sol[k]
                if k >= j30: bs[1] += sol[k]
                if k >= j10: bs[0] += sol[k]
                # unique buyers 300 and top buyer share
                if mark[uk] < stamp:
                    mark[uk] = stamp; acc[uk] = 0.0; ub300 += 1
                acc[uk] += sol[k]
            else:
                ss[3] += sol[k]
                if k >= j60: ss[2] += sol[k]
                if k >= j30: ss[1] += sol[k]
                if k >= j10: ss[0] += sol[k]
        top = 0.0
        if bs[3] > 0:
            for k in range(j300, i):
                if b[k] and acc[u[k]] > top: top = acc[u[k]]
            top = top / bs[3]
        # 60 s unique buyers / sellers, new wallets, biggest buy
        st2 = stamp + 1; st3 = stamp + 2
        for k in range(j60, i):
            uk = u[k]
            if b[k]:
                if mark[uk] != st2 and mark[uk] != st3:
                    mark[uk] = st2; ub60 += 1
                    if g - ufirst[uk] < 300.0: neww += 1
                if sol[k] > mx: mx = sol[k]
                sb60 += sol[k]; cb60 += 1
        st4 = stamp + 3
        for k in range(j60, i):
            if not b[k]:
                uk = u[k]
                if mark[uk] != st4: mark[uk] = st4; us60 += 1
        # unique buyers in the 60 s before that (60-120 s ago)
        for k in range(j120, j60):
            if b[k]:
                uk = u[k]
                if mark[uk] != st4 + 0.5:
                    mark[uk] = st4 + 0.5; ubp += 1
        if hi <= 0: hi = p0
        if lo >= 1e30: lo = p0
        if hi1 <= 0: hi1 = p0; thi1 = g
        out[q, 4] = p0 / hi - 1.0; out[q, 5] = p0 / lo - 1.0
        out[q, 6] = (p0 - lo) / (hi - lo) if hi > lo else 0.5
        out[q, 7] = g - thi; out[q, 8] = g - tlo; out[q, 9] = p0 / hi1 - 1.0; out[q, 10] = g - thi1
        out[q, 11] = bs[0]; out[q, 12] = ss[0]; out[q, 13] = bs[1]; out[q, 14] = ss[1]
        out[q, 15] = bs[2]; out[q, 16] = ss[2]; out[q, 17] = bs[3]; out[q, 18] = ss[3]
        out[q, 19] = bs[2] - ss[2]; out[q, 20] = bs[3] - ss[3]
        out[q, 21] = i - j10; out[q, 22] = i - j60; out[q, 23] = i - j300
        out[q, 24] = bs[2] / (bs[2] + ss[2]) if bs[2] + ss[2] > 0 else 0.5
        out[q, 25] = bs[3] / (bs[3] + ss[3]) if bs[3] + ss[3] > 0 else 0.5
        out[q, 26] = ub60; out[q, 27] = us60; out[q, 28] = ub300; out[q, 29] = ubp; out[q, 30] = top
        out[q, 31] = neww / ub60 if ub60 > 0 else 0.0
        out[q, 32] = mx; out[q, 33] = sb60 / cb60 if cb60 > 0 else 0.0
        out[q, 34] = g - born
        out[q, 35] = mc[i - 1]; out[q, 36] = mc[i - 1] / 28.0; out[q, 37] = amm[i - 1]
        out[q, 38] = (i - j30) / max((i - j300) / 10.0, 0.1)


@njit(cache=True)
def coin_labels(t, px, gs, D, t_end, tps, sls, tls, G, E, maxwait):
    n = len(t)
    ntp = len(tps); nsl = len(sls); ntl = len(tls)
    tpt = np.empty(ntp); slt = np.empty(nsl)
    for q in range(len(gs)):
        e = np.searchsorted(t, gs[q] + D, 'left')
        if e >= n or t[e] > gs[q] + D + maxwait: continue
        pe = px[e]; te = t[e]
        for a in range(ntp): tpt[a] = np.inf
        for a in range(nsl): slt[a] = np.inf
        tmax = te + tls[ntl - 1]
        k = e + 1
        while k < n and t[k] <= tmax:
            r = px[k] / pe - 1.0
            for a in range(ntp):
                if tpt[a] == np.inf and r >= tps[a]: tpt[a] = t[k]
            for a in range(nsl):
                if slt[a] == np.inf and r <= -sls[a]: slt[a] = t[k]
            k += 1
        s = 0
        for a in range(ntp):
            for c in range(nsl):
                for d in range(ntl):
                    x = min(tpt[a], slt[c]); lim = te + tls[d]
                    ex = x if x <= lim else lim
                    f = np.searchsorted(t, ex + D, 'left')
                    if f >= n:
                        if ex + D + 30.0 < t_end: f = n - 1
                        else:
                            s += 1; continue
                    gr = px[f] / pe - 1.0
                    if gr > 1.0: gr = 1.0
                    G[q, s] = gr; E[q, s] = t[f] - te
                    s += 1


def main():
    src, out = sys.argv[1], sys.argv[2]
    step = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
    d = pickle.load(open(src, "rb")); A = d["T"]
    t0, t1 = A[0, T_], A[-1, T_]
    nu = len(d["users"])
    # first time each wallet was seen
    ufirst = np.full(nu, np.inf); uu = A[:, U_].astype(np.int64)
    first_idx = np.unique(uu, return_index=True)
    ufirst[first_idx[0]] = A[first_idx[1], T_]
    # global flow (all coins) for the regime features
    gt = A[:, T_]; gb = np.where(A[:, B_] == 1, A[:, S_], 0.0); gsl = np.where(A[:, B_] == 1, 0.0, A[:, S_])
    cgb = np.concatenate([[0], np.cumsum(gb)]); cgs = np.concatenate([[0], np.cumsum(gsl)])
    order = np.argsort(A[:, C_], kind="stable"); A2 = A[order]; cuts = np.flatnonzero(np.diff(A2[:, C_])) + 1
    mark = np.zeros(nu); acc = np.zeros(nu)
    Xs, G2s, G8s, E2s, E8s, Cs, Ts = [], [], [], [], [], [], []
    G0 = np.floor(t0)
    nsh = len(SHAPES)
    for blk in np.split(A2, cuts):
        c = int(blk[0, C_]); t = blk[:, T_]; n = len(t)
        if n < 10: continue
        born = d["born"][c]; born = born if np.isfinite(born) else t[0]
        k0 = int(np.ceil((max(t[0], t0 + 300) - G0) / step)); k1 = int(np.floor((min(t[-1], t1) - G0) / step))
        if k1 <= k0: continue
        g = G0 + step * np.arange(k0, k1 + 1)
        i = np.searchsorted(t, g, side="right")
        j60 = np.searchsorted(t, g - 60, side="right")
        cs = np.concatenate([[0], np.cumsum(blk[:, S_])])
        v60 = cs[i] - cs[j60]; n60 = i - j60
        mcs = blk[np.maximum(i - 1, 0), M_]
        keep = (i > 0) & (n60 >= 3) & (v60 >= 0.5) & (mcs >= 30) & (mcs <= 40000)
        if not keep.any(): continue
        g = g[keep]; i = i[keep]
        X = np.zeros((len(g), NF))
        coin_feats(t, blk[:, B_] == 1, blk[:, S_], blk[:, P_], blk[:, M_], blk[:, A_], blk[:, U_].astype(np.int64), ufirst, g,
                   i, born, X, mark, acc)
        mark[:] = 0
        # regime
        a60 = np.searchsorted(gt, g - 60, "right"); a900 = np.searchsorted(gt, g - 900, "right"); z = np.searchsorted(gt, g, "right")
        X[:, FI["g_net60"]] = (cgb[z] - cgb[a60]) - (cgs[z] - cgs[a60]); X[:, FI["g_vol60"]] = (cgb[z] - cgb[a60]) + (cgs[z] - cgs[a60])
        X[:, FI["g_net900"]] = (cgb[z] - cgb[a900]) - (cgs[z] - cgs[a900]); X[:, FI["g_vol900"]] = (cgb[z] - cgb[a900]) + (cgs[z] - cgs[a900])
        X[:, FI["g_n60"]] = z - a60
        X[:, FI["g_rel_vol"]] = X[:, FI["g_vol60"]] * 15 / np.maximum(X[:, FI["g_vol900"]], 1e-6)
        X[:, FI["hour"]] = ((g + 2 * 3600) % 86400) / 3600.0  # Athens (EET, UTC+2)
        res = []
        for D in (2.0, 8.0):
            G = np.full((len(g), nsh), np.nan); E = np.full((len(g), nsh), np.nan)
            coin_labels(t, blk[:, P_], g, D, t1, TPS, SLS, TLS, G, E, 60.0)
            res.append((G, E))
        Xs.append(X.astype(np.float32)); G2s.append(res[0][0].astype(np.float16)); E2s.append(res[0][1].astype(np.float32))
        G8s.append(res[1][0].astype(np.float16)); E8s.append(res[1][1].astype(np.float32)); Cs.append(np.full(len(g), c)); Ts.append(g)
    C = np.concatenate(Cs)
    np.savez_compressed(out, X=np.concatenate(Xs), G2=np.concatenate(G2s), G8=np.concatenate(G8s), E2=np.concatenate(E2s),
                        E8=np.concatenate(E8s), C=C, T=np.concatenate(Ts), mints=np.array(d["mints"], dtype=object),
                        feats=np.array(FEATS), shapes=SHAPES, t0=t0, t1=t1, step=step)
    print(f"{src}: candidates {len(C):,}, coins {len(np.unique(C)):,}, span {(t1 - t0) / 3600:.2f} h", file=sys.stderr)


if __name__ == "__main__":
    main()
