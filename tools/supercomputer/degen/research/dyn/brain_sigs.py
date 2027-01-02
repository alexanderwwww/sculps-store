# Dynamic-exit study (26 Nov 2026), the brain's top picks as an entry family. research/brain/build.py's pictures on the newer tape
# (every 5 s per active coin, 53 features, label = TP15/SL5/120 s at 9 s / 6% / 0.5 SOL). Walk-forward scoring so no pick ever
# comes from a model that saw its own time: the timeline (candidate times) is cut in 5% blocks; block k (from 30% on) is scored by a
# LightGBM classifier (research/brain/train.py's parameters) trained on every row before block k minus a 10-min embargo (rows whose
# label fill lands after that are purged). A pick = score >= the top-Q quantile of the same model's scores on its own training
# rows; the first pick per coin is the entry (re-entries are the leech mode's job). Q = 0.2% (brain_q0.002) and 1% (brain_q0.01).
#   python3 brain_sigs.py TAPE_DIR BRAIN.npz
import sys, os, pickle, numpy as np, lightgbm as lgb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core as K
D, BZ = sys.argv[1], sys.argv[2]
Z = np.load(BZ, allow_pickle=True); X, M, NET, TO, mints = Z["X"], Z["M"], Z["NET"], Z["TOUT"], Z["mints"]
CFG = [tuple(c) for c in Z["cfg"]]; k = CFG.index((0.15, 120))
tc = M[:, 0]; ut = np.unique(tc); qf = lambda f: ut[min(int(f * len(ut)), len(ut) - 1)]
P = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=400, feature_fraction=0.7, bagging_fraction=0.7,
         bagging_freq=1, lambda_l2=10.0, verbose=-1, num_threads=4, seed=7)
y = (NET[:, k] > 0).astype(int)
picks = {0.002: [], 0.01: []}
for b in range(6, 20):
    lo, hi = qf(b * 0.05), (qf((b + 1) * 0.05) if b < 19 else np.inf)
    tr = np.flatnonzero((tc < lo - 600) & (TO[:, k] < lo - 600))
    te = np.flatnonzero((tc >= lo) & (tc < hi))
    mdl = lgb.train(P, lgb.Dataset(X[tr], y[tr]), num_boost_round=400)
    s_tr = mdl.predict(X[tr]); s_te = mdl.predict(X[te])
    for Q in picks:
        thr = np.quantile(s_tr, 1 - Q); sel = te[s_te >= thr]
        picks[Q] += [(str(mints[int(M[i, 1])]), float(tc[i])) for i in sel]
    print("block", b, "train", len(tr), "scored", len(te), {Q: int((s_te >= np.quantile(s_tr, 1 - Q)).sum()) for Q in picks}, flush=True)
T = K.Tape(D); OUT = {}
for Q, L in picks.items():
    seen = set(); R = []
    for m, t in sorted(L, key=lambda x: x[1]):
        if m in seen: continue
        seen.add(m); r = K.comps(T, m, t)
        if r is not None: R.append(r)
    OUT[f"brain_q{Q}"] = R; print(f"brain_q{Q}", "picks", len(L), "coins", len(seen), "traded", len(R), flush=True)
pickle.dump(OUT, open(D + "/brain_sigs.pkl", "wb"))
