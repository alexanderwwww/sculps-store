# KOL round trips (372 kolscan wallets) with deep chart features at their entry; winners vs losers; also every wallet's
# round trips (all traders) for a large sample.   python3 kols_deep.py rec.pkl out.json
import json, pickle, sys, statistics as st, numpy as np
from feat import features, simulate
D = pickle.load(open(sys.argv[1], "rb")); coins = D["coins"]; users = D["users"]; born = D["born"]
sol_usd = D["sol"][-1][1] if D["sol"] else 140
kols = json.load(open("/home/user/sculps-store/tools/supercomputer/degen/kols.json"))["wallets"]
kid = {i for i, u in users.items() if u in kols}
trips = []
for m, A in coins.items():
    op = {}
    for r in A:
        u = r[6]
        if u not in kid: continue
        p = op.get(u)
        if r[1] == 1:
            if p is None: p = op[u] = {"mint": m, "kol": kols[users[u]], "t0": r[0], "px0": r[4], "buy": 0, "sell": 0, "tok": 0, "max": 0}
            p["buy"] += r[2]; p["tok"] += r[3]; p["max"] = max(p["max"], p["tok"])
        elif p:
            p["sell"] += r[2]; p["tok"] -= r[3]
            if p["tok"] <= 0.02 * p["max"]:
                p["t1"] = r[0]; p["pnl"] = p["sell"] / p["buy"] - 1 if p["buy"] else 0; trips.append(op.pop(u))
for p in trips:
    A = coins[p["mint"]]; f = features(A, p["t0"], born.get(p["mint"]), sol_usd); p["f"] = f
    s = simulate(A, p["t0"]); p["ours"] = s["net"] if s else None  # what OUR exit would have made on their entry (+4 s, 5% cost)
T = [p for p in trips if p["f"]]
W = [p for p in T if p["pnl"] > 0]; L = [p for p in T if p["pnl"] <= 0]
keys = [k for k in T[0]["f"] if k not in ("px",)]
def med(L, k):
    xs = [float(p["f"][k]) for p in L if p["f"].get(k) is not None]
    return round(st.median(xs), 4) if xs else None
rows = {k: (med(W, k), med(L, k)) for k in keys}
ours = [p["ours"] for p in T if p["ours"] is not None]
print(f"KOL trips {len(trips)}, with features {len(T)}: win {len(W)} lose {len(L)}; our exit on their entries: n {len(ours)} win {sum(x > 0 for x in ours) / max(len(ours), 1):.0%} avg {np.mean(ours):+.2%}")
print(f"{'feature':20} {'winners':>10} {'losers':>10}")
for k, (a, b) in rows.items(): print(f"{k:20} {a!s:>10} {b!s:>10}")
json.dump({"n": len(T), "medians": rows, "trips": [{k: v for k, v in p.items()} for p in T]}, open(sys.argv[2], "w"), default=float)
