import sys, numpy as np
sys.path.insert(0,'lib'); sys.path.insert(0,'.')
from asiaquant_lib import prep, simpos
Q=20
for inst,PV,cost,LIM,lab in (('nq',2,0.5,2000,'NASDAQ 20 MNQ'),('gold',10,0.2,500,'GOLD 20 MGC')):
    days,o,h,l,c=prep(inst)
    for A in ('A1','A2'):
        for mode in ('no stop','day stop','asia stop+reverse'):
            rows=[]
            for x in days:
                src=x[A]; s=np.sign(c[src[-1]]-o[src[0]])
                if s==0: continue
                e=c[src[-1]]; i0=src[-1]+1; iend=x['end']
                if mode=='no stop': st=e-s*1e9
                elif mode=='day stop': st=e-s*(LIM/(Q*PV))
                else: st=(l[src].min() if s>0 else h[src].max())
                p,w=simpos(s,e,st,Q,i0,iend,h,l,c,PV,cost,None,mode=='asia stop+reverse')
                rows.append((x['d'],p))
            P=np.array([r[1] for r in rows]); Y=np.array([r[0][:4] for r in rows])
            print(f"{lab} {A} {mode:18s}: days {len(P)} green {100*(P>0).mean():.0f}% total ${P.sum():+,.0f} avg ${P.mean():+,.0f}/day worst ${P.min():+,.0f} | "+" ".join(f"{y[2:]}:{P[Y==y].sum()/1000:+.0f}k" for y in sorted(set(Y))))
