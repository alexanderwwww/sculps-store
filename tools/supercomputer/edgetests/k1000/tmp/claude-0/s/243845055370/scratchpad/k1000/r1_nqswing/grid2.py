# Stage 2: the top stage-1 rule sets x sizing (fixed / LucidScale cushion risk) x pyramid, on each Lucid account model.
# Choose on TUNE only (most $/day with 0 burns; evals: also must pass), then report the frozen pick on TEST, full 2026, 2025.
import sys, json, itertools, time, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing'); sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import eng, sig, grid1
from multiprocessing import Pool
OUT = '/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing/'
S1 = json.load(open(OUT + 'stage1.json'))
# diverse top: best 4 per signal among the top 400, max 60
pick, cnt = [], {}
for r in S1[:600]:
    if cnt.get(r['sig'], 0) >= 4: continue
    cnt[r['sig']] = cnt.get(r['sig'], 0) + 1; pick.append(r)
    if len(pick) >= 60: break
SIZ = {'50': [('fix', q) for q in (3, 5, 8, 10, 15, 20, 30, 40)] + [('risk', r) for r in (0.25, 0.5, 0.75, 1.0, 1.5)],
       '150': [('fix', q) for q in (10, 15, 20, 30, 40, 60, 100)] + [('risk', r) for r in (0.25, 0.5, 0.75, 1.0, 1.5)]}
PYR = [(0, 0, 0, 0), (100, 1, 1.0, 100), (150, 2, 1.0, 150), (200, 2, 0.5, 200), (100, 3, 0.5, 50)]
ACC = ['A_eval50', 'B_direct50', 'C_direct150', 'D_eval150', 'D_eval150_noDLL']

def P_of(r, siz, pyr):
    P = dict(TRA=r['trail'][0], TR=r['trail'][1], HD=r['hd'], FLAT=1, REENT=r['re'], QMIN=1)
    if siz[0] == 'fix': P['QFIX'] = siz[1]
    else: P['RISK'] = siz[1]
    P.update(ADD=pyr[0], NADD=pyr[1], ADDM=pyr[2], ADDSTOP=pyr[3])
    return P

def job(a):
    ri, acc, siz, pyr, win = a
    r = pick[ri]; st, pu = grid1.G[r['sig']]; sl = grid1.G[tuple(r['stop'])]
    res = eng.evaluate('nq', st, sl, P_of(r, siz, pyr), acc, win, pul=pu)
    res = {k: (float(v) if not isinstance(v, list) else [int(x) for x in v]) for k, v in res.items()}
    return (ri, acc, siz, pyr, win, res)

if __name__ == '__main__':
    t0 = time.time(); grid1.init()
    jobs = [(ri, acc, siz, pyr, w) for ri in range(len(pick)) for acc in ACC for siz in SIZ['150' if '150' in acc else '50'] for pyr in PYR for w in ('tune', 'test')]
    print('jobs', len(jobs), flush=True)
    with Pool(4) as p: out = p.map(job, jobs, chunksize=40)
    R = {}
    for ri, acc, siz, pyr, w, res in out: R.setdefault((ri, acc, tuple(siz), tuple(pyr)), {})[w] = res
    json.dump(dict(pick=pick, rows=[dict(ri=k[0], acc=k[1], siz=k[2], pyr=k[3], **v) for k, v in R.items()]), open(OUT + 'stage2_all.json', 'w'))
    print('done', time.time() - t0, flush=True)
    for acc in ACC:
        print('=====', acc)
        L = [(k, v) for k, v in R.items() if k[1] == acc]
        for maxb in (0, 1, 2, 4):
            c = [(k, v) for k, v in L if v['tune']['burns'] <= maxb and ('eval' not in acc or v['tune']['passes'] >= 1)]
            if not c: print(f'  tune burns<={maxb}: none'); continue
            k, v = max(c, key=lambda x: x[1]['tune']['per_day']); r = pick[k[0]]; tu = v['tune']; te = v['test']
            print(f"  tune burns<={maxb}: {r['sig']} stop {r['stop']} tr {r['trail']} hd {r['hd']} re {r['re']} {k[2]} pyr {k[3]} | TUNE {tu['per_day']:+.0f}/d b{tu['burns']:.0f} p{tu['passes']:.0f} | TEST {te['per_day']:+.0f}/d b{te['burns']:.0f} p{te['passes']:.0f} wd {te['worst_day']:+.0f}")
        # for orientation only (NOT a valid selection): best on TEST with 0 test burns
        c = [(k, v) for k, v in L if v['test']['burns'] == 0]
        if c:
            k, v = max(c, key=lambda x: x[1]['test']['per_day']); r = pick[k[0]]
            print(f"  [hindsight, test-picked] {r['sig']} {r['stop']} {r['trail']} hd{r['hd']} re{r['re']} {k[2]} {k[3]} TEST {v['test']['per_day']:+.0f}/d p{v['test']['passes']:.0f} | its TUNE {v['tune']['per_day']:+.0f} b{v['tune']['burns']:.0f}")
        mx = max(L, key=lambda x: x[1]['test']['per_day']); r = pick[mx[0][0]]
        print(f"  [hindsight, max test $/day any burns] {r['sig']} {mx[0][2]} {mx[0][3]} TEST {mx[1]['test']['per_day']:+.0f}/d b{mx[1]['test']['burns']:.0f}")
