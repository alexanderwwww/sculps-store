import sys, pickle, json, numpy as np, time
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
from run import d, grid
import pyr
from stage3 import rstats
from multiprocessing import Pool
G5 = {
 'orb_pyr': grid(dict(orm=[5, 15, 30], stop=[10, 15, 20, 30], step=[15, 25, 40, 60], adds=[0, 1, 2, 4], lock=[10, 20, 40], filt=['none', 'tr', 'vw+ema'])),
 'onb_pyr': grid(dict(start=[0, 5, 15], lastentry=[30, 60], stop=[10, 15, 20, 30], step=[15, 25, 40, 60], adds=[0, 1, 2, 4], lock=[10, 20, 40], filt=['none', 'tr', 'vw+ema'])),
 'gap_pyr': grid(dict(g=[0.0, 0.05, 0.15], delay=[1, 5], stop=[10, 15, 20, 30], step=[15, 25, 40, 60], adds=[0, 1, 2, 4], lock=[10, 20, 40], filt=['none', 'tr'])),
}
def job(a):
    fam, p = a; tr = pyr.FAMP[fam](d, p)
    # pts per unit-weighted: pnl already summed over units; cost per unit used
    tr2 = [(t[0], t[1] - 1.5 * (t[6] - 1), t[2], t[3], t[4], t[5]) for t in tr]   # extra units' cost folded into pnl (account charges 1 unit's cost)
    return fam, p, tr2, {w: rstats(tr2, w) for w in ('tune', 'test', 'full', 'y2025')}
if __name__ == '__main__':
    rows = []
    for fam in G5:
        with Pool(4) as P: rows += P.map(job, [(fam, p) for p in G5[fam]], chunksize=8)
        print(fam, len(G5[fam]), flush=True)
    pickle.dump(rows, open('/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/s5.pkl', 'wb'))
    ok = [r for r in rows if r[3]['tune']['n'] >= 30]
    for key, f in (('rday', lambda r: r[3]['tune']['rday']), ('calmar', lambda r: r[3]['tune']['ppd'] / max(1, r[3]['tune']['dd']))):
        ok.sort(key=lambda r: -f(r)); print('TOP by TUNE', key)
        for r in ok[:15]:
            s = r[3]; print(f"{r[0]:8s} tune rday {s['tune']['rday']:.3f} ppd {s['tune']['ppd']:5.1f} dd {s['tune']['dd']:5.0f} w{s['tune']['worst']:4.0f} | TEST rday {s['test']['rday']:.3f} ppd {s['test']['ppd']:5.1f} dd {s['test']['dd']:5.0f} | 2025 rday {s['y2025']['rday']:.3f} ppd {s['y2025']['ppd']:5.1f} | {r[1]}")
