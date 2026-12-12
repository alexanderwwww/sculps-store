# Alex 12 Dec 19:31: direction is decided 02:00-03:00 Athens; wait for the 04:00 candle and follow it, half stop (10 pts = $200 on 2 MGC),
# no entries before it and none from 05:00; be out around 05:00. 2 MGC, 10.2 USD costs.
import sys, json, numpy as np, datetime as dt
exec(open('flip30.py').read().split("SW=0\n")[0])
BYT={c[0]:c for c in C}
def T(d,h,m): return int(dt.datetime.combine(d,dt.time(h,m),ATH).timestamp()*1000)
def run(d0,d1,MODE="c4",EXIT=(5,0),STOP=10.0):
    res={}
    days=sorted({dt.datetime.fromtimestamp(c[0]/1000,ATH).date() for c in C})
    for day in days:
        if not (d0<=str(day)<=d1) or day.weekday()>=5: continue
        c4=BYT.get(T(day,4,0)); c330=BYT.get(T(day,3,30))
        if not c4 or not c330: continue
        if MODE=="c4":    side=1 if c4[4]>c4[1] else -1; e=c4[4]; t_in=T(day,4,30)      # follow the 04:00 candle, enter at its close
        elif MODE=="c330": side=1 if c330[4]>c330[1] else -1; e=c4[1]; t_in=T(day,4,0)  # direction from 03:30 candle, enter at 04:00 open
        elif MODE=="turn":                                                                # 02:00-04:00 made the night's extreme and 04:00 turns away from it
            A=[BYT.get(T(day,h,m)) for h,m in ((2,0),(2,30),(3,0),(3,30))]; N=[c for c in C if T(day-dt.timedelta(days=1),23,0)<=c[0]<T(day,2,0)]
            if None in A or not N: continue
            if min(x[3] for x in A)<min(x[3] for x in N) and c4[4]>c4[1]: side=1
            elif max(x[2] for x in A)>max(x[2] for x in N) and c4[4]<c4[1]: side=-1
            else: continue
            e=c4[4]; t_in=T(day,4,30)
        t_out=T(day,*EXIT); x=None
        for c in C:
            if c[0]<t_in: continue
            if c[0]>=t_out: break
            if side>0 and c[3]<=e-STOP: x=e-STOP; break
            if side<0 and c[2]>=e+STOP: x=e+STOP; break
            x=c[4]
        if x is None: continue
        res[str(day)]=(x-e)*side*20-10.2
    return res
P={"lastmonth":("2026-11-11","2026-12-11"),"last6":("2026-06-12","2026-12-11"),"prev6":("2025-12-12","2026-06-11"),"older6":("2025-06-12","2025-12-11")}
for MODE in ("c4","c330","turn"):
  for EX in ((5,0),(5,30),(6,0),(7,0)):
    out=[]
    for k,(a,b) in P.items():
        R=run(a,b,MODE,EX); v=[(2 if k=="lastmonth" else 1)*x for x in R.values()]
        if not v: out.append(k+" none"); continue
        out.append(f"{k} {round(sum(v))} w{round(100*sum(1 for x in v if x>0)/len(v))}% n{len(v)} wd{round(min(v))}")
    print(MODE,f"out {EX[0]:02d}:{EX[1]:02d}"," | ".join(out),flush=True)
