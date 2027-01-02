# Alex 2 Jan 2027: "study all 4h candles in Asia. It first burns, then changes direction, and you win every time."
# Asia 4h candles (NY time): A1 18:00-22:00, A2 22:00-02:00. BURN-FIRST = the candle's extreme AGAINST its close direction was made
# before the extreme WITH it (down-burn then up-close, or up-burn then down-close). Trade: 10 micros in the close direction at the candle
# close, hold to 16:14 NY. Versions: all candles / burn-first only / not burn-first. Day stop NQ -2000, gold -500; optional day cap +1500
# (take profit at 50% of the $3,000 target and come back tomorrow). Evals: 50K, +3000, trailing 2000 (intraday), best day <=50%.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
def study(inst,PV,COST,STOP):
    B=bars.load(inst,'1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
    o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
    first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
    out={}
    for name,(t0,t1) in (('A1 18-22',(1080,1320)),('A2 22-02',(1320,120))):
        rows=[]
        for a,b in zip(first,last):
            t=tod[a:b]; ix=np.arange(a,b)
            if t0<t1: seg=ix[(t>=t0)&(t<t1)]
            else: seg=ix[(t>=t0)|((t<t1)&(t<600))]
            if len(seg)<200: continue
            e_i=seg[-1]; s=np.sign(c[e_i]-o[seg[0]])
            if s==0: continue
            ih=seg[np.argmax(h[seg])]; il=seg[np.argmin(l[seg])]
            burn = (il<ih) if s>0 else (ih<il)
            burn_sz=((o[seg[0]]-l[seg].min()) if s>0 else (h[seg].max()-o[seg[0]]))
            hold=ix[(ix>e_i)&((t<=974)|(t>=1080))]
            hold=hold[hold<=ix[np.where(t<=974)[0][-1]]]
            if len(hold)<60: continue
            e=c[e_i]; W=0; P={}
            for cap in (None,1500):
                res=None; worst=0
                for q in hold:
                    w=((l[q] if s>0 else h[q])-e)*s*10*PV-COST*10*PV; b_=((h[q] if s>0 else l[q])-e)*s*10*PV-COST*10*PV; worst=min(worst,w)
                    if w<=STOP: res=STOP; break
                    if cap and b_>=cap: res=cap; break
                if res is None: res=(c[hold[-1]]-e)*s*10*PV-COST*10*PV
                P[cap]=(res,worst)
            rows.append((nd[a],burn,burn_sz,P))
        out[name]=rows
    return out
def ev(P,W,i,maxd=30):
    bal=peak=best=0
    for k in range(i,min(i+maxd,len(P))):
        if bal+W[k]<=peak-2000: return 'fail',k-i+1
        bal+=P[k]; best=max(best,P[k]); peak=max(peak,bal)
        if bal>=3000 and best<=0.5*bal: return 'pass',k-i+1
    return 'open',maxd
for inst,PV,COST,STOP,lab in (('nq',2,0.5,-2000,'NASDAQ 10 MNQ'),('gold',10,0.2,-500,'GOLD 10 MGC')):
    R=study(inst,PV,COST,STOP)
    for name,rows in R.items():
        bf=np.array([r[1] for r in rows])
        print(f"== {lab} {name}: {len(rows)} candles, burn-first {100*bf.mean():.0f}%")
        for sel,sl in (('all',np.ones(len(rows),bool)),('burn-first',bf),('no burn',~bf)):
            for cap in (None,1500):
                rr=[r for r,k in zip(rows,sl) if k]; D=[r[0] for r in rr]
                P=np.array([r[3][cap][0] for r in rr]); W=np.array([r[3][cap][1] for r in rr]); Y=np.array([d[:4] for d in D])
                e26=[ev(P,W,i) for i,d in enumerate(D) if d>='2025']; ps=[d for s_,d in e26 if s_=='pass']
                print(f"  {sel:10s} cap {str(cap):4s}: n{len(P)} win {100*(P>0).mean():.0f}% total ${P.sum():+,.0f} | "+" ".join(f"{y[2:]}:{P[Y==y].sum()/1000:+.0f}k" for y in sorted(set(Y)))+f" | eval 2025-26 pass {100*len(ps)/max(len(e26),1):.0f}% med {np.median(ps) if ps else 0:.0f}d")
