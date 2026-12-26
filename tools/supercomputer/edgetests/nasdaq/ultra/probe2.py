import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *
D=Data()
for k in range(len(D.days)):
    nb=D.day_last[k]-D.day_first[k]+1
    if nb!=45:
        f,l=D.day_first[k],D.day_last[k]
        print(D.days[k], D.days[k].strftime('%a'), nb, 'first', D.ny(f).strftime('%m-%d %H:%M'), 'last', D.ny(l).strftime('%m-%d %H:%M'))
# check open of next bar vs close of prev (gap) inside RTH
import statistics as st
g=[abs(D.o[i+1]-D.c[i]) for i in range(D.n-1) if 9<=D.hr[i]<=15 and D.tday[i]==D.tday[i+1]]
print('median |open-prevclose| RTH', st.median(g), 'max', max(g))
