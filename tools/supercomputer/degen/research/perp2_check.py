#!/usr/bin/env python3
"""Stress checks on the perp2_study passers (frozen configs): cost x2, per-coin breadth, distinct days, BTC-regime blocks
(2-week blocks over the whole history, tagged by BTC change), neighbouring exits on test, and max coins open at once."""
import sys, os, json, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perp2_study as S
import perp_bt as B

PICKS = [("sessus16_follow1", 1, "-", (0.03, 0.08, 48)), ("sessutc0_fade2", -1, "-", (0.03, 0.04, 12)),
         ("sessutc0_follow1", -1, "btc", (0.02, 0.12, 24))]
coins, X, sets = S.build()
T0 = X[4].min() + 60 * B.H; T1 = X[4].max() + B.H; C60 = T0 + 0.6 * (T1 - T0)
btc = S.arr("BTC_1h")
def btc_chg(a, b):
    k = (btc[:, 0] >= a) & (btc[:, 0] < b); c = btc[k, 4]; return c[-1] / c[0] - 1 if len(c) > 1 else 0
day = lambda t: dt.datetime.fromtimestamp(t / 1000, B.ATH).strftime("%m-%d")
for name, d, filt, (tp, sl, hd) in PICKS:
    e = sets[(name, d, filt)]
    o, h, l, c, t, cf = X; ent, end, st, coin = e
    def go(tp, sl, hd, cost=B.COST):
        tk, xi, net = B.sim(o, h, l, c, cf, ent.astype(np.int64), end.astype(np.int64), d, tp, sl, hd, cost)
        return st[tk], t[xi[tk]] + B.H, net[tk], coin[tk]
    s0, x0, n0, c0 = go(tp, sl, hd); te = s0 >= C60
    s2, x2, n2, _ = go(tp, sl, hd, 2 * B.COST); te2 = s2 >= C60
    print(f"\n== {name} {'short' if d == 1 else 'long'} {filt} TP{tp} SL{sl} {hd}h")
    print(f" test: {te.sum()} trades {100*(n0[te]>0).mean():.0f}% win avg {100*n0[te].mean():+.2f}% net ${100*n0[te].sum():+.0f} | cost x2: "
          f"{100*(n2[te2]>0).mean():.0f}% ${100*n2[te2].sum():+.0f} | distinct days {len(set(map(day, s0[te])))}")
    pc = {coins[int(k)]: 100 * n0[te & (c0 == k)].sum() for k in np.unique(c0[te])}
    print(f" coins positive on test {sum(v > 0 for v in pc.values())}/{len(pc)}; top {sorted(pc.items(), key=lambda x: -x[1])[:3]}; worst {sorted(pc.items(), key=lambda x: x[1])[:3]}")
    # whole-history regime blocks
    rows = {"rising": [], "flat": [], "falling": []}
    b = T0
    while b < T1:
        g = btc_chg(b, b + 14 * 86400000); m = (s0 >= b) & (s0 < b + 14 * 86400000)
        rows["rising" if g > 0.02 else "falling" if g < -0.02 else "flat"].append(n0[m]); b += 14 * 86400000
    print(" regime (whole history):", {k: (int(sum(len(x) for x in v)), round(100 * float(np.mean(np.concatenate(v) > 0)) if v and sum(len(x) for x in v) else 0),
                                        round(100 * float(np.concatenate(v).sum()) if v else 0)) for k, v in rows.items()})
    # neighbours on test
    nb = []
    for tp2 in S.TPS:
        for sl2 in S.SLS:
            for hd2 in S.HOLDS:
                if sum([tp2 != tp, sl2 != sl, hd2 != hd]) != 1: continue
                s_, x_, n_, _ = go(tp2, sl2, hd2); m = s_ >= C60
                nb.append((tp2, sl2, hd2, int(m.sum()), round(100 * (n_[m] > 0).mean()), round(100 * n_[m].sum())))
    print(" neighbours on test (tp,sl,h,n,win,$):", nb)
    # overlap: max positions open at once (all coins)
    ev = sorted([(a, 1) for a in s0] + [(b_, -1) for b_ in x0]); cur = mx = 0
    for _, k in ev: cur += k; mx = max(mx, cur)
    print(f" max open at once {mx}; month by month test:",
          {m: (int((te & (np.array([dt.datetime.fromtimestamp(z/1000, B.ATH).strftime('%b') for z in s0]) == m)).sum()),
               round(100 * n0[te & (np.array([dt.datetime.fromtimestamp(z/1000, B.ATH).strftime('%b') for z in s0]) == m)].sum()))
           for m in ("Sep", "Oct", "Nov")})
