# Out-of-sample copy test of the proven wallets: single copy (first proven buy per coin) and clusters (k proven wallets' first buys
# within N s), exits mirror / TP-SL / trail, optional age >= 60 s and no-mayhem filters.   python3 run.py SCRATCH SPLIT [END]
import sys, json, itertools, numpy as np, pandas as pd
import wallets as WL, sim as SM
S = sys.argv[1]; SPLIT = float(sys.argv[2]); END = float(sys.argv[3]) if len(sys.argv) > 3 else 2e9; TLO = float(sys.argv[4]) if len(sys.argv) > 4 else 0
D = pd.read_pickle(S + "/trades.pkl"); C = pd.read_pickle(S + "/creates.pkl")
W, _ = WL.proven(D, C, TLO, SPLIT)
PW = set(W[W.proven].index); print("proven", len(PW), file=sys.stderr)
T = D[(D.t >= SPLIT - 3600) & (D.t < END + 4 * 3600)]
CO = SM.Coins(T)
born = C.set_index("mint").t.to_dict(); first = T.groupby("mint").t.min().to_dict()
B = T[(T.buy == 1) & (T.t >= SPLIT) & (T.t < END) & T.user.isin(PW) & (T.user != T.creator)]
fb = B.sort_values("t").drop_duplicates(["user", "mint"])  # each proven wallet's first buy per coin
sells = T[(T.buy == 0) & T.user.isin(PW)].groupby(["user", "mint"]).t.apply(np.array).to_dict()
def first_sell(u, m, after):
    a = sells.get((u, m));
    if a is None: return None
    a = a[a > after]; return float(a.min()) if len(a) else None
EX = {"mirror": {"hold": 3 * 3600, "mir": 1}, "mirror_sl20": {"sl": -0.2, "hold": 3 * 3600, "mir": 1},
      "tp10_sl5": {"tp": .10, "sl": -.05, "hold": 600}, "tp15_sl5": {"tp": .15, "sl": -.05, "hold": 600}, "tp20_sl5": {"tp": .20, "sl": -.05, "hold": 600},
      "tp15_nosl": {"tp": .15, "hold": 1800}, "trail10_arm10": {"trail": .10, "trail_arm": .10, "sl": -.15, "hold": 1800},
      "trail20": {"trail": .20, "hold": 3 * 3600}}
def age_ok(m, t, a): b = born.get(m, first.get(m)); return a == 0 or (b is not None and t - b >= a)
out = []
def run(sig, label):  # sig: list of (t, mint, wallet)
    for a, nm in itertools.product([0, 60], [0, 1]):
        for xn, ex in EX.items():
            R = []
            for t, m, u in sig:
                if not age_ok(m, t, a): continue
                i = np.searchsorted(CO.c[m][0], t) if m in CO.c else None
                if i is None or i >= len(CO.c[m][0]): continue
                if nm and CO.c[m][5][min(i, len(CO.c[m][0]) - 1)]: continue
                mt = first_sell(u, m, t) if ex.get("mir") else None
                r = SM.trade(CO, m, t, ex, mt, END)
                if r: R.append(r)
            s = SM.summ(R, f"{label} age{a} {'nomay' if nm else 'all'} {xn}"); out.append(s)
# single copy: first proven buy on each coin
single = fb.drop_duplicates("mint")
run(list(zip(single.t, single.mint, single.user)), "single")
for k, N in itertools.product([2, 3], [30, 60, 300]):
    sig = []
    for m, g in fb.groupby("mint"):
        tt = g.t.values; uu = g.user.values
        for i in range(k - 1, len(tt)):
            if tt[i] - tt[i - k + 1] <= N: sig.append((tt[i], m, uu[i])); break
    run(sig, f"k{k}_N{N}")
pd.DataFrame(out).to_csv(S + f"/res_{int(SPLIT)}.csv", index=False)
df = pd.DataFrame(out); print(df.sort_values("net_sol", ascending=False).head(25).to_string())
print("cells n>=30:", (df.n >= 30).sum(), "positive:", ((df.n >= 30) & (df.net_sol > 0)).sum(), "pos wo best3:", ((df.n >= 30) & (df.net_wo_best3 > 0)).sum(),
      ">=60% win & pos:", ((df.n >= 30) & (df.net_sol > 0) & (df.win >= 0.6)).sum())
