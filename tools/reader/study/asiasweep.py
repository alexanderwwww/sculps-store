# Alex 2 Jan 2027: NY close = no trade. Asia opens. Inside Asia candle 1 (01:00-05:00 Athens) price sweeps liquidity (takes the early
# Asia low or high), final stage, confirmation -> enter 20 micros at the bottom/top in the reversal direction. London open (10:00 Athens)
# take half out. Hold the rest until New York close (23:14 Athens). Reverse is fine (if stopped, reverse once).
# Rule: early range = 01:00-02:30 Athens (18:00-19:30 NY). Sweep window 02:30-04:30 Athens. Sweep = trade beyond the early range.
# Confirm C1 = a 1m close back inside the range within 30 min; C2 = close back inside AND above/below the sweep candle's high/low.
# Stop = sweep extreme +- 2 pts. Cost 0.5 pt/contract. Train 2020-23, blind 2024-26.
import sys, numpy as np, itertools
sys.path.insert(0,'lib'); import bars
def run(inst,PV,cost,Q=20):
    B=bars.load(inst,'1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
    o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
    first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
    res={}
    for conf,half,rev in itertools.product(('C1','C2'),(True,False),(True,False)):
        rows=[]
        for a,b in zip(first,last):
            t=tod[a:b]; ix=np.arange(a,b)
            R=ix[(t>=1080)&(t<1170)]; W=ix[(t>=1170)&(t<1290)]; endk=np.where(t<=974)[0]
            if len(R)<80 or len(W)<100 or not len(endk): continue
            RH,RL=h[R].max(),l[R].min(); end=ix[endk[-1]]
            sig=None
            for j in W:
                for s,swept in ((1,l[j]<RL),(-1,h[j]>RH)):
                    if not swept or sig: continue
                    ext=l[j] if s>0 else h[j]; k0=j
                    for k in range(j,min(j+30,ix[-1])):
                        ext=min(ext,l[k]) if s>0 else max(ext,h[k])
                        back=(c[k]>RL) if s>0 else (c[k]<RH)
                        if conf=='C2': back=back and ((c[k]>h[k0]) if s>0 else (c[k]<l[k0]))
                        if back and k>j: sig=(s,k,c[k],ext); break
                if sig: break
            if not sig: continue
            s,k,e,ext=sig; st=ext-s*2; d=abs(e-st); q=Q; pnl=0.0; n=Q; side=s; ent=e; revd=False; cut=False
            lon=ix[np.where(t==180)[0][0]] if (t==180).any() else None
            i=k+1
            while i<=end:
                hit=(l[i]<=st) if side>0 else (h[i]>=st)
                if hit:
                    pnl+=q*(st-ent)*side*PV
                    if rev and not revd:
                        revd=True; side=-side; ent=st; st=ent-side*d; n+=q; i+=1; continue
                    q=0; break
                if half and not cut and lon is not None and i==lon:
                    pnl+=(q//2)*(c[i]-ent)*side*PV; q-=q//2; cut=True
                i+=1
            if q: pnl+=q*(c[end]-ent)*side*PV
            rows.append((nd[a],pnl-n*cost*PV,s))
        res[(conf,half,rev)]=rows
    return res
for inst,PV,cost,lab in (('nq',2,0.5,'NASDAQ 20 MNQ'),('gold',10,0.2,'GOLD 20 MGC')):
    R=run(inst,PV,cost)
    print("=====",lab)
    for key,rows in R.items():
        P=np.array([r[1] for r in rows]); Y=np.array([r[0][:4] for r in rows])
        tr=P[Y<'2024'].sum(); te=P[Y>='2024'].sum()
        print(f"{key[0]} halfAtLondon={int(key[1])} reverse={int(key[2])}: trades {len(P)} win {100*(P>0).mean():.0f}% | train ${tr:+,.0f} | BLIND ${te:+,.0f} | worst ${P.min():+,.0f} | "+" ".join(f"{y[2:]}:{P[Y==y].sum()/1000:+.0f}k" for y in sorted(set(Y))))
