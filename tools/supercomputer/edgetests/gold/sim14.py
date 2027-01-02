# Alex's 5 moves, rewritten clean (12 Dec), with the 3 fixes from the 4 losing days:
#  STRUCT: no long while highs AND lows are getting lower (downtrend); no short while both are getting higher.
#  RUN:    no long right after a run up of RUN% from the low of the last 6 candles (chasing the top); mirror for shorts.
#  KEEP:   at 23:00 the New York law only closes a trade against it if it is losing; a winning trade keeps running.
import sys, json, numpy as np, datetime as dt
exec(open('flip30.py').read().split("SW=0\n")[0])

# map's trend read (1h / 4h / day): close against its 20-bar average, from 30-min candles, only past data
_cl=np.array([c[4] for c in C],dtype=float); _cs=np.concatenate([[0],np.cumsum(_cl)]); IDX={int(c[0]):i for i,c in enumerate(C)}
def _ma(i,n): j=max(0,i-n+1); return (_cs[i+1]-_cs[j])/(i+1-j)
def mapbias(t,cl,which):
    i=IDX.get(int(t))
    if i is None: return 0
    v={"1h":40,"4h":160,"day":920}
    s=[1 if cl>_ma(i,v[k]) else -1 for k in which]
    return s[0] if all(x==s[0] for x in s) else 0
def sim(d0,d1,SWP=1.2,BIG=20,NYM=15,MAXT=2,STRUCT=False,RUN=None,KEEP=False,LOG=None,ADD=None,FIB=False,PROT=None,LATE=None,BRK=False,WAIT=None,SPIKE=None,CHOCH=False,DAYMAX=None,NADD=1,BIAS=None):
    res={}; trades=[]
    for day in sorted({dt.datetime.fromtimestamp(c[0]/1000,ATH).date() for c in C}):
        if not (d0<=str(day)<=d1) or day.weekday()>=5: continue
        prev=day-dt.timedelta(days=3 if day.weekday()==0 else 1)
        T=lambda d,h,m: dt.datetime.combine(d,dt.time(h,m),ATH).timestamp()*1000
        t23=T(prev,23,0); K=[c for c in C if T(prev,16,30)<=c[0]<T(day,16,0)]
        if len(K)<10: continue
        SW=SWP*K[0][1]/100; RP=RUN*K[0][1]/100 if RUN else None
        pos=0; side=0; e=None; et=None; hi=K[0]; lo=K[0]; legs=[]; nt=0; nyup=nydn=False; lawset=False
        sh=[]; sl=[]; add=False; ea=None; eat=None; ADDS=[]; best=None; ext=None; bx=None; pend=False
        AP=ADD*K[0][1]/100 if ADD else None
        def close(x,tm):
            legs.append((pos,e,x,et,tm))
            for ea_,eat_ in ADDS: legs.append((pos,ea_,x,eat_,tm))
        for i,c in enumerate(K):
            if i==0: continue
            tm,o,h,l,cl=c
            hr=dt.datetime.fromtimestamp(tm/1000,ATH).hour
            late=(bool(LATE) and LATE[0]<=hr<LATE[1]) or (bool(WAIT) and WAIT[0]<=hr<WAIT[1])
            if i>=4:   # confirmed swing points (2 candles each side)
                m=K[i-2]
                if m[2]>=max(K[j][2] for j in range(i-4,i+1)): sh.append(m[2])
                if m[3]<=min(K[j][3] for j in range(i-4,i+1)): sl.append(m[3])
            down= len(sh)>=2 and len(sl)>=2 and sh[-1]<sh[-2] and sl[-1]<sl[-2]
            up=   len(sh)>=2 and len(sl)>=2 and sh[-1]>sh[-2] and sl[-1]>sl[-2]
            if NYM is not None and tm>=t23 and not lawset:
                lawset=True; pre=[x for x in K if x[0]<t23]; mv=(pre[-1][4]-K[0][1]) if pre else 0; nyup=mv>=NYM; nydn=mv<=-NYM
                if nyup and pos>0 and not (KEEP and cl>e): close(cl,tm); pos=0; add=False; ADDS=[]
                if nydn and pos<0 and not (KEEP and cl<e): close(cl,tm); pos=0; add=False; ADDS=[]
            if pos and CHOCH and ((pos<0 and sh and cl>sh[-1] and sh[-1]<e+50) or (pos>0 and sl and cl<sl[-1] and sl[-1]>e-50)) and c[0]>et+3600000:
                close(cl,tm); pos=0; add=False; ADDS=[]
            openl=0
            if pos: openl=((h if pos<0 else l)-e)*pos*20*(2 if add else 1)
            if DAYMAX and sum((x-en)*p*20-10.2 for p,en,x,_,_ in legs)+openl<=-DAYMAX:
                if pos:
                    done_=sum((x-en)*p*20-10.2 for p,en,x,_,_ in legs); left=-DAYMAX-done_
                    xs=e+left/(pos*20*(2 if add else 1)); close(xs,tm); pos=0; add=False; ADDS=[]
                if pos: close(cl,tm); pos=0; add=False; ADDS=[]
                break
            if pos and not FIB and AP and not add and not late:
                if pos<0 and e-cl>=AP and cl<o and cl<=best: add=True; ea=cl; eat=tm
                elif pos>0 and cl-e>=AP and cl>o and cl>=best: add=True; ea=cl; eat=tm
            if pos:
                mv=abs(ext-bx); r=((h-bx)/mv if pos<0 else (bx-l)/mv) if mv>0 else 0   # how far this candle pulled back, as a Fibonacci ratio
                rc=((cl-bx)/mv if pos<0 else (bx-cl)/mv) if mv>0 else 0
                inprof=(e-bx if pos<0 else bx-e)>=(AP or 0)
                ref=ADDS[-1][0] if ADDS else e
                if FIB and AP and len(ADDS)<NADD and ((ref-bx) if pos<0 else (bx-ref))>=AP and not late:
                    if r>=0.382: pend=True                      # pullback reached the 38.2 zone
                    if pend and rc<=0.618 and ((pos<0 and cl<o) or (pos>0 and cl>o)): add=True; ADDS.append((cl,tm)); pend=False   # closed back our way from the zone
                if PROT and inprof and rc>=PROT:                # pulled back past 78.6: trend turned, bank it
                    close(cl,tm); pos=0; add=False; ADDS=[]
                    continue
                bx=min(bx,l) if pos<0 else max(bx,h)
                best=min(best,cl) if pos<0 else max(best,cl)
            if h>hi[2]: hi=c
            if l<lo[3]: lo=c
            bigdn=BIG and (o-cl)>=BIG; bigup=BIG and (cl-o)>=BIG
            spkup=bool(SPIKE) and any(K[j][4]-K[j][1]>=SPIKE for j in range(max(0,i-1),i+1))
            spkdn=bool(SPIKE) and any(K[j][1]-K[j][4]>=SPIKE for j in range(max(0,i-1),i+1))
            lo6=min(K[j][3] for j in range(max(0,i-5),i+1)); hi6=max(K[j][2] for j in range(max(0,i-5),i+1))
            if side>=0 and hi is not c and cl<hi[3] and hi[2]-cl>=SW and not bigdn:
                if pos>0: close(cl,tm)
                top=hi[2]; side=-1; lo=c; hi=c; nt+=1; pos=0
                if not (late or spkdn or (BIAS and mapbias(tm,cl,BIAS)!=-1) or (BRK and not (sl and cl<sl[-1])) or nydn or (MAXT and nt>MAXT) or (STRUCT and up) or (RP and hi6-cl>=RP)): pos=-1; e=cl; et=tm; add=False; ADDS=[]; best=cl; ext=top; bx=l; pend=False
                continue
            if side<=0 and lo is not c and cl>lo[2] and cl-lo[3]>=SW and not bigup:
                if pos<0: close(cl,tm)
                bot=lo[3]; side=1; hi=c; lo=c; nt+=1; pos=0
                if not (late or spkup or (BIAS and mapbias(tm,cl,BIAS)!=1) or (BRK and not (sh and cl>sh[-1])) or nyup or (MAXT and nt>MAXT) or (STRUCT and down) or (RP and cl-lo6>=RP)): pos=1; e=cl; et=tm; add=False; ADDS=[]; best=cl; ext=bot; bx=h; pend=False
                continue
        if pos: close(K[-1][4],K[-1][0])
        u=[(x-en)*p*20-10.2 for p,en,x,_,_ in legs]; trades+=u; res[str(day)]=sum(u)
        if LOG is not None: LOG[str(day)]=(legs,K)
    return res,trades
def stat(R,tr,mult=1):
    dv=[mult*v for v in R.values()]; tr=[mult*t for t in tr]; eq=np.cumsum(dv); dd=float((eq-np.maximum.accumulate(eq)).min()); w=[t for t in tr if t>0]
    return dict(tot=round(sum(tr)),n=len(tr),win=round(100*len(w)/max(1,len(tr))),wd=round(min(dv)),run=round(dd))

if __name__=="__main__":
    src=open('four.py').read(); exec(src[src.index("BYT="):src.index("P={")])
    P={"lastmonth":("2026-11-11","2026-12-11"),"last6":("2026-06-12","2026-12-11"),"prev6":("2025-12-12","2026-06-11"),"older6":("2025-06-12","2025-12-11")}
    B=dict(KEEP=True,ADD=0.6,FIB=True,PROT=0.786,BRK=True,WAIT=(15,23),SPIKE=20)
    for extra in [dict(),dict(BIAS=("day",)),dict(BIAS=("4h",)),dict(BIAS=("1h",)),dict(BIAS=("day","4h")),dict(BIAS=("4h","1h")),dict(BIAS=("day","4h","1h"))]:
        out={}
        for k,(a,b) in P.items():
            R,tr=sim(a,b,**dict(B,**extra)); m=2 if k=="lastmonth" else 1
            v=[m*x for x in R.values()]; t=[m*x for x in tr]
            out[k]=f"{round(sum(t))} w{round(100*sum(1 for x in t if x>0)/max(1,len(t)))}% n{len(t)} wd{round(min(v)) if v else 0}"
        print(extra," | ".join(f"{k} {v}" for k,v in out.items()),flush=True)
