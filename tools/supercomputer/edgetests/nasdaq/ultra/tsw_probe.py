import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *
import numpy as np
D = Data()
nd = len(D.days)
# RTH open (09:30 bar open) and 16:00 bar open (exit) per day
rth_o = [None]*nd; rth_x = [None]*nd; rth_h=[None]*nd; rth_l=[None]*nd
for i in range(D.n):
    k = D.dayidx[i]
    if D.hr[i] == 9 and D.mn[i] == 30: rth_o[k] = D.o[i]
    if D.hr[i] == 16 and D.mn[i] == 0: rth_x[k] = D.o[i]
for k in range(nd):
    if rth_o[k] is None or rth_x[k] is None: continue
    idx=[i for i in range(D.day_first[k], D.day_last[k]+1) if (D.hr[i],D.mn[i])>=(9,30) and D.hr[i]<16]
    rth_h[k]=max(D.h[i] for i in idx); rth_l[k]=min(D.l[i] for i in idx)
C = np.array(D.dC); H=np.array(D.dH); L=np.array(D.dL); O=np.array(D.dO)
def per(name):
    a,b = PERIODS[name]; return [k for k in range(nd) if a <= D.days[k] < b]
def feat(k, kind, N):
    # uses completed days < k
    if k - N - 1 < 0: return 0
    if kind == 'sma':
        return 1 if C[k-1] > C[k-N:k].mean() else -1
    if kind == 'mom':
        return 1 if C[k-1] > C[k-1-N] else -1
    if kind == 'don':  # position in N-day channel
        hh = H[k-N:k].max(); ll = L[k-N:k].min()
        x = (C[k-1]-ll)/(hh-ll); return 1 if x > 0.5 else -1
    if kind == 'prev':
        return 1 if C[k-1] > C[k-2] else -1
for name in ['IS (tune here) Jul25-Jun26','Aug-Dec 2025','6 months before','OOS last 6 months']:
    ks = [k for k in per(name) if rth_o[k] is not None and rth_x[k] is not None]
    print('==', name, len(ks), 'days; mean RTH move', round(np.mean([rth_x[k]-rth_o[k] for k in ks]),1), 'mean overnight (prev 16:30 close->09:30)', round(np.mean([rth_o[k]-C[k-1] for k in ks]),1))
    for kind in ['sma','mom','don','prev']:
        row=[]
        for N in ([5,10,20,50] if kind!='prev' else [1]):
            s = [feat(k,kind,N) for k in ks]
            rth = [s_*(rth_x[k]-rth_o[k]) for s_,k in zip(s,ks)]
            on = [s_*(rth_o[k]-C[k-1]) for s_,k in zip(s,ks)]
            full = [s_*(C[k]-C[k-1]) for s_,k in zip(s,ks)]
            row.append(f"{kind}{N}: rth {np.mean(rth):+6.1f} ovn {np.mean(on):+6.1f} full {np.mean(full):+6.1f} long% {100*np.mean(np.array(s)>0):.0f}")
        print('   ' + ' | '.join(row))
