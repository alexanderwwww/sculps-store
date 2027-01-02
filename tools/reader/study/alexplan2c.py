# Alex 2 Jan 2027 plan (MNQ, $2/pt, 0.5 pt cost per contract per side-trip):
# 1) London first 4h candle = 03:00-07:00 NY. At 07:00 NY enter 10 MNQ in its direction (close vs open).
# 2) 07:50 NY: close half (5). After that, if price burns London's extreme AGAINST us (long: breaks London low; short: breaks London high)
#    -> close the 5 and reverse with 5 the other way.
# 3) 13:30 NY (after New York's first 4 hours 09:30-13:30): add 5 MNQ in the direction of 09:30->13:30.
# 4) Everything out at 16:20 NY. Rule 42: if the day's open+closed P&L hits -$2,000, everything out (checked every minute).
import sys, numpy as np, csv
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
PV=2.0
rows=[]
for a,b in zip(first,last):
    t=tod[a:b]; ix=np.arange(a,b)
    def at(m):
        k=np.where(t==m)[0]; return ix[k[0]] if len(k) else None
    i3,i7,i750,i930,i1330,i1620=at(180),at(420),at(470),at(570),at(810),at(974)
    if None in (i3,i7,i750,i930,i1330,i1620): continue
    L=np.arange(i3,i7); LH,LL=h[L].max(),l[L].min(); s=1 if c[i7-1]>o[i3] else -1 if c[i7-1]<o[i3] else 0
    if s==0: continue
    pos=[(s,10,c[i7-1])]   # (side, qty, entry) entered at 07:00 price (close of 06:59 bar)
    closed=0.0; cost=10*0.5; worst=0.0; flipped=False; added=False; out=False
    for q in range(i7,i1620+1):
        if q>i7 and not flipped and pos:
            sd,n,e=pos[0]
            if (sd==1 and l[q]<LL) or (sd==-1 and h[q]>LH):
                px=LL if sd==1 else LH; closed+=n*(px-e)*sd; pos=[(-sd,5,px)]; cost+=5*0.5+n*0  ; flipped=True
        if q==i750 and pos and not flipped:
            sd,n,e=pos[0]; closed+=5*(c[q]-e)*sd; cost+=0; pos=[(sd,n-5,e)]
        # day stop check on worst price of the bar
        opn=sum(n*((l[q] if sd==1 else h[q])-e)*sd for sd,n,e in pos)*PV
        worst=min(worst,closed-cost*PV+opn)
        if closed-cost*PV+opn<=-2000:
            closed+=sum(n*((l[q] if sd==1 else h[q])-e)*sd for sd,n,e in pos); pos=[]; out=True; break
        if q==i1330 and not added:
            d=1 if c[q]>o[i930] else -1; pos.append((d,5,c[q])); cost+=5*0.5; added=True
    if not out:
        closed+=sum(n*(c[i1620]-e)*sd for sd,n,e in pos)
    pnl=closed*PV-cost*PV
    rows.append((nd[a],pnl,worst))
P=np.array([r[1] for r in rows]); Y=np.array([r[0][:4] for r in rows])
print(f"days {len(P)}, win {100*(P>0).mean():.0f}%, total ${P.sum():+,.0f}, avg ${P.mean():+.0f}/day, worst day ${P.min():+,.0f}, best ${P.max():+,.0f}")
print("by year: "+"  ".join(f"{y}: ${P[Y==y].sum():+,.0f} ({100*(P[Y==y]>0).mean():.0f}%)" for y in sorted(set(Y))))
with open('/tmp/claude-0/s/243845055370/scratchpad/evalteam/trades_alexplan2c.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['date','pnl_usd','worst_usd']); [w.writerow(r) for r in rows]
