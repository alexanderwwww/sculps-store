# Equivalence test: the clean final file must reproduce the research engine trade for trade. Prints no P&L.
import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
import nyo, ny_orb
from harness_any import Data, backtest
D = Data()
P = dict(SETUP='orb', ORM=15, SLA=0.2, TGT=2.0, TF='mom5', FIRST=False, WEND='13:00')
for label, kw_a, kw_b, room, mm in [('1 MNQ', dict(SIZE=1), dict(SIZE=1), 1e12, 1000),
                                     ('room 2000', dict(RISK=0.25, MAXQ=40), dict(RISK=0.25, MAXQ=40), 2000.0, 40),
                                     ('room 5000', dict(RISK=0.2, MAXQ=100), dict(RISK=0.2, MAXQ=100), 5000.0, 100)]:
    a = backtest(nyo.make(**P, **kw_a), data=D, room=room, max_micro=mm)
    b = backtest(ny_orb.make(**ny_orb.BEST, **kw_b), data=D, room=room, max_micro=mm)
    ta = [(t['entry'], t['exit'], t['side'], t['max'], round(t['pnl'], 6), t['why']) for t in a['trips']]
    tb = [(t['entry'], t['exit'], t['side'], t['max'], round(t['pnl'], 6), t['why']) for t in b['trips']]
    print(label, 'trades', len(ta), len(tb), 'IDENTICAL' if ta == tb and a['burns'] == b['burns'] else 'DIFFERENT')
    if ta != tb:
        for x, y in zip(ta, tb):
            if x != y: print('  first diff', D.ny(x[0]), x[:4], D.ny(y[0]), y[:4]); break
