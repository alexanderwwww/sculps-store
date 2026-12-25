# LongShort PRO remake test: WaveTrend cross in the extreme zone -> LONG/SHORT, stop 0.5%, target 1.5%, 2.5x size,
# one trade at a time. Bitcoin 5m (Bitstamp, Jan 2025 -> 18 Dec 2026). Fees: 0.05% per side on the position (taker).
import json, numpy as np, sys
R=np.array(json.load(open(sys.argv[1]))); t,o,h,l,c=R[:,0],R[:,1],R[:,2],R[:,3],R[:,4]
def ema(x,n):
    a=2/(n+1); y=np.empty_like(x); y[0]=x[0]
    for i in range(1,len(x)): y[i]=a*x[i]+(1-a)*y[i-1]
    return y
hlc3=(h+l+c)/3
def wavetrend(n1=10,n2=21):
    esa=ema(hlc3,n1); d=ema(abs(hlc3-esa),n1); ci=(hlc3-esa)/(0.015*np.where(d==0,1e-9,d)); w1=ema(ci,n2)
    w2=np.convolve(w1,np.ones(4)/4)[:len(w1)]; return w1,w2
yr=(t//31557600+1970).astype(int)
def run(OB,SL=0.005,TP=0.015,LEV=2.5,FEE=0.0005):
    w1,w2=wavetrend(); bal=10000.0; T=[]; i=50; n=len(c)
    while i<n-1:
        up=w1[i]>w2[i] and w1[i-1]<=w2[i-1] and w1[i]<-OB
        dn=w1[i]<w2[i] and w1[i-1]>=w2[i-1] and w1[i]>OB
        if not(up or dn): i+=1; continue
        s=1 if up else -1; e=c[i]; st=e*(1-s*SL); tg=e*(1+s*TP); j=i+1; r=None
        while j<n:
            if (s==1 and l[j]<=st) or (s==-1 and h[j]>=st): r=-SL; break
            if (s==1 and h[j]>=tg) or (s==-1 and l[j]<=tg): r=TP; break
            j+=1
        if r is None: break
        pnl=bal*LEV*(r-2*FEE); T.append((yr[i],pnl,r>0)); bal+=pnl; i=j+1
        if bal<=0: break
    P=np.array([x[1] for x in T]); W=np.array([x[2] for x in T]); Y=np.array([x[0] for x in T])
    pf=P[P>0].sum()/max(-P[P<0].sum(),1e-9)
    print(f"zone ±{OB}: {len(T)} trades, win {100*W.mean():.0f}%, profit factor {pf:.2f}, $10,000 -> ${bal:,.0f}",
          " | "+"  ".join(f"{y}: {100*W[Y==y].mean():.0f}% win ${P[Y==y].sum():+,.0f}" for y in sorted(set(Y))))
    return bal
for OB in (40,53,60,70): run(OB)
print('no fees, zone 53:'); run(53,FEE=0)
