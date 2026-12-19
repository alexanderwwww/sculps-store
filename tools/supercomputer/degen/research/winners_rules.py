# Candidate entry rules taken from the winners' buy-time chart (winners_feats.py), scanned over every trade of a recording and
# simulated honestly (winners.sim: entry at the first price 8 s after the signal, TP/SL/time exit with 8 s delay, 7% cost, 0.1 SOL).
#   python3 winners_rules.py grid REC.pkl            exits grid on the FIRST HALF only (the one place anything is tuned)
#   python3 winners_rules.py test REC.pkl [REC.pkl]  fixed rules + fixed exits, every half of every recording
import sys, pickle, itertools
from collections import deque
import numpy as np
import winners as W

def r_bot(f):     # engine.py tourney_dip base filter (for comparison)
    return f["age_seen"] >= 60 and f["mc"] >= 42 and -0.30 <= f["dd5"] <= -0.15 and f["net60"] > 0 and f["buy60"] + f["sell60"] >= 2
def r_fresh(f):   # R1, the winners' median picture: young coin, ran ~50% off its 5-min low, first pullback 10-25% within 30 s of
                  # the high, heavy two-way flow from many wallets, no single wallet doing the buying
    age = f["age"] if np.isfinite(f["age"]) else f["age_seen"]
    return (60 <= age <= 600 and 50 <= f["mc"] <= 250 and -0.25 <= f["dd5"] <= -0.10 and f["s_since_hi5"] <= 30 and f["up_lo5"] >= 0.30
            and f["buy60"] >= 12 and f["ubuy60"] >= 20 and (f["top_buyer_share300"] or 1) <= 0.2)
def r_fresh_hl(f):  # R2 = R1 + the last closed 15 s candle green (buyers already lifting it)
    return r_fresh(f) and f["last_green"]
def r_flow(f):    # R3, flow only: big 5-min net inflow, many buyers, mid-range (not at the top, not a dump)
    age = f["age"] if np.isfinite(f["age"]) else f["age_seen"]
    return (60 <= age <= 900 and f["mc"] >= 50 and f["net300"] >= 8 and f["ubuy60"] >= 25 and 0.4 <= f["pos5"] <= 0.8 and f["dd5"] <= -0.08
            and (f["top_buyer_share300"] or 1) <= 0.2)
def r_bot_plus(f):  # R4 = our bot's dip + the winners' two biggest differences: fresh high (<= 30 s ago) and 20+ buyers in 60 s
    return r_bot(f) and f["s_since_hi5"] <= 30 and f["ubuy60"] >= 20
def r_aru4(f):     # R5, the style of the biggest winner (ARu4n5, +111 / +271 / +77 SOL in the three recordings): an older, bigger coin
                  # (mc 200-600 SOL, 2+ min), a shallow dip (5-12% under the 5-min high) in the middle of its range, spread-out holders
    age = f["age"] if np.isfinite(f["age"]) else f["age_seen"]
    return (age >= 120 and 200 <= f["mc"] <= 600 and -0.12 <= f["dd5"] <= -0.05 and 0.3 <= f["pos5"] <= 0.7 and f["top10"] <= 0.12
            and f["ubuy60"] >= 10)
RULES = {"bot_tourney_dip": r_bot, "R1_fresh_pullback": r_fresh, "R2_fresh_pullback_green": r_fresh_hl, "R3_flow": r_flow, "R4_bot+fresh+crowd": r_bot_plus, "R5_aru4_style": r_aru4}

def signals(V, rule, cool=300):
    """Every trade is a moment; cheap gate (mc >= 40 and >= 8% under the 5-min high via a running max) before the full features."""
    out = []
    for c, v in V.items():
        dq = deque(); last = -1e18
        for k in range(len(v.t)):
            t = v.t[k]
            while dq and v.px[dq[-1]] <= v.px[k]: dq.pop()
            dq.append(k)
            while v.t[dq[0]] < t - 300: dq.popleft()
            if t - last < cool or v.mc[k] < 40 or v.px[k] / v.px[dq[0]] - 1 > -0.08: continue
            f = W.feat_at(v, t + 1e-6)
            if f and rule is r_aru4: f["top10"] = W.holders_top10(v, [t + 1e-6])[0]
            if f and rule(f): out.append((c, t + 1e-6)); last = t
    return out

def run(V, sigs, tp, sl, tmax, mid):
    res = []
    for c, t in sigs:
        s = W.sim(V[c], t, tp, sl, tmax)
        if s: res.append((t < mid, s["net"], s["ret"]))
    return res

CAP = 1.0  # a simulated trade's gain is capped at +100%: a few coins jump 10-600,000x between two recorded prices (rec2 6uE71C:
           # 9e-7 -> 0.50 SOL/token; rec1 GNd4M5 x16 in 15 s mixing curve and PumpSwap prices). Capped count is printed.
def summ(L):
    if not L: return "n    0"
    r = np.array([x[2] for x in L]); nc = int((r > CAP).sum()); n = 0.1 * (np.minimum(r, CAP) - 0.07)
    tot_x = n.sum() - n.max()
    return (f"n {len(n):4d} win {np.mean(n > 0) * 100:3.0f}% avg {np.mean(n) * 1000:+6.2f} med {np.median(n) * 1000:+6.2f} mSOL "
            f"tot {n.sum():+6.3f} (w/o best {tot_x:+6.3f}) SOL" + (f" capped {nc}" if nc else ""))

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "grid":
        d = pickle.load(open(sys.argv[2], "rb")); V = W.coin_views(d); A = d["T"]; mid = (A[0, 0] + A[-1, 0]) / 2
        for name, rule in RULES.items():
            sg = [x for x in signals(V, rule) if x[1] < mid]; best = []
            for tp, sl, tmax in itertools.product((0.15, 0.25, 0.4, 0.6), (0.10, 0.15, 0.25, 0.40), (30, 60, 120, 300)):
                r = run(V, sg, tp, sl, tmax, mid)
                if len(r) >= 15: best.append((np.mean([x[1] for x in r]), tp, sl, tmax, len(r)))
            best.sort(reverse=True)
            print(name, "signals H1", len(sg), "top exits (avg mSOL, tp, sl, tmax, n):", [(round(b[0] * 1000, 2),) + b[1:] for b in best[:4]], flush=True)
    if cmd == "test":
        EX = {k: tuple(map(float, v.split(","))) for k, v in (a.split("=") for a in sys.argv[2].split(";"))}
        for rec in sys.argv[3:]:
            d = pickle.load(open(rec, "rb")); V = W.coin_views(d); A = d["T"]; mid = (A[0, 0] + A[-1, 0]) / 2
            print("==", rec.split("/")[-1], "%.2f h" % ((A[-1, 0] - A[0, 0]) / 3600), flush=True)
            for name, rule in RULES.items():
                tp, sl, tmax = EX.get(name, EX.get("default"))
                r = run(V, signals(V, rule), tp, sl, tmax, mid)
                print(f"  {name:26s} tp {tp:.2f} sl {sl:.2f} t {tmax:4.0f} | H1 {summ([x for x in r if x[0]])} | H2 {summ([x for x in r if not x[0]])} | all {summ(r)}", flush=True)
