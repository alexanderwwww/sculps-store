# Alex: same London burn plan (2 micros, 1 out at 16:00 NY, 1 held to next day's 16:00 NY) but with his eyes-stop:
# get out of BOTH micros the moment a 15-minute candle CLOSES beyond the entry (above it on a short, below on a long).
# Entry versions: (a) at the 1m close back inside Asia (live), (b) a limit right AT the Asia level that was burned
# (filled as price runs through it) - "my entry is the absolute limit, the burn". NQ 1m 2020 -> 18 Dec 2026.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; tod=B.hour.astype(int)*60+B.minute.astype(int); dd=B.ny_date
days,di=np.unique(dd,return_inverse=True); starts=np.r_[0,np.flatnonzero(np.diff(di))+1]; ends=np.r_[starts[1:],len(c)]
close_idx={}
for k,(a,b) in enumerate(zip(starts,ends)):
    t=tod[a:b]; E=np.arange(a,b)[(t>=15*60+59)&(t<=16*60)]
    if len(E): close_idx[k]=E[-1]
q15=(tod%15==14)            # the last 1m bar of every 15-minute candle -> its close is the 15m close
res={}
for k,(a,b) in enumerate(zip(starts,ends)):
    t=tod[a:b]; ix=np.arange(a,b); A=ix[(t>=18*60)|(t<120)]; L=ix[(t>=120)&(t<480)]
    if len(A)<300 or len(L)<300 or k not in close_idx or k+1 not in close_idx: continue
    aH,aL=h[A].max(),l[A].min(); yr=int(str(days[k])[:4]); x1=close_idx[k]; x2=close_idx[k+1]
    burn=None
    for i in L:
        if h[i]>aH: burn=(i,-1,aH); break
        if l[i]<aL: burn=(i,1,aL); break
    if burn is None: continue
    i0,s,lv=burn; V={'(b) limit AT the burned Asia level':(i0,lv)}
    for i in L[L>=i0]:
        if (s==-1 and c[i]<aH) or (s==1 and c[i]>aL): V['(a) 1m close back inside']=(i,c[i]); break
    for vn,(e,ep) in V.items():
        if e>=x1: continue
        stop=None
        for j in range(e+1,x2+1):
            if q15[j] and ((s==-1 and c[j]>ep) or (s==1 and c[j]<ep)): stop=j; break
        if stop is not None and stop<=x1: p=2*((c[stop]-ep)*s-0.5); how='stopped'   # both micros out
        elif stop is not None: p=((c[x1]-ep)*s-0.5)+((c[stop]-ep)*s-0.5); how='runner stopped'
        else: p=((c[x1]-ep)*s-0.5)+((c[x2]-ep)*s-0.5); how='full'
        res.setdefault(vn,[]).append((yr,2*p,how))
for vn,v in sorted(res.items()):
    Y=np.array([x[0] for x in v]); P=np.array([x[1] for x in v]); Hw=np.array([x[2] for x in v])
    print(f"== {vn}: {len(P)} trades, win {100*(P>0).mean():.0f}%, total ${P.sum():+,.0f}, avg ${P.mean():+.0f}/day | stopped same day {100*(Hw=='stopped').mean():.0f}%")
    print("   by year: "+"  ".join(f"{y}: {100*(P[Y==y]>0).mean():.0f}% ${P[Y==y].sum():+,.0f}" for y in sorted(set(Y))))
    print(f"   worst trade ${P.min():+,.0f} | best ${P.max():+,.0f}")
