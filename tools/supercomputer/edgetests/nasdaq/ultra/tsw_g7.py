import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    base = dict(SYS='pull', TF='D', N=5, TREND='leg', F1=0.382, TRIG='reject', SLF=1.0, TPF=-0.272, WIN=(9.5, 15.0), FLAT=True)
    extras = [{'N': n} for n in (3, 8, 10, 15, 22, 44)] + \
             [{'N': 5, 'F1': f} for f in (0.236, 0.5, 0.618)] + \
             [{'TF': 240, 'N': n, 'F1': 0.618, 'F2': 0.786, 'TRIG': 'touch'} for n in (12, 24, 36, 60)] + \
             [{'TF': 240, 'N': n, 'F1': 0.382, 'TRIG': 'reject'} for n in (6, 12, 24, 36, 60)] + \
             [{'TF': 240, 'N': n, 'F1': 0.5, 'F2': 0.786, 'TRIG': 'touch', 'TREND': 'hhhl'} for n in (24, 36)] + \
             [{'N': n, 'F1': 0.382, 'F2': 0.618, 'TRIG': 'touch'} for n in (5, 10)]
    cfg = [{**base, 'SETS': ({},)}]
    for e in extras:
        cfg.append({**base, 'SETS': ({}, e)})
        cfg.append({**base, 'SETS': (e, {})})
        cfg.append({**base, 'SETS': (e,)})
    print(len(cfg), 'configs'); t = time.time()
    res = run_grid(cfg, 'tsw_g7.json')
    I = 'IS (tune here) Jul25-Jun26'
    for x in res:
        s = x['s'][I]
        print(f"  IS ${s['profit']:+7,} ${s['per_week']:+4}/wk {s['trades']:3}tr win {s['win%']}% dd ${s['maxdd']:,} wday ${s['worst_day']:,} r/dd {s['profit']/max(1,s['maxdd']):.1f} A ${x['s']['Aug-Dec 2025']['profit']:+,} B ${x['s']['6 months before']['profit']:+,} {x['p']['SETS']}")
