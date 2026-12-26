# crowd_dip_safe study 25 Nov, step 4: baseline on every recorded hour, breakdowns, then tune on the first 60% of time / judge on the
# last 40% and a 3-fold walk-forward.   python3 eval.py CDS.pkl STREAM.jsonl
import sys, json, itertools, time, collections, subprocess
import numpy as np
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import sim as S
R = S.load(sys.argv[1])
bad = set()
for l in subprocess.run(["grep", "-a", '^\\["X"', sys.argv[2]], capture_output=True, text=True).stdout.splitlines(): bad.add(json.loads(l)[2])
S.check(R, bad)
ath = lambda t: time.gmtime(t + 2 * 3600)  # Athens = UTC+2 in November
def show(T, title):
    print(f"\n== {title}:", S.summ(T))
    for key, f in (("day (Athens)", lambda r: time.strftime("%d %b", ath(r["t_sig"]))), ("Athens hour", lambda r: ath(r["t_sig"]).tm_hour)):
        g = collections.defaultdict(list)
        for r in T: g[f(r)].append(r)
        print(" by", key + ":", "; ".join(f"{k}: n{len(v)} {S.summ(v)['win']:.0%} {S.summ(v)['net']:+.2f}" for k, v in sorted(g.items())))
base = S.run(R, S.signals(R, bad=bad))
show(base, "crowd_dip_safe, all data (0.5 SOL, 6%, 9 s)")
# what makes it lose: on the loose population (crowd_dip first signal, no vol gate, no-dead) and on the base trades
loose = S.run(R, S.signals(R, V=0.5, dead=False, bad=bad))
print(f"\n== what makes it lose (loose crowd_dip first signals, n{len(loose)}, and crowd_dip_safe n{len(base)})")
for feat, cuts in (("vr", [0.5, 1, 1.4, 2, 3, 5]), ("age", [60, 300, 900, 1800, 3600]), ("g", [10, 15, 20, 30, 50]), ("mc", [100, 150, 250, 400, 800]),
                   ("dd", [-0.45, -0.35, -0.30, -0.25, -0.20]), ("buyers", [0, 20, 40, 80]), ("sr", [0, .45, .5, .55]), ("amm", [0, 1]), ("dev_out", [0, 1]), ("runup", [0, 2, 4, 8])):
    for nm, T in (("loose", loose), ("safe", base)):
        parts = []
        for a, b in zip(cuts, cuts[1:] + [1e18]):
            v = [r for r in T if a <= r["f"][feat] < b]
            if v: s = S.summ(v); parts.append(f"[{a},{b if b < 1e17 else 'inf'}) n{s['n']} {s['win']:.0%} {s['avg']:+.1f}%")
        print(f" {feat:7s} {nm:5s}", " | ".join(parts))
for nm, T in (("loose", loose), ("safe", base)):
    g = collections.defaultdict(list)
    for r in T: g[ath(r["t_sig"]).tm_hour // 4 * 4].append(r)
    print(" hour4 ", nm, " | ".join(f"{k:02d}-{k+4:02d}h n{len(v)} {S.summ(v)['win']:.0%} {S.summ(v)['avg']:+.1f}%" for k, v in sorted(g.items())))
print(" mayhem: never traded (crowd_dip skips mayhem coins); mayhem share of coins", round(np.mean(list(R["mayhem"].values())), 3))
# tuning grid: V (vol gate), G (holders), lo (deepest dip), M (cap floor)
GRID = list(itertools.product([0.8, 1.0, 1.2, 1.4, 1.7, 2.0, 2.5, 3.0], [5, 10, 15, 20], [-0.60, -0.45, -0.35], [50, 100, 200]))
ts = sorted(c["t"] for c in R["cands"]); T0, T1 = min(r["t_sig"] for r in loose), max(r["t_sig"] for r in loose)
def cell(V, G, lo, M, a, b):
    sig = {m: c for m, c in S.signals(R, M=M, lo=lo, G=G, V=V, bad=bad).items() if a <= c["t"] < b}
    return S.run(R, sig)
cache = {}
def get(p):
    if p not in cache: cache[p] = S.run(R, S.signals(R, M=p[3], lo=p[2], G=p[1], V=p[0], bad=bad))
    return cache[p]
def score(T):  # tune target: net without the best 3, needs 20+ trades
    s = S.summ(T); return s["wo3"] if s["n"] >= 20 else -1e9
cut = T0 + 0.6 * (T1 - T0)
print(f"\n== tune on the first 60% (to {time.strftime('%d %b %H:%M', ath(cut))} Athens), judge on the last 40%")
rk = sorted(GRID, key=lambda p: -score([r for r in get(p) if r["t_sig"] < cut]))
for p in rk[:8] + [(1.4, 10, -0.45, 100)]:
    tr = [r for r in get(p) if r["t_sig"] < cut]; te = [r for r in get(p) if r["t_sig"] >= cut]
    print(f" V{p[0]} G{p[1]} lo{p[2]} M{p[3]}: train {S.summ(tr)}  TEST {S.summ(te)}")
best = rk[0]
print(f"\n== walk-forward, 3 folds (tune on everything before the fold, judge on the fold)")
edges = [T0 + k * (T1 - T0) / 4 for k in range(5)]
oos = []
for k in range(1, 4):
    a, b = edges[k], edges[k + 1]
    pk = max(GRID, key=lambda p: score([r for r in get(p) if r["t_sig"] < a]))
    te = [r for r in get(pk) if a <= r["t_sig"] < b + 1]
    bs = [r for r in get((1.4, 10, -0.45, 100)) if a <= r["t_sig"] < b + 1]
    oos += te
    print(f" fold {k}: {time.strftime('%d %H:%M', ath(a))}-{time.strftime('%d %H:%M', ath(b))} pick V{pk[0]} G{pk[1]} lo{pk[2]} M{pk[3]} -> {S.summ(te)}   (crowd_dip_safe as is: {S.summ(bs)})")
print(" walk-forward out-of-sample total:", S.summ(oos))
# neighbourhood of the 60% pick on the test part
print("\n== neighbours of the pick on the last 40%:")
for p in GRID:
    if sum(x != y for x, y in zip(p, best)) == 1:
        print(f" V{p[0]} G{p[1]} lo{p[2]} M{p[3]}: {S.summ([r for r in get(p) if r['t_sig'] >= cut])}")
