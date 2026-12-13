"""Stage 2: pick candidates on TUNE only (ratio points/day to max drawdown, >= 20 trades), build a greedy portfolio on TUNE,
then size every candidate on all account models (fixed micro and risk-$ grids). Choose the size on TUNE (max $/day with 0 burns and
0 intraday flags), freeze, report TEST, full 2026 and 2025. Also Alex rule 41 (gold $500 day, 15 micro)."""
import sys, os, json, pickle, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grid import W, d
import account as A
from core import COST
HERE = os.path.dirname(os.path.abspath(__file__))
R = pickle.load(open(HERE + '/stage1.pkl', 'rb'))

def ratio(st): return st['ppd'] / max(st['dd'], 1.0)
cand = [(n, p, tr, st) for n, p, tr, st in R if st['tune']['n'] >= 20 and st['tune']['ppd'] > 0]
cand.sort(key=lambda x: -ratio(x[3]['tune']))
fams = {}
for c in cand:
    fams.setdefault(c[0], [])
    if len(fams[c[0]]) < 3: fams[c[0]].append(c)
picks = [c for v in fams.values() for c in v]

# greedy portfolio on TUNE (1 contract each, daily sum)
def daily(trs, ks):
    s = {k: 0.0 for k in ks}
    for t in trs:
        if t['k'] in s: s[t['k']] += t['pnl'] - COST
    return np.array([s[k] for k in ks])
def rdd(x):
    eq = np.cumsum(x); dd = np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]); return x.mean() / max(dd, 1)
pool = cand[:300]
port = [pool[0]]; cur = daily(pool[0][2], W['tune'])
for _ in range(10):
    best = None
    for c in pool:
        if any(c is q for q in port): continue
        x = cur + daily(c[2], W['tune']); r = rdd(x)
        if best is None or r > best[0]: best = (r, c, x)
    if best[0] <= rdd(cur): break
    port.append(best[1]); cur = best[2]
port_tr = [t for c in port for t in c[2]]
picks.append(('PORTFOLIO', [dict(name=c[0], **c[1]) for c in port], port_tr, None))

FIX = {'A_eval50': [1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40], 'B_direct50': [1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40],
       'C_direct150': [1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40, 60, 80, 100], 'D_eval150': [1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40, 60, 80, 100],
       'D_eval150_noDLL': [1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40, 60, 80, 100]}
RISK = [100, 200, 300, 500, 750, 1000, 1500, 2000, 3000]

def size_and_report(trs, cap=None):
    bd = A.by_day(trs); res = {}
    for m in A.MODELS:
        grid = [('fixed', n) for n in FIX[m]] + [('risk', r) for r in RISK]
        best = None
        for sz in grid:
            r = A.run_min(d, bd, W['tune'], m, sz, cap)
            if r['burns'] == 0 and r['intraday_flags'] == 0 and (best is None or r['per_day'] > best[1]['per_day']): best = (sz, r)
        if best is None:
            res[m] = dict(size=None, note='every size burns on TUNE'); continue
        sz = best[0]
        res[m] = dict(size=f'{sz[0]} {sz[1]}', tune=best[1], test=A.run_min(d, bd, W['test'], m, sz, cap), full2026=A.run_min(d, bd, W['full'], m, sz, cap),
                      y2025=A.run_min(d, bd, W['y2025'], m, sz, cap))
    return res

out = []
for n, p, tr, st in picks:
    o = dict(name=n, params=p, pts=st)
    o['firm_rules'] = size_and_report(tr)
    o['rule41'] = size_and_report(tr, cap=(500, 15))
    out.append(o)
    print('\n###', n, p if n != 'PORTFOLIO' else [x['name'] for x in p])
    if st: print('  pts TUNE', st['tune'], '| TEST', st['test'])
    for lab in ['firm_rules', 'rule41']:
        for m, r in o[lab].items():
            if r.get('size') is None: print(f'  {lab:10s} {m:16s} burns at every size'); continue
            print(f"  {lab:10s} {m:16s} {r['size']:10s} TUNE {r['tune']['per_day']:7.1f}/d | TEST {r['test']['per_day']:7.1f}/d b{r['test']['burns']} f{r['test']['intraday_flags']} w{r['test']['worst_day']} | 2026 {r['full2026']['per_day']:7.1f} b{r['full2026']['burns']} | 2025 {r['y2025']['per_day']:7.1f} b{r['y2025']['burns']}"
                  + (f" pass1st {r['test'].get('first_pass_day')}" if 'passes' in r['test'] else ''))
json.dump(out, open(HERE + '/stage2.json', 'w'), default=str, indent=1)
