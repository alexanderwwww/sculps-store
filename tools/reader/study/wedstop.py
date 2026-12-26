# Alex: "the loss is imaginary, you will never stay to lose that much". Make it real: same Wednesday turn trade with a hard
# stop, checked minute by minute (1m data). Entry Wed 16:00 NY close, exit next Monday 16:00 NY close (or stop).
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); h,l,c,o=[x.astype(float) for x in (B.h,B.l,B.c,B.o)]; tod=B.hour.astype(int)*60+B.minute.astype(int)
days,di=np.unique(B.ny_date,return_inverse=True); st=np.r_[0,np.flatnonzero(np.diff(di))+1]; en=np.r_[st[1:],len(c)]
DD=[(dt.date.fromisoformat(str(days[k])),a,b) for k,(a,b) in enumerate(zip(st,en)) if b-a>=600]
def trades(yr):
    out=[]; X=[d for d in DD if d[0].year==yr]; first=X[0][0].isocalendar()[1]
    for i,(d,a,b) in enumerate(X):
        if d.weekday()!=2 or d.isocalendar()[1]==first: continue
        mon=[x for x in X[:i] if x[0].isocalendar()[1]==d.isocalendar()[1] and x[0].weekday()==0]
        if not mon: continue
        side=-np.sign(c[b-1]-o[mon[0][1]])
        nx=[x for x in X[i+1:] if x[0].weekday()==0 and (x[0]-d).days>=3]
        if not nx or side==0: continue
        out.append((side,b-1,nx[0][2]-1))
    return out
for yr in (2026,2025,2024,2023):
    T=trades(yr)
    for S in (None,100,200,300,500):
        P=[]
        for side,e,x in T:
            E=c[e]; seg=slice(e+1,x+1); r=None
            if S:
                adv=(E-l[seg]) if side==1 else (h[seg]-E); hit=np.flatnonzero(adv>=S)
                if len(hit): r=-S-0.5
            P.append(r if r is not None else side*(c[x]-E)-0.5)
        P=np.array(P); eq=np.cumsum(P)
        print(f"{yr} stop {('none' if S is None else str(S)+' pts'):8s} {len(P)} trades | win {100*(P>0).mean():3.0f}% | 1 micro ${2*P.sum():+8,.0f} | 15 micro ${30*P.sum():+9,.0f} | worst trade 15 micro ${30*P.min():+8,.0f} | worst drawdown 15 micro ${30*(eq-np.maximum.accumulate(eq)).min():+9,.0f}")
    print()
