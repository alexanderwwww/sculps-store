# The brain under the lag x cost grid (26 Nov 2026). Same LightGBM as research/brain/train.py, on brain_build.py's data.
# Honest split, as the rest of the grid: TRAIN = first 45% of the candidate timeline (model fit), VAL = 45-60% (picks exit config
# and confidence threshold), TEST = last 40% (looked at once). Rows whose exit fill crosses a boundary are purged, + 10 min embargo.
# Per lag: one regressor per exit config on the GROSS return (ranking does not depend on the cost), and one classifier per
# (config, cost) on win = gross > cost. Per (lag, cost): the val pick (n >= 30; best val net among 60%+ win & net >= 0, else best
# val net) is read on TEST. Trades: time order, top-confidence only, one open trade per coin.   python3 brain_grid.py DS.npz OUT.json
import sys, json, os, numpy as np, lightgbm as lgb
Z = np.load(sys.argv[1]); OUT = sys.argv[2]
X, M, GR, TO, NAMES, CFG, LAGS = Z["X"], Z["M"], Z["GROSS"], Z["TOUT"], list(Z["names"]), [tuple(c) for c in Z["cfg"]], list(Z["lags"])
COSTS = [0.015, 0.025, 0.04, 0.06]
tc, mid = M[:, 0], M[:, 1].astype(np.int64)
ut = np.unique(tc)
def q(f): return ut[min(int(f * len(ut)), len(ut) - 1)]
SIZE, EMB = 0.5, 600
NT = int(os.environ.get("THREADS", 3)); ROUNDS = int(os.environ.get("ROUNDS", 300))
P = dict(objective="binary", learning_rate=0.04, num_leaves=31, min_data_in_leaf=400, feature_fraction=0.7, bagging_fraction=0.7,
         bagging_freq=1, lambda_l2=10.0, verbose=-1, num_threads=NT, seed=7)
PR = dict(P, objective="huber", alpha=0.2)
QS = [0.001, 0.002, 0.005, 0.01, 0.02, 0.03, 0.05, 0.1]

def pick(idx, score, thr, to):
    sel = idx[score >= thr]; busy = {}; out = []
    for i in sel:
        m = mid[i]
        if busy.get(m, -1) >= tc[i]: continue
        out.append(i); busy[m] = to[i]
    return np.array(out, dtype=np.int64)

def stats(tr, g, cost):
    if len(tr) == 0: return {"n": 0, "win": 0, "avg": 0, "sol": 0, "wo3": 0}
    net = g[tr] - cost; s = np.sort(net)
    return {"n": int(len(tr)), "win": round(float((net > 0).mean()), 3), "avg": round(float(net.mean() * 100), 2),
            "sol": round(float(net.sum() * SIZE), 3), "wo3": round(float(s[:-3].sum() * SIZE), 3)}

a, b, c = 0.45, 0.60, 1.0
res = {}
for li, lag in enumerate(LAGS):
    to_all = TO[:, li, :]
    tr = np.flatnonzero((tc < q(a) - EMB) & (to_all.max(1) < q(a) - EMB))
    va = np.flatnonzero((tc >= q(a)) & (tc < q(b) - EMB) & (to_all.max(1) < q(b) - EMB))
    te = np.flatnonzero(tc >= q(b))
    cands = {str(cost): [] for cost in COSTS}
    for k, (x, n) in enumerate(CFG):
        g = GR[:, li, k]; to = to_all[:, k]
        models = [("reg", None, lgb.train(PR, lgb.Dataset(X[tr], np.clip(g[tr], -0.5, 1.0), feature_name=NAMES), num_boost_round=ROUNDS))]
        for cost in COSTS:
            if (g[tr] > cost).mean() < 0.01: continue
            models.append(("clf", cost, lgb.train(P, lgb.Dataset(X[tr], (g[tr] > cost).astype(int), feature_name=NAMES), num_boost_round=ROUNDS)))
        for kind, mc, mdl in models:
            sv, st = mdl.predict(X[va]), mdl.predict(X[te])
            for cost in COSTS:
                if kind == "clf" and mc != cost: continue
                for qq in QS:
                    thr = np.quantile(sv, 1 - qq); v = stats(pick(va, sv, thr, to), g, cost)
                    if v["n"] < 30: continue
                    t = stats(pick(te, st, thr, to), g, cost)
                    cands[str(cost)].append({"cfg": f"tp{int(x*100)}_sl5_{int(n)}s", "kind": kind, "q": qq, "val": v, "test": t,
                                             "val_ok": v["win"] >= 0.6 and v["sol"] >= 0})
        print(f"lag {lag} cfg {k} done", flush=True)
    cell = {}
    for cost in COSTS:
        L = cands[str(cost)]
        if not L: cell[str(cost)] = None; continue
        ch = max(L, key=lambda r: (r["val_ok"], r["val"]["sol"])); te_ = ch["test"]
        ch = dict(ch, **{"pass": te_["n"] >= 30 and te_["win"] >= 0.6 and te_["sol"] >= 0,
                        "strict": te_["n"] >= 30 and te_["win"] >= 0.6 and te_["sol"] >= 0 and te_["wo3"] >= 0,
                        "any_test_pass": sum(1 for r in L if r["test"]["n"] >= 30 and r["test"]["win"] >= 0.6 and r["test"]["sol"] >= 0 and r["val_ok"])})
        cell[str(cost)] = ch
        print(f"lag {lag} cost {cost}: pick {ch['cfg']} {ch['kind']} top{ch['q']} val {ch['val']} -> TEST {te_} {'STRICT' if ch['strict'] else 'PASS' if ch['pass'] else ''}", flush=True)
    res[str(lag)] = cell
    json.dump({"lags": LAGS, "costs": COSTS, "res": res}, open(OUT, "w"), indent=1)
