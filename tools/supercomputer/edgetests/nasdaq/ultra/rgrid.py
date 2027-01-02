# R-based IS-only evaluation: 1 lot, R = trade P&L / (stop distance x $2 + costs). Never prints OOS.
import sys, os, json, itertools, multiprocessing as mp
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from nyo import *
IS = PERIODS['IS (tune here) Jul25-Jun26']; A = PERIODS['Aug-Dec 2025']; B = PERIODS['6 months before']
DATA = None
def rstats(p, D):
    LOG = []
    r = backtest(make(**p, SIZE=1, LOG=LOG), data=D, room=1e12, max_micro=1000)
    info = {x[0] + 1 + p.get('DELAY', 0): x for x in LOG}
    Rs = []
    for t in r['trips']:
        d = D.tday[t['entry']]
        if not (IS[0] <= d < IS[1]): continue
        lg = info.get(t['entry'])
        if lg is None: continue
        Rs.append((d, t['pnl'] / (lg[2] * PT + 2 * SIDE_COST), t['pnl']))
    if not Rs: return None
    # daily R and drawdown in R
    byd = {}
    for d, R, _ in Rs: byd[d] = byd.get(d, 0) + R
    eq = pk = dd = 0
    for d in sorted(byd): eq += byd[d]; pk = max(pk, eq); dd = max(dd, pk - eq)
    sa = sum(R for d, R, _ in Rs if A[0] <= d < A[1]); sb = sum(R for d, R, _ in Rs if B[0] <= d < B[1])
    return {'n': len(Rs), 'sumR': round(sum(R for _, R, _ in Rs), 2), 'avgR': round(sum(R for _, R, _ in Rs) / len(Rs), 3),
            'win': round(100 * sum(R > 0 for _, R, _ in Rs) / len(Rs)), 'ddR': round(dd, 2), 'A': round(sa, 2), 'B': round(sb, 2),
            'usd1': round(sum(x for *_, x in Rs)), 'worstR': round(min(byd.values()), 2)}
def one(p):
    global DATA
    if DATA is None: DATA = Data()
    return {'p': p, 's': rstats(p, DATA)}
def run(G, out):
    with mp.Pool(4) as pool: res = pool.map(one, G, chunksize=8)
    json.dump(res, open(out, 'w')); return res
if __name__ == '__main__':
    D = Data()
    for p in json.loads(sys.argv[1]): print(p, rstats(p, D))
