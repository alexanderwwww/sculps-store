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
def run(days,o,h,l,c,PV,cost,LIM,D,E,S,rev,cap):
    out=[]
    for x in days:
        A1,A2=x['A1'],x['A2']; d1=np.sign(c[A1[-1]]-o[A1[0]]); d2=np.sign(c[A2[-1]]-o[A2[0]])
        s={'A1':d1,'A2':d2,'A12':d1 if d1==d2 else 0}[D]
        if s==0: out.append((x['d'],0.0,0.0)); continue
        src=A1 if D=='A1' else A2
        if E=='E0': i0=src[-1]; e=c[i0]; hi,lo=h[src].max(),l[src].min(); i0+=1
        else:
            R=x['LO'] if E=='E1' else x['NO']; hi,lo=h[R].max(),l[R].min(); lvl=hi if s>0 else lo
            ix,t=x['ix'],x['t']; win=ix[(ix>R[-1])&(((t<570) if E=='E1' else (t<660)))&((t<=974)|(t>=1080))]
            br=win[(h[win]>lvl) if s>0 else (l[win]<lvl)]
            if not len(br): out.append((x['d'],0.0,0.0)); continue
            i0=br[0]; e=lvl; i0+=1
        if S=='S0': st=lo if s>0 else hi
        else: st=e-s*x['atr']*(0.25 if S=='S1' else 0.5)
        dist=abs(e-st)
        if dist<=0: out.append((x['d'],0.0,0.0)); continue
        q=int(min(10,LIM//(dist*PV+cost*PV)))
        if q<1 or i0>x['end']: out.append((x['d'],0.0,0.0)); continue
        p,w=simpos(s,e,st,q,i0,x['end'],h,l,c,PV,cost,cap,rev)
        out.append((x['d'],p,w))
    return out
def evals(rows,lo,hi):
    D=[r[0] for r in rows];P=np.array([r[1] for r in rows]);W=np.array([r[2] for r in rows])
    res=[]
    for i,d in enumerate(D):
        if not(lo<=d<hi): continue
        bal=peak=best=0; r='open'
        for k in range(i,min(i+30,len(P))):
            if bal+W[k]<=peak-2000: r='fail'; break
            bal+=P[k]; best=max(best,P[k]); peak=max(peak,bal)
            if bal>=3000 and best<=0.5*bal: r='pass'; break
        res.append(r)
    return 100*res.count('pass')/max(len(res),1)
for inst,PV,cost,LIM,lab in (('nq',2,0.5,2000,'NASDAQ'),('gold',10,0.2,500,'GOLD')):
    days,o,h,l,c=prep(inst); allr=[]
    for D,E,S,rev,cap in itertools.product(('A1','A2','A12'),('E0','E1','E2'),('S0','S1','S2'),(False,True),(None,1500)):
        rows=run(days,o,h,l,c,PV,cost,LIM,D,E,S,rev,cap); P=np.array([r[1] for r in rows]); Y=np.array([r[0][:4] for r in rows])
        tr=P[Y<'2024'].sum(); te=P[Y>='2024'].sum(); ptr=evals(rows,'2020','2024'); pte=evals(rows,'2024','2027')
        allr.append((ptr,tr,D,E,S,rev,cap,te,pte,{y:P[Y==y].sum() for y in sorted(set(Y))},(P!=0).sum(),(P>0).sum()))
    print(f"===== {lab}: top 8 picked on 2020-23 (eval pass%, then money); blind 2024-26 shown =====")
    allr.sort(key=lambda r:(round(r[0]),r[1]),reverse=True)
    for r in allr[:8]:
        print(f"{r[2]} {r[3]} {r[4]} rev={int(r[5])} cap={r[6]} | TRAIN pass {r[0]:.0f}% ${r[1]:+,.0f} | BLIND pass {r[8]:.0f}% ${r[7]:+,.0f} | trades {r[10]} green {100*r[11]/max(r[10],1):.0f}% | "+" ".join(f"{y[2:]}:{v/1000:+.0f}k" for y,v in r[9].items()))
    print(f"-- {lab}: top 5 by train money --")
    for r in sorted(allr,key=lambda r:r[1],reverse=True)[:5]:
        print(f"{r[2]} {r[3]} {r[4]} rev={int(r[5])} cap={r[6]} | TRAIN ${r[1]:+,.0f} pass {r[0]:.0f}% | BLIND ${r[7]:+,.0f} pass {r[8]:.0f}%")
    print(f"-- {lab}: combos positive in train AND blind: {sum(1 for r in allr if r[1]>0 and r[7]>0)} of {len(allr)}")
