import pickle, sys, os
from strats import *
P = pickle.load(open("rec_P.pkl", "rb")) if os.environ.get("SRC") == "rec" else load(10)
V = [dict(K=1, R=1.5, hold=60, mode_entry="dir"), dict(K=1, R=3, hold=60, mode_entry="dir"), dict(K=1, R=3, hold=60, mode_entry="brk"),
     dict(K=3, R=3, hold=60, mode_entry="dir"), dict(K=3, R=1.5, hold=60, mode_entry="dir"), dict(K=1, R=10, hold=60, mode_entry="dir")]
for v in V:
    for col in ("gmgn", "jup"):
        tr = sorted([r for p in P.values() for r in orb(p, col, mode="migr", **v)], key=lambda r: r[3])
        if not tr: print(v, "none"); continue
        h = len(tr) // 2; out = []
        for part in (tr[:h], tr[h:]):
            x = np.array([r[0] for r in part]); s = np.sort(x)
            out.append("n %d mean %+.1f%% med %+.1f%% win %.0f%% no-top3 %+.1f%%" % (len(x), x.mean() * 100, np.median(x) * 100, (x > 0).mean() * 100, s[:-3].mean() * 100 if len(s) > 3 else np.nan))
        print(v["K"], v["R"], v["mode_entry"], col, " | ".join(out))
