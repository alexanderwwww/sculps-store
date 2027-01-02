"""Tight-stop, hold-to-close family grid. Ranking metric = R/day = (avg net pts per window day) / (worst day loss in pts),
because Alex's rule 42 ($2,000/day) and the firm DLL cap the day loss, so $/day at full allowed size = R/day x day limit."""
import sys, pickle, json, numpy as np, time
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
from run import *
from multiprocessing import Pool
def rstats(tr, w):
    t, nd = window(tr, w); dp = np.zeros(nd)
    for x in t: dp[x[0]] += x[1] - core.COST
    if not len(t): return dict(n=0, ppd=0, worst=0, rday=0, dd=0, win=0)
    eq = np.cumsum(dp); dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    worst = max(1.0, -dp.min())
    return dict(n=len(t), ppd=round(dp.sum() / nd, 2), worst=round(worst, 1), rday=round(dp.sum() / nd / worst, 3), dd=round(dd, 1),
                ddw=round(dd / worst, 1), win=round(float(np.mean([x[1] - core.COST > 0 for x in t])), 3))
G3 = {
 'orb': grid(dict(orm=[5, 10, 15, 30, 45, 60], conf=[1, 5], stop=[10, 15, 20, 25, 30], R=[None], tend=[389], trail=[None, 150], filt=['none', 'tr', 'vw+ema', 'ema+macd'], maxt=[1, 2])),
 'level_break': grid(dict(lvl=['on', 'pd'], stop=[10, 15, 20, 25, 30], R=[None], trail=[None, 150], filt=['none', 'tr', 'vw+ema', 'ema+macd'], lastentry=[30, 60, 120, 240], start=[0, 5, 15])),
 'first_hour': grid(dict(T=[15, 30, 45, 60, 90, 120], x=[0.0, 0.1, 0.2, 0.3], stop=[10, 15, 20, 25, 30], R=[None], trail=[None, 150], filt=['none', 'tr', 'vw+ema', 'ema+macd'])),
 'gap': grid(dict(g=[0.0, 0.05, 0.15], mode=['follow', 'fade'], delay=[1, 5, 15, 30], confirm=[False, True], stop=[10, 15, 20, 25, 30], R=[None], trail=[None, 150], filt=['none', 'tr', 'ema'])),
}
def job3(a):
    fam, p = a; tr = strats.FAM[fam](d, p)
    return fam, p, tr, {w: rstats(tr, w) for w in ('tune', 'test', 'full', 'y2025')}
if __name__ == '__main__':
    allrows = []
    for fam in G3:
        t0 = time.time()
        with Pool(4) as P: res = P.map(job3, [(fam, p) for p in G3[fam]], chunksize=8)
        allrows += res
        print(fam, len(res), f'{time.time()-t0:.0f}s', flush=True)
    pickle.dump(allrows, open('/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/s3.pkl', 'wb'))
    ok = [r for r in allrows if r[3]['tune']['n'] >= 30]
    ok.sort(key=lambda r: -r[3]['tune']['rday'])
    print('TOP 30 by TUNE R/day (selection uses tune only)')
    for r in ok[:30]:
        s = r[3]; print(f"{r[0]:11s} tune {s['tune']['rday']:.3f} ppd {s['tune']['ppd']:5.1f} dd/w {s['tune']['ddw']:4.1f} | TEST {s['test']['rday']:.3f} ppd {s['test']['ppd']:5.1f} dd/w {s['test']['ddw']:4.1f} win {s['test']['win']} | 2025 {s['y2025']['rday']:.3f} | {r[1]}")
