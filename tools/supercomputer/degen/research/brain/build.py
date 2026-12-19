# brain dataset (25 Nov 2026): every 5 s per active coin, the trader's picture (feat.py) + what each exit would have paid.
# Data: the proven/ merge (proven/load.py -> trades.pkl, 3.31M de-duplicated chain trades). Fills as sim.py / tourney.Trade:
# entry at the first print >= t+9 s, exit decided on prints (TP +X% / SL -5% / time N s after the entry), filled at the first print
# >= decision + 9 s (a coin that stops trading sells at its last print); own impact at 0.5 SOL per side; cost 6% on the curve,
# PumpSwap by cap (5.6% < 2K SOL, 4.7% < 10K, 3.0% above). Gross capped +300%.
# A candidate needs: coin >= 60 s old, >= 3 trades and >= 0.5 SOL in the last 60 s, and no recorder gap (> 30 s with no print of
# any coin) from 300 s before to 340 s after.        python3 build.py PC_DIR OUT.npz
import sys, os, math, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feat as FT
LAG, SIZE, STEP = 9.0, 0.5, 5.0
CFG = [(x, n) for x in (0.10, 0.15, 0.20) for n in (60, 120, 300)]
SL = -0.05
G = {}

def cost(amm, mc): return 0.06 if not amm else (0.056 if mc < 2000 else 0.047 if mc < 10000 else 0.03)

def coin(job):
    a, b, born = job
    t = G["t"][a:b]; px = G["px"][a:b]; sol = G["sol"][a:b]; buy = G["buy"][a:b]; usr = G["user"][a:b]
    amm = G["amm"][a:b]; may = G["may"][a:b]; cre = G["cre"][a]
    n = len(t)
    if n < 20: return None
    lr = np.abs(np.diff(np.log(px), prepend=np.log(px[0])))
    imp = np.where(sol >= 0.02, lr / np.maximum(sol, 1e-9), np.nan); imp[0] = np.nan
    def kimp(i):
        x = imp[max(0, i - 120):i + 1]; x = x[~np.isnan(x)][-50:]
        return float(np.median(x)) if len(x) else 0.0
    def slip(i): return math.exp(min(kimp(i) * SIZE / 2, 1.0))
    devsell = (usr == cre) & (buy == 0)
    dev_first = t[devsell][0] if devsell.any() else np.inf
    t0 = math.ceil((born + 60) / STEP) * STEP
    tcs = np.arange(t0, t[-1], STEP)
    if not len(tcs): return None
    cs = np.r_[0, np.cumsum(sol)]
    inow = np.searchsorted(t, tcs, side="right")
    i60 = np.searchsorted(t, tcs - 60, side="right")
    ok = ((inow - i60) >= 3) & ((cs[inow] - cs[i60]) >= 0.5)
    gs, ge = G["gap_s"], G["gap_e"]  # a candidate window [tc-300, tc+340] must not touch a gap
    k = np.searchsorted(ge, tcs - 300, side="right")  # first gap ending after window start
    ok &= ~((k < len(gs)) & (gs[np.minimum(k, len(gs) - 1)] < tcs + 340))
    X, M, NET, TOUT = [], [], [], []
    for tc, i1, ok1 in zip(tcs, inow, ok):
        if not ok1: continue
        i0 = np.searchsorted(t, tc - 300, side="right")
        sl_ = slice(i0, i1)
        mayhem = int(may[i1 - 1]); mc = px[i1 - 1] * (2e9 if mayhem else 1e9)
        x = FT.feats(tc, t[sl_], buy[sl_], sol[sl_], px[sl_], usr[sl_], tc - born, mc, int(amm[i1 - 1]), mayhem, kimp(i1 - 1), int(dev_first <= tc))
        ie = np.searchsorted(t, tc + LAG)
        if ie >= n: continue
        e = px[ie]; si = slip(ie); ti = t[ie]; c = cost(amm[ie], px[ie] * (2e9 if may[ie] else 1e9))
        nets, touts = [], []
        for X_, N in CFG:
            je = np.searchsorted(t, ti + N)  # first print >= ti + N: the time exit decision
            seg = px[ie + 1:je + 1] / e - 1
            hit = np.flatnonzero((seg >= X_) | (seg <= SL))
            if len(hit): dec = t[ie + 1 + hit[0]]
            elif je < n: dec = t[je]
            else: dec = None
            jx = np.searchsorted(t, dec + LAG) if dec is not None else n - 1
            jx = min(jx, n - 1)
            g = min(px[jx] / slip(jx) / (e * si) - 1, 3.0)
            nets.append(g - c); touts.append(t[jx])
        X.append(x); M.append((tc, G["mid"][a], mc, amm[i1 - 1], mayhem)); NET.append(nets); TOUT.append(touts)
    if not X: return None
    return np.array(X, np.float32), np.array(M, np.float64), np.array(NET, np.float32), np.array(TOUT, np.float64)

if __name__ == "__main__":
    pc, out = sys.argv[1], sys.argv[2]
    D = pd.read_pickle(pc + "/trades.pkl"); C = pd.read_pickle(pc + "/creates.pkl")
    D = D[["t", "mint", "buy", "sol", "px", "user", "creator", "amm", "mayhem"]]
    tu = np.sort(D.t.values); g = np.diff(tu); gi = np.flatnonzero(g > 30)
    G["gap_s"] = np.r_[-np.inf, tu[gi], tu[-1]]; G["gap_e"] = np.r_[tu[0], tu[gi + 1], np.inf]
    print("gaps", len(gi), "covered h", round((tu[-1] - tu[0] - g[gi].sum()) / 3600, 2), flush=True)
    D["mid"], mints = pd.factorize(D.mint)
    D["uid"], _ = pd.factorize(D.user)
    cu = pd.Series(pd.factorize(pd.concat([D.user, D.creator]))[0][len(D):], index=D.index)
    D["cid"] = cu.values
    D = D.sort_values(["mid", "t"], kind="stable").reset_index(drop=True)
    G.update(t=D.t.values, px=D.px.values, sol=D.sol.values, buy=D.buy.values.astype(np.int8), user=D.uid.values,
             amm=D.amm.values.astype(np.int8), may=D.mayhem.values.astype(np.int8), cre=D.cid.values, mid=D.mid.values)
    # creator ids must live in the same id space as users: re-map
    uid_of = dict(zip(D.user.values, D.uid.values)); G["cre"] = np.array([uid_of.get(c, -1) for c in D.creator.values])
    born = C.set_index("mint").t.to_dict()
    starts = np.r_[0, np.flatnonzero(np.diff(D.mid.values)) + 1]; ends = np.r_[starts[1:], len(D)]
    jobs = [(a, b, born.get(mints[G["mid"][a]], G["t"][a])) for a, b in zip(starts, ends) if b - a >= 20]
    del D
    print("coins", len(jobs), flush=True)
    with Pool(4) as P: R = [r for r in P.imap_unordered(coin, jobs, chunksize=20) if r is not None]
    X = np.concatenate([r[0] for r in R]); M = np.concatenate([r[1] for r in R]); NET = np.concatenate([r[2] for r in R]); TO = np.concatenate([r[3] for r in R])
    o = np.argsort(M[:, 0], kind="stable")
    np.savez_compressed(out, X=X[o], M=M[o], NET=NET[o], TOUT=TO[o], names=np.array(FT.NAMES), cfg=np.array(CFG), mints=np.array(mints))
    print("candidates", len(X), "features", X.shape[1], flush=True)
