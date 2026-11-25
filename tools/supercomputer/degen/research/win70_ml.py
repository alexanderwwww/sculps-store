# win70 ML (25 Nov 2026): LightGBM P(win) per exit shape and world, trained on TUNE, threshold chosen on VAL, optional
# restriction to the tourney_dip base or to R4. One entry per coin per 300 s, coins of TUNE dropped from VAL.
#   python3 win70_ml.py TUNE.npz VAL.npz[,VAL2.npz] OUT.json
import sys, json
import numpy as np
import lightgbm as lgb
from win70_lib import DS, pick, score, WORLDS, shape_name

DROP = {"hour", "g_vol60", "g_vol900", "g_n60", "g_net60", "g_net900"}  # day-level levels do not transfer; ratios below do
COOL = 300.0
SHAPES = [(tp, sl, tl) for tp in (0.04, 0.06, 0.09, 0.13, 0.20) for sl in (0.25, 0.35, 0.50, 1.0) for tl in (60.0, 120.0, 240.0)]


def design(ds):
    keep = [k for k, f in enumerate(ds.feats) if f not in DROP]
    X = ds.X[:, keep].astype(np.float32)
    g = lambda n: ds.f(n)
    extra = np.column_stack([g("g_net900") / np.maximum(g("g_vol900"), 1e-6), g("g_net60") / np.maximum(g("g_vol60"), 1e-6)])
    return np.hstack([X, extra.astype(np.float32)])


def base_masks(ds):
    f = ds.f
    bot = (f("age") >= 60) & (f("mc_sol") >= 42) & (f("dd_hi5") <= -0.15) & (f("dd_hi5") >= -0.30) & (f("net60") > 0) & (f("buy60") + f("sell60") >= 2)
    return {"all": np.ones(len(ds.C), bool), "bot": bot, "R4": bot & (f("s_hi5") <= 30) & (f("ub60") >= 20)}


def main():
    tune = DS(sys.argv[1]); vals = [DS(p, drop_mints=tune.coins) for p in sys.argv[2].split(",")]
    Xt = design(tune); Xv = [design(v) for v in vals]
    sid = {tuple(np.round(s, 4)): k for k, s in enumerate(tune.shapes)}
    rows = []
    rng = np.random.default_rng(0)
    for W, (D, c) in WORLDS.items():
        for sh in SHAPES:
            j = sid[tuple(np.round(sh, 4))]
            y = tune.G[D][:, j].astype(np.float64); ok = ~np.isnan(y)
            # subsample every 3rd second (rows 1 s apart are near copies) to cut time
            sel = np.flatnonzero(ok); sel = sel[rng.random(len(sel)) < 0.34]
            lab = (y[sel] - c > 0).astype(int)
            m = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=400, subsample=0.7,
                                   subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, n_jobs=1, verbose=-1)
            m.fit(Xt[sel], lab)
            pt = m.predict_proba(Xt)[:, 1]; pv = [m.predict_proba(x)[:, 1] for x in Xv]
            bt = base_masks(tune); bv = [base_masks(v) for v in vals]
            for B in ("all", "bot", "R4"):
                cand = pt[bt[B]]
                if len(cand) < 100: continue
                for q in (0.5, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.998):
                    thr = float(np.quantile(cand, q))
                    it = np.flatnonzero(pick(tune.C, tune.T, bt[B] & (pt >= thr), COOL))
                    st = score(tune, it, D, c, [j])
                    vv = []
                    for v, p, b in zip(vals, pv, bv):
                        iv = np.flatnonzero(pick(v.C, v.T, b[B] & (p >= thr), COOL))
                        s = score(v, iv, D, c, [j]); vv.append({k: float(s[k][0]) for k in ("n", "win", "avg", "a1", "a2", "per_h")})
                    n = sum(x["n"] for x in vv)
                    rows.append({"world": W, "shape": shape_name(sh), "shape_id": j, "base": B, "q": q, "thr": thr,
                                 "tune": {k: float(st[k][0]) for k in ("n", "win", "avg", "a1", "a2", "per_h")}, "val": vv, "val_n": n,
                                 "val_win": sum(x["n"] * x["win"] for x in vv) / max(n, 1),
                                 "val_avg": sum(x["n"] * (x["avg"] if x["n"] else 0) for x in vv) / max(n, 1)})
            print(W, shape_name(sh), "done", file=sys.stderr, flush=True)
    json.dump(rows, open(sys.argv[3], "w"))
    for W in WORLDS:
        R = [r for r in rows if r["world"] == W and r["val_n"] >= 20 and r["val_win"] >= 0.7 and r["val_avg"] > 0]
        R.sort(key=lambda r: -r["val_avg"])
        print(W, "val passes", len(R), file=sys.stderr)
        for r in R[:10]:
            print(W, r["shape"], r["base"], r["q"], "tune n%d %.0f%% %+.1f%%" % (r["tune"]["n"], 100 * r["tune"]["win"], 100 * r["tune"]["avg"]),
                  "val n%d %.0f%% %+.1f%%" % (r["val_n"], 100 * r["val_win"], 100 * r["val_avg"]), file=sys.stderr)


if __name__ == "__main__":
    main()
