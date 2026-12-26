# Big-loser study 25 Nov, step 2: what separates smart_pb_dev / crowd_dip's big losers (net <= -30%) from the winners at the
# signal, and do skip rules or smaller sizes fix the money out of sample.  python3 bl25_eval.py capA.json capD.json [capE.json]
import json, statistics, sys
SIZE, COST = 0.5, 0.06
def load(p, tag):
    R = []
    for c in json.load(open(p)):
        if not c["real"] or c.get("blind"): continue
        R.append({**c["f"], "sys": c["sys"], "mint": c["mint"], "net": c["real"]["net"], "why_out": c["real"]["why_out"], "slice": tag})
    return R
A = load(sys.argv[1], "A"); D = load(sys.argv[2], "D"); E = load(sys.argv[3], "E") if len(sys.argv) > 3 else []
# slice 2 is split again on its own time: D1 / D2 (the smart list was trained on data up to 09:39 UTC, so D2 is its clean test)
ts = sorted(r["t"] for r in D); mid = ts[len(ts) // 2] if ts else 0
for r in D: r["slice"] = "D1" if r["t"] < mid else "D2"
FE = ["mc", "age", "amm", "mayhem", "depth", "imp", "smart_n", "smart_sol", "smart_max", "smart_sells", "dev_sold_out", "dev_none", "dev_hold",
      "dev_prev", "since_hi", "dd5", "dd_ath", "runup", "buy10", "sell10", "sr10", "buy30", "sell30", "sr30", "vol60", "sr60", "buyers60",
      "vol300", "vol5_mc", "hgrow60", "holders", "top1", "top10", "hour"]
def st(R, size=None):
    n = len(R); w = sum(r["net"] > 0 for r in R)
    sol = sum(r["net"] * (size(r) if size else SIZE) for r in R)
    return f"n{n:3d} win {100 * w / n if n else 0:5.1f}% net {sol:+7.3f} SOL"
def show(name, R):
    print(f"  {name:34s} all {st(R)} | " + " | ".join(f"{s} {st([r for r in R if r['slice'] == s])}" for s in ("A", "D1", "D2", "E") if any(r['slice'] == s for r in R)))

for SY in ("smart_pb_dev", "crowd_dip"):
    R = [r for r in A + D if r["sys"] == SY]; RE = [r for r in E if r["sys"] == SY]
    print(f"\n===== {SY}"); show("as is", R + RE)
    big = [r for r in R if r["net"] <= -0.30]; win = [r for r in R if r["net"] > 0]
    print(f"  big losers {len(big)} (sum {sum(r['net'] for r in big) * SIZE:+.2f} SOL), winners {len(win)} (sum {sum(r['net'] for r in win) * SIZE:+.2f} SOL)")
    print(f"  {'feature':12s} {'big med':>9s} {'win med':>9s}   (A+D)")
    for f in FE:
        b = [r[f] for r in big]; w = [r[f] for r in win]
        if b and w: print(f"  {f:12s} {statistics.median(b):9.3g} {statistics.median(w):9.3g}")
    # single thresholds: pick on TRAIN, test on TEST, both directions
    for tr, te in ((("A",), ("D1", "D2")), (("A", "D1"), ("D2",)), (("D1", "D2"), ("A",))):
        TR = [r for r in R if r["slice"] in tr]; TE = [r for r in R if r["slice"] in te]
        if len(TR) < 15: continue
        cands = []
        for f in FE:
            vals = sorted(set(round(r[f], 4) for r in TR))
            qs = [vals[int(len(vals) * q)] for q in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)] if len(vals) > 10 else vals
            for v in set(qs):
                for op in ("<", ">="):
                    keep = (lambda r, f=f, v=v, op=op: r[f] < v if op == "<" else r[f] >= v)
                    K = [r for r in TR if keep(r)]
                    if len(K) < max(10, 0.4 * len(TR)): continue
                    cands.append((sum(r["net"] for r in K), f, op, v, keep))
        cands.sort(key=lambda x: -x[0])
        print(f"  -- pick on {'+'.join(tr)} ({len(TR)}), test on {'+'.join(te)} ({len(TE)}): top 5 keep-rules")
        for s_, f, op, v, keep in cands[:5]:
            print(f"     keep {f} {op} {v:<10g} train {st([r for r in TR if keep(r)])}   TEST {st([r for r in TE if keep(r)])}")
