# BUNDLE HOLDERS AT ENTRY (26 Nov, the one untested lever from THE EQUATION): does the bundle still sitting in the coin at our
# entry predict the one-slot bundle dump (L's tail, ~1 trade in 5 at -65..-80%)?
# Per trade (eq-<lag>.pkl from replay.py) the coin's tape up to the signal (trades.pkl.gz + creates.pkl in the cwd):
#   launch bundle  wallets (not the dev) whose first buy landed in the creation slot or the next LS slots
#   cluster        >= 3 different wallets buying in ONE slot with the same size (+-TOL), at any time before the signal
#   features       n_lb / n_cl (wallets still holding > 1 token), lb_share / cl_share / bun_share (their tokens now / supply),
#                  cs_share (supply bought in the creation slot, dev included), lb_sold / cl_sold (share of their bought tokens sold),
#                  lb_any_sold (any launch-bundle wallet sold yet), dev_share
#   label          dump = eq.py's "loss: rug crash" (10 s drop >= 30%, a -50% low, or a rug end); also msell = >= 3 wallets sold in
#                  one slot while we held (the bundle-dump signature itself)
# Then: feature vs dump rate (pooled), and the SKIP filter on final_stretch / older_dip / crowd_dip_safe: threshold tuned on the
# first 60% of time, judged on the last 40%, plus a 3-fold walk-forward (4 time quarters, train on the past, test the next).
#   cd <tape dir> && python3 .../research/eq/bundle.py eq-9.pkl
import sys, os, pickle, collections, math
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen")
import eq as EQ
import stream as ST
LS = int(os.environ.get("BN_LS", 2)); TOL = 0.05; LAG = 9
SYS3 = ("final_stretch", "older_dip", "crowd_dip_safe")
P = pickle.load(open(sys.argv[1], "rb")); T = EQ.trades(P)
mints = {d["mint"] for d in T}
D = pd.read_pickle("trades.pkl.gz"); D = D[D.mint.isin(mints)].sort_values(["mint", "t"], kind="stable")
C = pd.read_pickle("creates.pkl").set_index("mint")
G = {m: g[["t", "buy", "sol", "tok", "user", "slot", "creator", "mayhem"]].values for m, g in D.groupby("mint", sort=False)}
del D
def feats(m, t_sig):
    g = G.get(m)
    if g is None or m not in C.index: return None
    cs = int(C.at[m, "slot"]); cr = C.at[m, "creator"] or g[0][6]
    sup = ST.supply(bool(g[0][7]))
    rows = g[g[:, 0] <= t_sig]
    if not len(rows) or cs < 0: return None
    bal = collections.defaultdict(float); bought = collections.defaultdict(float); sold = collections.defaultdict(float); first = {}
    byslot = collections.defaultdict(list); cs_tok = 0.0
    for t, buy, sol, tok, u, sl, _, _ in rows:
        if buy:
            bal[u] += tok; bought[u] += tok; first.setdefault(u, sl); byslot[sl].append((sol, u))
            if sl == cs: cs_tok += tok
        else: bal[u] -= tok; sold[u] += tok
    lb = {u for u, s in first.items() if s <= cs + LS and u != cr}
    cl = set()
    for sl, xs in byslot.items():
        if len(xs) < 3: continue
        xs = sorted(xs)
        for i in range(len(xs)):  # the largest same-size group (each size within TOL of the group's smallest)
            grp = {u for s, u in xs[i:] if s <= xs[i][0] * (1 + TOL) and xs[i][0] > 0}
            if len(grp) >= 3: cl |= grp - {cr}
    def part(S):
        hold = [u for u in S if bal[u] > 1]
        b = sum(bought[u] for u in S); s = sum(sold[u] for u in S)
        return len(hold), sum(max(bal[u], 0) for u in S) / sup, (s / b if b else 0.0), int(any(sold[u] > 0 for u in S))
    n_lb, lb_share, lb_sold, lb_any = part(lb); n_cl, cl_share, cl_sold, cl_any = part(cl); n_b, b_share, b_sold, _ = part(lb | cl)
    return dict(n_lb=n_lb, lb_share=lb_share, lb_sold=lb_sold, lb_any_sold=lb_any, n_cl=n_cl, cl_share=cl_share, cl_sold=cl_sold,
                n_bun=n_b, bun_share=b_share, bun_sold=b_sold, cs_share=cs_tok / sup, dev_share=max(bal.get(cr, 0.0), 0) / sup,
                age=t_sig - C.at[m, "t"])
def msell(m, t0, t1):
    g = G.get(m)
    if g is None: return 0
    r = g[(g[:, 0] >= t0) & (g[:, 0] <= t1) & (g[:, 1] == 0)]
    by = collections.defaultdict(set)
    for x in r: by[x[5]].add(x[4])
    return max((len(v) for v in by.values()), default=0)
HOLD = {(r["system"], r["mint"]): r.get("hold_s", 0) for r in P["rows"]}
R = []
for d in T:
    e = P["res"][(d["sys"], d["mint"])]
    f = feats(d["mint"], e["t_sig"])
    if f is None: continue
    hold = HOLD.get((d["sys"], d["mint"]), 0) or 0
    d2 = dict(d); d2.update(f); d2["dump"] = int(EQ.kind(d) == "loss: rug crash"); d2["msell"] = msell(d["mint"], e["t_sig"] + LAG, e["t_sig"] + 2 * LAG + hold)
    R.append(d2)
X = pd.DataFrame(R); X.drop(columns=["inn", "x"]).to_pickle(f"bundle-{P['lag']:g}.pkl")
F = ["n_lb", "lb_share", "lb_sold", "lb_any_sold", "n_cl", "cl_share", "cl_sold", "n_bun", "bun_share", "bun_sold", "cs_share", "dev_share"]
pc = lambda x: f"{100 * x:+.1f}%"
print(f"trades with a create row: {len(X)} of {len(T)}; dumps {X.dump.sum()} ({100 * X.dump.mean():.0f}%); msell>=3 in dumps {100 * (X[X.dump == 1].msell >= 3).mean():.0f}% vs others {100 * (X[X.dump == 0].msell >= 3).mean():.0f}%")
S3 = X[X.sys.isin(SYS3)]
print(f"\n## Feature terciles vs dump rate (the three systems pooled, n{len(S3)}, dumps {S3.dump.sum()}) and (all systems, n{len(X)})")
for f in F:
    out = [f"{f:12s}"]
    for Y in (S3, X):
        v = Y[f].values
        if np.unique(v).size <= 3:
            for u in np.unique(v)[:4]:
                k = Y[v == u]; out.append(f"={u:.3g}: n{len(k)} dump {100 * k.dump.mean():.0f}% EV {pc(k.net.mean())}")
        else:
            q = np.quantile(v, [1 / 3, 2 / 3])
            for lo, hi, nm in ((-np.inf, q[0], "lo"), (q[0], q[1], "mid"), (q[1], np.inf, "hi")):
                k = Y[(v > lo) & (v <= hi)] if nm != "lo" else Y[v <= hi]
                out.append(f"{nm}(<={hi:.3g}): n{len(k)} dump {100 * k.dump.mean():.0f}% EV {pc(k.net.mean())}")
        out.append(" || ")
    print("  ".join(out))
# AUC of each feature for the dump label (higher = more dumps), all systems
def auc(y, s):
    o = np.argsort(s, kind="stable"); r = np.empty(len(s)); r[o] = np.arange(1, len(s) + 1)
    # ties: average rank
    ss = pd.Series(s).rank().values; n1 = y.sum(); n0 = len(y) - n1
    return (ss[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) if n1 and n0 else float("nan")
print("\nAUC for dump (0.5 = blind):", ", ".join(f"{f} {auc(X.dump.values, X[f].values):.2f}/{auc(S3.dump.values, S3[f].values):.2f}" for f in F), "(all / three systems)")

# ---- the SKIP filter: skip when feature > thr (or < thr), threshold from train
def stats(k):
    if not len(k): return dict(n=0, p=0, W=0, L=0, EV=float("nan"), wo3=float("nan"))
    w = k.net[k.net > 0]; l = -k.net[k.net <= 0]; s = np.sort(k.net.values)
    return dict(n=len(k), p=len(w) / len(k), W=w.mean() if len(w) else 0, L=l.mean() if len(l) else 0, EV=k.net.mean(), wo3=s[:-3].mean() if len(k) > 3 else float("nan"))
def fmt(s): return f"n{s['n']} p {100 * s['p']:.0f}% W {pc(s['W'])} L {pc(-s['L'])} EV {pc(s['EV'])} wo3 {pc(s['wo3'])}"
RULES = [(f, sgn) for f in F for sgn in (1, -1)]
def cands(tr, f):
    v = np.unique(tr[f].values); return v if len(v) < 40 else np.unique(np.quantile(tr[f].values, np.linspace(0.05, 0.95, 37)))
def skip(k, f, sgn, thr): return (k[f] > thr) if sgn > 0 else (k[f] < thr)
def best(tr, minkeep=0.4):
    out = None
    for f, sgn in RULES:
        for thr in cands(tr, f):
            sk = skip(tr, f, sgn, thr); kp = tr[~sk]
            if len(kp) < minkeep * len(tr) or sk.sum() == 0: continue
            sc = kp.net.sum() / len(tr)  # money per signal seen (skips count as 0)
            if out is None or sc > out[0]: out = (sc, f, sgn, thr)
    return out
t0, t1 = X.t.min(), X.t.max(); cut = t0 + 0.6 * (t1 - t0)
print(f"\n## SKIP filter, tuned on the first 60% of time (to {pd.Timestamp(cut, unit='s', tz='Europe/Athens'):%d %b %H:%M} Athens), judged on the last 40%")
CHOSEN = {}
for name in SYS3 + ("ALL3",):
    k = S3 if name == "ALL3" else X[X.sys == name]
    tr, te = k[k.t < cut], k[k.t >= cut]
    b = best(tr)
    if not b: print(name, "no rule"); continue
    _, f, sgn, thr = b; CHOSEN[name] = (f, sgn, thr)
    sk = skip(te, f, sgn, thr); kept = te[~sk]
    dr = te[sk].dump.sum() / max(te.dump.sum(), 1); gr = (te[sk].net > 0).sum() / max((te.net > 0).sum(), 1)
    print(f"{name}: rule skip {f} {'>' if sgn > 0 else '<'} {thr:.4g} | train {fmt(stats(tr))} -> {fmt(stats(tr[~skip(tr, f, sgn, thr)]))}")
    print(f"   TEST no filter {fmt(stats(te))}")
    print(f"   TEST filtered  {fmt(stats(kept))}  | removes {100 * dr:.0f}% of dumps ({te[sk].dump.sum()}/{te.dump.sum()}) vs {100 * gr:.0f}% of winners ({(te[sk].net > 0).sum()}/{(te.net > 0).sum()})")
    if name == "ALL3":
        for s in SYS3:
            q = te[te.sys == s]; print(f"   ALL3 rule on {s} TEST: {fmt(stats(q))} -> {fmt(stats(q[~skip(q, f, sgn, thr)]))}")
print("\n## 3-fold walk-forward (quarters of time; train on all earlier quarters, tune, judge the next)")
qs = t0 + (t1 - t0) * np.array([0, .25, .5, .75, 1.0001])
for name in SYS3 + ("ALL3",):
    k = S3 if name == "ALL3" else X[X.sys == name]
    base, filt, rl = [], [], []
    for i in (1, 2, 3):
        tr = k[k.t < qs[i]]; te = k[(k.t >= qs[i]) & (k.t < qs[i + 1])]
        b = best(tr)
        if not b: continue
        _, f, sgn, thr = b; rl.append(f"{f}{'>' if sgn > 0 else '<'}{thr:.3g}")
        base.append(te); filt.append(te[~skip(te, f, sgn, thr)])
    if base:
        B, Fz = pd.concat(base), pd.concat(filt)
        print(f"{name}: rules {rl}\n   OOS no filter {fmt(stats(B))}\n   OOS filtered  {fmt(stats(Fz))}  dumps removed {100 * (1 - Fz.dump.sum() / max(B.dump.sum(), 1)):.0f}%, winners removed {100 * (1 - (Fz.net > 0).sum() / max((B.net > 0).sum(), 1)):.0f}%")
pickle.dump(CHOSEN, open("bundle-chosen.pkl", "wb"))
