# Train / validate / test the pump.fun entry models (25 Nov 2026). Reads the npz files of build.py.
#   python3 train.py A|B OUT.json
# A: train 24 Nov morning (rec1, first 75% by time), validate rec1 last 25% + rec2 (new coins only), TEST 25 Nov (tourney feed).
# B: train 25 Nov (tourney, first 75%), validate its last 25% (new coins only), TEST 24 Nov (rec1 + rec2).
# No coin is in two of train / validation / test (by mint). Features are past-only (build.py); the winner-wallet list of each
# direction comes from its training data only (mkwinners.py).
# Trades are taken one at a time per coin (no new entry on a coin until the previous one is filled out).
import sys, json, os
import numpy as np
import lightgbm as lgb
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

D = os.environ.get("MLDIR", "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad/ml")
EMB = 200.0  # s between train and validation (longest label horizon is 180 s + fills)

def load(name):
    z = np.load(f"{D}/{name}.npz")
    mints = dict(zip(z["cids"].tolist(), z["mints"].tolist()))
    M = np.array([mints[c] for c in z["C"].tolist()])
    return dict(X=z["X"], Y=z["Y"], E=z["E"], G=z["G"], M=M, feats=list(z["feats"]), shapes=[tuple(s) for s in z["shapes"]],
                t0=float(z["t0"]), t1=float(z["t1"]))

def sub(d, m):
    return {k: (v[m] if isinstance(v, np.ndarray) and len(v) == len(m) else v) for k, v in d.items()}

def cat(a, b):
    out = dict(a)
    for k in ("X", "Y", "E", "G", "M"): out[k] = np.concatenate([a[k], b[k]])
    out["hours"] = a["hours"] + b["hours"]; out["t1"] = max(a["t1"], b["t1"]); return out

def split(direction):
    if direction == "A":
        r1, r2, te = load("rec1_A"), load("rec2_A"), load("tour_A")
        cut = r1["t0"] + 600 + 0.75 * (r1["t1"] - r1["t0"] - 600)
        tr = sub(r1, r1["G"] < cut); tr["hours"] = (cut - r1["t0"] - 600) / 3600
        trm = set(tr["M"].tolist())
        va1 = sub(r1, (r1["G"] >= cut + EMB) & ~np.isin(r1["M"], list(trm))); va1["hours"] = (r1["t1"] - cut - EMB) / 3600
        va2 = sub(r2, ~np.isin(r2["M"], list(trm))); va2["hours"] = (r2["t1"] - r2["t0"] - 600) / 3600
        va = cat(va1, va2)
        seen = trm | set(va["M"].tolist()) | set(r1["M"].tolist()) | set(r2["M"].tolist())
        ts = sub(te, ~np.isin(te["M"], list(seen))); ts["hours"] = (te["t1"] - te["t0"] - 600) / 3600; ts["t0"] = te["t0"]
        return tr, va, ts
    tu, r1, r2 = load("tour_B"), load("rec1_B"), load("rec2_B")
    cut = tu["t0"] + 0.75 * (tu["t1"] - tu["t0"])  # the winner list used the first 75% too
    tr = sub(tu, tu["G"] < cut); tr["hours"] = (cut - tu["t0"] - 600) / 3600
    trm = set(tr["M"].tolist())
    va = sub(tu, (tu["G"] >= cut + EMB) & ~np.isin(tu["M"], list(trm))); va["hours"] = (tu["t1"] - cut - EMB) / 3600
    seen = set(tu["M"].tolist())
    a = sub(r1, ~np.isin(r1["M"], list(seen))); a["hours"] = (r1["t1"] - r1["t0"] - 600) / 3600
    b = sub(r2, ~np.isin(r2["M"], list(seen)))
    b["hours"] = (r2["t1"] - r2["t0"] - 600) / 3600
    a["part"] = np.zeros(len(a["G"])); b["part"] = np.ones(len(b["G"]))
    ts = cat(a, b); ts["part"] = np.concatenate([a["part"], b["part"]])
    return tr, va, ts

def take(G, M, E, p, thr):
    """Non-overlapping trades per coin, in time order, where p >= thr. Returns selected indices."""
    o = np.lexsort((G, M)); busy = {}; sel = []
    for k in o:
        if p[k] < thr or np.isnan(E[k]): continue
        m = M[k]
        if G[k] < busy.get(m, -1e18): continue
        sel.append(k); busy[m] = G[k] + 8 + E[k] + 8
    return np.array(sel, dtype=int)

def stats(y, hours):
    n = len(y)
    if n == 0: return {"n": 0}
    return {"n": int(n), "win": round(float((y > 0).mean()), 3), "avg_net": round(float(y.mean()), 4),
            "med_net": round(float(np.median(y)), 4), "per_h": round(n / hours, 2), "sum_net": round(float(y.sum()), 3)}

def models():
    return {
        "lgbm": lambda: lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=200,
                                           subsample=0.8, subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, n_jobs=1, verbose=-1),
        "logit": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000)),
        "tree": lambda: DecisionTreeClassifier(max_depth=4, min_samples_leaf=300),
    }

def prep(X, feats):
    X = X.astype(np.float64).copy()
    # signed log for heavy tails (helps the logistic model; trees do not care)
    for j, f in enumerate(feats):
        if f.startswith(("buy", "sell", "nb", "ns", "ub", "us", "wb", "ws", "wsol", "max_buy", "avg_buy", "age", "mc_usd", "s_since")):
            X[:, j] = np.sign(X[:, j]) * np.log1p(np.abs(X[:, j]))
    return np.nan_to_num(X, nan=-1.0, posinf=10, neginf=-10)

def run(direction):
    tr, va, ts = split(direction)
    feats = tr["feats"]; shapes = tr["shapes"]
    Xtr, Xva, Xts = prep(tr["X"], feats), prep(va["X"], feats), prep(ts["X"], feats)
    info = {"direction": direction, "train_rows": len(Xtr), "val_rows": len(Xva), "test_rows": len(Xts),
            "train_coins": len(set(tr["M"].tolist())), "val_coins": len(set(va["M"].tolist())), "test_coins": len(set(ts["M"].tolist())),
            "train_h": round(tr["hours"], 2), "val_h": round(va["hours"], 2), "test_h": round(ts["hours"], 2)}
    print(json.dumps(info), flush=True)
    res = []
    for s, shape in enumerate(shapes):
        ytr = tr["Y"][:, s]; mtr = ~np.isnan(ytr)
        for name, mk in models().items():
            if name != "lgbm" and s % 1: continue
            clf = mk(); clf.fit(Xtr[mtr], (ytr[mtr] > 0).astype(int))
            pva = clf.predict_proba(Xva)[:, 1]; pts = clf.predict_proba(Xts)[:, 1]
            yva = va["Y"][:, s]
            # thresholds from validation quantiles of p (top 0.25% .. top 20%)
            for q in (0.9975, 0.995, 0.99, 0.98, 0.95, 0.9, 0.8):
                thr = float(np.quantile(pva[~np.isnan(yva)], q))
                sv = take(va["G"], va["M"], va["E"][:, s], pva, thr); sv = sv[~np.isnan(yva[sv])]
                st = take(ts["G"], ts["M"], ts["E"][:, s], pts, thr); yt = ts["Y"][st, s]; st = st[~np.isnan(yt)]; yt = ts["Y"][st, s]
                # test halves: A = first/second half of the tourney by time; B = rec1 / rec2
                if direction == "A":
                    mid = (ts["t0"] + 600 + ts["t1"]) / 2; h1 = ts["G"][st] < mid; hh = (ts["hours"] / 2, ts["hours"] / 2)
                else:
                    h1 = ts["part"][st] == 0; hh = (ts["hours"] - (va["hours"] * 0 + 0), 0)  # filled below
                    hh = (load_hours["rec1"], load_hours["rec2"])
                res.append({"shape": shape, "model": name, "q": q, "thr": round(thr, 4),
                            "val": stats(yva[sv], va["hours"]), "test": stats(yt, ts["hours"]),
                            "test_h1": stats(yt[h1], hh[0]), "test_h2": stats(yt[~h1], hh[1])})
        print(s, shape, flush=True)
    return info, res

load_hours = {}

if __name__ == "__main__":
    direction, out = sys.argv[1], sys.argv[2]
    if direction == "B":
        for k in ("rec1_B", "rec2_B"):
            z = np.load(f"{D}/{k}.npz"); load_hours[k[:4]] = (float(z["t1"]) - float(z["t0"]) - 600) / 3600
    info, res = run(direction)
    json.dump({"info": info, "results": res}, open(out, "w"))
