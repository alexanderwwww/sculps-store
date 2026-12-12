# grid.py + holder features (balances rebuilt from the stream; exact only when the coin was seen from creation) and the two
# certain-rug vetoes (dev sold, biggest 5-min buyer dumped >= 50%).   python3 grid2.py rec.pkl grid2.pkl
import pickle, sys, numpy as np
from feat import features, simulate
from multiprocessing import Pool
D = pickle.load(open(sys.argv[1], "rb")); coins = D["coins"]; born = D["born"]; sol_usd = D["sol"][-1][1] if D["sol"] else 140
SUP = 1e9
def one(m):
    A = coins[m]; out = []; T = A[:, 0]; bal = {}; k = 0; b0 = born.get(m); early = set(); dev_sold = False; dev = None
    t = np.ceil(T[0] / 5) * 5 + 5
    while t <= T[-1]:
        while k < len(A) and T[k] < t:
            r = A[k]; u = r[6]; s = 1 if r[1] == 1 else -1; bal[u] = bal.get(u, 0) + s * r[3]
            if r[7] == 1: dev = u
            if r[7] == 1 and r[1] == 0: dev_sold = True
            if r[1] == 1 and b0 and r[0] - b0 <= 1.5 and r[7] != 1: early.add(u)
            k += 1
        j = k
        if j > 0 and t - T[j - 1] <= 15:
            mc = A[j - 1, 5] * sol_usd
            if 3000 <= mc <= 300000:
                f = features(A, t, b0, sol_usd)
                if f and f["from_hi5"] <= -0.05 and f["pump"] >= 0.15:
                    s = simulate(A, t)
                    if s:
                        hv = sorted((v for v in bal.values() if v > 1), reverse=True)
                        exact = b0 is not None and b0 <= T[0] + 2
                        f.update(s); f.update({"mint": m, "t": t, "exact_holders": exact, "holders": len(hv), "top10_pct": 100 * sum(hv[:10]) / SUP,
                                  "dev_pct": 100 * max(bal.get(dev, 0), 0) / SUP if dev is not None else 0.0,
                                  "early_pct": 100 * sum(max(bal.get(u, 0), 0) for u in early) / SUP, "dev_sold": dev_sold})
                        # biggest buyer of the last 5 min dumped >= half of it
                        j3 = int(np.searchsorted(T, t - 300)); W = A[j3:j]; bb = {}; ss = {}
                        for r in W:
                            (bb if r[1] == 1 else ss)[r[6]] = (bb if r[1] == 1 else ss).get(r[6], 0) + r[2]
                        w = max(bb, key=bb.get) if bb else None
                        f["whale_dump"] = bool(w is not None and bb[w] >= 1.0 and ss.get(w, 0) >= 0.5 * bb[w])
                        out.append(f)
        t += 5
    return out
if __name__ == "__main__":
    with Pool(3) as P: R = P.map(one, list(coins), chunksize=8)
    rows = [x for r in R for x in r]
    pickle.dump(rows, open(sys.argv[2], "wb")); print(len(rows), "dip moments")
