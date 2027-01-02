# fol4 follow scores on the merged tape (sw_lib.follow_scores rule: each wallet's FIRST buy per coin, age gate 60 s, our copy 9 s late,
# TP +50 / SL -30 / 30 min, fills as sw_lib.sim). Saves per (wallet, ts, t_done, gross) so a list can be built from ANY cut, using only
# copies whose exit was already filled before the cut.   python3 follow.py DIR
import sys, pickle, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen/research")
from multiprocessing import Pool
LAG = 9.0; CAP = 3.0
def sim(t, px, ts, tp=0.5, sl=-0.3, hold=1800, t_end=None):
    n = len(t); i0 = int(np.searchsorted(t, ts + LAG, "left"))
    if i0 >= n: return None
    e, tin = px[i0], t[i0]
    j = int(np.searchsorted(t, tin + hold, "left")); k1 = min(j + 1, n)
    r = px[i0 + 1:k1] / e - 1; tt = t[i0 + 1:k1]
    hit = np.flatnonzero((r >= tp) | (r <= sl) | (tt - tin >= hold))
    if len(hit):
        dec = tt[hit[0]]; f = int(np.searchsorted(t, dec + LAG, "left"))
        if f >= n:
            if t_end - t[-1] < 120: return None
            f = n - 1
        return min(px[f] / e - 1, CAP), t[f]
    if t_end - t[-1] < 120: return None
    return min(px[-1] / e - 1, CAP), t[-1]
def work(args):
    out = []
    for mint, t, b, px, u, born, t_end in args:
        seen = set()
        for i in np.flatnonzero(b):
            w = u[i]
            if w in seen: continue
            seen.add(w); ts = max(t[i], born + 60)
            r = sim(t, px, ts, t_end=t_end)
            if r: out.append((w, ts, r[1], r[0]))
    return out
if __name__ == "__main__":
    Dd = sys.argv[1]
    D = pd.read_pickle(Dd + "/trades.pkl.gz"); C = pd.read_pickle(Dd + "/creates.pkl")
    born = dict(zip(C.mint, C.t)); T_END = D.t.max()
    D = D.sort_values(["mint", "t"], kind="stable")
    t = D.t.values; b = D.buy.values.astype(bool); px = D.px.values; m = D.mint.values; u = D.user.values
    st = np.r_[0, np.flatnonzero(m[1:] != m[:-1]) + 1, len(m)]
    jobs = []
    for a, z in zip(st[:-1], st[1:]):
        mm = m[a]; bn = born.get(mm, t[a] - 3600)
        jobs.append((mm, t[a:z], b[a:z], px[a:z], u[a:z], bn, T_END))
    chunks = [jobs[i::3] for i in range(3)]
    with Pool(3) as P: R = P.map(work, chunks)
    F = [x for r in R for x in r]
    pickle.dump(F, open(Dd + "/follow.pkl", "wb"), protocol=4)
    print("copies", len(F), "wallets", len({x[0] for x in F}))
