# Dump-gate study 25 Nov, step 2: label every captured signal (max drawdown within 120 s after the realistic entry <= -30%), train a
# dump predictor on one period, test it on the other (both directions), and show each system's trades with the gate on.
#   python3 dump25_eval.py CAPS.pkl
import collections, pickle, sys, warnings
import numpy as np
warnings.filterwarnings("ignore")
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_predict
CAPS = pickle.load(open(sys.argv[1], "rb"))
CUT = 1795599540  # 25 Nov 09:39 UTC: smartwallets.json was built on data before this
SYS = ["crowd_dip", "smart_pb", "second_leg", "kol_cluster", "kol_15", "migration", "older_dip"]

def label(c):
    T = c["ticks"]; i = next((j for j, x in enumerate(T) if x[0] >= c["t_sig"] + 9), None)
    if i is None: return None
    e = T[i][1]; lo = min(px for t, px in T[i:] if t <= T[i][0] + 120)
    return lo / e - 1
R = []
for c in CAPS:
    if not c["real"]: continue
    d = label(c)
    if d is None: continue
    c["dd"] = d; c["y"] = int(d <= -0.30); c["g"] = c["real"]["gross"]
    c["P"] = 1 if c["file"] in ("R1", "R2", "A") else 2; R.append(c)
FN = sorted(R[0]["f"])
def X(rows): return np.array([[r["f"][k] for k in FN] for r in rows], dtype=float)
def uniq(rows):  # kol_cluster and kol_15 share their entries: one row per (mint, signal) for training
    seen = set(); out = []
    for r in rows:
        k = (r["mint"], round(r["t_sig"], 2))
        if k not in seen: seen.add(k); out.append(r)
    return out
def st(rows, cost):
    n = len(rows)
    if not n: return "n0"
    net = [r["g"] - cost for r in rows]
    return f"n{n:3} {sum(x > 0 for x in net) / n:4.0%} {np.mean(net):+6.1%}"
def board(rows, flag=None, tag=""):
    out = []
    for s in SYS:
        a = [r for r in rows if r["sys"] == s]; k = [r for r, f in zip(rows, flag) if r["sys"] == s and not f] if flag is not None else a
        out.append(f"   {s:12} all {st(a, .06)} (3%: {np.mean([r['g'] - .03 for r in a]) if a else 0:+.1%}) | gated {st(k, .06)} (3%: {np.mean([r['g'] - .03 for r in k]) if k else 0:+.1%})")
    return "\n".join(out)
def pr(y, f):
    tp = sum(1 for a, b in zip(y, f) if a and b); fp = sum(1 for a, b in zip(y, f) if b and not a); fn = sum(1 for a, b in zip(y, f) if a and not b)
    return f"flagged {sum(f)}/{len(f)}, dumps {sum(y)}, precision {tp / max(1, tp + fp):.0%}, recall {tp / max(1, tp + fn):.0%}"

print("rows", len(R), "dump rate", f"{np.mean([r['y'] for r in R]):.0%}", {p: (sum(1 for r in R if r["P"] == p), f"{np.mean([r['y'] for r in R if r['P'] == p]):.0%}") for p in (1, 2)})
print("dump vs result: dumps' mean gross", f"{np.mean([r['g'] for r in R if r['y']]):+.1%}", "non-dumps", f"{np.mean([r['g'] for r in R if not r['y']]):+.1%}",
      "| wins among dumps", f"{np.mean([r['g'] > .06 for r in R if r['y']]):.0%}", "| losers (net<0) that are dumps", f"{np.mean([r['y'] for r in R if r['g'] < .06]):.0%}")
# oracle: a perfect dump flag
print("\nORACLE (a perfect flag), both periods:"); print(board(R, [r["y"] for r in R]))

# single-feature AUC on each period (direction and stability)
def auc(x, y):
    o = np.argsort(x, kind="mergesort"); rk = np.empty(len(x)); rk[o] = np.arange(1, len(x) + 1)
    p = sum(y); n = len(y) - p
    return (rk[np.array(y) == 1].sum() - p * (p + 1) / 2) / (p * n) if p and n else .5
print("\nsingle features, AUC for 'dump' (P1 / P2):")
U1, U2 = uniq([r for r in R if r["P"] == 1]), uniq([r for r in R if r["P"] == 2])
aucs = []
for k in FN:
    a1 = auc(np.array([r["f"][k] for r in U1]), [r["y"] for r in U1]); a2 = auc(np.array([r["f"][k] for r in U2]), [r["y"] for r in U2])
    aucs.append((min(a1, a2) if a1 > .5 else min(1 - a1, 1 - a2), k, a1, a2))
for m, k, a1, a2 in sorted(aucs, reverse=True)[:15]: print(f"   {k:20} {a1:.2f} / {a2:.2f}")

def run(tr_p, te_p):
    TR, TE = [r for r in R if r["P"] == tr_p], [r for r in R if r["P"] == te_p]
    UT = uniq(TR); Xt, yt = X(UT), np.array([r["y"] for r in UT]); Xe, ye = X(TE), [r["y"] for r in TE]
    print(f"\n================ train P{tr_p} ({len(UT)} unique signals, {yt.mean():.0%} dumps) -> test P{te_p} ({len(TE)} trades)")
    models = {"gbm": GradientBoostingClassifier(n_estimators=150, max_depth=2, learning_rate=.05, subsample=.8, random_state=1),
              "logit": None}
    for nm in models:
        if nm == "gbm": m = models[nm]; oof = cross_val_predict(m, Xt, yt, cv=5, method="predict_proba")[:, 1]; m.fit(Xt, yt); pe = m.predict_proba(Xe)[:, 1]
        else:
            sc = StandardScaler().fit(Xt); m = LogisticRegression(C=.1, max_iter=2000)
            oof = cross_val_predict(m, sc.transform(Xt), yt, cv=5, method="predict_proba")[:, 1]; m.fit(sc.transform(Xt), yt); pe = m.predict_proba(sc.transform(Xe))[:, 1]
        print(f"  [{nm}] train-CV AUC {auc(oof, list(yt)):.2f}  test AUC {auc(pe, ye):.2f}")
        for q in (.5, .6, .7, .8):
            th = np.quantile(oof, q); f = [p >= th for p in pe]
            print(f"   skip the top {1 - q:.0%} by train risk (p >= {th:.2f}): {pr(ye, f)}")
            if q in (.6, .7): print(board(TE, f))
    # the single best rules (one feature, one threshold) picked on train
    best = []
    for k in FN:
        x = np.array([r["f"][k] for r in UT])
        for q in (.6, .7, .8, .9):
            for side in (1, -1):
                th = np.quantile(x, q if side == 1 else 1 - q); f = (x >= th) if side == 1 else (x <= th)
                if f.sum() < 10: continue
                prec = yt[f].mean(); rec = yt[f].sum() / max(1, yt.sum())
                best.append((prec * rec / (prec + rec + 1e-9), k, side, th, prec, rec))
    print("  single rules picked on train (F1), on test:")
    for sc_, k, side, th, prec, rec in sorted(best, reverse=True)[:6]:
        f = [(r["f"][k] >= th) if side == 1 else (r["f"][k] <= th) for r in TE]
        print(f"   {k} {'>=' if side == 1 else '<='} {th:.4g}  train prec {prec:.0%} rec {rec:.0%} | test {pr(ye, f)}")
    k, side, th = sorted(best, reverse=True)[0][1:4]
    print(board(TE, [(r["f"][k] >= th) if side == 1 else (r["f"][k] <= th) for r in TE]))
    return

print("\nBASELINE (no gate), P1 / P2 / late (>= 09:39 UTC):")
for p in (1, 2): print(f" P{p}"); print(board([r for r in R if r["P"] == p]))
print(" late"); print(board([r for r in R if r["t_sig"] >= CUT]))
run(1, 2); run(2, 1)
