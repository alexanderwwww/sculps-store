import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *
t0=time.time(); D=Data(); t1=time.time()
print('Data build', round(t1-t0,2), 's, days', len(D.days))
from collections import Counter
cnt=Counter(D.day_last[k]-D.day_first[k]+1 for k in range(len(D.days))); print('bars/day', sorted(cnt.items()))
k=200; print(D.days[k], [(D.hr[i],D.mn[i]) for i in range(D.day_first[k], D.day_last[k]+1)])
# weekdays present
print(Counter(D.wd[D.day_first[k]] for k in range(len(D.days))))
class Nop:
    def on_bar(self,i,ctx): return None
t0=time.time(); r=backtest(lambda D: Nop(), data=D); print('backtest nop', round(time.time()-t0,2))
# 09:30 bar presence
m=sum(1 for k in range(len(D.days)) if any(D.hr[i]==9 and D.mn[i]==30 for i in range(D.day_first[k], D.day_last[k]+1)))
print('days with 09:30 bar', m)
# typical size: 09:30 bar range and daily range in points
import statistics as st
rg=[D.h[i]-D.l[i] for i in range(D.n) if D.hr[i]==9 and D.mn[i]==30]
print('09:30 bar median range', st.median(rg), 'daily range median', st.median([D.dH[k]-D.dL[k] for k in range(len(D.days))]))
