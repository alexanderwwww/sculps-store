# Lag x cost grid (26 Nov 2026): how fast and how cheap must we be before a candidate wins 60%+ AND is net >= 0 out of sample?
# Candidates (signals are causal and lag-free; only the fills move with the lag):
#   cds     crowd_dip_safe family, signals from research/cds/replay.py's capture (the REAL tourney.py replay of the same tape)
#   fs      final_stretch family (curve first crosses p, coin >= 60 s, >= v SOL in 60 s), as humans/hum.py curve_cross
#   lowcap  low-cap pump start, rows from lp_cap.py (every recording), gates as lp_eval.py / tourney lowcap_pump
#   copy    proven wallets (proven/wallets.py), single + 2-3 wallet clusters; list chosen on EARLIER data only:
#           tuning signals in [30%, 60%) use wallets proven in [0, 30%); test signals in [60%, 100%] use wallets proven in [0, 60%)
# Honest test: every variant (entry x exit) is scored on TRAIN (< 60% time quantile of the tape) and TEST (the last 40%). Per
# (candidate, lag, cost) ONE variant is picked on TRAIN only (n >= 30; the best average among those with 60%+ wins and net >= 0,
# else the best average), then read on TEST once. PASS = test n >= 30, win >= 60%, net >= 0; STRICT = also net >= 0 without the
# best 3. 0.5 SOL, own impact per side, cost = every fee on top of impact.     python3 grid.py PC_DIR CDS.pkl LP_DIR OUT.json
import sys, os, json, glob, pickle, itertools, collections, time
import numpy as np, pandas as pd
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "proven"))
import tape as TP
LAGS = [0.5, 1.0, 2.0, 4.0, 9.0]
COSTS = [0.015, 0.025, 0.04, 0.06]
PC, CDS, LPD, OUT = sys.argv[1:5]
ONLY = os.environ.get("ONLY", "cds,fs,lowcap,copy").split(",")

def exits(holds, mirror=False):
    E = [(tp, sl, h, 0) for tp in (0.06, 0.10, 0.15, 0.20, 0.30, None) for sl in (None, -0.05, -0.10, -0.25) for h in holds]
    if mirror: E += [(None, None, 1800, 1), (None, -0.10, 1800, 1), (None, -0.25, 1800, 1), (0.15, None, 1800, 1), (0.30, -0.25, 1800, 1)]
    return E

print("loading tape", flush=True); t0 = time.time()
T = TP.Tape(PC)
SPLIT, Q30 = T.SPLIT, T.Q30
print("tape", len(T.c), "coins, split", SPLIT, "q30", Q30, f"{time.time() - t0:.0f}s", flush=True)
CAND = {}  # name -> (exits, {entry_label: [(mint, t_sig, mirror_t, period)]})

def period(t): return "tr" if t < SPLIT else "te"

if "cds" in ONLY:
    R = pickle.load(open(CDS, "rb")); cands = sorted(R["cands"], key=lambda c: c["t"])
    E = {}
    for V, M, (lo, hi), G in itertools.product((1.0, 1.4, 1.8), (50, 100, 200), ((-0.45, -0.20), (-0.35, -0.15)), (5, 10)):
        out = {}; killed = set()
        for c in cands:
            m = c["mint"]
            if m in out or m in killed: continue
            if not (c["mc"] >= M and lo <= c["dd"] <= hi and c["vr"] >= 0.5 and c["g"] >= G): continue
            if c["vr"] >= V: out[m] = c
            else: killed.add(m)
        E[f"V{V}_M{M}_dd{lo}..{hi}_G{G}"] = [(m, c["t"], None, period(c["t"])) for m, c in out.items()]
    CAND["cds"] = (exits((300, 1800)), E); del R

if "fs" in ONLY:
    K = 30 * 1.073e9; born = T.C.set_index("mint").t.to_dict(); E = {}
    first = {}
    for p in (0.5, 0.6, 0.7, 0.8):
        for m, (t, px, imp, amm, may) in T.c.items():
            if may[0] or m not in born: continue
            pr = (np.sqrt(K * px) - 30) / 85; idx = np.flatnonzero((amm == 0) & (pr >= p))
            if len(idx): first[(m, p)] = idx[0]
    sol = {m: g.sol.values for m, g in T.D.sort_values(["mint", "t"], kind="stable").groupby("mint", sort=False)}
    for p, v in itertools.product((0.5, 0.6, 0.7, 0.8), (0, 10, 20)):
        L = []
        for (m, pp), i in first.items():
            if pp != p: continue
            t = T.c[m][0]
            if t[i] - born[m] < 60: continue
            if v and sol[m][(t >= t[i] - 60) & (t <= t[i])].sum() < v: continue
            L.append((m, float(t[i]), None, period(t[i])))
        E[f"p{p}_v{v}"] = L
    CAND["fs"] = (exits((300, 1800)), E); del sol

if "lowcap" in ONLY:
    rows = {}
    for f in sorted(glob.glob(LPD + "/*.pkl")):
        if os.path.basename(f) == "t.pkl": continue
        for r in pickle.load(open(f, "rb"))["rows"]: rows.setdefault((r["mint"], round(r["t"], 3)), r)
    rows = sorted(rows.values(), key=lambda r: r["t"]); E = {}
    for N, B, A, cap in itertools.product((3, 6), (0.65, 0.80), (1.5, 2.5), (8000, 15000)):
        out = {}
        for r in rows:
            m = r["mint"]
            if m in out or r["mayhem"] or r["mc_usd"] > cap: continue
            if r["new30"] < N or r["bs30"] < B or r["vol60"] < A * max(r["vprev60"], 0.5) or r["hi_pre"] <= 0: continue
            if r["dev_sold30"] or r["dev_out"] or r["top_sold30"] > 0.3: continue
            out[m] = r
        E[f"new{N}_bs{B}_acc{A}_cap{cap}"] = [(m, r["t"], None, period(r["t"])) for m, r in out.items()]
    CAND["lowcap"] = (exits((30, 60, 300)), E)

if "copy" in ONLY:
    import wallets as WL
    D = T.D; C = T.C
    sells = D[D.buy == 0].groupby(["user", "mint"]).t.apply(np.sort).to_dict()
    def first_sell(u, m, after):
        a = sells.get((u, m))
        if a is None: return None
        a = a[a > after]; return float(a[0]) if len(a) else None
    born = C.set_index("mint").t.to_dict(); E = collections.defaultdict(list)
    for (wlo, whi), (slo, shi), per in (((0, Q30), (Q30, SPLIT), "tr"), ((0, SPLIT), (SPLIT, 2e9), "te")):
        W, _ = WL.proven(D, C, wlo, whi); PW = set(W[W.proven].index)
        print("copy", per, "proven wallets", len(PW), flush=True)
        B = D[(D.buy == 1) & (D.t >= slo) & (D.t < shi) & D.user.isin(PW) & (D.user != D.creator) & (D.mayhem == 0)]
        fb = B.sort_values("t").drop_duplicates(["user", "mint"])
        sigs = {"single": [(r.t, r.mint, r.user) for r in fb.drop_duplicates("mint").itertuples()]}
        for k, N in ((2, 60), (2, 300), (3, 300)):
            L = []
            for m, g in fb.groupby("mint"):
                tt = g.t.values; uu = g.user.values
                for i in range(k - 1, len(tt)):
                    if tt[i] - tt[i - k + 1] <= N: L.append((tt[i], m, uu[i])); break
            sigs[f"k{k}_N{N}"] = L
        for lab, L in sigs.items():
            for a in (0, 60):
                for t, m, u in L:
                    b = born.get(m)
                    if a and (b is None or t - b < a): continue
                    E[f"{lab}_age{a}"].append((m, float(t), first_sell(u, m, t), per))
    CAND["copy"] = (exits((60, 300, 1800), mirror=True), dict(E)); del sells

for k, (ex, E) in CAND.items():
    print(k, "entries", len(E), "exits", len(ex), "signals", {e: (sum(1 for s in L if s[3] == "tr"), sum(1 for s in L if s[3] == "te")) for e, L in list(E.items())[:4]}, flush=True)

def run_lag(lag):
    res = {}
    for name, (ex, E) in CAND.items():
        cache = {}
        G = {}
        for lab, L in E.items():
            for per in ("tr", "te"):
                rows = []
                for m, ts, mt, p in L:
                    if p != per: continue
                    key = (m, ts, mt)
                    if key not in cache: cache[key] = T.fill(m, ts, lag, ex, mt)
                    if cache[key] is not None: rows.append(cache[key])
                G[(lab, per)] = np.array(rows) if rows else np.zeros((0, len(ex)))
        cells = {}
        for cost in COSTS:
            best = None; both = 0; scored = []; pboth = []
            for lab in E:
                for q, x in enumerate(ex):
                    tr = TP.stats(G[(lab, "tr")][:, q], cost); te = TP.stats(G[(lab, "te")][:, q], cost)
                    ok_tr = tr["n"] >= 30 and tr["win"] >= 0.6 and tr["sol"] >= 0
                    ok_te = te["n"] >= 30 and te["win"] >= 0.6 and te["sol"] >= 0
                    both += ok_tr and ok_te
                    if ok_tr and ok_te: pboth.append({"entry": lab, "exit": list(x), "train": tr, "test": te})
                    if tr["n"] >= 30: scored.append((ok_tr, tr["avg"], tr["wo3"], lab, x, tr, te))
            picks = {}
            for rule, key in (("avg", lambda z: (z[0], z[1])), ("wo3", lambda z: (z[0], z[2]))):  # A: best train avg, B: best train net w/o best 3
                if not scored: picks[rule] = None; continue
                ok_tr, _, _, lab, x, tr, te = max(scored, key=key)
                picks[rule] = {"entry": lab, "exit": {"tp": x[0], "sl": x[1], "hold": x[2], "mirror": x[3]}, "train_ok": ok_tr, "train": tr, "test": te,
                               "pass": te["n"] >= 30 and te["win"] >= 0.6 and te["sol"] >= 0, "strict": te["n"] >= 30 and te["win"] >= 0.6 and te["sol"] >= 0 and te["wo3"] >= 0}
            cells[str(cost)] = {"pick": picks["avg"], "pick_wo3": picks["wo3"], "variants_pass_both": int(both), "both_top": sorted(pboth, key=lambda z: -z["test"]["wo3"])[:5], "variants": len(E) * len(ex)}
        res[name] = cells
        print(f"lag {lag} {name} done", flush=True)
    return lag, res

if __name__ == "__main__":
    with Pool(int(os.environ.get("PROCS", 3))) as P: out = dict(P.map(run_lag, LAGS))
    json.dump({"split": SPLIT, "q30": Q30, "lags": LAGS, "costs": COSTS, "res": {str(k): v for k, v in out.items()}}, open(OUT, "w"), indent=1)
    for name in CAND:
        print(f"\n== {name}: test of the train pick (n win avg% net SOL wo3) | variants passing both periods")
        for lag in LAGS:
            for pk in ("pick", "pick_wo3"):
                line = []
                for c in COSTS:
                    z = out[lag][name][str(c)]; p = z[pk]
                    if not p: line.append(f"{c*100:.1f}%: -"); continue
                    te = p["test"]; flag = "STRICT" if p["strict"] else "PASS" if p["pass"] else ""
                    line.append(f"{c*100:.1f}%: n{te['n']} {te['win']*100:.0f}% {te['avg']:+.1f}% {te['sol']:+.2f} wo3 {te['wo3']:+.2f} {flag} [{z['variants_pass_both']}]")
                print(f"lag {lag:>4}s {pk[5:] or 'avg':>3} | " + " | ".join(line))
