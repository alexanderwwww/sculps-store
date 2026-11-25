# win70 ML picks (25 Nov 2026): the three model rows chosen on validation in win70_ml.py, retrained on rec1 with a fixed seed,
# re-checked on validation, then applied ONCE to the test file.
#   python3 win70_mlfinal.py TUNE.npz VAL1.npz,VAL2.npz [TEST.npz]
import sys
import numpy as np
import lightgbm as lgb
from win70_lib import DS, pick, score, WORLDS, shape_name
from win70_ml import design, base_masks

PICKS = [("W1", "R4", 0.5, "TP20/SLnone/120s"), ("W2", "all", 0.99, "TP20/SLnone/240s"), ("W3", "R4", 0.5, "TP20/SL35/240s")]


def line(ds, idx, D, c, j):
    net = ds.G[D][idx, j].astype(float) - c; ok = ~np.isnan(net); net = net[ok]; tt = ds.T[idx][ok]
    if not len(net): return "no trades"
    h1 = tt < ds.mid; s = np.sort(net)
    f = lambda m: f"n{m.sum()} {100 * (net[m] > 0).mean():.0f}% {100 * net[m].mean():+.1f}%" if m.any() else "n0"
    return (f"n {len(net)}, win {100 * (net > 0).mean():.0f}%, avg {100 * net.mean():+.1f}%, H1 {f(h1)}, H2 {f(~h1)}, "
            f"w/o best 3 {100 * s[:-3].mean() if len(s) > 3 else float('nan'):+.1f}%, worst {np.round(100 * s[:3], 1).tolist()}, {len(net) / ds.hours:.1f}/h")


def main():
    tune = DS(sys.argv[1]); vals = [DS(p, drop_mints=tune.coins) for p in sys.argv[2].split(",")]
    test = None
    if len(sys.argv) > 3:
        drop = set(tune.coins)
        for p in sys.argv[2].split(","): drop |= DS(p).coins
        test = DS(sys.argv[3], drop_mints=drop)
    Xt = design(tune)
    for W, B, q, shp in PICKS:
        D, c = WORLDS[W]; j = [k for k, s in enumerate(tune.shapes) if shape_name(s) == shp][0]
        y = tune.G[D][:, j].astype(float); sel = np.flatnonzero(~np.isnan(y))
        sel = sel[np.random.default_rng(7).random(len(sel)) < 0.34]
        m = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=400, subsample=0.7,
                               subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, n_jobs=1, verbose=-1, random_state=7)
        m.fit(Xt[sel], (y[sel] - c > 0).astype(int))
        pt = m.predict_proba(Xt)[:, 1]; bt = base_masks(tune)
        thr = float(np.quantile(pt[bt[B]], q))
        print(f"== ML {W} base {B} top {100 * (1 - q):.0f}% {shp} (p >= {thr:.3f})")
        print("  tune (in sample)", line(tune, np.flatnonzero(pick(tune.C, tune.T, bt[B] & (pt >= thr), 300.0)), D, c, j))
        for v in vals + ([test] if test is not None else []):
            p = m.predict_proba(design(v))[:, 1]; b = base_masks(v)
            print(f"  {'TEST ' if v is test else 'val '}{v.name}", line(v, np.flatnonzero(pick(v.C, v.T, b[B] & (p >= thr), 300.0)), D, c, j))


if __name__ == "__main__":
    main()
