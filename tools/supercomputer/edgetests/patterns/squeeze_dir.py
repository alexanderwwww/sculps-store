# Alex 20 Dec 2026: "how the pressure points reveal the next move". For every squeeze (BB20/2 inside Keltner20/1.5, >=6 bars)
# measure which way price breaks first (first close outside BB after release, within 20 bars) and test simple tells
# known at the moment the squeeze ends. First 2/3 of the data = learn, last 1/3 = check.
import sys; sys.path.insert(0,'lib'); import bars, numpy as np, pandas as pd
def events(tf):
    B=bars.load('nq',tf); o,h,l,c=[pd.Series(np.asarray(x,float)) for x in (B.o,B.h,B.l,B.c)]
    b=c.rolling(20).mean(); sd=c.rolling(20).std(ddof=0); u=b+2*sd; lo=b-2*sd
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1); atr=tr.rolling(20).mean()
    sq=(u<b+1.5*atr)&(lo>b-1.5*atr); e50=c.ewm(span=50,adjust=False).mean(); e200=c.ewm(span=200,adjust=False).mean()
    n=0; ev=[]
    for i in range(210,len(c)-22):
        n=n+1 if sq[i] else 0
        if sq[i] and not sq[i+1] and n>=6:
            j=i+1; d=0
            for k in range(j,j+20):
                if c[k]>u[k]: d=1;break
                if c[k]<lo[k]: d=-1;break
            if d==0: continue
            s=i-n+1
            hi_n=h[s:i+1].max(); lo_n=l[s:i+1].min(); pos=(c[i]-lo_n)/(hi_n-lo_n+1e-9)
            ev.append(dict(i=i,dir=d,
                prior=np.sign(c[s]-c[max(0,s-20)]),      # move into the squeeze
                slope=np.sign(b[i]-b[s]),                # middle line drift during the squeeze
                pos=1 if pos>0.5 else -1,                # close in upper/lower half of the neck
                trend=1 if c[i]>e200[i] else -1,         # above/below 200 EMA
                ema=1 if e50[i]>e200[i] else -1,
                last=np.sign(c[i]-o[i]),                 # colour of last neck candle
                lastthree=np.sign(c[i]-c[i-3])))
    return pd.DataFrame(ev)
for tf in ('15m','30m'):
    E=events(tf); k=int(len(E)*2/3); A,Bv=E[:k],E[k:]
    print(f"\n{tf}: {len(E)} squeezes broke out | up {100*(E.dir>0).mean():.0f}%")
    for f in ('prior','slope','pos','trend','ema','last','lastthree'):
        a=(A[f]==A.dir).mean(); bb=(Bv[f]==Bv.dir).mean()
        print(f"  {f:10} same side as breakout: learn {100*a:.0f}%  check {100*bb:.0f}%")
    for f1,f2 in (('pos','slope'),('pos','trend'),('slope','trend'),('pos','lastthree')):
        for X,nm in ((A,'learn'),(Bv,'check')):
            m=X[f1]==X[f2]; print(f"  {f1}+{f2} agree ({nm}): {m.sum()} cases, right {100*(X[m][f1]==X[m].dir).mean():.0f}%",end=' |')
        print()
