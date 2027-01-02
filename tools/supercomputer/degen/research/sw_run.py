# Smart-wallet study driver (25 Nov 2026). Walk forward, strict out of sample:
#   fold 1: wallets from rec1 (24 Nov 08:44-11:03)                  -> test rec2 (24 Nov 17:29) and tf (25 Nov 02:35-06:05)
#   fold 2: wallets from rec1 + rec2 + tf                            -> test rec-1125-0838 (25 Nov 10:38+) and tourney2 (11:42+)
# Variants are judged on fold 1; fold 2 is the confirmation.
#   python3 sw_run.py scores DIR      per-file wallet scores (trips, follow) -> DIR/score-<f>.pkl
#   python3 sw_run.py grid DIR        all variants on all test files -> DIR/rows.pkl
import sys, json, pickle, itertools, os, numpy as np
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sw_lib import *

D = sys.argv[2]
TRUST = {"r1": False, "r2": False, "tf": True, "r3": False, "t2": True, "r3a": False}
def first_half(d):
    """rec-1125 cut at its midpoint: the training part of fold 3 (its second half and tourney2 after that moment are the test)."""
    mid = (d["t0"] + d["t1"]) / 2; co = {}
    for m, c in d["coins"].items():
        j = int(np.searchsorted(c["t"], mid, "left"))
        if j: co[m] = {**{k: c[k][:j] for k in ("t", "b", "sol", "tok", "px", "u")}, "born": c["born"], "first": c["first"], "mayhem": c["mayhem"]}
    return {"coins": co, "t0": d["t0"], "t1": mid, "mid": mid}
def L(f): return pickle.load(open(f"{D}/{f}.pkl", "rb"))

def scores():
    for f in ("r1", "r2", "tf", "r3a"):
        d = L(f) if f != "r3a" else first_half(L("r3")); half = (d["t0"] + d["t1"]) / 2
        T = trips(d, half); T = {u: v for u, v in T.items() if v[0] >= 3}
        F = follow_scores(d, TRUST[f])
        pickle.dump({"trips": dict(T), "follow": dict(F)}, open(f"{D}/score-{f}.pkl", "wb"), protocol=4)
        print(f, "trip wallets", len(T), "follow wallets", len(F), flush=True)

def lists(train):
    """Wallet lists from the training files only."""
    users = pickle.load(open(f"{D}/users.pkl", "rb"))
    K = dict(json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kols.json")))["wallets"])
    K.update(json.load(open("/home/user/degen-rec/kol-rank.json"))["top"])
    out = {"kol": np.array([users[w] for w in K if w in users])}
    T = defaultdict(lambda: [0, 0.0, [], []]); F = defaultdict(list)
    for f in train:
        s = pickle.load(open(f"{D}/score-{f}.pkl", "rb"))
        for u, v in s["trips"].items():
            a = T[u]; a[0] += v[0]; a[1] += v[1]; a[2] += [v[2], v[3]]; a[3] += v[5]
        for u, v in s["follow"].items(): F[u] += v
    tr = []
    for u, (n, net, halves, holds) in T.items():
        if n >= 15 and net > 0 and all(h > 0 for h in halves) and np.median(holds) >= 5: tr.append(u)
    out["trips"] = np.array(tr)
    def fol(nmin, mmin, wmin):
        o = []
        for u, v in F.items():
            if len(v) < nmin: continue
            v = sorted(v); g = np.array([x[1] for x in v]) - 0.06; h = len(g) // 2
            if g.mean() > mmin and (g > 0).mean() >= wmin and g[:h].mean() > 0 and g[h:].mean() > 0: o.append(u)
        return np.array(o)
    out["fol4"] = fol(4, 0.05, 0.5)
    out["fol8"] = fol(8, 0.0, 0.5)
    out["all"] = np.union1d(np.union1d(out["kol"], out["trips"]), out["fol4"])
    return out

EXITS = [(tp, sl, h) for tp in (0.10, 0.15, 0.25, 0.5, 1.0) for sl in (-0.15, -0.3, -0.5) for h in (600, 1800)]

def run_file(d, trust, WL, t_from=0):
    rows = []
    for lname, W in WL.items():
        if not len(W): continue
        Wset = W
        for m, c in d["coins"].items():
            born = born_of(c, d, trust)
            if born is None: continue
            memo = {}
            for smin in (0.0, 2.0):
                ev = first_buys(c, Wset, smin)
                if not ev: continue
                for k, win, age in itertools.product((1, 2, 3), (60, 300, 900), (60, 120)):
                    ts = cluster_signal(c, born, ev, k, win, age)
                    if ts is None or ts < t_from: continue
                    # their sells after the signal: time of the 2nd (or 1st if one wallet) distinct listed seller
                    bu = {e[1] for e in ev if e[0] <= ts}; need = min(2, len(bu))
                    i = int(np.searchsorted(c["t"], ts, "right")); sel = []
                    for j in np.flatnonzero(~c["b"][i:]):
                        u = c["u"][i + j]
                        if u in bu and u not in sel:
                            sel.append(u)
                            if len(sel) >= need: sel_t = c["t"][i + j]; break
                    else: sel_t = None
                    cx = ctx(c, ts)
                    for entry in ("now", "pb10", "pb20"):
                        te = ts if entry == "now" else pullback(c, ts, 0.10 if entry == "pb10" else 0.20)
                        if te is None: continue
                        for (tp, sl, h) in EXITS:
                            for wx in (False, True):
                                if wx and sel_t is None: continue
                                key = (te, tp, sl, h, sel_t if wx else None)
                                if key not in memo: memo[key] = sim(c, te, tp, sl, h, exit_at=key[4], t_end=d["t1"])
                                r = memo[key]
                                if r is None: continue
                                rows.append((lname, smin, k, win, age, entry, tp, sl, h, wx, m, te, r[0], r[1], cx["mc"], cx["buyers60"], cx["top10"], cx["dd5"], c["mayhem"]))
    return rows

def grid(save=True):
    out = {}
    mid = first_half(L("r3"))["mid"]
    for fold, train, tests in (("f1", ["r1"], ["r2", "tf"]), ("f2", ["r1", "r2", "tf"], ["r3", "t2"]), ("f3", ["r1", "r2", "tf", "r3a"], ["r3", "t2"])):
        WL = lists(train); print(fold, {k: len(v) for k, v in WL.items()}, flush=True)
        pickle.dump(WL, open(f"{D}/lists-{fold}.pkl", "wb"))
        for f in tests:
            d = L(f); t_from = mid if fold == "f3" else 0
            R = run_file(d, TRUST[f], WL, t_from); out[(fold, f)] = (R, max(d["t0"], t_from), d["t1"]); print(fold, f, len(R), flush=True)
    if save: pickle.dump(out, open(f"{D}/rows.pkl", "wb"), protocol=4)
    return out

if __name__ == "__main__":
    {"scores": scores, "grid": grid}[sys.argv[1]]()
