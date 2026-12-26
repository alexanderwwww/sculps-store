# Alex 12 Dec: same swing-flip rule (35 pts), but if a trade is down $STOP, close it; re-enter the same side when a 30-min
# candle closes back past the entry price (or flip if the opposite validation comes first). 2 MGC.
import sys
exec(open('flip30.py').read().split("SW=0\n")[0])
SW=35
def run2(d0,d1,stop_usd,BIG=None,TP_BIG=False):
    SP=stop_usd/20.0; res={}; trades=[]
    for day in sorted({dt.datetime.fromtimestamp(c[0]/1000,ATH).date() for c in C}):
        if not (d0<=str(day)<=d1) or day.weekday()>=5: continue
        prev=day-dt.timedelta(days=3 if day.weekday()==0 else 1)
        t0=dt.datetime.combine(prev,dt.time(16,30),ATH).timestamp()*1000; t1=dt.datetime.combine(day,dt.time(16,0),ATH).timestamp()*1000
        K=[c for c in C if t0<=c[0]<t1]
        if len(K)<10: continue
        pos=0; side=0; e=None; ref=None; hi=K[0]; lo=K[0]; legs=[]
        for c in K[1:]:
            tm,o,h,l,cl=c
            if pos and ((pos>0 and l<=e-SP) or (pos<0 and h>=e+SP)):
                legs.append((pos,e,e-SP if pos>0 else e+SP)); ref=e; pos=0
            if h>hi[2]: hi=c
            if l<lo[3]: lo=c
            bigdn = BIG and (o-cl)>=BIG
            bigup = BIG and (cl-o)>=BIG
            if TP_BIG and pos>0 and bigup: legs.append((pos,e,cl)); pos=0; ref=None
            elif TP_BIG and pos<0 and bigdn: legs.append((pos,e,cl)); pos=0; ref=None
            if side>=0 and hi is not c and cl<hi[3] and hi[2]-cl>=SW and not bigdn:
                if pos>0: legs.append((pos,e,cl))
                pos=side=-1; e=cl; ref=None; lo=c; hi=c; continue
            if side<=0 and lo is not c and cl>lo[2] and cl-lo[3]>=SW and not bigup:
                if pos<0: legs.append((pos,e,cl))
                pos=side=1; e=cl; ref=None; hi=c; lo=c; continue
            if pos==0 and side and ref is not None and ((side>0 and cl>ref and not bigup) or (side<0 and cl<ref and not bigdn)):
                pos=side; e=cl
        if pos: legs.append((pos,e,K[-1][4]))
        u=[(x-en)*p*20-10.2 for p,en,x in legs]; trades+=u; res[str(day)]=sum(u)
    return res,trades

import numpy as np
for lab,(d0,d1) in {"last6":("2026-06-12","2026-12-11"),"prev6":("2025-12-12","2026-06-11")}.items():
  for BIG,TP in ((None,False),(15,False),(20,False),(25,False),(20,True),(25,True)):
    R,tr=run2(d0,d1,400,BIG,TP); dv=list(R.values())
    eq=np.cumsum(dv); dd=float((eq-np.maximum.accumulate(eq)).min()); w=[t for t in tr if t>0]
    print(lab,"big",BIG,"tp_on_big",TP,"total",round(sum(tr)),"trades",len(tr),"win%",round(100*len(w)/len(tr),1),"worst day",round(min(dv)),"worst run",round(dd))
