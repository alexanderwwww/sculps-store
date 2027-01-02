# Alex: "the 100% win version, I know it's fake, do it one time". HINDSIGHT ceiling, not tradeable:
# enter at the EXACT extreme where London burned the Asia liquidity (the London high if it took the Asia high -> short;
# the London low if it took the Asia low -> long), hold to 16:00 NY. Version 2 also picks the direction by hindsight
# (only the days the turn really came). 1 micro and 15 micros, $2/pt per micro, cost 0.5 pt.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); h,l,c=[x.astype(float) for x in (B.h,B.l,B.c)]; tod=B.hour.astype(int)*60+B.minute.astype(int); dd=B.ny_date
days,di=np.unique(dd,return_inverse=True); starts=np.r_[0,np.flatnonzero(np.diff(di))+1]; ends=np.r_[starts[1:],len(c)]
R=[]
for k,(a,b) in enumerate(zip(starts,ends)):
    t=tod[a:b]; ix=np.arange(a,b); A=ix[(t>=18*60)|(t<120)]; L=ix[(t>=120)&(t<480)]; X=ix[(t>=15*60+59)&(t<=16*60)]
    if len(A)<300 or len(L)<300 or len(X)==0: continue
    aH,aL=h[A].max(),l[A].min(); lH,lL=h[L].max(),l[L].min(); x=c[X[-1]]; yr=int(str(days[k])[:4])
    if lH>aH and lL>=aL: R.append((yr,lH-x-0.5))          # burned the high -> short from the exact top
    elif lL<aL and lH<=aH: R.append((yr,x-lL-0.5))        # burned the low  -> long from the exact bottom
    elif lH>aH and lL<aL: R.append((yr,max(lH-x,x-lL)-0.5))  # burned both: the better side (hindsight)
Y=np.array([r[0] for r in R]); P=np.array([r[1] for r in R])
for name,PP in (("V1 perfect entry at the burn extreme, turn direction",P),("V2 perfect entry + only the days the turn came",P[P>0])):
    YY=Y if PP is P else Y[P>0]
    print(f"== {name}: {len(PP)} days, win {100*(PP>0).mean():.0f}%, avg {PP.mean():.0f} pts/day")
    for m in (1,15):
        print(f"   {m:>2} micro: total ${2*m*PP.sum():+,.0f}, avg ${2*m*PP.mean():+,.0f}/day | by year: "+"  ".join(f"{y}: ${2*m*PP[YY==y].sum():+,.0f}" for y in sorted(set(YY))))
