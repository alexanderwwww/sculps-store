import sys, json, itertools, numpy as np, time
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
import core, strats
from multiprocessing import Pool
d = core.prep(core.build())
dates = d['dates']
W = {'tune': ('2026-01-01', '2026-06-11'), 'test': ('2026-06-12', '2026-12-11'), 'full': ('2026-01-01', '2026-12-11'), 'y2025': ('2025-01-01', '2025-12-31')}
WI = {w: (int(np.searchsorted(dates, np.datetime64(a))), int(np.searchsorted(dates, np.datetime64(b), 'right'))) for w, (a, b) in W.items()}

def window(trades, w):
    a, b = WI[w]
    return [(t[0] - a,) + tuple(t[1:]) for t in trades if a <= t[0] < b], b - a

def ptstats(trades, w):
    tr, nd = window(trades, w)
    if not tr: return dict(n=0, ppd=0, dd=0, win=0, calmar=0)
    dp = np.zeros(nd)
    for t in tr: dp[t[0]] += t[1] - core.COST
    eq = np.cumsum(dp); dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    # worst intraday adverse on top of the running drawdown is ignored here (screen only)
    return dict(n=len(tr), ppd=round(float(dp.sum() / nd), 2), dd=round(dd, 1), win=round(float(np.mean([t[1] - core.COST > 0 for t in tr])), 3),
                calmar=round(float(dp.sum() / nd) / max(dd, 1), 4), worstday=round(float(dp.min()), 1))

def grid(spec):
    keys = list(spec); out = []
    for vals in itertools.product(*[spec[k] for k in keys]): out.append(dict(zip(keys, vals)))
    return out

def job(args):
    fam, p = args
    try: tr = strats.FAM[fam](d, p)
    except Exception as e: return (fam, p, None, repr(e))
    return (fam, p, tr, None)

if __name__ == '__main__':
    pass
