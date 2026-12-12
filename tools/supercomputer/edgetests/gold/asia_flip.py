# Alex 12 Dec: New York closes up -> short the whole Asian session (18:00 reopen -> 09:30 NY open);
# at the NY open reverse -> long the New York session to the 17:00 close. Mirror if NY closes down. No stop. 15 micro.
import json,datetime as dt
from zoneinfo import ZoneInfo
from collections import defaultdict
NY=ZoneInfo('America/New_York'); PT=150; COST=76.5
B={}
for t,o,h,l,c in json.load(open('c.json')):
    t=t//1000 if t>1e11 else t; d=dt.datetime.fromtimestamp(t,NY); B[(d.date(),d.strftime('%H:%M'))]=(o,h,l,c)
days=sorted({k[0] for k in B if k[0].weekday()<5})
def run(MIN=0,DIR="session"):
    T=[]
    for i in range(len(days)-1):
        d=days[i]; n=days[i+1]
        op=B.get((d,"09:30")); cl=B.get((d,"16:30")); pre=B.get((d,"00:00"))
        if not op or not cl: continue
        mv=cl[3]-(op[0] if DIR=="session" else (B.get((days[i-1],"18:00"),op)[0] if i else op[0]))
        if abs(mv)<MIN: continue
        s=-1 if mv>0 else 1
        a=B.get((n,"18:00")) if n.weekday()!=0 else B.get((n,"18:00"))
        # Asian session starts at the 18:00 reopen on the evening of day d (bar dated d), ends at the 09:30 open of day n
        a=B.get((d,"18:00")); o2=B.get((n,"09:30")); c2=B.get((n,"16:30"))
        if a and o2: T.append((n,"asia",s,a[0],o2[0]))
        if o2 and c2: T.append((n,"ny",-s,o2[0],c2[3]))
    return [(d,k,s,e,x,s*(x-e)*PT-COST) for d,k,s,e,x in T]
def rep(T,a,b,k=None):
    t=[x for x in T if a<=x[0]<b and (k is None or x[1]==k)]
    dd=defaultdict(float)
    for x in t: dd[x[0]]+=x[5]
    return f"${sum(x[5] for x in t):+,.0f} | {len(t)} tr, win {100*sum(x[5]>0 for x in t)/max(1,len(t)):.0f}% | worst day ${min(dd.values()):+,.0f}"
D=dt.date
P=[("last6",D(2026,6,12),D(2026,12,12)),("prev6",D(2025,12,12),D(2026,6,12)),("Jun-Dec25",D(2025,6,1),D(2025,12,12)),("lastmonth",D(2026,11,11),D(2026,12,12))]
if __name__=="__main__":
    for DIR in ("session","day"):
      for MIN in (0,10,20,30):
        T=run(MIN,DIR)
        print(f"NY move from {DIR} open, min {MIN} pts:")
        for k,a,b in P: print(f"   {k:10} both {rep(T,a,b)} || asia only {rep(T,a,b,'asia')} || ny only {rep(T,a,b,'ny')}")
