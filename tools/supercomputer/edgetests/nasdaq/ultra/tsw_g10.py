import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    S2 = {'TF': 240, 'N': 36, 'F1': 0.618, 'F2': 0.786, 'TRIG': 'touch'}
    base = dict(SYS='pull', TF='D', N=5, TREND='leg', F1=0.382, TRIG='reject', SLF=1.0, TPF=-0.272, WIN=(9.5, 15.0), FLAT=True, SETS=({}, S2))
    cfg = []
    for ADDS in (1, 2, 3):
        for ADDSTEP in (0.2, 0.25, 0.3, 0.4):
            for ADDF in (1.0, 2.0, 3.0):
                for LOCK in (0.0, 0.5):
                    cfg.append({**base, 'ADDS': ADDS, 'ADDSTEP': ADDSTEP, 'ADDF': ADDF, 'LOCK': LOCK})
    res = run_grid(cfg, 'tsw_g10.json')
    I = 'IS (tune here) Jul25-Jun26'
    for x in res:
        s = x['s'][I]; p = x['p']
        print(f"  ADDS {p['ADDS']} step {p['ADDSTEP']} F {p['ADDF']} lock {p['LOCK']} | IS ${s['profit']:+7,} ${s['per_week']:+4}/wk {s['trades']:3}tr win {s['win%']}% dd ${s['maxdd']:,} wtrade ${s['worst_trade']:,} wday ${s['worst_day']:,} r/dd {s['profit']/max(1,s['maxdd']):.1f} max{s['max_micro']} A ${x['s']['Aug-Dec 2025']['profit']:+,} B ${x['s']['6 months before']['profit']:+,}")
