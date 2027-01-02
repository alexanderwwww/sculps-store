# Quant test (Alex 2 Jan 2027): Asia direction + confirmation + real stop (+ optional reverse once) + optional +$1,500 day cap.
# Size = min(10, floor(day_limit / (stop_dist*PV))) so one trade can't pass the day limit (NQ $2,000, gold $500).
# Direction: A1 (18-22 NY), A2 (22-02), A12 both agree. Entry: E0 Asia candle close | E1 London ORB (03:00-03:30) break in dir by 09:30 |
# E2 NY ORB (09:30-09:45) break in dir by 11:00. Stop: S0 structure (other side of the Asia candle for E0 / of the ORB for E1,E2),
# S1 0.25*ATR, S2 0.5*ATR (ATR = 20-day avg RTH range). Exit 16:14 NY. Pick on 2020-23, blind 2024-26.
import sys, numpy as np, itertools
sys.path.insert(0,'lib'); import bars
def prep(inst):
    B=bars.load(inst,'1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
    o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
    first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
    days=[]; rng=[]
    for a,b in zip(first,last):
        t=tod[a:b]; ix=np.arange(a,b)
        def seg(t0,t1): return ix[(t>=t0)&(t<t1)] if t0<t1 else ix[(t>=t0)|(t<t1)&(t<600)]
        A1,A2,LO,NO,RTH=seg(1080,1320),seg(1320,120),seg(180,210),seg(570,585),seg(570,960)
        endk=np.where(t<=974)[0]
        if min(len(A1),len(A2))<200 or len(LO)<25 or len(NO)<12 or len(RTH)<300 or not len(endk): rng.append(np.nan); continue
        atr=np.nanmean(rng[-20:]) if len(rng)>=20 else np.nan
        rng.append(h[RTH].max()-l[RTH].min())
        if np.isnan(atr): continue
        days.append(dict(d=nd[a],A1=A1,A2=A2,LO=LO,NO=NO,end=ix[endk[-1]],atr=atr,ix=ix,t=t))
    return days,o,h,l,c
def simpos(s,e,st,q,i0,iend,h,l,c,PV,cost,cap,rev,pnl0=0.0):
    # returns pnl$, worst$
    hh=h[i0:iend+1]; ll=l[i0:iend+1]; cc=c[i0:iend+1]
    adv=(ll-e)*s if s>0 else (e-hh); fav=(hh-e) if s>0 else (e-ll)
    hitS=np.nonzero(((ll<=st) if s>0 else (hh>=st)))[0]
    kS=hitS[0] if len(hitS) else None
    if cap:
        hitC=np.nonzero(pnl0+fav*q*PV-cost*q*PV>=cap)[0]; kC=hitC[0] if len(hitC) else None
    else: kC=None
    if kC is not None and (kS is None or kC<kS):
        w=pnl0+min(0,adv[:kC+1].min())*q*PV; return cap, min(w,pnl0)
    if kS is not None:
        p=pnl0+(st-e)*s*q*PV-cost*q*PV; w=p
        if rev and i0+kS+1<=iend:
            d=abs(st-e); p2,w2=simpos(-s,st,st+s*d,q,i0+kS+1,iend,h,l,c,PV,cost,cap,False,p)
            return p2,min(w,w2)
        return p,w
    p=pnl0+(cc[-1]-e)*s*q*PV-cost*q*PV; return p, pnl0+min(0,adv.min())*q*PV-cost*q*PV
