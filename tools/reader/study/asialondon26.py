# Alex 2 Jan 2027: take direction from Asia, let it ride. If London reverses -> take half out; when London turns back to Asia's
# direction, add the half back. Bigger chart decides (filter: daily trend = close vs 20-day average agrees with Asia).
# NQ: A1 candle (01:00-05:00 Athens), enter 05:00 Athens. Gold: A2 candle (05:00-09:00 Athens), enter 09:00 Athens.
# 20 micros. London = 03:00-08:00 NY (10:00-15:00 Athens). Reversal triggers: R1 = price burns the Asia candle's other side;
# R2 = price 0.25 x ATR against entry. Half back when price returns to the entry level (still before 16:14 NY). Exit 16:14 NY (23:14 Athens).
# Optional day stop (NQ -$2,000, gold -$500) on the whole position.
import sys, numpy as np
sys.path.insert(0,'lib'); sys.path.insert(0,'.')
from asiaquant_lib import prep
import bars
Q=20
def daytrend(inst):
    D=bars.load(inst,'1m'); nd=np.array([str(x)[:10] for x in D.ny_date]); c=D.c.astype(float)
    last=np.r_[np.nonzero(nd[1:]!=nd[:-1])[0],len(c)-1]; dc={nd[i]:c[i] for i in last}
    ks=sorted(dc); out={}
    for i,k in enumerate(ks):
        if i>=21: out[k]=np.sign(dc[ks[i-1]]-np.mean([dc[x] for x in ks[i-21:i-1]]))
    return out
for inst,PV,cost,LIM,A,lab in (('nq',2,0.5,2000,'A1','NASDAQ 20 MNQ'),('gold',10,0.2,500,'A2','GOLD 20 MGC')):
    days,o,h,l,c=prep(inst); tr=daytrend(inst)
    for trig in ('none','R1','R2'):
      for filt in (False,True):
        for stop in (False,):
            rows=[]
            for x in days:
                src=x[A]; s=np.sign(c[src[-1]]-o[src[0]])
                if s==0 or x['d']<'2026': continue
                if filt and tr.get(x['d'],0)!=s: continue
                e=c[src[-1]]; ix,t=x['ix'],x['t']; hold=ix[(ix>src[-1])&(ix<=x['end'])]
                opp=l[src].min() if s>0 else h[src].max(); thr=e-s*0.25*x['atr']
                q=Q; realized=0.0; trades=Q; out=False; cut=False; readd=False
                for i in hold:
                    tm=t[i-ix[0]]; lon=(180<=tm<480)
                    if stop:
                        worst=realized+q*((l[i] if s>0 else h[i])-e)*s*PV-trades*cost*PV
                        if worst<=-LIM: realized+=q*((l[i] if s>0 else h[i])-e)*s*PV; q=0; out=True; break
                    if trig!='none' and lon and not cut and q==Q:
                        lvl=opp if trig=='R1' else thr
                        if (l[i]<=lvl) if s>0 else (h[i]>=lvl):
                            realized+=(Q//2)*(lvl-e)*s*PV; q=Q-Q//2; cut=True; trades+=Q//2; cutpx=lvl
                    elif cut and not readd and tm<=974 and ((h[i]>=e) if s>0 else (l[i]<=e)):
                        # add half back at entry price: average entry stays e
                        q=Q; readd=True; trades+=Q//2
                if not out: realized+=q*(c[hold[-1]]-e)*s*PV
                rows.append((x['d'],realized-trades*cost*PV))
            P=np.array([r[1] for r in rows]); Y=np.array([r[0][:4] for r in rows])
            eq=np.cumsum(P); dd=(eq-np.maximum.accumulate(eq)).min(); M=np.array([r[0][5:7] for r in rows])
            print(f"  months: "+" ".join(f"{m}:{P[M==m].sum()/1000:+.0f}k" for m in sorted(set(M)))+f" | max drawdown ${dd:+,.0f} | avg/day ${P.mean():+,.0f}")
            print(f"{lab} trig={trig:4s} bigchart={int(filt)} daystop={int(stop)}: days {len(P)} green {100*(P>0).mean():.0f}% total ${P.sum():+,.0f} worst ${P.min():+,.0f} | "+" ".join(f"{y[2:]}:{P[Y==y].sum()/1000:+.0f}k" for y in sorted(set(Y))))
