import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *
D = Data()
S2 = {'TF': 240, 'N': 36, 'F1': 0.618, 'F2': 0.786, 'TRIG': 'touch'}
base = dict(SYS='pull', TF='D', N=5, TREND='leg', F1=0.382, TRIG='reject', SLF=1.0, TPF=-0.272, WIN=(9.5, 15.0), FLAT=True, SETS=({}, S2))
for name, extra in [('no adds', {}), ('ADDS1 .25 F1', dict(ADDS=1, ADDSTEP=0.25)), ('ADDS2 .25 F1', dict(ADDS=2, ADDSTEP=0.25)), ('ADDS2 .25 F2', dict(ADDS=2, ADDSTEP=0.25, ADDF=2.0)),
                    ('ADDS3 .25 F2', dict(ADDS=3, ADDSTEP=0.25, ADDF=2.0)), ('ADDS3 .25 F3', dict(ADDS=3, ADDSTEP=0.25, ADDF=3.0)), ('ADDS3 .2 F3', dict(ADDS=3, ADDSTEP=0.2, ADDF=3.0))]:
    r = backtest(make(**base, **extra), data=D, room=1e12)
    out = []
    for pn, (a, b) in ISP.items():
        days = sorted((v for d, v in r['daily'].items() if a <= d < b), reverse=True)
        out.append(f"{pn[:8]} ${sum(days):+,.0f} -best ${sum(days[1:]):+,.0f} -top3 ${sum(days[3:]):+,.0f}")
    print(f"{name:14}", ' | '.join(out))
