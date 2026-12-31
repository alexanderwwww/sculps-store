# Random-direction control: same entry time, stop, target, size, filter; direction = coin flip. 20 seeds.
import sys,pickle,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter')
exec(open('blind.py').read().split("res=pickle.load")[0])
cd={G:dict(conds(F630 if G==630 else F600)) for G in (600,630)}
P0=P[630]
for cn in ('adrv30>=q0.4(0.14)','all'):
    acc={per:[] for per in ('IS','2025','2026')}
    for seed in range(20):
        rng=np.random.default_rng(seed); dd={}
        for d,(s,fav,adv,cl) in P0.items():
            i=sim.di.get(d)
            if i is None or np.isnan(X['atr'][i]): continue
            if rng.random()<0.5: fav,adv,cl=adv,fav,-cl
            dd[d]=[exitp(fav,adv,cl,0.4*X['atr'][i],1550/20)]
        sim.T['ctl']=dd; tab=daytab('ctl',cd[630][cn],np.full(len(X['d']),10))
        for per in acc: acc[per].append(stats(tab,per,10)[:2])
    print(cn,' '.join(f"{per}: p10 {np.mean([a for a,b in v]):.1f} f10 {np.mean([b for a,b in v]):.1f}" for per,v in acc.items()))
# trade-level stats of the real rule
sim.T['real']=build(630,0.4,10,1550); m=cd[630]['adrv30>=q0.4(0.14)']
for lo,hi in (('2020','2025'),('2025','2026'),('2026','2027')):
    pn=[sim.T['real'][d][0][0] for d in sim.T['real'] if lo<=d<hi and m[sim.di[d]]]
    pn=np.array(pn); print(lo,'n',len(pn),'win% hitTP',round(100*np.mean(pn>=1550/20-0.6),1),'win%>0',round(100*np.mean(pn>0),1),'mean pts',round(pn.mean(),2),'mean $ at 10',round(pn.mean()*20))
