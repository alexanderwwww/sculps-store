# Grid over every reading of "monthly Fibonacci, long the bottom edge, short the top edge" on Nasdaq.
# Selection uses the IS period only (Jul 2025 - Jun 2026); OOS (last 6 months) is only reported.
import sys, os, json, itertools, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fib_edge import *

GRID = dict(MODE=['prevmonth', 'roll22', 'roll44'], Z=[0.0, 0.118, 0.236], ENTRY=['touch', 'reject'],
            EXIT=['mid', '382', 'opp'], SL=[None, 0.118, 0.236, 0.382], FLAT=[False, True], MAXD=[None, 10])
KEYS = list(GRID)
DATA = None

def per(res):
    st = stats(res)
    return {p: {kk: st[p][kk] for kk in st[p]} for p in st}

def run(cfg):
    global DATA
    if DATA is None: DATA = Data()
    p = dict(zip(KEYS, cfg))
    r = backtest(make(**p, SIZE=20), data=DATA, room=1e12)
    out = {'cfg': p, 'fixed20': per(r)}
    if p['SL'] is not None:
        for rk in (0.25, 0.5):
            w = backtest(make(**p, RISK=rk), data=DATA)
            out[f'wallet_r{rk}'] = per(w)
    return out

if __name__ == '__main__':
    cfgs = list(itertools.product(*[GRID[k] for k in KEYS]))
    with mp.Pool(min(8, os.cpu_count() or 2)) as pool:
        res = pool.map(run, cfgs, chunksize=8)
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fib_grid.json'), 'w'), default=str)
    print('runs', len(res))
