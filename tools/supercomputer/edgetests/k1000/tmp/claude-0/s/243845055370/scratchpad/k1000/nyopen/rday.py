import pickle, glob, json, numpy as np, sys
sys.path.insert(0, '.')
from run import window
import core
def rday(tr, w):
    t, nd = window(tr, w)
    if len(t) < 10: return None
    dp = np.zeros(nd)
    for x in t: dp[x[0]] += x[1] - core.COST
    worst = -dp.min() if dp.min() < 0 else 1
    return dp.sum() / nd / worst, dp.sum() / nd, worst
rows = []
for f in glob.glob('scr_*.pkl') + glob.glob('s2_*.pkl'):
    S = pickle.load(open(f, 'rb'))
    if 'trades' in S and isinstance(list(S['trades'].keys())[0], int):
        items = [(r['p'], S['trades'][r['i']]) for r in S['rows']]
    else:
        items = [(r['p'], S['trades'][json.dumps(r['p'], sort_keys=True)]) for r in S['rows']]
    for p, tr in items:
        a = rday(tr, 'tune'); b = rday(tr, 'test'); c = rday(tr, 'y2025')
        if a and b: rows.append((f[:-4], a, b, c, p))
rows.sort(key=lambda r: -r[1][0])
print('top by TUNE R/day (avg day / worst day), R/day test, 2025')
for r in rows[:25]: print(r[0], 'tune %.3f (%.1f/%.0f)' % r[1], '| test %.3f (%.1f/%.0f)' % r[2], '| 25 %s' % (('%.3f' % r[3][0]) if r[3] else '-'), r[4])
rows.sort(key=lambda r: -min(r[1][0], r[2][0]))
print('best min(tune,test) (report only, not a selection rule)')
for r in rows[:10]: print(r[0], 'tune %.3f (%.1f/%.0f)' % r[1], '| test %.3f (%.1f/%.0f)' % r[2], '| 25 %s' % (('%.3f' % r[3][0]) if r[3] else '-'), r[4])
