# Human-trader hypotheses, 25 Nov 2026. Stage 2: each hypothesis is a few readable rules on the checkpoint table of
# hyp25_build.py. Parameters and the exit are picked on one day only, then the pick is run once on the other day (no coin in both).
# Reported in two worlds: 6% round trip (0.5 SOL, Alex's size now) and 3%. Entry/exit fills are 8 s late (built into the table).
#   python3 hyp25_eval.py ALL.pkl [--rev]      --rev: tune on 25 Nov, test on 24 Nov
import sys, pickle, itertools, json
import numpy as np, pandas as pd

d = pickle.load(open(sys.argv[1], "rb")); X = d["X"]; G = d["G"]; TP, SL, TM = d["TP"], d["SL"], d["TM"]
REV = "--rev" in sys.argv
COOL = 300.0; MIN_N = 25
ok = (X.may.values == 0) & (X.entry_i.values >= 0)
X = X.assign(nb60s=X.nb60.clip(lower=1), vol300=X.b300 + X.s300)
tune_day, test_day = (25, 24) if REV else (24, 25)
tune_coins = set(X.c.values[X.day.values == tune_day])
in_tune = X.day.values == tune_day
in_test = (X.day.values == test_day) & ~np.isin(X.c.values, list(tune_coins))
# halves: 24 Nov = rec1 first half | rec1 second half + rec2; 25 Nov = tf (night) | rec-1125 + tourney2 (morning)
r1 = X.src.values == 0; mid1 = np.median(X.t.values[r1]) if r1.any() else 0
half = np.where(X.day.values == 24, np.where((X.src.values == 0) & (X.t.values < mid1), 1, 2), np.where(X.src.values == 2, 1, 2))

def cooldown(mask):
    idx = np.flatnonzero(mask)
    if not len(idx): return idx
    o = idx[np.lexsort((X.t.values[idx], X.c.values[idx]))]; keep = []; lc = -1; lt = -1e18
    for i in o:
        c, t = X.c.values[i], X.t.values[i]
        if c != lc or t - lt >= COOL: keep.append(i); lc, lt = c, t
    return np.array(keep, dtype=np.int64)

EXITS = [(a, b, c) for a in range(len(TP) + 1) for b in range(len(SL)) for c in range(len(TM))]
def ename(e):
    a, b, c = e; tp = "mc10x" if a == len(TP) else f"TP{TP[a]:.0%}"; sl = "noSL" if SL[b] > 0.9 else f"SL{SL[b]:.0%}"
    return f"{tp} {sl} {TM[c]:.0f}s"

def stats(g, cost):
    g = g[np.isfinite(g)]
    if not len(g): return {"n": 0}
    net = g - cost
    return {"n": int(len(net)), "win": round(100 * float((net > 0).mean()), 1), "avg": round(100 * float(net.mean()), 2),
            "wo3": round(100 * float(np.sort(net)[:-3].mean()), 2) if len(net) > 5 else None}

def pick(masks):
    """masks: [(label, bool array)]. Best (label, exit) on the tune day at 6%: n >= MIN_N, both tune halves > 0 if possible."""
    best = None
    for lab, m in masks:
        idx = cooldown(m & ok & in_tune)
        if len(idx) < MIN_N: continue
        Gi = G[idx]; h = half[idx]
        for e in EXITS:
            g = Gi[:, e[0], e[1], e[2]]; f = np.isfinite(g)
            if f.sum() < MIN_N: continue
            net = g[f] - 0.06; avg = net.mean(); hh = h[f]
            a1 = net[hh == 1].mean() if (hh == 1).sum() >= 5 else -1; a2 = net[hh == 2].mean() if (hh == 2).sum() >= 5 else -1
            wo3 = np.sort(net)[:-3].mean()
            score = (min(a1, a2) > 0, wo3 > 0, avg)
            if best is None or score > best[0]: best = (score, lab, e, m)
    return best

def report(name, masks):
    b = pick(masks)
    if b is None: return {"hyp": name, "pick": None}
    _, lab, e, m = b; out = {"hyp": name, "pick": lab, "exit": ename(e)}
    for part, sel in (("tune", in_tune), ("test", in_test)):
        idx = cooldown(m & ok & sel); g = G[idx][:, e[0], e[1], e[2]]; h = half[idx]
        out[part] = {"w6": stats(g, 0.06), "w3": stats(g, 0.03), "h1_6": stats(g[h == 1], 0.06), "h2_6": stats(g[h == 2], 0.06)}
    return out

def grid(fn, **P):
    keys = list(P); out = []
    for vals in itertools.product(*[P[k] for k in keys]):
        kw = dict(zip(keys, vals)); out.append((" ".join(f"{k}={v}" for k, v in kw.items()), fn(**kw)))
    return out

x = {k: X[k].values for k in X.columns}
nb = x["nb60s"]; young = lambda a: np.nan_to_num(x["age"], nan=1e9) <= a
H = {}
H["H1 organic crowd"] = grid(lambda fb, ub, sm, mx: (x["fb60"] / nb >= fb) & (x["ub60"] >= ub) & (x["small60"] / nb >= sm) & (x["maxbuy60"] <= mx * np.maximum(x["b60"], 1e-9)) & (x["ret60"] > 0),
                             fb=[0.5, 0.7], ub=[10, 20, 40], sm=[0.6, 0.8], mx=[0.15, 0.3])
H["H2 holder growth accelerating"] = grid(lambda g, acc, mcx: (x["h_now"] - x["h60"] >= g) & ((x["h_now"] - x["h60"]) >= acc * np.maximum((x["h60"] - x["h180"]) / 2, 1)) & (x["mc"] <= mcx),
                                          g=[5, 10, 20, 40], acc=[1.0, 1.5, 2.5], mcx=[150, 400, 1e9])
H["H3a retail buy sizes (many small buys)"] = grid(lambda med, n: (x["medbuy60"] <= med) & (x["nb60"] >= n) & (x["b60"] > x["s60"]),
                                                   med=[0.05, 0.1, 0.2], n=[15, 30, 60])
H["H3b bigger fish arriving (avg buy x2)"] = grid(lambda r, n, dd: ((x["b60"] / nb) >= r * (x["bpre"] / np.maximum(x["nbpre"], 1))) & (x["nbpre"] >= 5) & (x["nb60"] >= n) & (x["dd5"] >= dd),
                                                 r=[2, 3, 5], n=[5, 15], dd=[-0.1, -0.3])
H["H4a first-time dev, dev holding"] = grid(lambda a, ub: (x["dev_n"] == 0) & np.isfinite(x["age"]) & young(a) & (x["dev_sold"] == 0) & (x["ub60"] >= ub),
                                            a=[120, 300, 900], ub=[5, 10, 20])
H["H4b serial dev whose last coin ran 5x+"] = grid(lambda best, a, ub: (x["dev_n"] >= 1) & (x["dev_best"] >= best) & young(a) & (x["ub60"] >= ub),
                                                   best=[140, 280], a=[300, 1800], ub=[0, 10])
H["H4c serial launcher (fade: 3+ coins, never ran)"] = grid(lambda n, a: (x["dev_n"] >= n) & (x["dev_best"] < 84) & young(a), n=[3], a=[300, 1800])
H["H5a copycat: 2nd/3rd coin of a narrative"] = grid(lambda lo, hi, a, ub: (x["nar_before"] >= lo) & (x["nar_before"] <= hi) & young(a) & (x["ub60"] >= ub),
                                                     lo=[1, 2], hi=[2, 5], a=[300, 1800], ub=[5, 15])
H["H5b the original once copycats appear"] = grid(lambda na, ub: (x["nar_before"] == 0) & (x["nar_after"] >= na) & (x["ub60"] >= ub) & np.isfinite(x["age"]),
                                                  na=[1, 2, 4], ub=[5, 15])
H["H6a new ATH after a 50%+ dump (proven buyers)"] = grid(lambda dd, ub: (x["ath_prior_dd"] <= dd) & (x["s_since_ath"] <= 5) & (x["ub60"] >= ub),
                                                          dd=[-0.4, -0.5, -0.65], ub=[5, 15, 30])
H["H6b near the high after a reclaimed 50%+ dump"] = grid(lambda dd, near: (x["reclaimed_dd"] <= dd) & (x["dd_ath"] >= -near) & (x["dd_ath"] <= -0.03),
                                                         dd=[-0.5, -0.65], near=[0.1, 0.2, 0.3])
H["H7 no big seller for a while, still rising"] = grid(lambda tq, r, ub: (x["t_bigsell"] >= tq) & (x["ret60"] >= r) & (x["age_seen"] >= 300) & (x["ub60"] >= ub),
                                                      tq=[120, 300, 600], r=[0.0, 0.05, 0.15], ub=[5, 15])
H["H8 whale sell absorbed within 30 s"] = grid(lambda k, sz, lo: (x["t_bigsell"] >= lo) & (x["t_bigsell"] <= 45) & (x["bigsell"] >= sz) & (x["after_b"] >= k * x["bigsell"]) & (x["rec_px"] >= 0),
                                               k=[1.0, 1.5], sz=[1, 3], lo=[5, 15])
H["H9 turnover (5-min volume / cap)"] = grid(lambda lo, hi, mcl: (x["vol300"] / x["mc"] >= lo) & (x["vol300"] / x["mc"] < hi) & (x["mc"] >= mcl) & (x["b300"] > x["s300"]),
                                             lo=[0.05, 0.2, 0.5, 1.0], hi=[0.2, 0.5, 1.0, 1e9], mcl=[30, 100])
H["H10 fade the first 10x (young crowd entry, exit at mc 10x)"] = [(l, m) for l, m in grid(lambda ub, a: young(a) & (x["ub60"] >= ub) & (x["mc"] < 140) & (x["ret60"] > 0), ub=[10, 20, 40], a=[120, 300])]
H["H11 whole market buying (10-min flow)"] = grid(lambda share, ub: (x["g600b"] / np.maximum(x["g600b"] + x["g600s"], 1e-9) >= share) & (x["ub60"] >= ub) & (x["ret60"] > 0),
                                                  share=[0.52, 0.55, 0.58], ub=[10, 20, 40])
H["H12 snipers are out (overhang gone)"] = grid(lambda left, ub, a: (x["sn_left"] <= left) & (x["ub60"] >= ub) & young(a) & (x["dd5"] >= -0.3),
                                                left=[0.05, 0.2, 0.4], ub=[5, 15], a=[600, 1800])
H["H13 sell exhaustion on a dip"] = grid(lambda r, ddl: (x["ns60"] <= r * x["nspre"]) & (x["nspre"] >= 5) & (x["nb60"] >= 0.8 * x["nbpre"]) & (x["dd5"] <= -0.1) & (x["dd5"] >= ddl),
                                        r=[0.3, 0.5], ddl=[-0.35, -0.5])
H["H14 seasoned traders buying, few fresh wallets"] = grid(lambda ex, fr, ub: (x["exp60"] / nb >= ex) & (x["fresh60"] / nb <= fr) & (x["ub60"] >= ub),
                                                         ex=[0.4, 0.6, 0.8], fr=[0.1, 0.3], ub=[5, 15])
H["H15 holders rising into a dip (accumulation)"] = grid(lambda g, dd: (x["h_now"] - x["h60"] >= g) & (x["dd5"] <= dd) & (x["dd5"] >= -0.45),
                                                       g=[5, 10, 20], dd=[-0.1, -0.2])
H["H16 hour of day (Athens)"] = grid(lambda h0, ub: (x["hour"] >= h0) & (x["hour"] < h0 + 3) & (x["ub60"] >= ub), h0=[0, 3, 6, 9, 12, 15, 18, 21], ub=[20])
v60 = x["b60"] + x["s60"]; vprev = np.maximum((x["vol300"] - v60) / 4, 1e-9); gsh = x["g600b"] / np.maximum(x["g600b"] + x["g600s"], 1e-9)
H["H17 volume ignition from a quiet base"] = grid(lambda k, base, r: (v60 >= k * vprev) & (x["vol300"] - v60 >= base) & (x["ret60"] >= r) & (x["age_seen"] >= 600),
                                                 k=[3, 5, 10], base=[0.5, 2], r=[0.0, 0.1])
H["H18 relative strength while the market sells"] = grid(lambda sh, r, ub: (gsh < sh) & (x["ret60"] >= r) & (x["ub60"] >= ub), sh=[0.48, 0.5], r=[0.05, 0.15, 0.3], ub=[10, 20])
H["H19 survivor (30+ min seen) at a fresh 5-min high, holders growing"] = grid(lambda a, g: (x["age_seen"] >= a) & (x["dd5"] >= -0.02) & (x["h_now"] - x["h60"] >= g),
                                                                            a=[1800, 3600], g=[3, 10, 20])
H["H20 community takeover: dev sold, holders still growing"] = grid(lambda g, a: (x["dev_sold"] == 1) & (x["h_now"] - x["h60"] >= g) & (np.nan_to_num(x["age"], nan=1e9) >= a),
                                                                  g=[5, 10, 20], a=[300, 900])
H["H21 = H9 + H15: real turnover, holders rising into a dip"] = grid(lambda lo, g, dd: (x["vol300"] / x["mc"] >= lo) & (x["mc"] >= 100) & (x["h_now"] - x["h60"] >= g) & (x["dd5"] <= dd) & (x["dd5"] >= -0.45),
                                                                   lo=[0.2, 0.5], g=[10, 20], dd=[-0.1, -0.2])

if __name__ == "__main__":
    print(f"tune day {tune_day}: {cooldown(ok & in_tune).size} base entries; test day {test_day}: {cooldown(ok & in_test).size}", flush=True)
    R = []
    for name, masks in H.items():
        r = report(name, masks); R.append(r); print(json.dumps(r), flush=True)
    json.dump(R, open(sys.argv[1].replace(".pkl", "-rev.json" if REV else "-eval.json"), "w"), indent=1)
