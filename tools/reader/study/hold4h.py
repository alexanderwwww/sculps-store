# Alex 2 Jan 2027: (A) London 4h candle 03:00-07:00 NY -> 10 micros in its direction at 07:00, hold to the last bar <=16:14 NY.
# (B) Asia 4h candle 18:00-22:00 NY -> 10 micros at 22:00, hold to the last bar <=16:14 NY (same trading day). No changes.
# NQ -> MNQ $2/pt, gold -> MGC $10/pt. Cost 0.5 pt (NQ) / 0.2 (gold) per contract. Optional day stop (NQ -2000, gold -500) checked on bar extremes.
import sys, numpy as np, csv
sys.path.insert(0,'lib'); import bars
def run(inst,PV,COST,STOP):
    B=bars.load(inst,'1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
    o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
    first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
    out={}
    for plan,(t0,t1) in (('London',(180,420)),('Asia',(1080,1320))):
        rows=[]
        for a,b in zip(first,last):
            t=tod[a:b]; ix=np.arange(a,b)
            if plan=='Asia': seg=ix[(t>=1080)&(t<1320)]
            else: seg=ix[(t>=180)&(t<420)]
            after=ix[(t<=974)&((t>=420) if plan=='London' else ((t>=1320)|(t<=974)))]
            if len(seg)<200: continue
            ent_i=seg[-1]; hold=ix[(ix>ent_i)&~((t>974)&(t<1080))]
            hold=hold[hold<=ix[np.where(t<=974)[0][-1]]] if (t<=974).any() else []
            if len(hold)<60: continue
            s=np.sign(c[ent_i]-o[seg[0]])
            if s==0: continue
            e=c[ent_i]; res=None; worst=0
            for q in hold:
                w=((l[q] if s>0 else h[q])-e)*s*10*PV-COST*10*PV; worst=min(worst,w)
                if STOP and w<=STOP: res=STOP; break
            if res is None: res=(c[hold[-1]]-e)*s*10*PV-COST*10*PV
            rows.append((nd[a],res,worst))
        out[plan]=rows
    return out
def ev(P,W,i,cons,maxd=30):
    bal=peak=best=0
    for k in range(i,min(i+maxd,len(P))):
        if bal+W[k]<=peak-2000: return 'fail',k-i+1
        bal+=P[k]; best=max(best,P[k]); peak=max(peak,bal)
        if bal>=3000 and (not cons or best<=0.5*bal): return 'pass',k-i+1
    return 'open',maxd
for inst,PV,COST,STOP,lab in (('nq',2,0.5,-2000,'NASDAQ 10 MNQ'),('gold',10,0.2,-500,'GOLD 10 MGC')):
    for stop in (None,STOP):
        R=run(inst,PV,COST,stop)
        for plan,rows in R.items():
            D=[r[0] for r in rows];P=np.array([r[1] for r in rows]);W=np.array([r[2] for r in rows]);Y=np.array([d[:4] for d in D])
            print(f"{lab} | {plan} 4h, hold to NY close | day stop {stop}: days {len(P)} win {100*(P>0).mean():.0f}% total ${P.sum():+,.0f} avg ${P.mean():+.0f} worst ${P.min():+,.0f}")
            print("   "+"  ".join(f"{y}: ${P[Y==y].sum():+,.0f}" for y in sorted(set(Y))))
            for yy in ('2025','2026'):
                idx=[i for i,d in enumerate(D) if d.startswith(yy)]
                for cons in (True,False):
                    rr=[ev(P,W,i,cons) for i in idx]; p=[d for s_,d in rr if s_=='pass']
                    print(f"     eval {yy} {'50% rule' if cons else 'no consistency'}: pass {100*len(p)/len(rr):.0f}% median {np.median(p) if p else 0:.0f} days")
