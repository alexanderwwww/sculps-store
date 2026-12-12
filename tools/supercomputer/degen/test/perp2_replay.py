#!/usr/bin/env python3
"""Replay test for perp_paper.py's extra rules (26 Nov 2026): drives the runner's own poll() hour by hour over the cached
15m history (perps2 cache) with a mocked clock, API, journal and state, then compares its closed trades with perp_bt.sim
on the same entries (1h exits). Writes nothing outside a temp dir. Run: python3 test/perp2_replay.py"""
import os, sys, json, tempfile, time
import numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv.append("--quiet"); sys.path.insert(0, HERE)
import perp_paper as P
sys.path.insert(0, os.path.join(HERE, "research"))
import perp2_study as S
import perp_bt as B

tmp = tempfile.mkdtemp(); P.JOURNAL = f"{tmp}/j.jsonl"; P.STATE = f"{tmp}/s.json"
D15 = {c: S.arr(f"{c}_15m") for c in set(P.COINS) | {"BTC"}}
D1 = {"BTC": S.arr("BTC_1h")}
FUND = {c: np.array(S.PF.load(f"{c}_fund")) for c in P.COINS}
CLOCK = [0]
def candles(coin, iv, n_ms):
    a = D15[coin] if iv == "15m" else D1[coin]
    return a[(a[:, 0] >= CLOCK[0] - n_ms) & (a[:, 0] <= CLOCK[0])]           # bars opened by now (the live API serves the forming bar too)
def funding_sum(coin, t0, t1):
    f = FUND[coin]; return float(f[(f[:, 0] > t0) & (f[:, 0] <= t1), 1].sum())
P.candles = candles; P.funding_sum = funding_sum
P.time.time = lambda: CLOCK[0] / 1000                             # poll() reads the clock from time.time
start = int(max(D15[c][0, 0] for c in P.COINS)) + 3 * 86400000
end = int(min(D15[c][-1, 0] for c in P.COINS))
s = P.load_state(); t = (start // B.H + 1) * B.H + 120000            # 2 min after each hour, like a 5-min poll landing early
while t < end:
    CLOCK[0] = t; P.poll(s); P.save_state(s); t += B.H
rows = [json.loads(l) for l in open(P.JOURNAL)]
coins, X, sets = S.build()
for name, R in P.RULES2.items():
    side = 1 if R["side"] == "short" else -1
    paper = {(r["coin"], r["entry_athens"]): r for r in rows if r.get("rule") == name and r["ev"] == "close"}
    opens = [r for r in rows if r.get("rule") == name and r["ev"] == "open"]
    e = sets[(R["setup"], side, R["filt"])]
    o, h, l, c, tt, cf = X; ent, endi, st, co = e
    tk, xi, net = B.sim(o, h, l, c, cf, ent.astype(np.int64), endi.astype(np.int64), side, R["tp"], R["sl"], R["hold"], B.COST)
    bt = {}
    for k in np.nonzero(tk)[0]:
        et = int(tt[ent[k]]); xt = int(tt[xi[k]]) + B.H
        if et >= start and xt <= CLOCK[0] - B.H: bt[(coins[int(co[k])], P.athens(et))] = net[k]
    both = set(paper) & set(bt)
    diff = max((abs(paper[k]["net_pct"] / 100 - bt[k]) for k in both), default=0)
    pn = np.array([paper[k]["net_pct"] for k in paper]) / 100
    print(f"{name}: paper opens {len(opens)} closes {len(paper)} | backtest trades in window {len(bt)} | matched {len(both)} | "
          f"max |net diff| {100*diff:.4f}% | paper win {100*(pn>0).mean() if len(pn) else 0:.0f}% net ${100*pn.sum():+.2f}")
    only_p = sorted(set(paper) - set(bt)); only_b = sorted(set(bt) - set(paper))
    if only_p or only_b: print("  only paper:", only_p[:8], " only backtest:", only_b[:8])
