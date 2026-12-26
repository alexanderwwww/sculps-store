# Alex: "you know it's gonna time and touch the fair value gap, I want to see it". For every FVG on NQ 5m/15m/1h
# (2020 -> 2026): does price come back to touch it, and after how many candles. Split by size, session it formed in,
# with/against trend, and distance. Only known-at-formation information is used to split.
import sys, numpy as np, talib
sys.path.insert(0,'lib'); import bars
def load(tf):
    if tf=='5m':
        B=bars.load('nq','1m'); t=B.t; g=t//300; idx=np.r_[0,np.nonzero(np.diff(g))[0]+1]; ends=np.r_[idx[1:]-1,len(t)-1]
        return (B.o[idx].astype(float),np.maximum.reduceat(B.h,idx).astype(float),np.minimum.reduceat(B.l,idx).astype(float),B.c[ends].astype(float),B.hour[idx].astype(int)*60+B.minute[idx].astype(int),np.array([int(str(x)[:4]) for x in B.ny_date[idx]]))
    B=bars.load('nq',tf); return (B.o.astype(float),B.h.astype(float),B.l.astype(float),B.c.astype(float),B.hour.astype(int)*60+B.minute.astype(int),np.array([int(str(x)[:4]) for x in B.ny_date]))
for tf in ('5m','15m','1h'):
    o,h,l,c,tod,yr=load(tf); n=len(c); atr=talib.ATR(h,l,c,14); e50=talib.EMA(c,50)
    G=[]
    for i in range(2,n-1):
        if np.isnan(atr[i]) or np.isnan(e50[i]): continue
        for side in (1,-1):
            if side==1 and l[i]>h[i-2]: top,bot=l[i],h[i-2]
            elif side==-1 and h[i]<l[i-2]: top,bot=l[i-2],h[i]
            else: continue
            sz=(top-bot)/atr[i]
            if sz<0.2: continue
            edge=top if side==1 else bot   # first edge price meets on the way back
            hit=-1
            for j in range(i+1,min(n,i+201)):
                if (side==1 and l[j]<=edge) or (side==-1 and h[j]>=edge): hit=j-i; break
            ses='Asia' if (tod[i]>=20*60 or tod[i]<2*60) else 'London' if tod[i]<8*60 else 'NY' if 9*60+30<=tod[i]<16*60 else 'other'
            withT=(side==1)==(c[i]>e50[i])
            G.append((side,sz,ses,withT,hit,yr[i]))
    A=np.array([(g[0],g[1],g[3],g[4],g[5]) for g in G],float); S=np.array([g[2] for g in G])
    def rep(lab,m):
        x=A[m,3]; k=len(x)
        if k<100: return
        hit=x>=0; med=np.median(x[hit]) if hit.any() else np.nan
        w5=(hit&(x<=5)).mean(); w20=(hit&(x<=20)).mean()
        print(f"  {lab:38} n{k:6}  touched {100*hit.mean():3.0f}%  within 5 candles {100*w5:3.0f}%  within 20 {100*w20:3.0f}%  median wait {med:.0f} candles")
    print(f"NQ {tf}: {len(A)} gaps (>=0.2 ATR)")
    rep("all",np.ones(len(A),bool))
    rep("2026 only",A[:,4]==2026)
    for lo,hi in ((0.2,0.5),(0.5,1.0),(1.0,99)): rep(f"size {lo}-{hi} ATR",(A[:,1]>=lo)&(A[:,1]<hi))
    for s in ('Asia','London','NY','other'): rep(f"formed in {s}",S==s)
    rep("with the 50-EMA trend",A[:,2]==1); rep("against the 50-EMA trend",A[:,2]==0)
    rep("bull gaps",A[:,0]==1); rep("bear gaps",A[:,0]==-1)
