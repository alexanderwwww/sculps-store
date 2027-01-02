import sys,pickle,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter')
exec(open('search2.py').read().split("res=[]; CN={}")[0])
res=pickle.load(open('search2_res.pkl','rb'))
cd={G:dict(conds(F630 if G==630 else F600)) for G in (600,630)}
def rep(key,G,stp,n_,TP,cn):
    if key not in sim.T: sim.T[key]=build(G,stp,n_,TP)
    tab=daytab(key,cd[G][cn],np.full(len(X['d']),n_))
    s=[]
    for per in ('IS','2025','2026'):
        a=stats(tab,per,10); b=stats(tab,per,20); s.append(f"{per}: p10 {a[0]:4.1f} f10 {a[1]:4.1f} | p20 {b[0]:4.1f} f20 {b[1]:4.1f} med {b[2]}")
    ntr=sum(1 for d in sim.T[key] if cd[G][cn][sim.di[d]])
    print(f"{key} | {cn} | trade days {ntr}\n   "+"\n   ".join(s))
seen=set()
for r in res[:8]: rep(*r[3:9])
print('--- same configs, no filter')
for k in ('drv630_0.4_n10_tp1550','drv630_ext_n12_tp1550','drv600_0.4_n15_tp1550','drv630_0.4_n12_tp1550'):
    _,g,s,n,t=k.split('_') if False else (None,)+tuple(k.split('_'))
    G=int(g[3:]); stp=s if s=='ext' else float(s); rep(k,G,stp,int(n[1:]),int(t[2:]),'all')
