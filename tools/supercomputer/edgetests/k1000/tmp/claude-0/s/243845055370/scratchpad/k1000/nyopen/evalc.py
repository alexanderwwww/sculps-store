import sys, pickle, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
from run import window, ptstats, WI
import core
FAMS = ['orb', 'vwap_pb', 'first_hour', 'trend_day', 'gap', 'level_break', 'orb_fvg', 'fib_drive', 'macd_cross', 'power_hour']
SIZERS = {}
for q in (5, 10, 20, 40, 60, 100): SIZERS[f'fix{q}'] = core.fixed(q)
for f in (0.1, 0.15, 0.25, 0.35, 0.5): SIZERS[f'room{f}'] = core.roomsize(f)
ACCTS = ['A_eval50', 'B_direct50', 'C_direct150', 'D_eval150', 'D_eval150_nodll']

def acct(tr, w, m, sz):
    t, nd = window(tr, w); r = core.account(t, nd, m, SIZERS[sz]); r.pop('daypnl'); return r

if __name__ == '__main__':
    cands = []
    for fam in FAMS:
        S = pickle.load(open(f'/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/scr_{fam}.pkl', 'rb'))
        rows = [r for r in S['rows'] if r['tune']['n'] >= 15 and r['tune']['ppd'] > 3]
        rows.sort(key=lambda r: -r['tune']['ppd']); top = rows[:15]
        rows.sort(key=lambda r: -r['tune']['calmar']); top += rows[:15]
        seen = set()
        for r in top:
            if r['i'] in seen: continue
            seen.add(r['i']); cands.append((fam, r, S['trades'][r['i']]))
    print(len(cands), 'candidates')
    res = []
    for fam, r, tr in cands:
        for m in ACCTS:
            best = None
            for sz in SIZERS:
                a = acct(tr, 'tune', m, sz)
                score = a['per_day'] - 400 * a['burns']   # tune choice: profit, burns punished
                if best is None or score > best[0]: best = (score, sz, a)
            _, sz, a = best
            res.append(dict(fam=fam, p=r['p'], acct=m, size=sz, tune=a, test=acct(tr, 'test', m, sz), full=acct(tr, 'full', m, sz), y2025=acct(tr, 'y2025', m, sz)))
    json.dump(res, open('/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/evalc.json', 'w'), default=str)
    for m in ACCTS:
        rr = [x for x in res if x['acct'] == m]
        rr.sort(key=lambda x: -(min(x['test']['per_day'], x['tune']['per_day']) - 500 * x['test']['burns']))
        print('====', m)
        for x in rr[:6]:
            print(f"{x['fam']:11s} {x['size']:9s} tune {x['tune']['per_day']:7.0f}/d b{x['tune']['burns']} | TEST {x['test']['per_day']:7.0f}/d b{x['test']['burns']} worst {x['test']['worst_day']} pass {x['test']['passes']} {x['test']['pass_days'][:4]} | full {x['full']['per_day']:6.0f} b{x['full']['burns']} | 2025 {x['y2025']['per_day']:6.0f} b{x['y2025']['burns']} | {x['p']}")
