# Alex's way, 12 Dec: no clock. Catch every validated change of character on 30-min gold,
# hold the whole move until the trend breaks, then take the other side. 15 micro, $150/pt, $76.5 cost per trade.
import json,datetime as dt,sys
from zoneinfo import ZoneInfo
from collections import defaultdict
NY=ZoneInfo('America/New_York'); PT=150; COST=76.5
R=json.load(open('c.json')); R=[(t//1000 if t>1e11 else t,o,h,l,c) for t,o,h,l,c in R]
def nyd(t): return dt.datetime.fromtimestamp(t,NY)
def tday(t): return (nyd(t)+dt.timedelta(hours=6)).date()   # 18:00 NY starts the next trading day
def run(n=2,buf=0.0,minsw=0.0):
    sh=sl=None; pos=0; en=et=0; T=[]
    hi=[r[2] for r in R]; lo=[r[3] for r in R]
    lastlo_since=None
    for i in range(len(R)):
        t,o,h,l,c=R[i]
        # confirm fractal swing at i-n
        j=i-n
        if j>=n:
            if all(hi[j]>hi[k] for k in range(j-n,j+n+1) if k!=j):
                if sl is None or hi[j]-sl[1]>=minsw: sh=(j,hi[j])
            if all(lo[j]<lo[k] for k in range(j-n,j+n+1) if k!=j):
                if sh is None or sh[1]-lo[j]>=minsw: sl=(j,lo[j])
        # weekly close: flat at Friday 16:30 bar
        d=nyd(t)
        if pos and d.weekday()==4 and d.hour==16 and d.minute==30:
            T.append((tday(et),pos,en,c,et,t)); pos=0; continue
        if d.weekday()==4 and d.hour>=16: continue
        if sh and c>sh[1]+buf and pos<=0:
            if pos: T.append((tday(et),pos,en,c,et,t))
            pos=1; en=c; et=t; sh=None
        elif sl and c<sl[1]-buf and pos>=0:
            if pos: T.append((tday(et),pos,en,c,et,t))
            pos=-1; en=c; et=t; sl=None
    return [(d,s,e,x,a,b,s*(x-e)*PT-COST) for d,s,e,x,a,b in T]
def rep(T,a,b):
    t=[x for x in T if a<=x[0]<b]
    if not t: return "none"
    byd=defaultdict(float)
    for x in t: byd[x[0]]+=x[6]
    return f"${sum(x[6] for x in t):+,.0f} | {len(t)} tr, win {100*sum(1 for x in t if x[6]>0)/len(t):.0f}% | worst day ${min(byd.values()):+,.0f}"
D=dt.date
P=[("last6",D(2026,6,12),D(2026,12,12)),("prev6",D(2025,12,12),D(2026,6,12)),("Jun-Dec25",D(2025,6,1),D(2025,12,12)),("lastmonth",D(2026,11,11),D(2026,12,12))]
if __name__=="__main__":
    for n in (1,2,3,4):
        for buf in (0,3):
            for ms in (0,15,30):
                T=run(n,buf,ms); print(f"n{n} buf{buf} min{ms}: "+" || ".join(f"{k} {rep(T,a,b)}" for k,a,b in P),flush=True)
