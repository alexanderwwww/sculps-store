import sys,json; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
from eng import S
L=PORTS['P4_greedy3']; P=prep(L); w=weights(L); print([s['name'] for s in L], [round(x,2) for x in w])
pol=dict(kind='cushion',R=1308.08,fmin=0.05)
r=sim(P,w,'D_eval150','full2026',pol=pol,ret_days=True)
d=np.array(r['daily']); dd=DAYS[(DAYS>='2026-01-01')&(DAYS<='2026-12-11')]
h2=dd>='2026-06-12'
print('H1',d[~h2].sum(),'H2',d[h2].sum(),'H2/day',d[h2].mean(),'H2 worst',d[h2].min(),'H2 best',d[h2].max(),'H2 win days',(d[h2]>0).mean())
print('H2 top5 days',np.sort(d[h2])[-5:], 'share of top day',d[h2].max()/d[h2].sum())
c=np.cumsum(d); print('cum at month ends',[ (str(dd[i]),round(c[i])) for i in range(0,len(dd),21)])
for f in ():
    for acc in ('D_eval150','C_direct150','B_direct50','A_eval50'):
        r=sim(P,w,acc,'test',pol=dict(kind='fixed',f=f)); print('fixed f',f,acc,round(r['per_day']),r['burns'],r['burn_days'][:6],r['worst'])
i=np.argmax(d); day=dd[i]; di=list(DAYS).index(day); print('best day',day, d[i])
for k,p in enumerate(P):
    for t in p['tr']:
        if t[0]//S<=di<=t[1]//S: print(L[k]['name'],DAYS[int(t[0]//S)],int(t[0]%S),DAYS[int(t[1]//S)],int(t[1]%S),t[2:],(t[4]-t[3])*t[2])
c=G['gold']['c'].reshape(ND,S); print('gold close prev/day', c[di-1,-1], c[di,-1], 'range', G['gold']['h'].reshape(ND,S)[di].max()-G['gold']['l'].reshape(ND,S)[di].min())
