# win70 study library: load the win70_build.py npz files, pick entries one per coin per cooldown, score every exit shape
# under the three execution worlds. Imported by win70_search.py / win70_ml.py.
import numpy as np
from numba import njit

WORLDS = {"W1": (8, 0.07), "W2": (8, 0.03), "W3": (2, 0.03)}  # name: (delay s, round-trip cost)


class DS:
    def __init__(s, path, drop_mints=None, name=None):
        z = np.load(path, allow_pickle=True)
        s.name = name or path.split("/")[-1].split(".")[0]
        s.feats = list(z["feats"]); s.fi = {f: k for k, f in enumerate(s.feats)}
        X = z["X"]; C = z["C"]; T = z["T"]; mints = z["mints"]
        s.t0 = float(z["t0"]); s.t1 = float(z["t1"]); s.shapes = z["shapes"]
        keep = np.ones(len(C), bool)
        if drop_mints:
            bad = np.array([m in drop_mints for m in mints])
            keep = ~bad[C]
        s.X = X[keep]; s.C = C[keep]; s.T = T[keep]
        s.G = {2: z["G2"][keep], 8: z["G8"][keep]}; s.E = {2: z["E2"][keep], 8: z["E8"][keep]}
        s.mint_of = mints
        s.coins = set(mints[np.unique(s.C)].tolist())
        s.hours = (s.t1 - s.t0) / 3600
        s.mid = (s.t0 + s.t1) / 2

    def f(s, name):
        return s.X[:, s.fi[name]]


@njit(cache=True)
def pick(C, T, mask, cool):
    out = np.zeros(len(C), np.bool_)
    lastc = -1; lastt = -1e18
    for k in range(len(C)):
        if C[k] != lastc: lastc = C[k]; lastt = -1e18
        if mask[k] and T[k] - lastt >= cool:
            out[k] = True; lastt = T[k]
    return out


def score(ds, idx, delay, cost, shape_ids=None):
    """Per shape: n, win rate, avg net, halves (avg), trades/h. idx = selected rows."""
    G = ds.G[delay][idx].astype(np.float64)
    if shape_ids is not None: G = G[:, shape_ids]
    net = G - cost; ok = ~np.isnan(net)
    n = ok.sum(0); w = (net > 0).sum(0)
    avg = np.where(n > 0, np.nansum(net, 0) / np.maximum(n, 1), np.nan)
    h1 = ds.T[idx] < ds.mid
    n1 = ok[h1].sum(0); n2 = ok[~h1].sum(0)
    a1 = np.where(n1 > 0, np.nansum(net[h1], 0) / np.maximum(n1, 1), np.nan)
    a2 = np.where(n2 > 0, np.nansum(net[~h1], 0) / np.maximum(n2, 1), np.nan)
    w1 = np.where(n1 > 0, (net[h1] > 0).sum(0) / np.maximum(n1, 1), np.nan)
    w2 = np.where(n2 > 0, (net[~h1] > 0).sum(0) / np.maximum(n2, 1), np.nan)
    return {"n": n, "win": w / np.maximum(n, 1), "avg": avg, "n1": n1, "n2": n2, "a1": a1, "a2": a2, "w1": w1, "w2": w2,
            "per_h": n / ds.hours}


def shape_name(sh):
    tp, sl, tl = sh
    return f"TP{int(round(tp*100))}/SL{'none' if sl >= 1 else int(round(sl*100))}/{int(tl)}s"
