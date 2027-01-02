import sys, itertools, json
from strats import *
P = pickle.load(open("rec_P.pkl", "rb")) if os.environ.get("SRC") == "rec" else load(int(os.environ.get("MINBARS", "10")))
allt = np.concatenate([p["t"] for p in P.values()]); T0, T1 = allt.min(), allt.max(); WH = float(os.environ.get("WINDOW_H", "0"))
if WH: T0 = T1 - WH * 3600  # one dense window: every coin's trades inside it, split at its midpoint
MID = (T0 + T1) / 2 if WH else float(np.median(np.concatenate([p["t"][p["v"] > 1000] for p in P.values()])))  # equal data in both halves (most coins are hours old, a few are days old)
days = (T1 - T0) / 86400
print(f"pools {len(P)}  span {days:.2f} d  POOL_FEE {POOL_FEE}", flush=True)
def stats(tr):
    if not tr: return dict(n=0)
    x = np.array([r[0] for r in tr]); s = np.sort(x)
    # one coin at a time
    q = sorted(tr, key=lambda r: r[3]); busy = 0; k = 0
    for r in q:
        if r[3] >= busy: k += 1; busy = r[4]
    return dict(n=len(x), mean=x.mean(), med=np.median(x), win=(x > 0).mean(), no3=s[:-3].mean() if len(s) > 3 else np.nan, solo=k, gross=np.mean([r[5] for r in tr]))
GRID = {
 "crt": [dict(tf=tf, N=N, tgt=tg, hold_blocks=hb) for tf in (1, 5) for N in (15, 30, 60, 120, 240) for tg in ("far", "mid") for hb in (0.5, 1) if N / tf >= 3],
 "orb_migr": [dict(K=K, R=R, hold=h, mode="migr", mode_entry=me) for K in (1, 3, 5, 15, 30) for R in (1.5, 3, 5, 10) for h in (30, 60, 240) for me in ("dir", "brk")],
 "orb_burst": [dict(K=K, R=R, hold=h, mode="burst", burst_x=bx, mode_entry=me) for K in (1, 3, 5) for R in (1.5, 3, 5) for h in (15, 60) for bx in (5, 10, 20) for me in ("dir", "brk")],
 "xs": [dict(tf=tf, trend=tr, stopk=sk, tgtk=tk, hold=h) for tf in (1, 5) for tr in ("htf", "ema", "none") for sk in (1.5, 3) for tk in (None, 3, 6) for h in (60, 240)],
}
FN = {"crt": crt, "orb_migr": orb, "orb_burst": orb, "xs": xsx}
only = sys.argv[1:] or list(GRID)
res = []
for m in only:
    for v in GRID[m]:
        for col in ("gmgn", "jup"):
            tr = [r for p in P.values() for r in FN[m](p, col, **v)]
            tr = [r for r in tr if r[3] >= T0]
            if m == "orb_migr":
                h1 = [r for r in tr if r[3] < MID]; h2 = [r for r in tr if r[3] >= MID]
            else:
                h1 = [r for r in tr if r[3] < MID]; h2 = [r for r in tr if r[3] >= MID]
            res.append(dict(m=m, v=v, col=col, h1=stats(h1), h2=stats(h2)))
    print("done", m, flush=True)
pickle.dump(dict(res=res, days=days, MID=MID, T0=T0, T1=T1, npools=len(P)), open(f"res_{os.environ.get('TAG','base')}_{'_'.join(only)}.pkl", "wb"))
hd = (T1 - MID) / 86400  # the second half's length in days (the busy one); trades/day use it for both halves
hd1 = (MID - T0) / 86400
for m in only:
    for col in ("gmgn", "jup"):
        R = [r for r in res if r["m"] == m and r["col"] == col and r["h1"]["n"] >= int(os.environ.get("NMIN_" + m, os.environ.get("NMIN", "50")))]
        if not R: print(m, col, "no variant with n>=50 in H1"); continue
        best = max(R, key=lambda r: r["h1"]["mean"]); a, b = best["h1"], best["h2"]
        bothpos = [r for r in R if r["h2"]["n"] >= int(os.environ.get("NMIN", "50")) // 2 and r["h1"]["mean"] > 0 and r["h2"]["mean"] > 0]
        print(f"{m:9s} {col:4s} best-H1 {best['v']}\n   H1 n={a['n']} {a['mean']*100:+.2f}%/tr (gross {a['gross']*100:+.2f}, no-top3 {a['no3']*100:+.2f}, win {a['win']:.0%}) solo/day {a['solo']/hd1:.1f}"
              f" | H2 n={b.get('n',0)} {b.get('mean',np.nan)*100:+.2f}%/tr (no-top3 {b.get('no3',np.nan)*100:+.2f}) solo/day {b.get('solo',0)/hd:.1f} | variants+both {len(bothpos)}/{len(R)}")
        for r in sorted(bothpos, key=lambda r: -min(r['h1']['mean'], r['h2']['mean']))[:3]:
            print(f"     both+: {r['v']} H1 {r['h1']['n']} {r['h1']['mean']*100:+.2f} ({r['h1']['no3']*100:+.2f}) H2 {r['h2']['n']} {r['h2']['mean']*100:+.2f} ({r['h2']['no3']*100:+.2f})")
