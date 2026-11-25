# drop coin-windows with a 2.7x+ jump in one print, a 3,000+ SOL print, or a cap over 5e7 SOL (multi-pool / non-SOL quote garbage) -> bad.pkl
import pickle, math
F = pickle.load(open("amm.pkl", "rb")); X = pickle.load(open("feat.pkl", "rb")); bad = set()
for (fi, m), f in X.items():
    L = F[fi]["amm"][m]
    if any(abs(math.log(b[4] / a[4])) > 1.0 for a, b in zip(L, L[1:])) or max(r[2] for r in L) > 3000 or max(r[4] for r in L) * 1e9 > 5e7: bad.add((fi, m))
pickle.dump(bad, open("bad.pkl", "wb")); print(len(bad), "dropped")
