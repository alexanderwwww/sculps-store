import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from eng import *
D=Data()
C=[dict(SIG='choch',TF=60,L=3,BRK='ctf',FILT='h20',H=1,SL=None,FLAT=True),
   dict(SIG='agree',L4=2,L1=1,L30=3,FILT='agree',H=1,SL=None,FLAT=True),
   dict(SIG='agree',L4=2,L1=1,L30=3,FILT='agree',H=1,SL='orig',FLAT=False),
   dict(SIG='choch',TF=60,L=2,H=1,SL='orig',FLAT=False),
   dict(SIG='choch',TF=30,L=2,H=1,SL='orig',FLAT=False)]
for P in C:
    out=[]
    for side in (1,-1):
        r=backtest(make(SIDE=side,**P),data=D,room=NOLIM); s=stats(r,SUB_IS)
        out.append({k:v['profit'] for k,v in s.items()})
    print(P); print('   long', out[0]); print('   short', out[1])
# buy and hold IS
k0=next(k for k,d in enumerate(D.days) if d>=PERIODS[IS][0]); k1=max(k for k,d in enumerate(D.days) if d<PERIODS[IS][1])
print('IS NQ move pts', D.dO[k0], D.dC[k1], D.dC[k1]-D.dO[k0], '20 MNQ $', round((D.dC[k1]-D.dO[k0])*40))
