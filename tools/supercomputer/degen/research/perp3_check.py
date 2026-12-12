#!/usr/bin/env python3
"""Stress checks on perp3_study strict passers (configs as picked on train): cost x2, coins positive on test, distinct test days,
BTC-regime blocks over the whole history (2-week blocks tagged by BTC change), month by month on test, neighbouring exits on test,
neighbouring hours (same move, same mode, picked exit), max open at once. Run: python3 perp3_check.py"""
import sys, os, json, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perp3_study as S
import perp_bt as B
coins = [c for c, _ in json.load(open(f"{S.M2}/coins.json"))]
kept, X, F = S.build(S.M2, coins); sp = S.Split(X); C60 = sp.cut(0.6)
rows = [r for r in json.load(open(S.OUT))["scan"]["rows"] if r["passed"]]
only = sys.argv[1:]
btc = np.array(S.load(S.M2, "BTC_1h"), float)
def btc_chg(a, b):
    k = (btc[:, 0] >= a) & (btc[:, 0] < b); c = btc[k, 4]; return c[-1] / c[0] - 1 if len(c) > 1 else 0
mon = lambda t: dt.datetime.fromtimestamp(t / 1000, B.ATH).strftime("%b")
for row in rows:
    h, sign, x, mode = row["hour_ath"], -1 if row["bar"] == "down" else 1, row["x"], row["mode"]
    tag = f"{h:02d}h_{row['bar']}{int(100*x)}_{mode}"
    if only and tag not in only: continue
    d = 1 if row["side"] == "short" else -1; cfg = (row["pick"]["tp"], row["pick"]["sl"], row["pick"]["hold"])
    e = S.entries(F, S.fam_mask(F, h, sign, x))
    def go(tp, sl, hd, cost=B.COST, e=e):
        o, hh, l, c, t, cf = X; ent, end, ret = e
        tk, xi, net = B.sim(o, hh, l, c, cf, ent.astype(np.int64), end.astype(np.int64), d, tp, sl, hd, cost)
        return t[ent[tk]], t[xi[tk]] + B.H, net[tk], F["coin"][ent[tk]]
    s0, x0, n0, c0 = go(*cfg); te = s0 >= C60
    s2, _, n2, _ = go(*cfg, cost=2 * B.COST); te2 = s2 >= C60
    print(f"\n== {tag} {row['side']} TP{cfg[0]} SL{cfg[1]} {cfg[2]}h | chance {row.get('chance_expected')}")
    print(f" test {te.sum()} {100*(n0[te]>0).mean():.0f}% ${100*n0[te].sum():+.0f} | cost x2 {100*(n2[te2]>0).mean():.0f}% ${100*n2[te2].sum():+.0f} "
          f"| test days {len(set((s0[te]//86400000).tolist()))} | whole {len(n0)} {100*(n0>0).mean():.0f}% ${100*n0.sum():+.0f}")
    pc = {kept[int(k)]: 100 * n0[te & (c0 == k)].sum() for k in np.unique(c0[te])}
    print(f" coins+ on test {sum(v > 0 for v in pc.values())}/{len(pc)}")
    blk = {"rising": [], "flat": [], "falling": []}; b = sp.T0
    while b < sp.T1:
        g = btc_chg(b, b + 14 * 86400000); m = (s0 >= b) & (s0 < b + 14 * 86400000)
        blk["rising" if g > 0.02 else "falling" if g < -0.02 else "flat"].append(n0[m]); b += 14 * 86400000
    print(" BTC blocks:", {k: (int(sum(len(z) for z in v)), round(100 * float(np.concatenate(v).sum()))) for k, v in blk.items() if v})
    print(" months (all):", {m: round(100 * float(n0[np.array([mon(z) for z in s0]) == m].sum())) for m in ("May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov")})
    nb = []
    for tp2 in S.TPS:
        for sl2 in S.SLS:
            for hd2 in S.HOLDS:
                if sum([tp2 != cfg[0], sl2 != cfg[1], hd2 != cfg[2]]) != 1: continue
                s_, _, n_, _ = go(tp2, sl2, hd2); m = s_ >= C60
                nb.append((round(100 * (n_[m] > 0).mean()), round(100 * n_[m].sum())))
    print(f" neighbour exits on test: {sum(v > 0 for _, v in nb)}/{len(nb)} positive, win {min(w for w,_ in nb)}-{max(w for w,_ in nb)}%")
    nh = []
    for h2 in ((h - 1) % 24, (h + 1) % 24):
        s_, _, n_, _ = go(*cfg, e=S.entries(F, S.fam_mask(F, h2, sign, x))); m = s_ >= C60
        nh.append((h2, int(m.sum()), round(100 * (n_[m] > 0).mean()) if m.sum() else 0, round(100 * n_[m].sum()), round(100 * n_.sum())))
    print(" neighbour hours (h, test n, win, test $, whole $):", nh)
    ev = sorted([(a, 1) for a in s0] + [(b_, -1) for b_ in x0]); cur = mx = 0
    for _, k in ev: cur += k; mx = max(mx, cur)
    print(f" max open at once {mx}")
