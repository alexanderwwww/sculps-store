import pickle, math, statistics as S, collections
F = pickle.load(open("amm.pkl", "rb"))
def qest(prev, r):
    t, buy, sol, tok, px = r[:5]
    if sol < 0.05 or prev <= 0: return None
    if buy:
        g = px / prev
        if g <= 1.00001: return None
        return sol / (math.sqrt(g) - 1)
    g = prev / px
    if g <= 1.00001: return None
    s = math.sqrt(g); return sol * s / (s - 1)
rows = []  # per coin-file: median Q, median mc, n
for f in F:
    for m, L in f["amm"].items():
        qs = []; prev = None
        for r in L:
            if prev is not None and r[6] - prev[6] <= 1:  # consecutive prints within 1 slot: few missed trades in between
                q = qest(prev[4], r)
                if q: qs.append((q, r[4] * 1e9))
            prev = r
        if len(qs) >= 10:
            rows.append((S.median(q for q, _ in qs), S.median(mc for _, mc in qs), len(qs), sum(r[2] for r in L), f["file"]))
print("coins with >=10 depth reads:", len(rows))
B = [(0, 50), (50, 100), (100, 200), (200, 500), (500, 1e9)]
FEE = [(1000, 0.0165), (10000, 0.0115), (30000, 0.0092), (100000, 0.0056), (1e18, 0.0031)]
def fee(mc):
    for l, x in FEE:
        if mc < l: return x
print("pool SOL | coins | med cap SOL | impact 0.5 SOL round trip | pool fee rt | total GMGN (+1%/side +0.16% prio) | total Jupiter (+0.1%/side)")
for lo, hi in B:
    R = [r for r in rows if lo <= r[0] < hi]
    if not R: continue
    imp = [2 * (0.5 / r[0]) for r in R]; fe = [2 * fee(r[1]) for r in R]
    tg = [a + b + 0.02 + 0.0032 for a, b in zip(imp, fe)]; tj = [a + b + 0.002 for a, b in zip(imp, fe)]
    print(f"{lo:>4}-{hi if hi < 1e8 else 'inf'}  {len(R):5d}  {S.median(r[1] for r in R):8.0f}  {S.median(imp):.2%}  {S.median(fe):.2%}  {S.median(tg):.2%}  {S.median(tj):.2%}")
# check: Q vs sqrt(mc)
import random
xs = sorted(rows, key=lambda r: r[1]); print("Q/sqrt(mc) median:", S.median(r[0] / math.sqrt(r[1]) for r in rows))
pickle.dump(rows, open("depth.pkl", "wb"))
