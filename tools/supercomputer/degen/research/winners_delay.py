# How much of the winners' edge survives our delay. (a) Copy their exact round trips: buy at the first price `d` s after their
# buy, sell at the first price `d` s after their sell, 7% cost. (b) The candidate rules with the same exits at delay d.
#   python3 winners_delay.py WINNERS.txt TRIPS.json REC.pkl [TRIPS.json REC.pkl ...]
import sys, json, pickle
import numpy as np
import winners as W, winners_rules as R

def px_at(v, t):
    i = int(np.searchsorted(v.t, t, side="left")); return v.px[min(i, len(v.t) - 1)]

if __name__ == "__main__":
    win = set(open(sys.argv[1]).read().split()); ex = {"R4_bot+fresh+crowd": (0.6, 0.25, 120), "bot_tourney_dip": (0.6, 0.15, 120), "R1_fresh_pullback": (0.6, 0.15, 60)}
    for tripsf, rec in zip(sys.argv[2::2], sys.argv[3::2]):
        d = pickle.load(open(rec, "rb")); J = json.load(open(tripsf)); V = W.coin_views(d)
        uidx = {u: i for i, u in enumerate(d["users"])}; wu = {uidx[w] for w in win if w in uidx}
        T = [x for x in J["trips"] if int(x[0]) in wu]
        own = [x[5] / x[4] - 1 - 0.02 for x in T if x[4] > 0]
        print("==", rec.split("/")[-1], "winner round trips", len(T), "their own avg net %.1f%%, median %.1f%%" % (np.mean(own) * 100, np.median(own) * 100))
        for dl in (0, 1, 2, 4, 8):
            r = [min(px_at(V[int(c)], ts + dl) / px_at(V[int(c)], tb + dl) - 1, R.CAP) - 0.07 for (u, c, tb, ts, b, s, nb, ns) in T]
            print(f"  copy their trips at +{dl} s (7% cost): avg {np.mean(r) * 100:+.1f}%  median {np.median(r) * 100:+.1f}%  win {np.mean(np.array(r) > 0) * 100:.0f}%")
        for name, (tp, sl, tm) in ex.items():
            sg = R.signals(V, R.RULES[name]); line = []
            for dl in (0, 2, 4, 8):
                rr = [W.sim(V[c], t, tp, sl, tm, delay=dl) for c, t in sg]; rr = [min(x["ret"], R.CAP) - 0.07 for x in rr if x]
                line.append(f"+{dl}s avg {np.mean(rr) * 100:+.1f}% (n {len(rr)})")
            print(f"  {name:22s} " + " | ".join(line), flush=True)
