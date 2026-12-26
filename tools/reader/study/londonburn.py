# Alex 26 Dec 2026 (voice + text): 1 micro, NO stop. Spot = the moment London burns liquidity (takes the Asia high or
# low). Enter exactly on that candle. Hold until the market close (16:00 NY = 23:00 Athens, and 17:00 NY tested too).
# Entry versions: FADE = burn then the 1m candle closes back inside Asia -> trade the other way (classic sweep);
#                 FADE-IMMEDIATE = on the burn candle itself, trade against it; GO = trade with the burn.
# NQ 1m (Dukascopy) 2020-01 -> 18 Dec 2026. MNQ $2/pt, cost 0.5 pt. Reports per year + worst trade + worst open loss.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; tod=B.hour.astype(int)*60+B.minute.astype(int); dd=B.ny_date
days,di=np.unique(dd,return_inverse=True); starts=np.r_[0,np.flatnonzero(np.diff(di))+1]; ends=np.r_[starts[1:],len(c)]
res={}
for a,b in zip(starts,ends):
    t=tod[a:b]; ix=np.arange(a,b)
    A=ix[(t>=18*60)|(t<120)]; L=ix[(t>=120)&(t<480)]
    if len(A)<300 or len(L)<300: continue
    aH,aL=h[A].max(),l[A].min(); yr=int(str(days[di[a]])[:4])
    for ex_name,ex_t in (('16:00 NY',16*60),('17:00 NY',16*60+59)):
        E=ix[(t>=ex_t-1)&(t<=ex_t)]
        if len(E)==0: continue
        xe=E[-1]
        # first burn in London
        burn=None
        for i in L:
            if h[i]>aH: burn=(i,-1); break   # burned the high -> fade = short
            if l[i]<aL: burn=(i,1); break    # burned the low  -> fade = long
        if burn is None: continue
        i0,fs=burn
        variants={}
        variants['FADE-IMMEDIATE']=(i0,fs)
        variants['GO with the burn']=(i0,-fs)
        j=None
        for i in L[L>=i0]:
            if (fs==-1 and c[i]<aH) or (fs==1 and c[i]>aL): j=i; break
        if j is not None: variants['FADE after close back inside']=(j,fs)
        for vn,(e,s) in variants.items():
            if e>=xe: continue
            pts=(c[xe]-c[e])*s-0.5
            mae=((l[e:xe+1].min()-c[e]) if s==1 else (c[e]-h[e:xe+1].max()))
            res.setdefault((vn,ex_name),[]).append((yr,pts,mae))
for k,v in sorted(res.items()):
    Y=np.array([x[0] for x in v]); P=np.array([x[1] for x in v]); M=np.array([x[2] for x in v])
    print(f"== {k[0]} | exit {k[1]} | {len(P)} days, win {100*(P>0).mean():.0f}%, total {P.sum():+,.0f} pts = ${2*P.sum():+,.0f} on 1 micro, avg ${2*P.mean():+.0f}/day")
    print("   by year: "+"  ".join(f"{y}: {100*(P[Y==y]>0).mean():.0f}% ${2*P[Y==y].sum():+,.0f}" for y in sorted(set(Y))))
    print(f"   worst day ${2*P.min():+,.0f} | worst open loss during a trade ${2*M.min():+,.0f} (no stop) | 2026 days {int((Y==2026).sum())}")
