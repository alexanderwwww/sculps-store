# Alex 25 Dec 2026 (two MNQ 1m screenshots): a move one way, then ONE strong opposite candle that swallows the last
# few candles = character change -> trade the new direction. Bull: prior move down >= MV ATR over the last LB candles,
# then a green candle, body >= BM x average body, closing above the bodies of the last K candles. Bear mirrored.
# Entry at that candle's close, stop beyond its far end, target R multiples, 0.5 pt cost, 60-candle limit. 2026 only.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
def sma(x,n):
    c=np.cumsum(np.r_[0,x]); o=np.full(len(x),np.nan); o[n-1:]=(c[n:]-c[:-n])/n; return o
def load(tf):
    if tf=='5m':
        B=bars.load('nq','1m'); m=np.array([str(d)>='2025-12-01' for d in B.ny_date]); i0=np.argmax(m)
        t=B.t[i0:]; g=(t//300); idx=np.r_[0,np.nonzero(np.diff(g))[0]+1]
        o=B.o[i0:][idx]; c=B.c[i0:][np.r_[idx[1:]-1,len(t)-1]]
        h=np.maximum.reduceat(B.h[i0:],idx); l=np.minimum.reduceat(B.l[i0:],idx); d=np.array([str(x) for x in B.ny_date[i0:]])[idx]
        return o.astype(float),h.astype(float),l.astype(float),c.astype(float),d
    B=bars.load('nq',tf); m=np.array([str(d)>='2025-12-01' for d in B.ny_date]); i0=np.argmax(m)
    return B.o[i0:].astype(float),B.h[i0:].astype(float),B.l[i0:].astype(float),B.c[i0:].astype(float),np.array([str(x) for x in B.ny_date[i0:]])
def test(D, K=3, BM=1.5, MV=1.5, LB=8, R=2.0):
    o,h,l,c,d=D; n=len(c); bd=abs(c-o); ab=sma(bd,20); pc=np.r_[c[0],c[:-1]]
    atr=sma(np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc))),14)
    top=np.maximum(o,c); bot=np.minimum(o,c)
    trades=[]; busy=-1
    for i in range(max(LB,25),n-1):
        if d[i]<'2026-01-01' or i<=busy or np.isnan(atr[i]) or bd[i]<BM*ab[i]: continue
        s=0
        if c[i]>o[i] and c[i]>top[i-K:i].max() and c[i-1]-c[i-LB]<=-MV*atr[i]: s=1
        elif c[i]<o[i] and c[i]<bot[i-K:i].min() and c[i-1]-c[i-LB]>=MV*atr[i]: s=-1
        if not s: continue
        st=l[i]-0.25 if s==1 else h[i]+0.25; risk=abs(c[i]-st); tg=c[i]+s*R*risk; out=None
        for j in range(i+1,min(n,i+61)):
            if (s==1 and l[j]<=st) or (s==-1 and h[j]>=st): out=-risk; busy=j; break
            if (s==1 and h[j]>=tg) or (s==-1 and l[j]<=tg): out=R*risk; busy=j; break
        if out is None: j=min(n-1,i+60); out=(c[j]-c[i])*s; busy=j
        trades.append((d[i],out-0.5,risk))
    if not trades: return None
    p=np.array([x[1] for x in trades]); days=len(set(x for x in d if x>='2026-01-01'))
    by={}
    for x,y,_ in trades: by[x]=by.get(x,0)+y*2
    h1=np.array([x[1] for x in trades if x[0]<'2026-07-01']); h2=np.array([x[1] for x in trades if x[0]>='2026-07-01'])
    return dict(n=len(p),win=100*(p>0).mean(),avg=p.mean(),usd=p.sum()*2,perday=p.sum()*2/days,worst=min(by.values()),risk=np.median([x[2] for x in trades]),h1=h1.sum()*2,h2=h2.sum()*2)
for tf in ('1m','5m','15m'):
    D=load(tf)
    for K in (2,3,4):
        for MV in (1.0,1.5,2.5):
            for R in (1.0,2.0,3.0):
                r=test(D,K=K,MV=MV,R=R)
                if r: print(f"{tf} swallow{K} move{MV} R{R}: n{r['n']} win {r['win']:.0f}% avg {r['avg']:+.1f}pt  ${r['usd']:+,.0f}/micro (${r['perday']:+.0f}/day)  Jan-Jun ${r['h1']:+,.0f} Jul-Dec ${r['h2']:+,.0f}  worst day ${r['worst']:+,.0f}  stop {r['risk']:.1f}pt",flush=True)
