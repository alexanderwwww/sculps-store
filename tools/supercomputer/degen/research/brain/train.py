# brain training (25 Nov 2026). Gradient boosting (LightGBM) on build.py's candidates. Time splits on the candidate timeline:
# MAIN train first 60%, validation next 20% (picks exit config, model kind and the probability threshold), test last 20% (looked
# at once). WALK-FORWARD 3 folds: train [0, b-15%), val [b-15%, b), test [b, b+15%) for b = 55/70/85%. Training rows whose exit
# fill lands after the split are purged, plus a 10 min embargo. Trades: time order, top-confidence only, one per coin at a time
# (a coin is free again after the exit fill). P&L at 0.5 SOL.      python3 train.py DS.npz OUTDIR
import sys, json, numpy as np, lightgbm as lgb
Z = np.load(sys.argv[1]); OUT = sys.argv[2]
X, M, NET, TO, NAMES, CFG = Z["X"], Z["M"], Z["NET"], Z["TOUT"], list(Z["names"]), [tuple(c) for c in Z["cfg"]]
tc, mid = M[:, 0], M[:, 1].astype(np.int64)
ut = np.unique(tc)
def q(f): return ut[min(int(f * len(ut)), len(ut) - 1)]
SIZE, EMB = 0.5, 600
P = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=400, feature_fraction=0.7, bagging_fraction=0.7,
         bagging_freq=1, lambda_l2=10.0, verbose=-1, num_threads=4, seed=7)
PR = dict(P, objective="huber", alpha=0.2)
QS = [0.001, 0.002, 0.005, 0.01, 0.02, 0.03, 0.05, 0.1, 0.2]

def pick(idx, score, thr, k):
    """indices traded: time order, score >= thr, one open trade per coin."""
    sel = idx[score >= thr]; busy = {}; out = []
    for i in sel:
        m = mid[i]
        if busy.get(m, -1) >= tc[i]: continue
        out.append(i); busy[m] = TO[i, k]
    return np.array(out, dtype=np.int64)

def stats(tr, k):
    if len(tr) == 0: return {"n": 0}
    pnl = NET[tr, k] * SIZE; s = np.sort(pnl); h = tc[tr] < np.median(tc[tr])
    return {"n": int(len(tr)), "win": round(float((pnl > 0).mean()), 3), "avg_pct": round(float(NET[tr, k].mean() * 100), 2),
            "net_sol": round(float(pnl.sum()), 3), "wo_best3": round(float(s[:-3].sum()), 3), "h1": round(float(pnl[h].sum()), 3),
            "h2": round(float(pnl[~h].sum()), 3), "coins": int(len(set(mid[tr].tolist())))}

def fit(tr_idx, k, kind):
    y = (NET[tr_idx, k] > 0).astype(int) if kind == "clf" else np.clip(NET[tr_idx, k], -0.5, 1.0)
    d = lgb.Dataset(X[tr_idx], y, feature_name=NAMES, free_raw_data=False)
    return lgb.train(P if kind == "clf" else PR, d, num_boost_round=400)

def fold(a, b, c, d, tag, models=None):
    tr = np.flatnonzero((tc < q(b) - EMB) & (tc >= q(a)) & (TO.max(1) < q(b) - EMB))
    va = np.flatnonzero((tc >= q(b)) & (tc < q(c) - EMB) & (TO.max(1) < q(c) - EMB))
    te = np.flatnonzero((tc >= q(c)) & (tc < q(d)))
    res = []; base = {}
    for k, (x, n) in enumerate(CFG):
        base[f"tp{int(x*100)}_{n}"] = {"win_all": round(float((NET[te, k] > 0).mean()), 3), "avg_all": round(float(NET[te, k].mean() * 100), 2)}
        for kind in ("clf", "reg"):
            mdl = fit(tr, k, kind)
            sv, st = mdl.predict(X[va]), mdl.predict(X[te])
            best = None
            for qq in QS:
                thr = np.quantile(sv, 1 - qq); v = stats(pick(va, sv, thr, k), k)
                if v["n"] >= 30 and (best is None or v["net_sol"] > best[1]["net_sol"]): best = (thr, v, qq)
            if best is None: continue
            t = stats(pick(te, st, best[0], k), k)
            res.append({"cfg": f"tp{int(x*100)}_sl5_{n}s", "k": k, "kind": kind, "q": best[2], "thr": float(best[0]), "val": best[1], "test": t, "_m": mdl})
    res.sort(key=lambda r: -r["val"]["net_sol"])
    ch = res[0]
    print(f"\n== {tag}: train {len(tr)} val {len(va)} test {len(te)} rows; base rate on test: {json.dumps(base)}")
    for r in res[:8]: print(f"  {r['cfg']:16s} {r['kind']} top{r['q']:.3f} | val {r['val']} | test {r['test']}")
    print(f"  CHOSEN on val: {ch['cfg']} {ch['kind']} -> TEST {ch['test']}")
    return ch, res, (tr, va, te)

if __name__ == "__main__":
    print("rows", len(X), "features", len(NAMES), "time", q(0), q(1), "h", round((q(1) - q(0)) / 3600, 1))
    ch, res, (tr, va, te) = fold(0, 0.6, 0.8, 1.0001, "MAIN 60/20/20")
    imp = ch["_m"].feature_importance("gain"); o = np.argsort(-imp)
    print("  top features (gain):", ", ".join(f"{NAMES[i]} {imp[i] / imp.sum():.1%}" for i in o[:15]))
    wf = []
    for b in (0.55, 0.70, 0.85):
        c2, _, _ = fold(0, b - 0.15, b, b + 0.15 + (0.0001 if b == 0.85 else 0), f"WF test {b:.0%}-{b+0.15:.0%}")
        wf.append(c2)
    keep = {k: v for k, v in ch.items() if k != "_m"}
    json.dump({"main": keep, "wf": [{k: v for k, v in c.items() if k != "_m"} for c in wf],
               "features": [(NAMES[i], float(imp[i] / imp.sum())) for i in o]}, open(OUT + "/result.json", "w"), indent=1)
    ch["_m"].save_model(OUT + "/model.txt")
