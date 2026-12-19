import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from eng import *
D=Data(); A=adr(D)
import statistics
ks=[k for k,d in enumerate(D.days) if A[k]]
print('ADR median pts', statistics.median(A[k] for k in ks), 'min', min(A[k] for k in ks), 'max', max(A[k] for k in ks))
P=dict(SIG='choch', TF=30, L=4, BRK='c30', FILT='h20', FN=24, H=1, SL=None, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True, SLA=0.5, RISK=0.3, MAXQ=40)
r=backtest(make(**P), data=D, room=2000, max_micro=40)
print(len(r['trips']), r['burns'][:5])
for t in r['trips'][:10]: print(D.ny(t['entry']), D.ny(t['exit']), t['side'], round(t['pnl']), t['why'], t['max'])
