import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from eng import *
from collections import Counter
D=Data()
r=backtest(make(SIG='choch',TF=240,L=2,H=2,FLAT=True), data=D, room=NOLIM)
print(Counter((D.hr[t['entry']],D.mn[t['entry']]) for t in r['trips']).most_common(8))
print(Counter((D.hr[t['exit']],D.mn[t['exit']]) for t in r['trips']).most_common(8))
for t in r['trips'][:12]:
    print(D.ny(t['entry']), D.ny(t['exit']), t['side'], round(t['pnl']), t['why'], t['max'])
r=backtest(make(SIG='choch',TF=240,L=2,H=2), data=D, room=NOLIM)
for t in r['trips'][:12]:
    print(D.ny(t['entry']), D.ny(t['exit']), t['side'], round(t['pnl']), t['why'], t['max'])
