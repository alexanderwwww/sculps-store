# Turnover study 25 Nov (research/turnover-25nov.md), step 2. Reads turn25_cap.py outputs (A = 24 Nov + 25 Nov night, D = 25 Nov
# 08:38+, E = live tournament-2 feed copy, overlaps D) and prints: (1) crowd_dip_safe by period / half / hour / mayhem / curve-vs-PumpSwap,
# (2) the turnover gate "5-min volume >= k x cap" on the other entries, k picked on A and tested on D, (3) the tv_* turnover entries.
#   python3 turn25_eval.py A1.json,A2.json,A3.json D.json [E.json]
import json, sys, time
CUT = 1795604400  # 25 Nov 11:00 UTC: D1 / D2
def load(paths, tag):
    R = []
    for p in paths.split(","):
        for c in json.load(open(p)):
            if not c["real"] or c.get("blind"): continue
            f = c["f"]; R.append({**f, "sys": c["sys"], "mint": c["mint"], "net": c["real"]["net"], "pnl": c["real"]["pnl_sol"],
                                  "file": c.get("file"), "slice": tag if tag != "D" else ("D1" if f["t"] < CUT else "D2")})
    return R
A = load(sys.argv[1], "A"); D = load(sys.argv[2], "D"); E = load(sys.argv[3], "E") if len(sys.argv) > 3 else []
ALL = A + D
def st(R):
    n = len(R)
    if not n: return "n  0"
    w = sum(r["net"] > 0 for r in R); s = sum(r["pnl"] for r in R)
    wo = s - max(r["pnl"] for r in R)
    return f"n{n:3d} {100 * w / n:5.1f}% {s:+7.3f} (-best {wo:+6.3f})"
def row(name, R, keys):
    print(f"  {name:30s} " + " | ".join(f"{k} {st([r for r in R if r['slice'] in k.split('+')])}" for k in keys))
SL = ["A", "D1", "D2", "D1+D2"]

print("===== 1. crowd_dip_safe (and crowd_dip) stress test")
for SY in ("crowd_dip_safe", "crowd_dip"):
    R = [r for r in ALL if r["sys"] == SY]; RE = [r for r in E if r["sys"] == SY]
    print(f"-- {SY}: all {st(R)}   E(live copy) {st(RE)}")
    for f in ("rec1", "rec2", "tf"): print(f"   period {f:8s} {st([r for r in R if r['file'] == f])}")
    for h in range(8, 14): print(f"   D {h:02d}h UTC    {st([r for r in R if r['slice'].startswith('D') and r['hour'] == h])}")
    row("halves", R, SL)
    hrs = sorted(set(r["hour"] for r in R)); print("   by hour (UTC): " + "; ".join(f"{h}: {st([r for r in R if r['hour'] == h])}" for h in hrs))
    print(f"   mayhem {st([r for r in R if r['mayhem']])} | normal {st([r for r in R if not r['mayhem']])}")
    print(f"   curve {st([r for r in R if not r['amm']])} | PumpSwap {st([r for r in R if r['amm']])}")
    if SY == "crowd_dip":
        for k in (1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.5, 3.0): row(f"gate vol5/mc >= {k}", [r for r in R if r["vol5_mc"] >= k], SL)
        for k in (1.2, 1.4, 1.8): print(f"   E gate {k}: {st([r for r in RE if r['vol5_mc'] >= k])}")

KS = (0.25, 0.5, 0.75, 1.0, 1.2, 1.4, 1.7, 2.0, 2.5, 3.0, 4.0)
def pick(TR, minn):
    best = None
    for k in KS:
        K = [r for r in TR if r["vol5_mc"] >= k]
        if len(K) < minn: continue
        s = sum(r["pnl"] for r in K)
        if best is None or s > best[0]: best = (s, k)
    return best
print("\n===== 2. turnover gate on the other entries (k picked on A, tested on D)")
for SY in ("smart_pb", "smart_pb_dev", "kol_cluster", "older_dip", "migration", "r4", "crowd_dip"):
    R = [r for r in ALL if r["sys"] == SY]; RA = [r for r in R if r["slice"] == "A"]; RE = [r for r in E if r["sys"] == SY]
    print(f"-- {SY}"); row("as is", R, SL); print(f"   E as is {st(RE)}")
    for k in KS: row(f"vol5/mc >= {k}", [r for r in R if r["vol5_mc"] >= k], SL)
    b = pick(RA, max(10, int(0.3 * len(RA))))
    if b:
        k = b[1]; T = [r for r in R if r["slice"] != "A" and r["vol5_mc"] >= k]
        print(f"   PICK on A: k={k} -> A {st([r for r in RA if r['vol5_mc'] >= k])} | TEST D {st(T)} | E {st([r for r in RE if r['vol5_mc'] >= k])}")

print("\n===== 3. turnover as its own entry (tv_<k*10>_<zone>_<exit>)")
TV = sorted(set(r["sys"] for r in ALL if r["sys"].startswith("tv_")))
for SY in TV:
    R = [r for r in ALL if r["sys"] == SY]; RE = [r for r in E if r["sys"] == SY]
    row(SY, R, SL); print(f"  {'':30s} normal-only " + " | ".join(f"{k} {st([r for r in R if r['slice'] in k.split('+') and not r['mayhem']])}" for k in ("A", "D1+D2")) + f" | E {st(RE)}")
# gates on the tv entries: mc floor, mayhem off, holders growth, buyers; picked on A (n >= 15), tested on D
print("\n-- gate search on tv entries (pick on A, n>=15, test D1+D2)")
G = []
for SY in TV:
    R = [r for r in ALL if r["sys"] == SY]
    for f in ("mc", "hgrow60", "buyers60", "vol60", "sr60", "age", "holders", "top10", "smart_n"):
        vals = sorted(r[f] for r in R if r["slice"] == "A")
        if len(vals) < 20: continue
        for q in (0.2, 0.4, 0.6):
            v = vals[int(len(vals) * q)]
            for op in (">=", "<"):
                for may in (None, 0):
                    keep = lambda r, f=f, v=v, op=op, may=may: (r[f] >= v if op == ">=" else r[f] < v) and (may is None or r["mayhem"] == may)
                    KA = [r for r in R if r["slice"] == "A" and keep(r)]
                    if len(KA) < 15: continue
                    KD = [r for r in R if r["slice"] != "A" and keep(r)]
                    G.append((sum(r["pnl"] for r in KA) / len(KA), SY, f, op, v, may, KA, KD, [r for r in E if r["sys"] == SY and keep(r)]))
G.sort(key=lambda x: -x[0])
for g in G[:12]:
    print(f"  {g[1]:14s} {g[2]}{g[3]}{g[4]:.3g} {'normal' if g[5] == 0 else 'all':6s} A {st(g[6])} | TEST D {st(g[7])} | E {st(g[8])}")
