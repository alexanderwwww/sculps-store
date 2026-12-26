import pickle, numpy as np, pandas as pd, feat
from multiprocessing import Pool
D = pickle.load(open("rec.pkl", "rb")); coins = D["coins"]
R = pd.read_pickle("R.pkl"); R = R[~(R.dev_sold | R.whale_dump)]; rows = list(zip(R.mint, R.t))
def one(li):
    feat.LAT_IN = li[0]; feat.LAT_OUT = li[1]
    return [(s["gross"] if s else np.nan) for s in (feat.simulate(coins[m], t) for m, t in rows)]
if __name__ == "__main__":
    L = [(0, 0), (1, 1), (2, 2), (4, 3), (8, 5)]
    with Pool(3) as P: out = P.map(one, L)
    for l, v in zip(L, out):
        g = pd.Series(v).clip(upper=1.0); print(f"latency in {l[0]}s out {l[1]}s: gross avg {g.mean():+.2%} median {g.median():+.2%} -> net at 5% {g.mean() - .05:+.2%}")
