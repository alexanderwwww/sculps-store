import sys, time; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from eng import *
D=Data()
for P in [dict(SIG='choch',TF=240,L=2,H=2), dict(SIG='choch',TF=60,L=2,H=1), dict(SIG='daily',Q=0.7,H=1),
          dict(SIG='sweep',H=2), dict(SIG='turn',X=0.75,H=1,SL=None), dict(SIG='agree',H=2),
          dict(SIG='choch',TF=240,L=2,H=2,FLAT=True), dict(SIG='choch',TF=240,L=2,H=2,ENTRY='fib'),
          dict(SIG='choch',TF=240,L=2,H=2,TRAIL=240,PF=0.5,PFL=0.1)]:
    t=time.time(); r=backtest(make(**P), data=D, room=NOLIM)
    s=stats(r, SUB_IS); print(round(time.time()-t,2), P, {k:(v['profit'],v['trades'],v['win%'],v['worst_day']) for k,v in s.items()})
    from collections import Counter; print('   ', Counter(t['why'] for t in r['trips']))
