# win70 rule search (25 Nov 2026): the R4 family (tourney_dip base + fresh high + crowd) widened with depth, flow, size,
# whale and regime knobs, crossed with 168 exit shapes, scored under W1 (8 s / 7%), W2 (8 s / 3%), W3 (2 s / 3%).
#   python3 win70_search.py TUNE.npz VAL.npz[,VAL2.npz] OUT.json
# Pass on TUNE: n >= 30, win >= 70%, avg net > 0, both halves > 0. Then every pass is scored on VAL (coins seen in TUNE dropped).
import sys, json, itertools, time
import numpy as np
from win70_lib import DS, pick, score, WORLDS, shape_name

GRID = dict(dmin=[0.05, 0.10, 0.15], dmax=[0.25, 0.30, 0.40], hi_age=[20, 30, 45, 60], ub60=[10, 15, 20, 30, 40],
            net60=[None, 0.0], mc_min=[42, 70], mc_max=[None, 1000], net300=[None, 0.0, 5.0], top=[None, 0.25],
            g900=[None, 0.0])
COOL = 300.0


def mask(ds, r):
    f = ds.f
    m = (f("age") >= 60) & (f("mc_sol") >= r["mc_min"]) & (f("dd_hi5") <= -r["dmin"]) & (f("dd_hi5") >= -r["dmax"]) \
        & (f("buy60") + f("sell60") >= 2) & (f("s_hi5") <= r["hi_age"]) & (f("ub60") >= r["ub60"])
    if r["net60"] is not None: m &= f("net60") > r["net60"]
    if r["mc_max"] is not None: m &= f("mc_sol") <= r["mc_max"]
    if r["net300"] is not None: m &= f("net300") >= r["net300"]
    if r["top"] is not None: m &= f("top_buyer300") <= r["top"]
    if r["g900"] is not None: m &= f("g_net900") > r["g900"]
    return m


def rules():
    keys = list(GRID)
    for vals in itertools.product(*[GRID[k] for k in keys]):
        r = dict(zip(keys, vals))
        if r["dmin"] >= r["dmax"]: continue
        yield r


def run(tune, vals, out):
    passes = []; t_ = time.time(); nr = 0
    for r in rules():
        nr += 1
        m = mask(tune, r); idx = np.flatnonzero(pick(tune.C, tune.T, m, COOL))
        if len(idx) < 30: continue
        for W, (D, c) in WORLDS.items():
            s = score(tune, idx, D, c)
            ok = (s["n"] >= 30) & (s["win"] >= 0.70) & (s["avg"] > 0) & (s["a1"] > 0) & (s["a2"] > 0)
            for j in np.flatnonzero(ok):
                passes.append({"rule": r, "world": W, "shape": int(j), "tune": {k: float(s[k][j]) for k in ("n", "win", "avg", "a1", "a2", "per_h")}})
    print(f"rules {nr}, passes on tune {len(passes)} ({time.time() - t_:.0f} s)", file=sys.stderr)
    # validation
    cache = {}
    for p in passes:
        key = json.dumps(p["rule"], sort_keys=True)
        if key not in cache:
            cache[key] = [np.flatnonzero(pick(v.C, v.T, mask(v, p["rule"]), COOL)) for v in vals]
        D, c = WORLDS[p["world"]]
        p["val"] = []
        for v, idx in zip(vals, cache[key]):
            s = score(v, idx, D, c, [p["shape"]])
            p["val"].append({k: float(s[k][0]) for k in ("n", "win", "avg", "a1", "a2", "per_h")})
        # pooled validation
        n = sum(x["n"] for x in p["val"])
        p["val_n"] = n
        p["val_win"] = sum(x["n"] * x["win"] for x in p["val"]) / max(n, 1)
        p["val_avg"] = sum(x["n"] * (x["avg"] if x["n"] else 0) for x in p["val"]) / max(n, 1)
        p["shape_name"] = shape_name(tune.shapes[p["shape"]])
    json.dump(passes, open(out, "w"))
    for W in WORLDS:
        P = [p for p in passes if p["world"] == W]
        good = [p for p in P if p["val_n"] >= 20 and p["val_win"] >= 0.70 and p["val_avg"] > 0]
        print(f"{W}: pass tune {len(P)}, also pass val (pooled n>=20, win>=70%, avg>0) {len(good)}", file=sys.stderr)
        good.sort(key=lambda p: -min(p["val_win"], p["tune"]["win"]))
        for p in good[:8]:
            print(W, p["shape_name"], p["rule"], "tune n%d %.0f%% %+.1f%%" % (p["tune"]["n"], 100 * p["tune"]["win"], 100 * p["tune"]["avg"]),
                  "val n%d %.0f%% %+.1f%%" % (p["val_n"], 100 * p["val_win"], 100 * p["val_avg"]),
                  [("n%d %.0f%% %+.1f%%" % (x["n"], 100 * x["win"], 100 * x["avg"])) for x in p["val"]], file=sys.stderr)


if __name__ == "__main__":
    tune = DS(sys.argv[1])
    vals = [DS(p, drop_mints=tune.coins) for p in sys.argv[2].split(",")]
    run(tune, vals, sys.argv[3])
