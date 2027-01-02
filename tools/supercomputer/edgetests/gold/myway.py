# Alex's way (drawn 12 Dec on 9-11 Dec), New York time, 15 micro gold:
# A: at the NY close, trade AGAINST the NY session move: enter close of the 16:00 bar, out close of 21:00 bar.
# B: at the NY morning, trade AGAINST the overnight move (21:00 prev -> 08:00): enter close of 08:30 bar, out close of 21:30 bar.
# C: after the day leg, trade AGAINST it (08:30 -> 21:30): enter close of 00:30 bar (next day), out close of 06:30 bar.
import json,sys,datetime as dt
from zoneinfo import ZoneInfo
from collections import defaultdict
NY=ZoneInfo('America/New_York'); MIC=15; PT=10*MIC; COST=5.1*MIC
B={}
for t,o,h,l,c in json.load(open('c.json')):
    d=dt.datetime.fromtimestamp(t/1000 if t>1e11 else t,NY); B[(d.date(),d.strftime('%H:%M'))]=(o,h,l,c)
days=sorted({k[0] for k in B})
def bar(d,hm): return B.get((d,hm))
def nextday(d):
    i=days.index(d); return days[i+1] if i+1<len(days) else None
def prevday(d):
    i=days.index(d); return days[i-1] if i>0 else None
def run(conf=False, which="ABC"):
    T=[]
    for d in days:
        if d.weekday()>4: continue
        # A
        if "A" in which:
            o=bar(d,"09:30"); e=bar(d,"16:00"); x=bar(d,"21:00")
            if o and e and x:
                mv=e[3]-o[0]; s=-1 if mv>0 else 1
                if not conf or (e[3]-e[0])*s>0: T.append(("A",d,s,e[3],x[3]))
        # B
        if "B" in which:
            p=prevday(d); a=bar(p,"21:00") if p else None; m=bar(d,"08:00"); e=bar(d,"08:30"); x=bar(d,"21:30")
            if a and m and e and x:
                s=-1 if m[3]-a[3]>0 else 1
                if not conf or (e[3]-e[0])*s>0: T.append(("B",d,s,e[3],x[3]))
        # C
        if "C" in which:
            n=nextday(d); a=bar(d,"08:30"); b=bar(d,"21:30"); e=bar(n,"00:30") if n else None; x=bar(n,"06:30") if n else None
            if a and b and e and x:
                s=-1 if b[3]-a[3]>0 else 1
                if not conf or (e[3]-e[0])*s>0: T.append(("C",n,s,e[3],x[3]))
    return [(k,d,s,en,ex,s*(ex-en)*PT-COST) for k,d,s,en,ex in T]
def rep(T,a,b):
    t=[x for x in T if a<=x[1]<b]
    if not t: return "none"
    byd=defaultdict(float)
    for x in t: byd[x[1]]+=x[5]
    w=sum(1 for x in t if x[5]>0)
    return f"profit ${sum(x[5] for x in t):+,.0f} | {len(t)} trades, win {100*w/len(t):.0f}% | worst day ${min(byd.values()):+,.0f}"
D=dt.date
P=[("Last 6 months (Jun-Dec 2026)",D(2026,6,12),D(2026,12,12)),("Dec 2025-Jun 2026",D(2025,12,12),D(2026,6,12)),("Jun-Dec 2025",D(2025,6,1),D(2025,12,12)),("Last month",D(2026,11,11),D(2026,12,12))]
T=run()
print("CHECK 9-11 Dec:",[(k,str(d),s,round(en,1),round(ex,1),round(u)) for k,d,s,en,ex,u in T if D(2026,12,9)<=d<=D(2026,12,11)])
for conf in (False,True):
  for w in ("ABC","A","B","C","AB","BC","AC"):
    T=run(conf,w); print(f"conf={conf} {w}: "+" || ".join(f"{n}: {rep(T,a,b)}" for n,a,b in P))
