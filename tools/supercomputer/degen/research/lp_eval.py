# Low-cap pump study 25 Nov, step 2: sweep entry thresholds x exit shapes on the TRAIN recordings (24 Nov + 25 Nov to 12:36 UTC),
# then judge the picks ONLY on the TEST recordings (25 Nov 12:36-19:44 UTC). Fills like tourney.Trade: entry at the first print
# >= signal + 9 s, exit at the first print >= decision + 9 s, each side slipped by the coin's own impact (exp(k * 0.5 / 2)), 6% cost.
#   python3 lp_eval.py DIR
import bisect, itertools, math, os, pickle, sys, collections
D = sys.argv[1]; SIZE, COST, LAG = 0.5, 0.06, 9.0
TRAIN = ["rec1", "rec2", "tf", "r0838", "r1118", "r1149", "r1158"]
TEST = ["r1236", "t2a", "r1559", "t2live"]

def load(names, windows=None):
    rows, paths, seen = [], {}, set()
    for n in names:
        P = pickle.load(open(os.path.join(D, n + ".pkl"), "rb"))
        lo, hi = (windows or {}).get(n, (0, 9e18))
        for r in P["rows"]:
            if lo <= r["t"] < hi: r["file"] = n; rows.append(r)
        for m, p in P["paths"].items():
            if m not in paths: paths[m] = p
    rows.sort(key=lambda r: r["t"])
    return rows, paths

def tmax(n): P = pickle.load(open(os.path.join(D, n + ".pkl"), "rb")); return max(p[-1][0] for p in P["paths"].values())
def tmin(n): P = pickle.load(open(os.path.join(D, n + ".pkl"), "rb")); return min(p[0][0] for p in P["paths"].values())
e1236, s1559, e1559 = tmax("r1236"), tmin("r1559"), tmax("r1559")
WIN = {"t2a": (e1236, s1559), "t2live": (e1559, 9e18)}
TR, TRP = load(TRAIN); TE, TEP = load(TEST, WIN)
print(f"train rows {len(TR)} coins {len({r['mint'] for r in TR})}; test rows {len(TE)} coins {len({r['mint'] for r in TE})}", flush=True)

CACHE = {}
def sim(r, P, ex):
    key = (r["mint"], r["t"], ex)
    if key in CACHE: return CACHE[key]
    p = P[r["mint"]]; ts = [q[0] for q in p] if not isinstance(p, tuple) else None
    T = [q[0] for q in p]; i = bisect.bisect_left(T, r["t"] + LAG)
    if i >= len(p): CACHE[key] = None; return None
    tp, sl, hold, arm, trail = ex
    t_in, e, k = p[i]; si = math.exp(min(k * SIZE / 2, 1)); peak = e; dec = None; out = None
    for j in range(i + 1, len(p)):
        t, px, k = p[j]
        if dec is not None:
            if t >= dec + LAG: out = (px, k); break
            continue
        if t - t_in > 900: out = (p[j - 1][1], p[j - 1][2]); break  # stall
        peak = max(peak, px); x = px / e - 1
        if (tp is not None and x >= tp) or (sl is not None and x <= sl) or t - t_in >= hold or \
           (arm is not None and peak >= e * (1 + arm) and px <= peak * (1 - trail)): dec = t
    if out is None: out = (p[-1][1], p[-1][2])
    so = math.exp(min(out[1] * SIZE / 2, 1)); g = (out[0] / so) / (e * si) - 1
    CACHE[key] = g - COST; return g - COST

def stats(nets):
    n = len(nets)
    if not n: return {"n": 0, "win": 0, "sol": 0, "wo3": 0, "avg": 0}
    s = sorted(nets)
    return {"n": n, "win": 100 * sum(x > 0 for x in nets) / n, "sol": sum(nets) * SIZE, "wo3": sum(s[:-3]) * SIZE, "avg": sum(nets) / n}
def fmt(S): return f"n{S['n']:4d} win {S['win']:5.1f}% net {S['sol']:+7.2f} SOL wo3 {S['wo3']:+7.2f} avg {S['avg']*100:+6.1f}%"

def pick(rows, f):
    out, done = [], set()
    for r in rows:
        if r["mint"] in done: continue
        if f(r): done.add(r["mint"]); out.append(r)
    return out

G = {"mc": [8000, 10000, 12000, 15000], "new30": [3, 5, 8, 12], "bs30": [0.65, 0.75, 0.85], "acc": [0, 1.5, 2.5],
     "fresh": [False, True], "base": [9, 0.5], "clean": [False, True], "mayhem": [0, 1], "chase": [9, 0.3]}
def rule(v):
    def f(r):
        if r["mc_usd"] > v["mc"] or r["new30"] < v["new30"] or r["bs30"] < v["bs30"]: return False
        if v["acc"] and r["vol60"] < v["acc"] * max(r["vprev60"], 0.5): return False
        if v["fresh"] and r["hi_pre"] < 0: return False
        if r["base_rng"] > v["base"]: return False
        if v["clean"] and (r["dev_sold30"] or r["dev_out"] or r["top_sold30"] > 0.3): return False
        if not v["mayhem"] and r["mayhem"]: return False
        if r["ret30"] > v["chase"]: return False
        return True
    return f
EXITS = [(0.10, -0.05, 60, None, None), (0.15, -0.05, 60, None, None), (0.20, -0.05, 90, None, None), (0.10, -0.05, 30, None, None),
         (0.30, -0.10, 90, None, None), (0.50, -0.10, 90, None, None), (0.50, -0.20, 180, None, None), (1.0, -0.20, 300, None, None),
         (None, -0.10, 90, 0.20, 0.10), (None, -0.10, 180, 0.30, 0.15), (None, -0.20, 300, 0.30, 0.20), (None, None, 90, None, None),
         (0.15, None, 90, None, None), (0.30, None, 180, None, None)]
def ename(e): return f"tp{'-' if e[0] is None else int(e[0]*100)}/sl{'-' if e[1] is None else int(e[1]*100)}/h{e[2]}" + (f"/trail{int(e[4]*100)}@+{int(e[3]*100)}" if e[3] else "")

if __name__ == "__main__":
    import json
    trh = sorted(r["t"] for r in TR); mid = trh[len(trh) // 2]
    res = []
    for combo in itertools.product(*G.values()):
        v = dict(zip(G, combo)); f = rule(v)
        A = pick(TR, f)
        if len(A) < 30: continue
        for ex in EXITS:
            nets = [sim(r, TRP, ex) for r in A]; nets = [x for x in nets if x is not None]
            S = stats(nets); h1 = stats([sim(r, TRP, ex) for r in A if r["t"] < mid and sim(r, TRP, ex) is not None])
            h2 = stats([sim(r, TRP, ex) for r in A if r["t"] >= mid and sim(r, TRP, ex) is not None])
            res.append((v, ex, S, h1, h2))
    print("cells", len(res), "positive train", sum(1 for x in res if x[2]["sol"] > 0), "pos both halves + wo3", sum(1 for x in res if x[3]["sol"] > 0 and x[4]["sol"] > 0 and x[2]["wo3"] > 0))
    # per exit: the share of cells positive
    for ex in EXITS:
        R = [x for x in res if x[1] == ex]
        print(f"  {ename(ex):28s} cells {len(R):5d} pos {sum(x[2]['sol'] > 0 for x in R):5d} median avg {sorted(x[2]['avg'] for x in R)[len(R)//2]*100 if R else 0:+.1f}%")
    good = [x for x in res if x[3]["sol"] > 0 and x[4]["sol"] > 0 and x[2]["wo3"] > 0]
    good.sort(key=lambda x: -x[2]["wo3"])
    out = []
    print("\nTOP train picks (both train halves +, + without best 3) -> TEST")
    for v, ex, S, h1, h2 in good[:40]:
        B = pick(TE, rule(v)); nets = [x for x in (sim(r, TEP, ex) for r in B) if x is not None]; T = stats(nets)
        print(f"{json.dumps(v)} {ename(ex)}\n   TRAIN {fmt(S)} | TEST {fmt(T)}")
        out.append({"v": v, "ex": ex, "train": S, "test": T})
    json.dump(out, open(os.path.join(D, "picks.json"), "w"))
