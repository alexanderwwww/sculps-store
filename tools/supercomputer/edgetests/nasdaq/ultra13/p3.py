import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from pert import *
D=Data()
ON2=dict(SIG='agree', L4=3, L1=1, L30=3, FILT='h20', H=1, SL='orig', PF=0.5, PFL=0.1, TRAIL=60, FLAT=False, SLA=0.6)
for w in ((),(2,)):
    P=dict(ON2); P['WSKIP']=w
    s=stats(backtest(make(**P),data=D,room=NOLIM),SUB_IS)
    print('WSKIP',w, {k:(v['profit'],v['trades'],v['win%'],v['worst_day']) for k,v in s.items()})
# weekday split of entries for the two picks, IS only
FL=dict(SIG='choch', TF=60, L=3, BRK='c30', FILT='h20', FN=24, H=1, SL=None, SLA=0.5, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True)
for nm,P in (('flat',FL),('night',dict(ON2))):
    r=backtest(make(**P),data=D,room=NOLIM)
    a,b=PERIODS[IS]
    from collections import defaultdict
    w=defaultdict(lambda:[0,0,0])
    for t in r['trips']:
        if a<=D.tday[t['entry']]<b:
            x=w[D.wd[t['entry']]]; x[0]+=1; x[1]+=t['pnl']; x[2]+=t['pnl']>0
    print(nm, {d:(v[0],round(v[1]),round(100*v[2]/v[0])) for d,v in sorted(w.items())})
