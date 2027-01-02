# Slower BTC systems (4h and daily bars) where the 0.10% cost is small vs the move. Same $100 risk, pick on 2025, judge 2026.
import json, numpy as np, datetime as dt, sys
a=np.array(json.load(open(sys.argv[1])),dtype=float); COST=0.001
def bars(sec):
    k=(a[:,0]//sec).astype(np.int64); uk,idx=np.unique(k,return_index=True)
    o=a[idx,1]; c=np.r_[a[idx[1:]-1,4],a[-1,4]]; h=np.maximum.reduceat(a[:,2],idx); l=np.minimum.reduceat(a[:,3],idx)
    t=uk*sec; y=np.array([dt.datetime.fromtimestamp(int(x),dt.UTC).year for x in t]); return o,h,l,c,t,y
def ema(x,p):
    e=np.empty_like(x); al=2/(p+1); e[0]=x[0]
    for i in range(1,len(x)): e[i]=al*x[i]+(1-al)*e[i-1]
    return e
res=[]
for tfn,sec in (("4h",14400),("1D",86400)):
    o,h,l,c,t,y=bars(sec); n=len(c)
    tr=np.maximum(h-l,np.maximum(abs(h-np.r_[c[0],c[:-1]]),abs(l-np.r_[c[0],c[:-1]]))); atr=ema(tr,14)
    for N in ((10,20,55) if tfn=="1D" else (12,30,60,120)):
        for trail in (2,3,4):
            for side in ("both","long","short"):
                pos=0; out=[]
                for i in range(N+1,n-1):
                    if pos==0:
                        hiN=h[i-N:i].max(); loN=l[i-N:i].min()
                        s=1 if c[i]>hiN else (-1 if c[i]<loN else 0)
                        if s==0 or (side=="long" and s<0) or (side=="short" and s>0): continue
                        e=o[i+1]; sd=trail*atr[i]; st=e-s*sd; best=e; pos=s; ei=i+1; continue
                    j=i
                    if pos>0: best=max(best,h[j-1]); st=max(st,best-trail*atr[j-1])
                    else: best=min(best,l[j-1]); st=min(st,best+trail*atr[j-1])
                    if (pos>0 and l[j]<=st) or (pos<0 and h[j]>=st):
                        out.append((ei,(st-e)*pos/sd-COST*e/sd)); pos=0
                r=np.array([x[1] for x in out]); yy=y[[x[0] for x in out]] if out else np.array([])
                row=[tfn,N,trail,side]
                for Y in (2025,2026):
                    m=r[yy==Y] if len(r) else r
                    row+= [len(m), (100*(m>0).mean() if len(m) else 0), m.sum()*100]
                res.append(row)
res.sort(key=lambda r:-r[6])
print("picked on 2025 -> 2026 unseen ($ at $100 risk per trade, costs in)")
for r in res[:12]: print(f"{r[0]} Donchian {r[1]:3d} trail {r[2]}ATR {r[3]:5s} | 2025 n{r[4]:3d} {r[5]:3.0f}% ${r[6]:+6.0f} | 2026 n{r[7]:3d} {r[8]:3.0f}% ${r[9]:+6.0f}")
b=[r for r in res if r[6]>0 and r[9]>0 and r[4]>=8]
print("positive both years (>=8 trades in 2025):",len(b),"of",len(res))
for r in sorted(b,key=lambda r:-min(r[6],r[9]))[:10]: print(f"  {r[0]} Donchian {r[1]:3d} trail {r[2]}ATR {r[3]:5s} | 2025 n{r[4]:3d} {r[5]:3.0f}% ${r[6]:+6.0f} | 2026 n{r[7]:3d} {r[8]:3.0f}% ${r[9]:+6.0f}")
