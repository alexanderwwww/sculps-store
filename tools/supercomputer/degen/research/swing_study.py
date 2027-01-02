"""Run the swing grid: tune on the earlier weeks, test once on the latest weeks. Writes /home/user/degen-rec/swing/study.json."""
import numpy as np, json, itertools, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swing_bt import *
TEST_DAYS = float(os.environ.get("TEST_DAYS", 21))
MIN_COVER = 0.6          # pool must have real (traded) candles in >= 60% of 5m slots, else fills are fiction
D = load_all(); BTC = D.pop("_BTC")
cov = {s: float((a[:, 5] > 0).mean()) for s, a in D.items()}
D = {s: a for s, a in D.items() if cov[s] >= MIN_COVER}
T_END = max(a[-1, 0] for a in D.values()); CUT = T_END - TEST_DAYS * 86400
print("tokens", len(D), "dropped thin:", sorted(s for s in cov if cov[s] < MIN_COVER), "cut", dt.datetime.fromtimestamp(CUT, ATH))
TF = {"5m": 1, "15m": 3, "1h": 12}
FE = {(s, tf): features(a, k) for s, a in D.items() for tf, k in TF.items()}
HOURS = {key: athens_hour(F["t"] + 300 * TF[key[1]]) for key, F in FE.items()}   # hour at bar CLOSE, Athens
BOK = {key: btc_ok(BTC, F["t"] + 300 * TF[key[1]]) for key, F in FE.items()}

SYSTEMS = {
  "ema_pullback": [dict(trend=t, tol=tol) for t in ("fast", "slow") for tol in (0, 0.005)],
  "breakout24":   [dict(vmult=m) for m in (1.5, 2, 3, 5)],
  "vwap_reclaim": [dict(vw_trend=x) for x in (0, 1)],
  "rsi_bounce":   [dict(rtrend=x) for x in (0, 1)],
  "dip":          [dict(d=d, rtrend=x) for d in (0.08, 0.12, 0.2) for x in (0, 1)],
}
EXITS = [(tp, sl, h) for tp in (0.03, 0.05, 0.08, 0.12, 0.2) for sl in (0.03, 0.05, 0.08, 0.12, 0.2) for h in (1, 4, 12, 24)]
FILTERS = [(w, b) for w in (0, 1) for b in (0, 1)]   # w: 15-19 Athens window, b: BTC 1h uptrend

def entries(system, p, tf, filt):
    E = {}
    for s_, a in D.items():
        F = FE[(s_, tf)]; idx = signals(F, system, p)
        if filt[0]: idx = idx[(HOURS[(s_, tf)][idx] >= 15) & (HOURS[(s_, tf)][idx] < 19)]
        if filt[1]: idx = idx[BOK[(s_, tf)][idx]]
        E[s_] = np.unique(F["last5"][idx] + 1)
    return E

def run_all(E, part):
    """-> {(tp,sl,h): [(sym, t_in, t_out, gross_ret), ...]} for one part. Train trades must close before CUT."""
    R = {k: [] for k in itertools.product(TPS, SLS, HOLDS)}
    for s_, e5 in E.items():
        a = D[s_]; t = a[np.minimum(e5, len(a) - 1), 0]
        e5 = e5[(t < CUT) if part == "train" else (t >= CUT)]
        G, e5 = sim_grid(a, e5)
        for key, (ex, r) in G.items():
            k = one_at_a_time(e5, ex, r)
            for q in k:
                if part == "train" and a[ex[q], 0] >= CUT: continue
                R[key].append((s_, int(a[e5[q], 0]), int(a[ex[q], 0]), float(r[q])))
    return R

def stats(tr, size=0.5):
    if not tr: return dict(n=0)
    r = np.array([x[3] for x in tr]); order = np.argsort([x[2] for x in tr])
    eq = np.cumsum(r[order] * size); dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    by = {}
    for x in tr: by[x[0]] = by.get(x[0], 0) + x[3] * size
    top = sorted(by.items(), key=lambda kv: -abs(kv[1]))[:3]
    return dict(n=len(r), win=round(float((r > 0).mean()) * 100, 1), avg=round(float(r.mean()) * 100, 2),
                net_sol=round(float(r.sum() * size), 3), dd_sol=round(dd, 3), tokens=len(by),
                top=[(k, round(v, 3)) for k, v in top])

def net(tr, cost): return [(x[0], x[1], x[2], x[3] - cost) for x in tr]

if __name__ == "__main__":
    res = []; t0 = time.time()
    for system, plist in SYSTEMS.items():
        for p, tf, filt in itertools.product(plist, TF, FILTERS):
            E = entries(system, p, tf, filt)
            Rtr = run_all(E, "train"); Rte = run_all(E, "test")
            for ex in Rtr:
                for cost in (0.015, 0.03):
                    st = stats(net(Rtr[ex], cost))
                    if st["n"] >= 20:
                        res.append(dict(cost=cost, system=system, p=p, tf=tf, filt=filt, ex=ex, train=st,
                                        test=stats(net(Rte[ex], cost))))   # test kept sealed: selection reads train only
        print(system, len(res), round(time.time() - t0), flush=True)
    json.dump(res, open(g.CACHE + "/study.json", "w"))
