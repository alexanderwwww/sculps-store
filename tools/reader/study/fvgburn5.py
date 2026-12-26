# Alex 26 Dec 2026: "trade every fair value gap: price burns the liquidity at the gap, then you enter, close every 1 hour".
# FVG on 1m and 5m: bullish gap = low[i] > high[i-2]; bearish gap = high[i] < low[i-2]. Live, never looks ahead.
# Entry when price comes back into the gap (first touch), two versions:
#   BOUNCE: trade the gap's direction on the touch (bull gap touched -> buy), close 60 minutes later.
#   BREAK : wait until price runs fully THROUGH the gap (burns it) -> trade the way it broke, close 60 minutes later.
# Alex: 5 micros per trade, close 1 micro every hour (fully out after 5 h). One trade at a time, $2/pt per micro, cost 0.5 pt per micro, no stop. NQ 2020 -> 18 Dec 2026.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m')
def make(tf):
    if tf==1: return [x.astype(float) for x in (B.o,B.h,B.l,B.c)]+[B.t]
    g=B.t//(60*tf); idx=np.r_[0,np.nonzero(np.diff(g))[0]+1]; ends=np.r_[idx[1:]-1,len(g)-1]
    return [B.o[idx].astype(float),np.maximum.reduceat(B.h,idx).astype(float),np.minimum.reduceat(B.l,idx).astype(float),B.c[ends].astype(float),B.t[idx]]
for tf in (5,1):
    o,h,l,c,t=make(tf); n=len(c); H=60//tf; yr=(t//31557600+1970).astype(int)
    for mode in ('BOUNCE','BREAK'):
        gaps=[]; busy=-1; T=[]
        for i in range(2,n-5*H-1):
            if l[i]>h[i-2]: gaps.append([1,l[i],h[i-2],i])      # bull gap: top=l[i], bottom=h[i-2]
            if h[i]<l[i-2]: gaps.append([-1,l[i-2],h[i],i])     # bear gap: top=l[i-2], bottom=h[i]
            keep=[]
            for g in gaps[-30:]:
                s,top,bot,k=g
                if k>=i: keep.append(g); continue
                touched=(s==1 and l[i]<=top) or (s==-1 and h[i]>=bot)
                broke=(s==1 and c[i]<bot) or (s==-1 and c[i]>top)
                if mode=='BOUNCE' and touched:
                    if i>busy: e=top if s==1 else bot; T.append((yr[i],sum((c[i+q*H]-e)*s-0.5 for q in range(1,6)))); busy=i+5*H
                    continue
                if mode=='BREAK' and broke:
                    if i>busy: T.append((yr[i],sum((c[i+q*H]-c[i])*(-s)-0.5 for q in range(1,6)))); busy=i+5*H
                    continue
                keep.append(g)
            gaps=keep
        Y=np.array([x[0] for x in T]); P=2*np.array([x[1] for x in T])
        print(f"== FVG {tf}m {mode}, 5 micros, 1 out per hour: {len(P)} trades, win {100*(P>0).mean():.0f}%, total ${P.sum():+,.0f} (avg ${P.mean():+.1f}/trade), worst trade ${P.min():+,.0f}")
        print("   by year: "+"  ".join(f"{y}: {100*(P[Y==y]>0).mean():.0f}% ${P[Y==y].sum():+,.0f}" for y in sorted(set(Y))), flush=True)
