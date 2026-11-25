# Does the "eye" see anything? Shape-only diagnostic: the same LightGBM but with the cost/depth features removed (kimp, mayhem,
# mc, curve, amm, age, dev_sold), non-mayhem rows only, trained on the first 60% to rank NET (TP15/SL5/120 s), test AUC on gross
# win and the net of the top slices on the last 20%.        python3 shape.py DS.npz
import sys, numpy as np, lightgbm as lgb
from sklearn.metrics import roc_auc_score
Z = np.load(sys.argv[1]); X, M, NET = Z["X"], Z["M"], Z["NET"]; NAMES = list(Z["names"]); k = 4
drop = {"kimp", "mayhem", "mc", "curve", "amm", "age", "dev_sold"}; keep = [i for i, n in enumerate(NAMES) if n not in drop]
ok = M[:, 4] == 0; tc = M[:, 0]; ut = np.unique(tc); a, b = ut[int(.6 * len(ut))], ut[int(.8 * len(ut))]
tr = np.flatnonzero(ok & (tc < a - 600)); te = np.flatnonzero(ok & (tc >= b))
m = lgb.train(dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=400, feature_fraction=0.7, verbose=-1, num_threads=4, seed=7),
              lgb.Dataset(X[tr][:, keep], (NET[tr, k] > 0).astype(int)), 300)
p = m.predict(X[te][:, keep]); y = NET[te, k]
print("test AUC (net win)", round(roc_auc_score(y > 0, p), 3), "base win", round(float((y > 0).mean()), 3), "avg", round(float(y.mean() * 100), 2))
for q in (0.001, 0.005, 0.01, 0.05, 0.2):
    s = p >= np.quantile(p, 1 - q); print(f"  top {q:.1%}: rows {s.sum()} win {(y[s] > 0).mean():.3f} avg {y[s].mean() * 100:.2f}%")
imp = m.feature_importance("gain"); o = np.argsort(-imp)[:10]
print("  shape features:", ", ".join(f"{NAMES[keep[i]]} {imp[i] / imp.sum():.1%}" for i in o))
