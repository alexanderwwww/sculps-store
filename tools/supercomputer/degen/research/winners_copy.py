# Plain copy-trading, out of sample (Alex 25 Nov: "copy the winners, gather a lot of them").
# The wallet list is built ONLY on training data; the copy is simulated ONLY on held-out data:
#   split A: train = tourney first half,  test = tourney second half
#   split B: train = rec1 (24 Nov, whole), test = rec2 (24 Nov, later) and the tourney (25 Nov), each by halves
# A wallet qualifies on training data with >= MIN_TRIPS closed round trips, net > 0 after 2% cost, net > 0 in both halves of the
# training window, and (variant "hold5") a median hold >= 5 s (a 1-2 s hold is a bot we cannot follow at 8 s).
# Signal "1w": a listed wallet opens a position on a coin. Signal "2w/N": a second listed wallet opens on the same coin within N s
# of another listed wallet's open. Fill: first price 8 s after the signal. Exit: our own TP / SL / time (see EXITS), filled at the
# first price 8 s later. 7% round-trip cost, 0.1 SOL, one position per coin at a time, gain capped at +100%.
#   python3 winners_copy.py TOUR.pkl REC1.pkl REC2.pkl
import sys, pickle
from collections import defaultdict
import numpy as np
import winners as W

MIN_TRIPS = {"half": 10, "full": 15}; DELAY = 8.0; COST = 0.07; CAP = 1.0
# Alex 25 Nov: the exits are OUR targets, whatever the copied wallet does: TP +10 / +15 / +20 %, a 15% stop, 300 s time limit
# (stop and time fixed before any test, not tuned). The wallet's own sell is NOT an exit (USE_THEIR_SELL False).
EXITS = {"tp10/sl15/300s": (0.10, 0.15, 300), "tp15/sl15/300s": (0.15, 0.15, 300), "tp20/sl15/300s": (0.20, 0.15, 300)}
USE_THEIR_SELL = False

def sub(d, t0, t1):
    A = d["T"]; m = (A[:, 0] >= t0) & (A[:, 0] < t1); return dict(d, T=A[m])

def qualify(d, min_trips, hold5):
    R, mid = W.trips(d); rows = W.wallet_table(d, R, mid, min_trips)
    return {r["wallet"] for r in rows if r["net_sol"] > 0 and r["h1_net"] > 0 and r["h2_net"] > 0 and (not hold5 or r["med_hold_s"] >= 5)}

def events(d, wallets):
    """Per coin: opens [(t, uid)] and first sells after each open {(uid, open_t): sell_t} of listed wallets."""
    ui = {u: i for i, u in enumerate(d["users"])}; L = {ui[w] for w in wallets if w in ui}
    pos = {}; opens = defaultdict(list); sells = {}
    for r in d["T"]:
        u = int(r[W.U_])
        if u not in L: continue
        key = (u, int(r[W.C_])); p = pos.get(key)
        if r[W.B_] == 1:
            if p is None: p = pos[key] = [0.0, 0.0, r[W.T_], False]; opens[key[1]].append((r[W.T_], u))
            p[0] += r[W.K_]; p[1] = max(p[1], p[0])
        elif p is not None:
            if not p[3]: sells[(u, key[1], p[2])] = r[W.T_]; p[3] = True
            p[0] -= r[W.K_]
            if p[0] <= 0.1 * p[1]: del pos[key]
    return opens, sells

def sim(v, t_sig, exit_t, tp, sl, tmax):
    i = int(np.searchsorted(v.t, t_sig + DELAY, side="left"))
    if i >= len(v.t) or v.t[i] > t_sig + DELAY + 60: return None
    te, pe = v.t[i], v.px[i]; trig = min(te + tmax, exit_t if exit_t else 1e18)
    for k in range(i + 1, len(v.t)):
        if v.t[k] >= trig: break
        r = v.px[k] / pe - 1
        if r >= tp or r <= -sl: trig = v.t[k]; break
    j = int(np.searchsorted(v.t, trig + DELAY, side="left")); px = v.px[min(j, len(v.t) - 1)]
    return te, trig + DELAY, min(px / pe - 1, CAP) - COST

def copy_test(d, wallets, mode, N, tp, sl, tmax):
    V = W.coin_views(d); opens, sells = events(d, wallets); out = []
    for c, L in opens.items():
        L.sort(); busy_until = -1e18
        for k, (t, u) in enumerate(L):
            if mode == "1w": trig = [(u, t)]
            else:
                prev = [(u2, t2) for (t2, u2) in L[:k] if u2 != u and t - t2 <= N]
                if not prev: continue
                trig = prev + [(u, t)]
            if t < busy_until: continue
            ex = [sells.get((uu, c, tt)) for uu, tt in trig]; ex = [x for x in ex if x]
            s = sim(V[c], t, min(ex) if (ex and USE_THEIR_SELL) else None, tp, sl, tmax)
            if s: out.append((t, s[2])); busy_until = s[1]
    return out

def line(L, mid):
    def f(X):
        if not X: return "n    0"
        n = np.array(X) * 0.1; return f"n {len(n):4d} win {np.mean(n > 0) * 100:3.0f}% avg {n.mean() * 1000:+6.2f} mSOL tot {n.sum():+6.2f}"
    return f"H1 {f([x[1] for x in L if x[0] < mid])} | H2 {f([x[1] for x in L if x[0] >= mid])}"

if __name__ == "__main__":
    tour, rec1, rec2 = (pickle.load(open(p, "rb")) for p in sys.argv[1:4])
    A = tour["T"]; tmid = (A[0, 0] + A[-1, 0]) / 2
    splits = [("A train tourney H1 -> test tourney H2", sub(tour, A[0, 0], tmid), "half", [("tourney H2", sub(tour, tmid, A[-1, 0] + 1))]),
              ("B train rec1 -> test rec2 + tourney", rec1, "full", [("rec2", rec2), ("tourney", tour)])]
    for name, train, kind, tests in splits:
        for hold5 in (True, False):
            Wl = qualify(train, MIN_TRIPS[kind], hold5)
            print(f"== {name} | wallets qualify ({'hold>=5s' if hold5 else 'any hold'}): {len(Wl)}", flush=True)
            for tname, td in tests:
                T = td["T"]; mid = (T[0, 0] + T[-1, 0]) / 2
                for ex, (tp, sl, tm) in EXITS.items():
                    for mode, N in (("1w", 0), ("2w", 30), ("2w", 60), ("2w", 120)):
                        L = copy_test(td, Wl, mode, N, tp, sl, tm)
                        print(f"  {tname:10s} {ex:27s} {mode}{'/' + str(N) + 's' if N else '    '} {line(L, mid)}", flush=True)
