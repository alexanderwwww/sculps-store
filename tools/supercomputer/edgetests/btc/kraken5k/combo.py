import sys, datetime as dt, numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/btceval')
from eng import load, simulate, summary, evals
import strats as S
t,o,h,l,c=load(sys.argv[1]); X=S.ctx(t,o,h,l,c)
ts=lambda y,m,d: int(dt.datetime(y,m,d,tzinfo=dt.timezone.utc).timestamp())
P25=(ts(2025,1,1),ts(2026,1,1)); P26=(ts(2026,1,1),ts(2027,1,1)); PQ=(ts(2026,10,1),ts(2027,1,1))
L=S.orb(t,o,h,l,c,X,start=(3,0),mins=60,until=(8,0),stopmode='range',tf='4h')
N=S.orb(t,o,h,l,c,X,start=(9,30),mins=60,until=(12,0),stopmode='range',tf='4h')
both=sorted(L+N)
for lab,sig in (('London 10:00-11:00 Athens range',L),('New York 16:30-17:30 Athens range',N),('both',both)):
    for ex in (dict(tp_r=3,trail_r=None),dict(tp_r=None,trail_r=2.0)):
        for risk in (30,50):
            tr=simulate(t,h,l,c,sig,risk,**ex)
            a=summary(tr,*P25); b=summary(tr,*P26); q=summary(tr,*PQ)
            print(f"{lab:36} {'TP 3R' if ex['tp_r'] else 'trail 2R'} risk ${risk}: 2025 pass {a['passes']}/{a['passes']+a['fails']} ({a['passrate']}%) net ${a['net']:+} | 2026 pass {b['passes']}/{b['passes']+b['fails']} ({b['passrate']}%) net ${b['net']:+}, win {b['win']:.0f}%, {b['n']} trades, median {b['days_to_pass']} days to pass | Oct-Dec 2026 net ${q['net']:+} pass {q['passes']}/{q['passes']+q['fails']}")
