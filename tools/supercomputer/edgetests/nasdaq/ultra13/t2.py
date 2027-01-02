import sys, time; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from eng import *
for P in [dict(SIG='choch',TF=240,L=2,H=2,TRAIL=240,PF=0.5,PFL=0.1), dict(SIG='choch',TF=60,L=2,H=1,BRK='ctf',BOS=True),
          dict(SIG='daily',Q=0.7,H=1,DAYC='rth',FLAT=True), dict(SIG='sweep',H=2,FLAT=True,ENTRY='fib'),
          dict(SIG='agree',H=2,FILT='both',ENTRY='sess',SESS='london'), dict(SIG='turn',X=0.75,H=1,SL=None,FLAT=True,RISK=0.3,SLA=0.5),
          dict(SIG='choch',TF=240,L=2,H=3,FLAT=True,ENTRY='fib',TRAIL=60,PF=0.3)]:
    print(P, lookahead_check(make(**P), room=2000), lookahead_check(make(**P), room=NOLIM))
