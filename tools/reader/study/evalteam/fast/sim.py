# Eval sim identical in rules to ../evalsim.py (target +3000, trailing 2000 EOD incl. intraday open-loss touch, trail stops at start,
# best day <= 50% of profit, day stop at -DS $ after the trade that crosses it), but with per-day size and a day filter.
import pickle,numpy as np
alld=[l.strip() for l in open('/tmp/claude-0/s/243845055370/scratchpad/evalteam/days.txt')]
X=pickle.load(open('/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter/feat.pkl','rb'))
T=pickle.load(open('/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter/trades.pkl','rb'))
di={d:i for i,d in enumerate(X['d'])}
def daytab(sysname,mask,size,DS=1000):
    """per calendar day in alld: (worst intraday $, day $) or None"""
    out=[]
    for d in alld:
        i=di.get(d); tr=T[sysname].get(d)
        if i is None or tr is None or not mask[i] or size[i]<=0: out.append(None); continue
        PT=2.0*size[i]; day=0; worst=0
        for p,mae in tr:
            worst=min(worst,day-mae*PT); day+=p*PT
            if day<=-DS: break
        out.append((worst,day))
    return out
def run(tab,s,maxd):
    bal=hwm=best=0
    for n,k in enumerate(range(s,min(s+maxd,len(alld))),1):
        x=tab[k]; worst,day=x if x else (0,0)
        floor=min(hwm-2000,0) if hwm<2000 else 0
        if bal+worst<=floor or bal+day<=floor: return 0,n
        bal+=day; best=max(best,day); hwm=max(hwm,bal)
        if bal>=3000 and best<=0.5*bal: return 1,n
    return 2,n
PER={'IS':('2020-02-01','2024-12-31'),'2025':('2025-01-01','2025-12-31'),'2026':('2026-01-01','2026-12-18')}
def stats(tab,per,maxd):
    lo,hi=PER[per]; st=[k for k,d in enumerate(alld) if lo<=d<=hi]
    R=[run(tab,s,maxd) for s in st]; p=[n for r,n in R if r==1]
    return 100*len(p)/len(st),100*sum(r==0 for r,_ in R)/len(st),(int(np.median(p)) if p else None)
