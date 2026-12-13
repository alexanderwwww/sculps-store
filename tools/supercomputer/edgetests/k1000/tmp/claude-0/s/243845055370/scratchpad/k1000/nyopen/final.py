import sys, pickle, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
from run import window
import core, stage6
B = '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/'
S4 = pickle.load(open(B + 's4_s5.pkl', 'rb')); S6 = pickle.load(open(B + 's6.pkl', 'rb'))
def find(S, fam, p):
    for x in S['res']:
        if x['fam'] == fam and x['p'] == p: return x, S['trades'][json.dumps([fam, p], sort_keys=True)]
C = [('onb_pyr', {'start': 0, 'lastentry': 30, 'stop': 15, 'step': 60, 'adds': 1, 'lock': 40, 'filt': 'vw+ema'}, S4),
     ('power_hour', {'T': 330, 'x': 0.2, 'stop': 20, 'trail': 30, 'filt': 'tr'}, S6),
     ('first_hour', {'T': 90, 'x': 0.2, 'stop': 100, 'R': 3, 'trail': None, 'filt': 'tr+vw+ema'}, S6)]
out = []
for fam, p, S in C:
    x, tr = find(S, fam, p)
    acc = {}
    for m in stage6.ACCTS:
        sz = x['acc'][m]['size']; sizer = stage6.SZ.get(sz) or __import__('stage4').SZ[sz]
        r = {}
        for w in ('tune', 'test', 'full', 'y2025'):
            t, nd = window(tr, w); a = core.account(t, nd, m, sizer, fitstop=True); dp = a.pop('daypnl')
            a['win_trades'] = round(float(np.mean([q[1] - 1.5 > 0 for q in t])), 3) if t else 0
            a['days'] = nd; a['trades'] = len(t); r[w] = a
        acc[m] = dict(size=sz, **r)
        T = r['test']; F = r['full']
        print(f"{fam:10s} {m:16s} {sz:10s} tune {r['tune']['per_day']:6.0f} | TEST {T['per_day']:6.0f}/d (ex best day {T['per_day_ex1']:5.0f}) b{T['burns']} worst {T['worst_day']:6.0f} best {T['best_day']:7.0f} dips {T['intraday_dips']} pass {T['passes']} {T['pass_days'][:3]} | FULL {F['per_day']:6.0f} b{F['burns']} pass {F['passes']} {F['pass_days'][:3]} | 2025 {r['y2025']['per_day']:5.0f} b{r['y2025']['burns']} | win {T['win_trades']} n{T['trades']}")
    out.append(dict(fam=fam, p=p, acc=acc))
json.dump(out, open(B + 'final_results.json', 'w'), indent=1, default=float)
