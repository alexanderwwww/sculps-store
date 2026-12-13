import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from eng import *
H1=bars.load('nq','1h'); H4=bars.load('nq','4h')
def pivots(B):
    h=B.h.astype(float); l=B.l.astype(float); sh=np.full(len(h),np.nan); sl=np.full(len(h),np.nan); ch=cl=np.nan
    for i in range(4,len(h)):
        if h[i-2]>max(h[i-4],h[i-3],h[i-1],h[i]): ch=h[i-2]
        if l[i-2]<min(l[i-4],l[i-3],l[i-1],l[i]): cl=l[i-2]
        sh[i]=ch; sl[i]=cl
    return sh,sl
sh,sl=pivots(H4); j=bars.htf_index(H1,H4); g=bar_g(H1)
hc=H1.c.astype(float); cm=(H1.hour.astype(int)*60+H1.minute.astype(int)+60)
ok=(j>=5)&(cm>=600)&(cm<=960)&(g>=0)
jj=np.where(j<0,0,j)
d=np.where(hc>sh[jj],1,np.where(hc<sl[jj],-1,0))*ok
import time; t=time.time()
st=run_sig('nq',g,d,SL=100,TR=200,hold=3*1440)
print(len(st['tr']),time.time()-t)
p=daily_pnl(st)*10
m=(DAYS>='2026-06-12')&(DAYS<='2026-12-11'); print('test/day',p[m].sum()/m.sum(), m.sum())
m=(DAYS>='2026-01-01')&(DAYS<='2026-06-11'); print('tune/day',p[m].sum()/m.sum())
