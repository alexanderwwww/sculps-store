# IS-only grid runner: prints/stores ONLY the in-sample periods (IS and its two halves). OOS is never computed here.
import sys, json, itertools, time
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from eng import *
from multiprocessing import Pool
_D = None
def _run(P):
    global _D
    if _D is None: _D = Data()
    try:
        r = backtest(make(**P), data=_D, room=NOLIM)
    except Exception as e:
        return (P, {'err': repr(e)})
    s = stats(r, SUB_IS)
    return (P, {k: {kk: v[kk] for kk in ('profit', 'trades', 'win%', 'worst_day', 'worst_trade')} for k, v in s.items()})
def run(plist, out):
    t = time.time()
    with Pool(4) as pool:
        res = pool.map(_run, plist, chunksize=8)
    json.dump([[P, s] for P, s in res], open(out, 'w'))
    print(f'{len(res)} runs in {time.time() - t:.0f}s -> {out}')
    return res
def score(s):
    a = s.get(IS, {}).get('profit', -1e9); b = s.get('Aug-Dec 2025', {}).get('profit', -1e9); c = s.get('6 months before', {}).get('profit', -1e9)
    return a, b, c
