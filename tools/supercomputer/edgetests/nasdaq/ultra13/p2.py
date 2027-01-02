import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from pert import *
D=Data()
FL1=dict(SIG='choch', TF=30, L=4, BRK='c30', FILT='h20', FN=24, H=1, SL=None, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True)
FL2=dict(SIG='choch', TF=60, L=3, BRK='c30', FILT='h20', FN=24, H=1, SL=None, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True)
ON2=dict(SIG='agree', L4=3, L1=1, L30=3, FILT='h20', H=1, SL='orig', PF=0.5, PFL=0.1, TRAIL=60, WSKIP=(2,), FLAT=False)
for nm,B in (('FL1',FL1),('FL2',FL2),('ON2',ON2)):
    for sla in (0.3,0.4,0.5,0.6,0.8,1.0):
        P=dict(B); P['SLA']=sla
        s=stats(backtest(make(**P),data=D,room=NOLIM),SUB_IS)
        print(nm,'SLA',sla, {k:(v['profit'],v['win%'],v['worst_day']) for k,v in s.items()})
