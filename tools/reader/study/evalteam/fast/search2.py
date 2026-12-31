import sys,itertools,pickle,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter'); import sim
from sim import X,alld,stats,daytab
exec(open('search.py').read().split("res=[]")[0].split("from sim import *")[1])
P=pickle.load(open('paths.pkl','rb')); COST=0.5
def exitp(fav,adv,cl,r,t):
    hs=np.flatnonzero(adv>=r); ht=np.flatnonzero(fav>=t) if np.isfinite(t) else np.array([],int)
    i_s=hs[0] if len(hs) else 10**6; i_t=ht[0] if len(ht) else 10**6
    if i_s==10**6 and i_t==10**6: return cl[-1]-COST, float(adv.max())
    if i_s<=i_t: return -r-COST, r
    return t-COST, float(adv[:i_t+1].max())
def build(G,stp,n,TP):
    dd={}
    for d,(s,fav,adv,cl) in P[G].items():
        i=sim.di.get(d)
        if i is None or np.isnan(X['atr'][i]): continue
        if stp=='ext':
            r=float(np.where(s>0,X['c30']-X['l30'],X['h30']-X['c30'])[i] if G==600 else np.where(s>0,X['c60']-X['l60'],X['h60']-X['c60'])[i])
            if r<=0: continue
        else: r=float(stp)*X['atr'][i]
        t=TP/(2*n) if TP else np.inf
        dd[d]=[exitp(fav,adv,cl,r,t)]
    return dd
res=[]; CN={}
for G in (600,630):
    C1=conds(F630 if G==630 else F600); CN[G]=C1
    for stp in ('ext',0.15,0.25,0.4):
        for n_ in (4,6,8,10,12,15):
            for TP in (0,1000,1300,1550,2000):
                key=f'drv{G}_{stp}_n{n_}_tp{TP}'; sim.T[key]=build(G,stp,n_,TP); sz=np.full(len(X['d']),n_)
                for cn,cm in C1:
                    p,f,md=stats(daytab(key,cm,sz),'IS',10); res.append((p,f,md,key,G,stp,n_,TP,cn))
        print(G,stp,max(r[0] for r in res),flush=True)
res.sort(key=lambda r:(-r[0],r[1])); pickle.dump(res,open('search2_res.pkl','wb'))
for r in res[:30]: print(f"IS pass10 {r[0]:5.1f} fail {r[1]:5.1f} med {r[2]} | {r[3]} | {r[8]}")
