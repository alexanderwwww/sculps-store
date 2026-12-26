import sys, pickle, numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from eng import DAYS
W={'tune':('2026-01-01','2026-06-11'),'test':('2026-06-12','2026-12-11'),'y25':('2025-01-01','2025-12-31')}
M={k:(DAYS>=a)&(DAYS<=b) for k,(a,b) in W.items()}
def stats(p,k):
    x=p[M[k]]; c=np.cumsum(x); dd=(np.maximum.accumulate(np.concatenate(([0],c)))[1:]-c).max()
    return x.sum()/len(x), dd, x.min()
if __name__=='__main__':
    S=pickle.load(open('streams.pkl','rb'))
    rows=[]
    for s in S:
        r={k:stats(s['pnl'],k) for k in W}
        rows.append((s['name'],len(s['tr']),r))
    for inst in ('nq','gold'):
        R=[x for x in rows if x[0].startswith(inst)]
        R.sort(key=lambda x:-x[2]['tune'][0]/max(x[2]['tune'][1],1))
        print('=====',inst,'top by tune per-day / tune maxDD (per 1 micro)')
        for n,nt,r in R[:30]:
            print(f"{n:42} tr{nt:4} | tune {r['tune'][0]:6.1f}/d dd{r['tune'][1]:6.0f} | test {r['test'][0]:6.1f}/d dd{r['test'][1]:6.0f} | y25 {r['y25'][0]:6.1f}/d dd{r['y25'][1]:6.0f}")
        R.sort(key=lambda x:-x[2]['tune'][0])
        print('-- top by tune per-day')
        for n,nt,r in R[:12]:
            print(f"{n:42} tr{nt:4} | tune {r['tune'][0]:6.1f}/d dd{r['tune'][1]:6.0f} | test {r['test'][0]:6.1f}/d dd{r['test'][1]:6.0f} | y25 {r['y25'][0]:6.1f}/d dd{r['y25'][1]:6.0f}")
        print('positive in tune:',sum(x[2]['tune'][0]>0 for x in R),'of',len(R),' positive tune&test:',sum(x[2]['tune'][0]>0 and x[2]['test'][0]>0 for x in R),' all3:',sum(x[2]['tune'][0]>0 and x[2]['test'][0]>0 and x[2]['y25'][0]>0 for x in R))
