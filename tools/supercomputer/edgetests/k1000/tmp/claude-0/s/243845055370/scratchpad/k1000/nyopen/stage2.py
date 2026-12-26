import sys, pickle, json, numpy as np, time
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
from run import *
import core
from multiprocessing import Pool
SZ = {}
for q in (10, 20, 30, 40, 60, 80, 100): SZ[f'fix{q}'] = core.fixed(q)
for a, b in ((10, 40), (20, 40), (10, 100), (20, 100), (40, 100), (30, 60)): SZ[f'ramp{a}-{b}'] = core.ramp(a, b)
for a, b in ((10, 500), (20, 500), (10, 250), (20, 1000), (5, 200)): SZ[f'cush{a}/{b}'] = core.cushion(a, b)
ACCTS = ['A_eval50', 'B_direct50', 'C_direct150', 'D_eval150', 'D_eval150_nodll']
GUARDS = {'g150': 150, 'none': None}

def acct(tr, w, m, sz, g):
    t, nd = window(tr, w); r = core.account(t, nd, m, SZ[sz], guard=GUARDS[g], scale=GUARDS[g] is not None); r.pop('daypnl'); return r

def evaluate(tr):
    out = {}
    for m in ACCTS:
        best = None
        for g in GUARDS:
            for sz in SZ:
                if m.startswith(('A', 'B')) and (sz.endswith('100') and sz.startswith('fix')): continue
                a = acct(tr, 'tune', m, sz, g)
                sc = a['per_day'] - 1000 * a['burns'] + (0 if 'target' not in core.MODELS[m] else 50 * a['passes'])
                if best is None or sc > best[0]: best = (sc, sz, g, a)
        _, sz, g, a = best
        out[m] = dict(size=sz, guard=g, tune=a, test=acct(tr, 'test', m, sz, g), full=acct(tr, 'full', m, sz, g), y2025=acct(tr, 'y2025', m, sz, g))
    return out

G2 = {
 'first_hour': grid(dict(T=[45, 60, 90, 120, 150], x=[0.1, 0.2, 0.3, 0.4], stop=[40, 70, 100, 150], R=[None, 3], trail=[None, 80, 150], filt=['none', 'tr', 'vw+ema', 'ema+macd', 'tr+vw+ema'])),
 'orb': grid(dict(orm=[15, 30, 45, 60], conf=[5], stop=[30, 50, 80, 'opp', 'adr0.25'], R=[None, 4], tend=[389], trail=[None, 100], filt=['none', 'tr', 'vw+ema', 'ema+macd'], lastentry=[120, 240])),
 'gap': grid(dict(g=[0.05, 0.15, 0.25], mode=['follow'], delay=[5, 15, 30], confirm=[True], stop=[40, 60, 100, 150], R=[None], trail=[None, 100], filt=['none', 'tr', 'ema'])),
 'level_break': grid(dict(lvl=['on', 'pd'], stop=[40, 60, 80, 120], R=[None], trail=[None, 100, 150], filt=['none', 'tr', 'vw+ema', 'ema+macd'], lastentry=[30, 60, 120, 240], start=[0, 15])),
 'power_hour': grid(dict(T=[270, 300, 330], x=[0.2, 0.3, 0.4, 0.6], stop=[20, 30, 40], trail=[None, 20, 30], filt=['tr', 'ema', 'tr+ema'])),
 'trend_day': grid(dict(T=[60, 90, 120, 150], orm=[15, 30], stop=['vwap', 40, 80, 120], R=[None], trail=[None, 100], filt=['none', 'tr', 'ema'])),
}

def job2(a):
    fam, p = a
    tr = strats.FAM[fam](d, p)
    s = dict(tune=ptstats(tr, 'tune'), test=ptstats(tr, 'test'))
    return fam, p, tr, s

if __name__ == '__main__':
    fams = sys.argv[1:] or list(G2)
    for fam in fams:
        t0 = time.time()
        with Pool(4) as P: res = P.map(job2, [(fam, p) for p in G2[fam]], chunksize=8)
        # sizing only for configs with tune ppd > 4 pts (screen), top 60 by tune ppd and top 60 by tune calmar
        ok = [r for r in res if r[3]['tune']['n'] >= 12 and r[3]['tune']['ppd'] > 4]
        a = sorted(ok, key=lambda r: -r[3]['tune']['ppd'])[:60]; b = sorted(ok, key=lambda r: -r[3]['tune']['calmar'])[:60]
        pick = {json.dumps(r[1], sort_keys=True): r for r in a + b}
        with Pool(4) as P: ev = P.map(evaluate, [r[2] for r in pick.values()], chunksize=4)
        rows = [dict(fam=fam, p=r[1], pts=r[3], acc=e) for r, e in zip(pick.values(), ev)]
        pickle.dump(dict(rows=rows, trades={json.dumps(r[1], sort_keys=True): r[2] for r in pick.values()}), open(f'/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/s2_{fam}.pkl', 'wb'))
        print(f'== {fam}: {len(G2[fam])} configs, {len(rows)} sized, {time.time()-t0:.0f}s')
        for m in ACCTS:
            rr = sorted(rows, key=lambda x: -x['acc'][m]['tune']['per_day'] + 1000 * x['acc'][m]['tune']['burns'])[:3]
            for x in rr:
                A = x['acc'][m]
                print(f"  {m:16s} {A['size']:10s} {A['guard']:4s} tune {A['tune']['per_day']:6.0f} b{A['tune']['burns']} | TEST {A['test']['per_day']:6.0f} b{A['test']['burns']} worst {A['test']['worst_day']:6.0f} dips {A['test']['intraday_dips']} pass {A['test']['passes']} {A['test']['pass_days'][:3]} | full {A['full']['per_day']:5.0f} b{A['full']['burns']} | 25 {A['y2025']['per_day']:5.0f} b{A['y2025']['burns']} | {x['p']}")
        sys.stdout.flush()
