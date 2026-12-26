# Robustness for proven_copy: stricter wallet lists, slow (copyable) wallets only, buy size, two folds, and the lag/cost diagnostic
# (lag 0 s / cost 0 shows whether ANY edge exists before our delay and fees).   python3 robust.py SCRATCH
import sys, itertools, numpy as np, pandas as pd
import wallets as WL, sim as SM
S = sys.argv[1]
D = pd.read_pickle(S + "/trades.pkl"); C = pd.read_pickle(S + "/creates.pkl")
born = C.set_index("mint").t.to_dict()
FOLDS = [("A train<25Nov14:03Z test to end", 0, 1795615000, 2e9), ("B train<25Nov08:38Z test 08:38-14:03Z", 0, 1795595900, 1795615000)]
EX = {"mirror": {"hold": 10800, "mir": 1}, "tp15_sl5": {"tp": .15, "sl": -.05, "hold": 600}, "tp15_nosl": {"tp": .15, "hold": 1800}, "tp10_sl20": {"tp": .10, "sl": -.20, "hold": 900}}
for fname, lo, split, end in FOLDS:
    W, _ = WL.proven(D, C, lo, split)
    T = D[(D.t >= split - 3600) & (D.t < min(end, 2e9) + 14400)]; CO = SM.Coins(T)
    first = T.groupby("mint").t.min().to_dict()
    sells = T[T.buy == 0].groupby(["user", "mint"]).t.apply(np.array).to_dict()
    LISTS = {"base": W.proven, "strict n15 w70": W.proven & (W.n >= 15) & (W.wins >= .7),
             "slow hold>=120s": W.proven & (W.hold >= 120), "big bsol>=0.5": W.proven & (W.bsol >= 0.5),
             "loose n5 w60": (~W.bot) & (W.n >= 5) & (W.wins >= .6) & (W.net > 0)}
    for ln, mask in LISTS.items():
        PW = set(W[mask].index)
        B = T[(T.buy == 1) & (T.t >= split) & (T.t < end) & T.user.isin(PW) & (T.user != T.creator)].sort_values("t").drop_duplicates(["user", "mint"])
        sigs = {"single": [(r.t, r.mint, r.user) for r in B.drop_duplicates("mint").itertuples()]}
        for k, N in [(2, 60), (2, 300), (3, 300)]:
            L = []
            for m, g in B.groupby("mint"):
                tt = g.t.values; uu = g.user.values
                for i in range(k - 1, len(tt)):
                    if tt[i] - tt[i - k + 1] <= N: L.append((tt[i], m, uu[i])); break
            sigs[f"k{k}N{N}"] = L
        for sn, sig in sigs.items():
            for (lag, zero), (xn, ex) in itertools.product([(9, 0), (0, 1)], EX.items()):
                SM.LAG = lag; R = []
                for t, m, u in sig:
                    if m not in CO.c: continue
                    b = born.get(m, first.get(m))
                    if b is None or t - b < 60: continue
                    i = min(np.searchsorted(CO.c[m][0], t), len(CO.c[m][0]) - 1)
                    if CO.c[m][5][i]: continue  # mayhem: untradeable impact at 0.5 SOL
                    mt = None
                    if ex.get("mir"):
                        a = sells.get((u, m)); a = a[a > t] if a is not None else []
                        mt = float(a.min()) if len(a) else None
                    r = SM.trade(CO, m, t, ex, mt, end)
                    if r:
                        if zero: r["pnl"] = r["gross"] * SM.SIZE
                        R.append(r)
                s = SM.summ(R)
                if s["n"] >= 10: print(f"{fname[:1]} {ln:16s} {sn:7s} {'lag9 cost' if not zero else 'lag0 GROSS'} {xn:10s} n{s['n']:4d} win {s['win']:.2f} avg {s['avg_pct']:7.2f}% net {s['net_sol']:8.3f} wo3 {s['net_wo_best3']:8.3f} h {s['h1']:.2f}/{s['h2']:.2f}", flush=True)
    SM.LAG = 9
