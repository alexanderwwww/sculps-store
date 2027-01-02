# Alex: 2 micros at the London burn. At the close (16:00 NY) sell 1 micro. Keep the other in the same direction until the
# NEXT day's close (16:00 NY). No stop. MNQ $2/pt per micro, cost 0.5 pt per micro.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; tod=B.hour.astype(int)*60+B.minute.astype(int); dd=B.ny_date
days,di=np.unique(dd,return_inverse=True); starts=np.r_[0,np.flatnonzero(np.diff(di))+1]; ends=np.r_[starts[1:],len(c)]
close_idx={}
for k,(a,b) in enumerate(zip(starts,ends)):
    t=tod[a:b]; E=np.arange(a,b)[(t>=15*60+59)&(t<=16*60)]
    if len(E): close_idx[k]=E[-1]
res={}
for k,(a,b) in enumerate(zip(starts,ends)):
    t=tod[a:b]; ix=np.arange(a,b); A=ix[(t>=18*60)|(t<120)]; L=ix[(t>=120)&(t<480)]
    if len(A)<300 or len(L)<300 or k not in close_idx or k+1 not in close_idx: continue
    aH,aL=h[A].max(),l[A].min(); yr=int(str(days[k])[:4]); x1=close_idx[k]; x2=close_idx[k+1]
    burn=None
    for i in L:
        if h[i]>aH: burn=(i,-1); break
        if l[i]<aL: burn=(i,1); break
    if burn is None: continue
    i0,fs=burn; V={'FADE-IMMEDIATE':(i0,fs),'GO with the burn':(i0,-fs)}
    for i in L[L>=i0]:
        if (fs==-1 and c[i]<aH) or (fs==1 and c[i]>aL): V['FADE after close back inside']=(i,fs); break
    for vn,(e,s) in V.items():
        if e>=x1: continue
        p1=(c[x1]-c[e])*s-0.5; p2=(c[x2]-c[e])*s-0.5
        mae=((l[e:x2+1].min()-c[e]) if s==1 else (c[e]-h[e:x2+1].max()))
        res.setdefault(vn,[]).append((yr,2*(p1+p2),2*p1,2*p2,2*2*mae))
for vn,v in sorted(res.items()):
    Y=np.array([x[0] for x in v]); T=np.array([x[1] for x in v]); P1=np.array([x[2] for x in v]); P2=np.array([x[3] for x in v]); M=np.array([x[4] for x in v])
    print(f"== {vn}: {len(T)} trades | total ${T.sum():+,.0f} (micro 1 to the close ${P1.sum():+,.0f}, micro 2 to next close ${P2.sum():+,.0f}) | trade wins {100*(T>0).mean():.0f}% | avg ${T.mean():+.0f}")
    print("   by year: "+"  ".join(f"{y}: ${T[Y==y].sum():+,.0f}" for y in sorted(set(Y))))
    print(f"   worst trade ${T.min():+,.0f} | worst open loss on both micros ${M.min():+,.0f} (no stop)")
