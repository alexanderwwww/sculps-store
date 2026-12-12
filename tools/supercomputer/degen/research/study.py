import pickle, sys, json, numpy as np, pandas as pd
R = pd.DataFrame(pickle.load(open(sys.argv[1], "rb"))); R["net"] = R.net.clip(upper=1.0)
R = R.sort_values("t").reset_index(drop=True)
t0, t1 = R.t.min(), R.t.max(); mid = (t0 + t1) / 2; R["h"] = np.where(R.t < mid, 1, 2); HRS = (t1 - t0) / 3600 / 2
def take(D, hold=100, global1=True):
    """Signals -> trades: one coin at a time, no re-entry into a coin that lost, (optionally) one position at a time overall."""
    busy_until = 0; coin_until = {}; lost = set(); keep = []
    for i, r in D.iterrows():
        if r.mint in lost or r.t < coin_until.get(r.mint, 0) or (global1 and r.t < busy_until): continue
        keep.append(i); coin_until[r.mint] = r.t + hold; busy_until = r.t + hold
        if r.net < 0: lost.add(r.mint)
    return D.loc[keep]
def rep(D, name, global1=True):
    out = []
    for h in (1, 2):
        X = take(D[D.h == h], global1=global1)
        out.append(f"h{h}: n {len(X):4d} win {(X.net > 0).mean() if len(X) else 0:4.0%} avg {X.net.mean() if len(X) else 0:+6.1%} ({len(X) / HRS:4.1f}/h)")
    print(f"{name:52} " + " | ".join(out))
veto = R.dev_sold | R.whale_dump
print(f"hours {2 * HRS:.2f}, dip moments {len(R)}, certain-rug vetoes (dev sold / whale dump) {veto.mean():.0%} of moments")
for lab, M in (("ALL caps 3K-300K", R), ("LIVE caps 20K-100K", R[(R.mc_usd >= 20000) & (R.mc_usd <= 100000)])):
    print(f"\n=== {lab} (net after 5% cost, live exits; trades = one at a time overall) ===")
    M = M[~(M.dev_sold | M.whale_dump)]
    rep(M, "every dip moment (>=5% under 5m high after >=15% pump)")
    rep(M[(M.from_hi5 <= -0.08) & (M.from_hi5 >= -0.45) & (M.pump >= 0.25) & (M.buy_share60 >= 0.5) & (M.green15 == True)], "live-like: 8-45% dip, move>=25%, buyers ahead 60s, green 15s")
    rep(M[(M.from_hi5 <= -0.20) & (M.dip_age >= 30) & (M.net15 < 0) & (M.dip_rate_vs_pump < 0.6)], "R1 KOL dip: >=20% under, dip>=30s, sellers last 15s, quiet dip")
    rep(M[(M.from_hi5 <= -0.20) & (M.from_hi5 >= -0.45) & (M.green15 == False) & (M.ret300 < 0)], "R2 red-candle deep: 20-45% under, red 15s, 5m down")
    rep(M[(M.n_dips >= 2) & (M.from_hi5 <= -0.10) & (M.higher_low == True) & (M.wick15 >= 0.25)], "R3 2nd+ dip, higher low, wick rejection >=25%")
    # gate proxies, coins seen from creation only
    E = M[M.exact_holders == True]
    g = (E.top10_pct > 30) | (E.dev_pct > 5) | (E.early_pct > 10) | (E.holders < 60)
    for nm, G in (("gate refuses (top10>30|dev>5|snipers>10|holders<60)", E[g]), ("gate allows", E[~g])):
        rep(G, nm)
    for nm, cond in (("  top10>30", E.top10_pct > 30), ("  dev>5", E.dev_pct > 5), ("  snipers/early>10", E.early_pct > 10), ("  holders<60", E.holders < 60)):
        print(f"{nm:20} refuses {cond.mean():4.0%} of moments; refused avg {E[cond].net.mean():+.1%} vs kept {E[~cond].net.mean():+.1%} | h1 {E[cond & (E.h==1)].net.mean():+.1%}/{E[~cond & (E.h==1)].net.mean():+.1%} h2 {E[cond & (E.h==2)].net.mean():+.1%}/{E[~cond & (E.h==2)].net.mean():+.1%}")
R.to_pickle("R.pkl")
