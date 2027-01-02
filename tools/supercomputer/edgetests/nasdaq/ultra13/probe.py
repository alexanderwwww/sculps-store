import sys, time; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *
t=time.time(); D=Data(); print('data',time.time()-t, D.n, len(D.days), D.ny(0), D.ny(D.n-1))
from collections import Counter
print(Counter((D.hr[i],D.mn[i]) for i in range(D.n)).most_common(50)[-10:])
print(sorted(Counter((D.hr[i],D.mn[i]) for i in range(D.n)).items())[:60])
# bars per day
print(Counter(D.day_last[k]-D.day_first[k]+1 for k in range(len(D.days))))
print([ (D.days[k], D.wd[D.day_first[k]], D.day_last[k]-D.day_first[k]+1) for k in range(len(D.days)) if D.day_last[k]-D.day_first[k]+1<40][:30])

