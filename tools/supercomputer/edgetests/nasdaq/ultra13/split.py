import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from final import *
D=Data()
for nm,P in (('FLAT',BEST),('NIGHT',BEST_NIGHT)):
    r=backtest(make(**P),data=D,room=NOLIM)
    for pn in ('IS (tune here) Jul25-Jun26','OOS last 6 months'):
        a,b=PERIODS[pn]
        g={}
        for t in r['trips']:
            if not (a<=D.tday[t['entry']]<b): continue
            h=D.hr[t['entry']]; m=D.mn[t['entry']]
            key = ('09:30 open' if (h,m)==(9,30) else 'in session') if nm=='FLAT' else ('Asia 18-03' if (h>=18 or h<3) else 'London 03-09:30' if (h,m)<(9,30) else 'NY 09:30-16')
            x=g.setdefault(key,[0,0,0]); x[0]+=1; x[1]+=t['pnl']; x[2]+=t['pnl']>0
        whys={}
        for t in r['trips']:
            if a<=D.tday[t['entry']]<b: whys[t['why']]=whys.get(t['why'],0)+1
        print(nm, pn.split(' ')[0], {k:(v[0], round(v[1]), f"{round(100*v[2]/v[0])}%") for k,v in g.items()}, whys)
