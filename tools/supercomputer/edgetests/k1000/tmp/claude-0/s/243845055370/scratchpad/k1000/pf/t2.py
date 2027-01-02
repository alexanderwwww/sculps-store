import sys,pickle; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from acct import *
S_=pickle.load(open('streams.pkl','rb')); by={s['name']:s for s in S_}
P=prep([by['nq|sw4hT|NY|sl100|tr200|h1'],by['nq|orb30|tr|sl50|tp0']])
r=sim(P,[5,5],'A_eval50','tune',ret_days=True)
d=np.array(r['daily']); days=np.nonzero((DAYS>='2026-01-01')&(DAYS<='2026-06-11'))[0]
for i in np.argsort(d)[:4]: print(DAYS[days[i]], d[i])
di=list(DAYS).index('2026-04-13')
for k,p in enumerate(P):
    for t in p['tr']:
        if t[0]//S<=di<=t[1]//S: print(k,int(t[0]//S),int(t[0]%S),int(t[1]//S),int(t[1]%S),t[2:],(t[4]-t[3])*t[2])
c=G['nq']['c'].reshape(ND,S); print(c[di-1,-1],c[di,:5],c[di,-1])
