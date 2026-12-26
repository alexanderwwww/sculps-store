# Alex 12 Dec rules: New York goes up -> only shorts in Asia (mirror for down). Enter on the 30-min candle that closes back
# below the low of New York's top candle (from 22:00 Athens). Never chase a big candle. Take profit on a big candle in our
# favour, else at EXIT (03:30 Athens). $ stop. One trade a night. 2 MGC, 10.2 USD costs.
import sys, numpy as np, datetime as dt
exec(open('flip30.py').read().split("SW=0\n")[0])
def night(d0,d1,NYM=15,BIG=None,TPB=None,EXIT=(3,30),STOP=400,LATE=(3,0)):
    res={}; trades=[]
    for day in sorted({dt.datetime.fromtimestamp(c[0]/1000,ATH).date() for c in C}):
        if not (d0<=str(day)<=d1) or day.weekday()>=5: continue
        prev=day-dt.timedelta(days=3 if day.weekday()==0 else 1)
        T=lambda d,h,m: dt.datetime.combine(d,dt.time(h,m),ATH).timestamp()*1000
        t0=T(prev,16,30); t22=T(prev,23,0); tl=T(day,*LATE); tx=T(day,*EXIT)
        K=[c for c in C if t0<=c[0]<tx]
        if len(K)<10: continue
        op=K[0][1]; hi=K[0]; lo=K[0]; pos=0; e=None; done=False; u=None
        pre=[c for c in K if c[0]<t22]
        if not pre: continue
        nyc=pre[-1][4]
        for c in K[1:]:
            tm,o,h,l,cl=c
            if pos:
                if (pos>0 and l<=e-STOP/20) or (pos<0 and h>=e+STOP/20):
                    x=e-STOP/20 if pos>0 else e+STOP/20; u=(x-e)*pos*20-10.2; pos=0; break
                if TPB and ((pos<0 and o-cl>=TPB) or (pos>0 and cl-o>=TPB)):
                    u=(cl-e)*pos*20-10.2; pos=0; break
                continue
            if h>hi[2]: hi=c
            if l<lo[3]: lo=c
            if done or tm<t22 or tm>=tl: continue
            if nyc-op>=NYM and hi is not c and cl<o and cl<hi[4] and not (BIG and o-cl>=BIG):
                pos=-1; e=cl; done=True; continue
            if op-nyc>=NYM and lo is not c and cl>o and cl>lo[4] and not (BIG and cl-o>=BIG):
                pos=1; e=cl; done=True; continue
        if pos: u=(K[-1][4]-e)*pos*20-10.2
        if u is not None: trades.append(u); res[str(day)]=u
    return res,trades
def rep(lab,R,tr):
    dv=list(R.values()); eq=np.cumsum(dv); dd=float((eq-np.maximum.accumulate(eq)).min()); w=[t for t in tr if t>0]
    return f"{lab}: total {round(sum(tr))} trades {len(tr)} win% {round(100*len(w)/len(tr),1)} worst {round(min(tr))} run {round(dd)} | 9Dec->10Dec {round(R.get('2026-12-10',0))} 16Nov {round(R.get('2026-11-16',0))}"
P={"last6":("2026-06-12","2026-12-11"),"prev6":("2025-12-12","2026-06-11")}
for cfg in [dict(),dict(STOP=600),dict(STOP=800),dict(STOP=10**6),dict(NYM=30,STOP=600),dict(BIG=25,STOP=600),dict(TPB=25,STOP=600),dict(STOP=600,EXIT=(6,0))]:
    out=[]
    for k,(a_,b_) in P.items():
        R,tr=night(a_,b_,**cfg); out.append(rep(k,R,tr))
    print(cfg, "||", " || ".join(out))
