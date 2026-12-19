"""Pool every system tried so far (screen, stage2, stage3 tight stops, stage5 pyramids). Rank on TUNE by
(pts/day without the best day) / max drawdown, so one crash day cannot carry a system. Size on TUNE with fresh accounts opened
on 7 dates; score = the WORST start's $/day without its best day. Frozen result then run on TEST (fresh 12 Jun), full 2026, 2025."""
import sys, pickle, json, glob, numpy as np, time
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
from run import window
import core
from multiprocessing import Pool
B = '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/'
SZ = {}
for K in (3, 5, 8, 12, 18, 25, 35, 50): SZ[f'roomK{K}'] = core.roomk(K)
for q in (2, 5, 10, 20, 30, 40, 60, 100): SZ[f'fix{q}'] = core.fixed(q)
for a, b in ((5, 200), (5, 500), (10, 500), (10, 1000), (2, 100), (2, 250), (20, 1000)): SZ[f'cush{a}/{b}'] = core.cushion(a, b)
for a, b in ((5, 20), (10, 40), (10, 100), (20, 60), (20, 100)): SZ[f'ramp{a}-{b}'] = core.ramp(a, b)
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
            b = sum(r['burns'] for r in rs); pdm = min(r['per_day_ex1'] for r in rs)
            sc = pdm - 2000 * b
            if 'target' in core.MODELS[m]: sc += 30 * min(r['passes'] for r in rs)
            if best is None or sc > best[0]: best = (sc, sz, b, pdm)
        _, sz, b, pdm = best
        out[m] = dict(size=sz, tune_starts_burns=b, tune_worst_start_ex1=round(pdm, 1), tune=run(tr, 'tune', m, sz), test=run(tr, 'test', m, sz),
                      full=run(tr, 'full', m, sz), y2025=run(tr, 'y2025', m, sz))
    return out
def ptsx(tr, w):
    t, nd = window(tr, w); dp = np.zeros(nd)
    for x in t: dp[x[0]] += x[1] - core.COST
    if len(t) < 25: return None
    eq = np.cumsum(dp); dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    ex1 = (dp.sum() - max(dp.max(), 0)) / nd
    return dict(ppd=dp.sum() / nd, ex1=ex1, dd=dd, cal=ex1 / max(dd, 1), win=float(np.mean([x[1] - core.COST > 0 for x in t])))
if __name__ == '__main__':
    pool = []
    for f in sorted(glob.glob(B + 'scr_*.pkl')):
        S = pickle.load(open(f, 'rb')); fam = f.split('scr_')[1][:-4]
        pool += [(fam, r['p'], S['trades'][r['i']]) for r in S['rows']]
    for f in sorted(glob.glob(B + 's2_*.pkl')):
        S = pickle.load(open(f, 'rb')); fam = f.split('s2_')[1][:-4]
        pool += [(fam, r['p'], S['trades'][json.dumps(r['p'], sort_keys=True)]) for r in S['rows']]
    for f in ('s3.pkl', 's5.pkl'):
        pool += [(r[0], r[1], r[2]) for r in pickle.load(open(B + f, 'rb'))]
    scored = []
    seen = set()
    for fam, p, tr in pool:
        key = json.dumps([fam, p], sort_keys=True)
        if key in seen: continue
        seen.add(key); s = ptsx(tr, 'tune')
        if s and s['ex1'] > 2: scored.append((s['cal'], fam, p, tr, s))
    scored.sort(key=lambda x: -x[0]); top = scored[:160]
    print(len(pool), 'systems in pool;', len(scored), 'positive ex-best-day on tune; sizing top', len(top), flush=True)
    t0 = time.time()
    with Pool(4) as P: ev = P.map(choose, [x[3] for x in top], chunksize=2)
    res = [dict(fam=x[1], p=x[2], tune_pts=x[4], test_pts=ptsx(x[3], 'test'), acc=e) for x, e in zip(top, ev)]
    pickle.dump(dict(res=res, trades={json.dumps([x[1], x[2]], sort_keys=True): x[3] for x in top}), open(B + 's6.pkl', 'wb'))
    print(f'{time.time()-t0:.0f}s')
    for m in ACCTS:
        rr = sorted(res, key=lambda x: -(x['acc'][m]['tune_worst_start_ex1'] - 2000 * x['acc'][m]['tune_starts_burns']))
        print('====', m, '(ranked by TUNE worst-start $/day without best day)')
        for x in rr[:8]:
            A = x['acc'][m]; T = A['test']
            print(f"  {x['fam']:11s} {A['size']:10s} tuneWS {A['tune_worst_start_ex1']:6.0f} b{A['tune_starts_burns']} | TEST {T['per_day']:6.0f}/d ex1 {T['per_day_ex1']:6.0f} b{T['burns']} worst {T['worst_day']:6.0f} dips {T['intraday_dips']} pass {T['passes']} {T['pass_days'][:3]} q{T['maxq_used']} | full {A['full']['per_day']:5.0f} b{A['full']['burns']} | 2025 {A['y2025']['per_day']:5.0f} b{A['y2025']['burns']} | {x['p']}")
