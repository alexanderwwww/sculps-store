# entry x depth x exit grid through tourney.Trade (9 s in, 9 s out, own impact per side at 0.5 SOL), cost by pool fee + platform
import sys, os, pickle, itertools, json, math, numpy as np
sys.argv = ["x", "--size", "0.5", "--cost", "0"]; sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen")
import tourney as TY
F = pickle.load(open("amm.pkl", "rb")); X = pickle.load(open("feat.pkl", "rb"))
for _b in pickle.load(open("bad.pkl", "rb")): X.pop(_b, None)  # multi-pool / non-SOL quote garbage (2.7x+ jumps in one print)
TRAIN = set(range(6)); TEST = set(range(6, 13))
FEE = [(1000, 0.0165), (10000, 0.0115), (30000, 0.0092), (100000, 0.0056), (1e18, 0.0031)]
def fee(mc):
    for l, x in FEE:
        if mc < l: return x
def cost(mc, col): return 2 * (fee(mc) + 0.01) + 0.0032 if col == "gmgn" else 2 * (fee(mc) + 0.001) + 0.0012
class C:  # coin stand-in: Trade only needs mint and slip()
    def __init__(s, m): s.mint = m; s.k = 0.0
    def slip(s, size=None): return math.exp(min(s.k * (0.5 if size is None else size) / 2, 1.0))
def entries():
    E = []
    for lo, hi in ((0.05, 0.12), (0.08, 0.20), (0.12, 0.30)):
        for w in ("hi300", "hi900"):
            for v in (1, 3, 10):
                for nb in (0, 1): E.append(("dip", lo, hi, w, v, nb))
    for m in (0.03, 0.05, 0.08, 0.12):
        for v in (1, 3, 10): E.append(("mom", m, v))
    return E
def sig(e, f, qmin):
    q = np.where(f["k"] > 0, 2 / np.maximum(f["k"], 1e-12), 0)
    ok = (q >= qmin) & (f["span"] >= 300)  # 5 min of this coin's tape seen in this file (the highs are real)
    vol = f["b60"] + f["s60"]
    if e[0] == "dip":
        dd = f["px"] / f[e[3]] - 1; ok &= (dd <= -e[1]) & (dd >= -e[2]) & (vol >= e[4])
        if e[5]: ok &= f["b60"] > f["s60"]
    else:
        ok &= (f["px"] / f["px60"] - 1 >= e[1]) & (vol >= e[2]) & (f["b60"] >= 0.6 * np.maximum(vol, 1e-9)) & (f["px"] >= 0.98 * f["hi300"])
    return ok
EXITS = [{"tp": tp, "sl": -0.05, "hold": h} for tp in (0.10, 0.15) for h in (120, 300, 600)]
def run(e, qmin, ex, files):
    out = []
    for (fi, m), f in X.items():
        if fi not in files: continue
        s = sig(e, f, qmin)
        if not s.any(): continue
        t, px, k = f["t"], f["px"], f["k"]; n = len(t); i = 0; c = C(m)
        idx = np.flatnonzero(s); p = 0
        while p < len(idx):
            i = idx[p]
            tr = TY.Trade("deep", c, t[i], "", ex); j = i + 1; mc = px[i] * 1e9
            while j < n and not tr.done:
                c.k = k[j]; tr.on_price(t[j], px[j], c); j += 1
            if not tr.done: c.k = k[n - 1]; tr.end(t[n - 1], px[n - 1], "file end", c)
            if tr.done == "cancel": break
            d = tr.done; g = d["gross"]
            out.append({"f": fi, "m": m, "t": float(t[i]), "gross": g, "ng": g - cost(mc, "gmgn"), "nj": g - cost(mc, "jup"), "q": 2 / k[i], "why": d["why_out"]})
            if g - cost(mc, "gmgn") <= 0: break  # never re-buy a coin that lost (hard rule)
            tend = tr.t_out + 300; p = np.searchsorted(idx, np.searchsorted(t, tend, "left"))  # 5 min cooldown after a close
    return out
def summ(R, key="ng"):
    if not R: return {"n": 0}
    x = sorted(r[key] for r in R); n = len(x)
    return {"n": n, "win": round(sum(v > 0 for v in x) / n, 3), "avg": round(sum(x) / n, 4), "sol": round(sum(x) * 0.5, 3),
            "wo3": round(sum(x[:-3]) / max(n - 3, 1), 4) if n > 3 else None}
if __name__ == "__main__":
    import concurrent.futures as cf
    cells = [(e, q, ex) for e in entries() for q in (50, 100, 200, 500) for ex in EXITS]
    def go(c):
        R = run(*c, TRAIN)
        a = [r for r in R if r["f"] <= 1]; b = [r for r in R if r["f"] >= 2]
        return {"e": c[0], "q": c[1], "ex": c[2], "all": summ(R), "h24": summ(a), "h25": summ(b), "jup": summ(R, "nj"), "gross": summ(R, "gross")}
    with cf.ProcessPoolExecutor(8) as exr: out = list(exr.map(go, cells, chunksize=8))
    pickle.dump(out, open("train.pkl", "wb"))
    ok = [o for o in out if o["all"]["n"] >= 30]
    ok.sort(key=lambda o: -o["all"]["avg"])
    print(len(cells), "cells,", len(ok), "with n>=30;", sum(o["all"]["avg"] > 0 for o in ok), "positive at GMGN cost;", sum(o["jup"]["avg"] > 0 for o in ok), "positive at Jupiter cost")
    for o in ok[:15]: print(o["e"], o["q"], o["ex"], o["all"], "24:", o["h24"].get("avg"), "25:", o["h25"].get("avg"), "jup", o["jup"]["avg"], "gross", o["gross"]["avg"])
