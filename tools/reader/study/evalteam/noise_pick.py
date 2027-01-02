import sys,itertools,numpy as np
exec(open('noise_opt.py').read().split("res=[]")[0])
def isdd(rows):
    dd=0;pk=0;eq=0;dayp={}
    for d,p,m in rows:
        if d<'2025': dayp[d]=dayp.get(d,0)+p
    for d in sorted(dayp): eq+=dayp[d]; pk=max(pk,eq); dd=min(dd,eq-pk)
    return eq,dd
R=[]
for step,mult,vw,start in itertools.product((15,30,60),(0.75,1.0,1.25,1.5),(True,False),(600,630)):
    r=run(step,mult,vw,start); tot,dd=isdd(r); R.append((tot/abs(dd),tot,dd,step,mult,vw,start,r))
R.sort(key=lambda x:-x[0])
for x in R[:5]:
    y={}
    for d,p,m in x[7]: y[d[:4]]=y.get(d[:4],0)+p
    print(f"ratio {x[0]:.2f} IS {x[1]:+.0f} ISdd {x[2]:.0f} step{x[3]} x{x[4]} vwap{int(x[5])} start{x[6]} | 2025 {y['2025']:+.0f} 2026 {y['2026']:+.0f}")
write('noise_pick',R[0][7])
