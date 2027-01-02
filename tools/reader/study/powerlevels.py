# Alex: "see power candles, levels of sells like volume profile, the indicator tells me where the next drop goes on scalps".
# Test: after a POWER candle (volume >= 2x the 20-candle average, body >= 60% of range), the next target is the nearest
# high-volume level (volume profile of the last 1,380 one-minute candles = one session, 5-pt bins, local peaks) beyond
# 0.5 ATR in the candle's direction. Stop = the far end of the power candle. Did price reach the level before the stop
# (within 60 candles)? Compared with chance: on a random walk the hit rate is stop/(stop+target).
# NQ 1m and 5m, 2020 -> 18 Dec 2026. Trade P&L at 16 micro ($32/pt), 0.5 pt cost. Volume = Dukascopy tick volume.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
def sma(x,n):
    c_=np.cumsum(np.r_[0,x]); o_=np.full(len(x),np.nan); o_[n-1:]=(c_[n:]-c_[:-n])/n; return o_
B=bars.load('nq','1m')
def make(tf):
    if tf==1: return B.o.astype(float),B.h.astype(float),B.l.astype(float),B.c.astype(float),B.v.astype(float),np.array([int(str(x)[:4]) for x in B.ny_date]),B.hour.astype(int)*60+B.minute.astype(int)
    t=B.t; g=t//(60*tf); idx=np.r_[0,np.nonzero(np.diff(g))[0]+1]; ends=np.r_[idx[1:]-1,len(t)-1]
    return (B.o[idx].astype(float),np.maximum.reduceat(B.h,idx).astype(float),np.minimum.reduceat(B.l,idx).astype(float),B.c[ends].astype(float),np.add.reduceat(B.v.astype(float),idx),np.array([int(str(x)[:4]) for x in B.ny_date[idx]]),B.hour[idx].astype(int)*60+B.minute[idx].astype(int))
for tf,LB,H in ((1,1380,60),(5,276,24)):
    o,h,l,c,v,yr,tod=make(tf); n=len(c); bd=abs(c-o); rg=h-l; av=sma(v,20)
    tr=np.maximum(rg,np.r_[0,np.maximum(abs(h[1:]-c[:-1]),abs(l[1:]-c[:-1]))]); atr=sma(tr,14)
    pw=np.nonzero((v>=2*av)&(bd>=0.6*rg)&(rg>0))[0]
    R=[]
    for i in pw:
        if i<LB or i+H>=n or np.isnan(atr[i]): continue
        s=1 if c[i]>o[i] else -1
        lo=l[i-LB:i].min(); hi=h[i-LB:i].max(); bins=np.arange(np.floor(lo/5)*5,hi+5,5)
        if len(bins)<5: continue
        mid=(l[i-LB:i]+h[i-LB:i])/2; vol=np.histogram(mid,bins=bins,weights=v[i-LB:i])[0]
        sm=np.convolve(vol,np.ones(3)/3,'same'); pk=np.nonzero((sm[1:-1]>sm[:-2])&(sm[1:-1]>=sm[2:])&(sm[1:-1]>np.median(sm)))[0]+1
        lv=(bins[pk]+2.5)
        cand=lv[lv<c[i]-0.5*atr[i]] if s==-1 else lv[lv>c[i]+0.5*atr[i]]
        if len(cand)==0: continue
        tg=cand.max() if s==-1 else cand.min(); st=h[i]+0.25 if s==-1 else l[i]-0.25
        sd=abs(st-c[i]); td=abs(tg-c[i]); out=None
        for j in range(i+1,i+H+1):
            if (s==-1 and h[j]>=st) or (s==1 and l[j]<=st): out=-sd; hit=0; break
            if (s==-1 and l[j]<=tg) or (s==1 and h[j]>=tg): out=td; hit=1; break
        if out is None: out=(c[i+H]-c[i])*s; hit=0
        R.append((yr[i],s,hit,sd/(sd+td),(out-0.5)*32,9*60+30<=tod[i]<16*60))
    A=np.array(R)
    def rep(lab,m):
        if m.sum()<50: return
        x=A[m]; print(f"   {lab:28} n{int(m.sum()):6}  reached the level {100*x[:,2].mean():4.1f}%  vs chance {100*x[:,3].mean():4.1f}%  | 16 micro: ${x[:,4].sum():+11,.0f}  (${x[:,4].mean():+.0f}/trade)")
    print(f"NQ {tf}m power candles -> next volume level")
    rep("all",np.ones(len(A),bool)); rep("power SELL candles (drops)",A[:,1]==-1); rep("power BUY candles",A[:,1]==1)
    rep("sells in New York hours",(A[:,1]==-1)&(A[:,5]==1)); rep("sells outside NY",(A[:,1]==-1)&(A[:,5]==0))
    for Y in range(2020,2027): rep(f"sells {Y}",(A[:,1]==-1)&(A[:,0]==Y))
