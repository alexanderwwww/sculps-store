# Alex 12 Dec: same swing-flip rule (35 pts), but if a trade is down $STOP, close it; re-enter the same side when a 30-min
# candle closes back past the entry price (or flip if the opposite validation comes first). 2 MGC.
import sys
exec(open('flip30.py').read().split("SW=0\n")[0])
SW=35
def run2(d0,d1,stop_usd,day_limit=None):
    SP=stop_usd/20.0; res={}; trades=[]
    for day in sorted({dt.datetime.fromtimestamp(c[0]/1000,ATH).date() for c in C}):
        if not (d0<=str(day)<=d1) or day.weekday()>=5: continue
        prev=day-dt.timedelta(days=3 if day.weekday()==0 else 1)
        t0=dt.datetime.combine(prev,dt.time(16,30),ATH).timestamp()*1000; t1=dt.datetime.combine(day,dt.time(16,0),ATH).timestamp()*1000
        K=[c for c in C if t0<=c[0]<t1]
        if len(K)<10: continue
        pos=0; side=0; e=None; ref=None; hi=K[0]; lo=K[0]; legs=[]
        done=False
        for c in K[1:]:
            tm,o,h,l,cl=c
            if done: break
            if day_limit:
                real=sum((x-en)*p*20-10.2 for p,en,x in legs)
                if pos:
                    worst_px=l if pos>0 else h
                    stop_px=e-SP if pos>0 else e+SP
                    lim_px=e+pos*((-day_limit-real+10.2)/20.0)
                    if (pos>0 and worst_px<=lim_px and lim_px>stop_px) or (pos<0 and worst_px>=lim_px and lim_px<stop_px):
                        legs.append((pos,e,lim_px)); pos=0; done=True; break
                elif real<=-day_limit: done=True; break
            if pos and ((pos>0 and l<=e-SP) or (pos<0 and h>=e+SP)):
                legs.append((pos,e,e-SP if pos>0 else e+SP)); ref=e; pos=0
            if h>hi[2]: hi=c
            if l<lo[3]: lo=c
            if side>=0 and hi is not c and cl<hi[3] and hi[2]-cl>=SW:
                if pos>0: legs.append((pos,e,cl))
                pos=side=-1; e=cl; ref=None; lo=c; hi=c; continue
            if side<=0 and lo is not c and cl>lo[2] and cl-lo[3]>=SW:
                if pos<0: legs.append((pos,e,cl))
                pos=side=1; e=cl; ref=None; hi=c; lo=c; continue
            if pos==0 and side and ref is not None and ((side>0 and cl>ref) or (side<0 and cl<ref)):
                pos=side; e=cl
        if pos and not done: legs.append((pos,e,K[-1][4]))
        if day_limit and sum((x-en)*p*20-10.2 for p,en,x in legs)<=-day_limit: done=True
        u=[(x-en)*p*20-10.2 for p,en,x in legs]; trades+=u; res[str(day)]=sum(u)
    return res,trades
import numpy as np
for lab,(d0,d1) in {"last6":("2026-06-12","2026-12-11"),"prev6":("2025-12-12","2026-06-11")}.items():
  for lim in (None,500,750,1000):
    R,tr=run2(d0,d1,400,lim); dv=list(R.values())
    eq=np.cumsum(dv); dd=float((eq-np.maximum.accumulate(eq)).min()); w=[t for t in tr if t>0]
    print(lab,"day limit",lim,"total",round(sum(tr)),"trades",len(tr),"win%",round(100*len(w)/len(tr),1),"worst day",round(min(dv)),"worst run",round(dd),"red days",sum(1 for x in dv if x<0))
