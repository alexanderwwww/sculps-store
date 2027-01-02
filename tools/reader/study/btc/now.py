import json, numpy as np, datetime as dt, sys
from zoneinfo import ZoneInfo
A=ZoneInfo('Europe/Athens'); a=np.array(json.load(open(sys.argv[1])),dtype=float); COST=0.001; sec=14400
k=(a[:,0]//sec).astype(np.int64); uk,idx=np.unique(k,return_index=True)
o=a[idx,1]; c=np.r_[a[idx[1:]-1,4],a[-1,4]]; h=np.maximum.reduceat(a[:,2],idx); l=np.minimum.reduceat(a[:,3],idx); t=uk*sec; n=len(c)
def ema(x,p):
    e=np.empty_like(x); al=2/(p+1); e[0]=x[0]
    for i in range(1,len(x)): e[i]=al*x[i]+(1-al)*e[i-1]
    return e
tr=np.maximum(h-l,np.maximum(abs(h-np.r_[c[0],c[:-1]]),abs(l-np.r_[c[0],c[:-1]]))); atr=ema(tr,14)
for side in ("short","both"):
    N=12;TR=3; pos=0; out=[]
    for i in range(N+1,n-1):
        if pos==0:
            s=1 if c[i]>h[i-N:i].max() else (-1 if c[i]<l[i-N:i].min() else 0)
            if s==0 or (side=="short" and s>0): continue
            e=o[i+1]; sd=TR*atr[i]; st=e-s*sd; best=e; pos=s; ei=i+1; continue
        if pos>0: best=max(best,h[i-1]); st=max(st,best-TR*atr[i-1])
        else: best=min(best,l[i-1]); st=min(st,best+TR*atr[i-1])
        if (pos>0 and l[i]<=st) or (pos<0 and h[i]>=st): out.append((ei,i,pos,e,st,(st-e)*pos/sd-COST*e/sd)); pos=0
    r=np.array([x[5] for x in out]); eq=np.cumsum(r)*100; dd=(eq-np.maximum.accumulate(np.r_[0,eq])[1:]).min()
    print(f"{side}: {len(r)} trades Jan25-now, win {100*(r>0).mean():.0f}%, total ${eq[-1]:+.0f} at $100 risk, worst drawdown ${dd:.0f}, best ${r.max()*100:+.0f}, avg win ${100*r[r>0].mean():.0f} avg loss ${100*r[r<=0].mean():.0f}")
    print("   last 4 trades:",[(dt.datetime.fromtimestamp(int(t[x[0]]),A).strftime('%d %b %H:%M'),'L' if x[2]>0 else 'S',round(x[3]),round(x[4]),round(100*x[5])) for x in out[-4:]])
    if pos: print("   OPEN NOW:", 'LONG' if pos>0 else 'SHORT', 'entry',round(e),'trailing stop',round(st),'since',dt.datetime.fromtimestamp(int(t[ei]),A).strftime('%d %b %H:%M Athens'))
    else: print("   flat now")
i=n-1; print("now",dt.datetime.fromtimestamp(int(t[i]),A).strftime('%d %b %H:%M'),"price",round(c[i]),"12-bar 4h low",round(l[i-12:i].min()),"high",round(h[i-12:i].max()),"ATR",round(atr[i]))
