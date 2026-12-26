# Grid runner for tsw.py. IS periods ONLY (never the OOS). 1 MNQ fixed unless the config says otherwise.
import sys, json, itertools, multiprocessing as mp
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *

_D = None
def _init():
    global _D
    _D = Data()

def run1(p, room=1e12, maxq=40, flat_weekend=False):
    pp = dict(p)
    for kk in ('WIN', 'ENT'):
        if kk in pp and isinstance(pp[kk], list): pp[kk] = tuple(pp[kk])
    r = backtest(make(**pp), data=_D, room=room, max_micro=maxq, flat_weekend=flat_weekend)
    s = stats(r, ISP)
    out = {}
    for name, v in s.items():
        a, b = ISP[name]
        v = dict(v); v['maxdd'] = round(maxdd(r, a, b)); out[name] = v
    return out

def job(p):
    try:
        return {'p': p, 's': run1(p)}
    except Exception as e:
        return {'p': p, 'err': repr(e)}

def grid(spec):
    keys = list(spec); vals = [spec[k] for k in keys]
    for combo in itertools.product(*vals):
        yield dict(zip(keys, combo))

def run_grid(configs, out, procs=4):
    with mp.Pool(procs, initializer=_init) as pool:
        res = pool.map(job, configs, chunksize=8)
    json.dump(res, open(out, 'w'))
    return res

def summarize(res, top=30, minn=15, key='ratio'):
    rows = []
    for x in res:
        if 'err' in x: continue
        s = x['s']; I = s.get('IS (tune here) Jul25-Jun26'); A = s.get('Aug-Dec 2025'); B = s.get('6 months before')
        if not I or I['trades'] < minn: continue
        rows.append((I['profit'] / max(1, I['maxdd']), I, A, B, x['p']))
    pos = [r for r in rows if r[1]['profit'] > 0 and r[2]['profit'] > 0 and r[3]['profit'] > 0]
    print(f"{len(res)} configs, {len(rows)} with >= {minn} IS trades, {sum(r[1]['profit'] > 0 for r in rows)} IS-positive, {len(pos)} positive in IS and both halves")
    for r in sorted(pos, key=lambda r: -r[0])[:top]:
        _, I, A, B, p = r
        print(f"  ret/dd {r[0]:5.2f} IS ${I['profit']:+7,} ${I['per_week']:+4}/wk {I['trades']:3}tr win {I['win%']:3}% dd ${I['maxdd']:,} wday ${I['worst_day']:+,} | A ${A['profit']:+,} B ${B['profit']:+,} | {p}")
    return pos
