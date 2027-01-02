"""Sizing on TUNE only, robust to the start date: a fresh account opened on tune day 0, 20, 40, 60 and 80 must never burn;
score = mean $/day over those starts. Frozen (system + sizing) is then run once on TEST (fresh account 12 Jun), full 2026 and 2025."""
import sys, pickle, json, numpy as np, time
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
from run import window, WI
import core, strats
from multiprocessing import Pool
SZ = {}
for K in (3, 5, 8, 12, 18, 25, 35, 50, 70): SZ[f'roomK{K}'] = core.roomk(K)
for q in (5, 10, 20, 30, 40, 60, 100): SZ[f'fix{q}'] = core.fixed(q)
for a, b in ((5, 200), (5, 500), (10, 500), (10, 1000), (2, 100)): SZ[f'cush{a}/{b}'] = core.cushion(a, b)
ACCTS = ['A_eval50', 'B_direct50', 'C_direct150', 'D_eval150', 'D_eval150_nodll']
STARTS = (0, 15, 30, 45, 60, 75, 90)

def run(tr, w, m, sz, start=0):
    t, nd = window(tr, w); r = core.account(t, nd, m, SZ[sz], fitstop=True, start=start); r.pop('daypnl'); return r

def choose(tr):
    out = {}
    for m in ACCTS:
        best = None
        for sz in SZ:
            rs = [run(tr, 'tune', m, sz, s) for s in STARTS]
            b = sum(r['burns'] for r in rs); pdm = min([r['per_day'] for r in rs])
            sc = pdm - 2000 * b
            if 'target' in core.MODELS[m]: sc += 20 * sum(r['passes'] for r in rs)
            if best is None or sc > best[0]: best = (sc, sz, b, pdm)
        _, sz, b, pdm = best
        out[m] = dict(size=sz, tune_starts_burns=b, tune_starts_per_day=round(pdm, 1), tune=run(tr, 'tune', m, sz), test=run(tr, 'test', m, sz),
                      full=run(tr, 'full', m, sz), y2025=run(tr, 'y2025', m, sz))
    return out

if __name__ == '__main__':
    SRC = sys.argv[1] if len(sys.argv) > 1 else 's3'
    rows = pickle.load(open(f'/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/{SRC}.pkl', 'rb'))
    ok = [r for r in rows if r[3]['tune']['n'] >= 30 and r[3]['tune']['ppd'] > 3]
    cal = lambda r: r[3]['tune']['ppd'] / max(r[3]['tune']['dd'], 1)
    a = sorted(ok, key=lambda r: -r[3]['tune']['rday'])[:40]; b = sorted(ok, key=cal)[::-1][:40]
    pick = {json.dumps([r[0], r[1]], sort_keys=True): r for r in a + b}
    t0 = time.time()
    with Pool(4) as P: ev = P.map(choose, [r[2] for r in pick.values()], chunksize=2)
    res = [dict(fam=r[0], p=r[1], pts=r[3], acc=e) for r, e in zip(pick.values(), ev)]
    pickle.dump(dict(res=res, trades={k: v[2] for k, v in pick.items()}), open(f'/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/s4_{SRC}.pkl', 'wb'))
    print(len(res), 'systems sized', f'{time.time()-t0:.0f}s')
    for m in ACCTS:
        rr = sorted(res, key=lambda x: -(x['acc'][m]['tune_starts_per_day'] - 2000 * x['acc'][m]['tune_starts_burns']))
        print('====', m, '(ranked by TUNE worst-start $/day)')
        for x in rr[:6]:
            A = x['acc'][m]
            print(f"  {x['fam']:11s} {A['size']:9s} tuneMS {A['tune_starts_per_day']:6.0f} b{A['tune_starts_burns']} | TEST {A['test']['per_day']:6.0f}/d b{A['test']['burns']} worst {A['test']['worst_day']:6.0f} dips {A['test']['intraday_dips']} pass {A['test']['passes']} {A['test']['pass_days'][:3]} q{A['test']['maxq_used']} | full {A['full']['per_day']:5.0f} b{A['full']['burns']} | 2025 {A['y2025']['per_day']:5.0f} b{A['y2025']['burns']} | {x['p']}")
