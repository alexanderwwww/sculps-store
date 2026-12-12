# Calibrate the candle fill model against the real tick tape: modeled entry (next bar open + 8/60 of its body) vs the first
# real trade price >= signal close + 8 s; modeled exit for stops vs the tape 9 s after the stop is touched.
import pickle, numpy as np, bt, strats
P = pickle.load(open("rec_P.pkl", "rb")); rows = []
orig = bt.sim
def spy(b, p, i, *a, **k):
    r = orig(b, p, i, *a, **k)
    if r and "ticks" in p and b is p:
        t, px = p["ticks"]; T = p["t"][i] + 60
        j = np.searchsorted(t, T + 8); j0 = np.searchsorted(t, T) - 1
        if j < len(t) and j0 >= 0:
            o1, c1 = b["o"][i + 1], b["c"][i + 1]; model = o1 + 8 / 60 * (c1 - o1)
            rows.append((px[j] / px[j0] - 1, model / b["c"][i] - 1))
    return r
strats.sim = spy
for p in P.values():
    strats.xsx(p, "jup", tf=1, trend="none", stopk=1.5, hold=60); strats.orb(p, "jup", K=1, R=3, hold=60, mode="burst", burst_x=5)
    strats.orb(p, "jup", K=3, R=3, hold=60, mode="migr"); strats.crt(p, "jup", tf=1, N=15)
a = np.array(rows); print("n", len(a), "real +8s drift mean %.2f%% med %.2f%% | model mean %.2f%% med %.2f%%" % (a[:, 0].mean() * 100, np.median(a[:, 0]) * 100, a[:, 1].mean() * 100, np.median(a[:, 1]) * 100))
