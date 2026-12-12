# Exits study 25 Nov, step 3: one exit family at a time on top of each entry's own TP, picked on the TUNE periods only, then the
# best few combined; the TEST periods are printed beside it but never used to pick.
#   python3 exits25_grid.py SYSTEM TUNE(comma) TEST(comma)
import itertools, sys
from exits25_sim import load, sim, stats
SYS, TUNE, TEST = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(",")
CUT, M_END = 1795599540, 1795604573  # 25 Nov 09:39 UTC: the smart-wallet list was built on data before this; rec-1125-0838 ends 11:02 UTC
def relabel(c):  # rec-1125-0838 (M) covers 08:38-11:02 UTC whole; the tournament-2 feed (C) counts only after M ends (no double signals)
    if c["period"] == "C" and c["t_sig"] <= M_END: return None
    c["period"] = "early" if c["t_sig"] < CUT else "late"; return c
C = [c for c in (relabel(x) for x in load(["R1", "R2", "A", "M", "C"])) if c and c["sys"] == SYS
     and not (c["end"] and c["end"][2] == "feed end" and c["end"][0] - c["t_sig"] < 1900)]  # cut off by the end of a recording
TU = [c for c in C if c["period"] in TUNE]; TE = [c for c in C if c["period"] in TEST]
BASE = {"crowd_dip": {"tp": .15, "hold": 1800}, "smart_pb": {"tp": .15, "sl": -.5, "hold": 600}}[SYS]

def ev(P, S): return [sim(c, P) for c in S]
def score(s): return s["avg"] if s["win"] >= 0.65 else s["avg"] - 1  # the goal: >= 65-70% wins, then the most net
def line(nm, P):
    a, b = stats(ev(P, TU), .06), stats(ev(P, TE), .06); b3 = stats(ev(P, TE), .03)
    return (score(a), f"{nm:55} TUNE n{a['n']:3} {a['win']:.0%} {a['avg']:+.1%} lossavg {a['avg_loss']:+.0%} | TEST n{b['n']:3} {b['win']:.0%} {b['avg']:+.1%} (3%: {b3['avg']:+.1%}) lossavg {b['avg_loss']:+.0%} worst {b['worst']:+.0%}", P)

FAM = {
    "tp":     [{"tp": x} for x in (.08, .10, .12, .15, .20, .25)],
    "sl":     [{"sl": x} for x in (-.15, -.20, -.25, -.30, -.40)],
    "hold":   [{"hold": x} for x in (60, 120, 180, 300, 600, 900)],
    "flow":   [{"flow": (W, X, mh)} for W in (15, 30) for X in (0.5, 1, 2, 4, 8) for mh in (0, 20, 60)],
    "top":    [{"top": (k, f)} for k in (1, 3, 10) for f in (0.1, 0.3, 0.6)],
    "smart":  [{"smart_sell": x} for x in (0.1, 0.5, 2)],
    "dev":    [{"dev_sell": True}],
    "hstall": [{"hstall": (W, g, mh)} for W in (30, 60) for g in (-3, 0, 2) for mh in (20, 60, 120)],
    "low":    [{"low": b} for b in (0, .03, .08, .15)] + [{"low": b, "low_mh": 30} for b in (0, .05)],
    "vstop":  [{"vstop": (W, V, mh)} for W in (30, 60) for V in (1, 3, 6) for mh in (30, 60, 120)],
    "uw":     [{"uw": (T, x)} for T in (20, 30, 45, 60, 90, 120, 180, 300) for x in (-.10, -.05, 0, .05)],
    "be":     [{"be": (a, l)} for a in (.05, .08, .10) for l in (-.02, 0, .02)],
    "trail":  [{"trail": (a, f)} for a in (.05, .08) for f in (.06, .10)],
    "half":   [{"half": h, "tp": 9, "tp2": t2, "rest_trail": rt, "sl": s} for h in (.08, .10, .15) for t2 in (.25, .40) for rt in (.10, .2) for s in (-.2, -.3)],
    "confirm": [{"confirm": (cd, d, w, fw)} for cd in (0, 5, 10) for d in (-.05, 0, .03) for w in (20, 60) for fw in (0, 15)],
}
if __name__ == "__main__":
    print(line("BASELINE " + str(BASE), BASE)[1])
    best = {}
    for fam, L in FAM.items():
        R = sorted((line(f"{fam} {P}", {**BASE, **P}) + (P,) for P in L), key=lambda x: -x[0])
        print(f"--- {fam}: best 3 on TUNE")
        for r in R[:3]: print(r[1])
        best[fam] = R[0]
    # combine: the families whose best beat the baseline on TUNE, two and three at a time
    b0 = line("", BASE)[0]
    good = sorted([f for f in best if best[f][0] > b0], key=lambda f: -best[f][0])[:7]
    print("--- combos of", good)
    R = []
    for k in (2, 3):
        for fs in itertools.combinations(good, k):
            P = dict(BASE)
            for f in fs: P.update({kk: vv for kk, vv in best[f][2].items() if kk not in BASE or kk in best[f][3]})
            R.append(line("+".join(fs), P))
    for r in sorted(R, key=lambda x: -x[0])[:10]: print(r[1], r[2])
