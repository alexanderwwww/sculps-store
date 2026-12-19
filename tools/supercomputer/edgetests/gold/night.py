# Alex 12 Dec 21:1x: 23:00 NY follow the trend until 03:00; 05:00 take the reverse until 09:10. No stop. 15 micro.
# "Trend" tested several ways. Exit 09:10 approximated by the 09:00 bar open (09:00) and the 09:00 bar close (09:30).
import json,datetime as dt
from zoneinfo import ZoneInfo
from collections import defaultdict
NY=ZoneInfo('America/New_York'); PT=150; COST=76.5
B={}
for t,o,h,l,c in json.load(open('c.json')):
    t=t//1000 if t>1e11 else t; d=dt.datetime.fromtimestamp(t,NY); B[(d.date(),d.strftime('%H:%M'))]=(t,o,h,l,c)
alld=sorted({k[0] for k in B})
def g(d,hm): return B.get((d,hm))
def run(TREND,REV,EXIT):
    out=[]
    for i in range(1,len(alld)):
        e=alld[i-1]; n=alld[i]          # e = evening date (23:00), n = next calendar day (03:00..09:10)
        if (n-e).days!=1 or n.weekday()>4: continue
        a=g(e,"23:00"); b=g(n,"03:00"); c5=g(n,"05:00"); x=g(n,"09:00")
        if not (a and b and c5 and x): continue
        if TREND=="since18": r=g(e,"18:00"); mv=a[1]-r[1] if r else None
        elif TREND=="2h": r=g(e,"21:00"); mv=a[1]-r[1] if r else None
        elif TREND=="nyday": r=g(e,"09:30"); q=g(e,"16:30"); mv=(q[4]-r[1]) if r and q else None
        elif TREND=="24h": r=g(alld[i-2] if i>=2 else e,"23:00"); mv=a[1]-r[1] if r else None
        if mv is None or mv==0: continue
        s=1 if mv>0 else -1
        out.append((n,"23-03",s,a[1],b[1],a[0],b[0]))
        s2=-s if REV=="first" else (-1 if b[1]-a[1]>0 else 1)
        xp=x[1] if EXIT=="0900" else x[4]
        out.append((n,"05-09",s2,c5[1],xp,c5[0],x[0] if EXIT=="0900" else x[0]+1800))
    return [(d,k,s,en,ex,ti,to,s*(ex-en)*PT-COST) for d,k,s,en,ex,ti,to in out]
def rep(T,a,b):
    t=[x for x in T if a<=x[0]<b]; dd=defaultdict(float)
    for x in t: dd[x[0]]+=x[7]
    wd=sum(v>0 for v in dd.values())
    return f"${sum(x[7] for x in t):+,.0f} | trades win {100*sum(x[7]>0 for x in t)/len(t):.0f}% | days win {100*wd/len(dd):.0f}% | worst day ${min(dd.values()):+,.0f}"
D=dt.date
P=[("last6",D(2026,6,12),D(2026,12,12)),("prev6",D(2025,12,12),D(2026,6,12)),("Jun-Dec25",D(2025,6,1),D(2025,12,12)),("lastmonth",D(2026,11,11),D(2026,12,12))]
if __name__=="__main__":
    for TREND in ("since18","2h","nyday","24h"):
      for REV in ("first","move"):
        T=run(TREND,REV,"0900")
        print(f"trend={TREND} reverse-of={REV}: "+" || ".join(f"{k} {rep(T,a,b)}" for k,a,b in P))
