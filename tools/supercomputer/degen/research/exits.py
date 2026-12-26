import pickle, numpy as np, pandas as pd
from multiprocessing import Pool
from feat import simulate
D = pickle.load(open("rec.pkl", "rb")); coins = D["coins"]
R = pd.read_pickle("R.pkl"); R = R[~(R.dev_sold | R.whale_dump)]
CF = {"live 12/-8/trail/90s": {}, "TP20 SL-12 90s": dict(tp=.20, sl=-.12), "TP30 SL-15 180s": dict(tp=.30, sl=-.15, hold=180, arm=.15, trail=.08),
      "TP12 SL-15 180s": dict(sl=-.15, hold=180), "TP8 SL-8 60s": dict(tp=.08, hold=60), "no trail TP20 SL-10 120s": dict(tp=.2, sl=-.1, hold=120, arm=9)}
rows = list(zip(R.mint, R.t))
def one(cf):
    return [ (s["net"] if s else np.nan) for s in (simulate(coins[m], t, **cf) for m, t in rows)]
if __name__ == "__main__":
    with Pool(3) as P: out = P.map(one, list(CF.values()))
    for (k, v) in zip(CF, out):
        x = pd.Series(v, index=R.index).clip(upper=1.0); R[k] = x
    L = (R.mc_usd >= 20000) & (R.mc_usd <= 1e5)
    for nm, M in (("all caps", R), ("live caps", R[L])):
        print("---", nm, len(M))
        for k in CF: print(f"{k:26} h1 {M[M.h==1][k].mean():+6.1%} h2 {M[M.h==2][k].mean():+6.1%}  win {(M[k]>0).mean():.0%}")
    R.to_pickle("R_exits.pkl")
