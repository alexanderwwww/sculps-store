# Alex 2 Jan 2027: "Asia always reverses the direction [of New York]. We wait, then buy the top or the bottom of that move,
# then wait the whole day and sell a little before the New York close." 20 MNQ, exit 16:10 NY (23:10 Athens).
# NY direction = previous RTH 09:30-16:00 close vs open. Asia move = 18:00-22:00 NY (01:00-05:00 Athens).
# Two readings: (A) ride Asia's reversal: enter with Asia's move; (B) Asia's reversal is the fake: enter back in NY's direction.
# Entry prices: at 05:00 Athens (Asia candle close, realistic) and at Asia's exact extreme (hindsight ceiling, impossible to know live).
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
PV=2; Q=20; cost=0.5
prevNY=None; rows=[]
for a,b in zip(first,last):
    t=tod[a:b]; ix=np.arange(a,b)
    A=ix[(t>=1080)&(t<1320)]; rth=ix[(t>=570)&(t<960)]; ex=ix[t<=970]
    if prevNY is not None and len(A)>200 and len(ex):
        nyd=prevNY; ad=np.sign(c[A[-1]]-o[A[0]]); endp=c[ex[-1]]
        rev= ad==-nyd
        for read in ('A ride Asia','B back to NY dir'):
            s=ad if read.startswith('A') else nyd
            e_real=c[A[-1]]
            e_perf=(l[A].min() if s>0 else h[A].max())
            for kind,e in (('at 05:00',e_real),('exact Asia extreme',e_perf)):
                rows.append((nd[a],read,kind,rev,(endp-e)*s*Q*PV-Q*cost*PV))
    prevNY=np.sign(c[rth[-1]]-o[rth[0]]) if len(rth)>300 else None
import collections
revrate=np.mean([r[3] for r in rows if r[1].startswith('A') and r[2]=='at 05:00']); print(f"Asia candle 1 went opposite to the previous New York day: {100*revrate:.0f}% of days")
G=collections.defaultdict(list)
for d,read,kind,rev,p in rows: G[(read,kind,'only reversal days')].append((d,p)) if rev else None; G[(read,kind,'every day')].append((d,p))
for k,v in sorted(G.items()):
    P=np.array([x[1] for x in v]); Y=np.array([x[0][:4] for x in v])
    print(f"{k[0]:17s} | {k[2]:18s} | entry {k[1]:19s}: days {len(P)} green {100*(P>0).mean():.0f}% total ${P.sum():+,.0f} avg ${P.mean():+,.0f}/day | "+" ".join(f"{y[2:]}:{P[Y==y].sum()/1000:+.0f}k" for y in sorted(set(Y))))
