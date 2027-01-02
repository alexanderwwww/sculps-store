# Structures study, step 2 (25 Nov 2026): universes x exit structures, tuned on one day, tested once on the other.
#   python3 struct_search.py TUNE.npz TEST.npz [EXTRA.npz ...] > out.txt
# A cell = (universe, structure). Entries: every checkpoint in the universe, at most one per coin per 10-min clock window.
# Net = gross - 7% round trip on 0.1 SOL. Tune pass: n >= 30, win >= 70%, avg > 0, both halves > 0, avg without best 3 > 0.
import sys, itertools, json
import numpy as np

COST = 0.07; MIN_N = 30; WIN = 0.70

def load(p):
    z = np.load(p, allow_pickle=False); cols = list(z["cols"]); R = z["R"]
    D = {c: R[:, i] for i, c in enumerate(cols)}
    D["mc_usd"] = D["mc"] * float(z["solusd"]); D["G"] = z["G"]; D["structs"] = list(z["structs"])
    D["mid"] = (float(z["t0"]) + float(z["tend"])) / 2; D["name"] = p.rsplit("/", 1)[-1]
    D["hour"] = ((D["g"] / 3600 + 2) % 24).astype(int)  # Athens (UTC+2 in November)
    return D

STAGE = {"all": lambda D: np.ones(len(D["g"]), bool), "curve": lambda D: D["amm"] == 0, "amm": lambda D: D["amm"] == 1}
MC = {"any": (0, 1e12), "20-100K": (2e4, 1e5), "100K-3M": (1e5, 3e6), "300K-3M": (3e5, 3e6)}
AGE = [0, 600, 1800, 3600]
UB = [0, 20, 50, 100]
RANK = [1e9, 20, 5]
TRIG = {
    "any": lambda D: np.ones(len(D["g"]), bool),
    "flush": lambda D: (D["ret60"] <= -0.15) & (D["base_rng"] <= 1.0) & (D["vs_base_lo"] >= -0.10),  # sharp drop after a held base
    "dip30": lambda D: (D["dd30"] <= -0.20) & (D["dd30"] >= -0.45),
    "up": lambda D: D["ret300"] >= 0.20,
    "prior_win": lambda D: D["prior_win"] == 1,
}

def nz(x): return np.nan_to_num(x, nan=-1e18)

def universes():
    for st, mc, age, ub, rk, dev, reg, tr, may in itertools.product(STAGE, MC, AGE, UB, RANK, (0, 1), (0, 1), TRIG, (0, 1)):
        yield dict(stage=st, mc=mc, age=age, ubuy600=ub, rank=rk, devout=dev, regime=reg, trig=tr, mayhem=may)

def mask(D, u, cache):
    key = (u["stage"], u["mc"], u["age"], u["ubuy600"], u["mayhem"])
    if key not in cache:
        lo, hi = MC[u["mc"]]
        cache.clear()
        cache[key] = STAGE[u["stage"]](D) & (D["mc_usd"] >= lo) & (D["mc_usd"] < hi) & (D["age"] >= u["age"]) & (D["ubuy600"] >= u["ubuy600"]) \
            & ((D["mayhem"] == 1) if u["mayhem"] else (D["mayhem"] == 0))
    m = cache[key] & (D["rank300"] <= u["rank"]) & TRIG[u["trig"]](D)
    if u["devout"]: m = m & (nz(D["since_dev_sell"]) >= 600) & (nz(D["since_dev_trade"]) >= 600)
    if u["regime"]: m = m & (D["reg_net15"] > 0)
    return m

def pick(D, m):
    idx = np.flatnonzero(m)
    if len(idx) == 0: return idx
    key = D["coin"][idx] * 1e6 + np.floor(D["g"][idx] / 600)
    _, first = np.unique(key, return_index=True)
    return idx[np.sort(first)]

def stats(D, idx, s):
    x = D["G"][idx, s].astype(np.float64); ok = np.isfinite(x); x = x[ok] - COST; t = D["g"][idx][ok]
    if len(x) == 0: return {"n": 0}
    h1 = x[t < D["mid"]]; h2 = x[t >= D["mid"]]; xs = np.sort(x)
    return {"n": int(len(x)), "win": round(float((x > 0).mean()), 3), "avg": round(float(x.mean()), 4), "med": round(float(np.median(x)), 4),
            "n1": int(len(h1)), "h1": round(float(h1.mean()), 4) if len(h1) else None, "w1": round(float((h1 > 0).mean()), 3) if len(h1) else None,
            "n2": int(len(h2)), "h2": round(float(h2.mean()), 4) if len(h2) else None, "w2": round(float((h2 > 0).mean()), 3) if len(h2) else None,
            "wo3": round(float(xs[:-3].mean()), 4) if len(xs) > 3 else None, "per_h": round(len(x) / ((D["mid"] - D["g"].min()) * 2 / 3600), 1)}

def tune_pass(st):
    return st["n"] >= MIN_N and st["win"] >= WIN and st["avg"] > 0 and (st["h1"] or -1) > 0 and (st["h2"] or -1) > 0 and (st["wo3"] or -1) > 0

def run(tune, tests):
    ns = tune["G"].shape[1]; cache = {}; passed = []; nu = 0; best_avg = []; best_win = []
    for u in universes():
        idx = pick(tune, mask(tune, u, cache))
        if len(idx) < MIN_N: continue
        nu += 1
        x = tune["G"][idx].astype(np.float64) - COST; t = tune["g"][idx]
        ok = np.isfinite(x); n = ok.sum(0)
        win = np.where(ok, x > 0, False).sum(0) / np.maximum(n, 1); avg = np.nansum(x, 0) / np.maximum(n, 1)
        for s in np.flatnonzero((n >= MIN_N) & (win >= WIN) & (avg > 0)):
            st = stats(tune, idx, s)
            if tune_pass(st): passed.append((u, s, st))
        # keep the best few cells by avg and by win (n >= MIN_N), for the honest-best report
        for s in np.flatnonzero(n >= MIN_N):
            best_avg.append((avg[s], json.dumps(u), int(s))); best_win.append((win[s] + 1e-3 * avg[s], json.dumps(u), int(s)))
    best_avg.sort(reverse=True); best_win.sort(reverse=True)
    print(f"# tune {tune['name']}: universes with n>={MIN_N}: {nu}; cells passing in-sample (win>={WIN}, avg>0, both halves>0, w/o best 3>0): {len(passed)}")
    res = []
    for u, s, st in passed:
        row = {"u": u, "struct": tune["structs"][s], "tune": st}
        for T in tests:
            cc = {}; row[T["name"]] = stats(T, pick(T, mask(T, u, cc)), s)
        res.append(row)
    return res, best_avg[:3000], best_win[:3000]

if __name__ == "__main__":
    tune = load(sys.argv[1]); tests = [load(p) for p in sys.argv[2:]]
    res, ba, bw = run(tune, tests)
    T0 = tests[0]["name"]
    def oos_ok(r, k): s = r[k]; return s["n"] >= 15 and s["win"] >= WIN and s["avg"] > 0 and (s["h1"] or -1) > 0 and (s["h2"] or -1) > 0
    good = [r for r in res if oos_ok(r, T0)]
    pos = [r for r in res if r[T0]["n"] >= 10 and r[T0]["avg"] > 0]
    print(f"# of those, tested on {T0}: n>=10 {sum(1 for r in res if r[T0]['n']>=10)}; avg>0 {len(pos)}; >=70% win + avg>0 + both halves>0 (n>=15): {len(good)}")
    oos = [r[T0]["avg"] for r in res if r[T0]["n"] >= 10]
    if oos: print(f"# OOS avg of in-sample passers (n>=10): mean {np.mean(oos):+.4f} median {np.median(oos):+.4f}; OOS win mean {np.mean([r[T0]['win'] for r in res if r[T0]['n']>=10]):.3f}")
    res.sort(key=lambda r: -(r[T0]["avg"] if r[T0]["n"] >= 10 else -9))
    for r in res[:25]: print(json.dumps(r))
    # honest best: the top in-sample cells by avg (n>=30) and by win rate, and what they did out of sample
    for title, L in (("top in-sample by avg", ba[:15]), ("top in-sample by win rate", bw[:15])):
        print("##", title)
        for _, uj, s in L:
            u = json.loads(uj); row = {"u": u, "struct": tune["structs"][s], "tune": stats(tune, pick(tune, mask(tune, u, {})), s)}
            for T in tests: row[T["name"]] = stats(T, pick(T, mask(T, u, {})), s)
            print(json.dumps(row))
    json.dump(res, open(sys.argv[1].replace(".npz", "") + "-passers.json", "w"))
