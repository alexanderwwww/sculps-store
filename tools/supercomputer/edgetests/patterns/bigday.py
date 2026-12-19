# Alex 13 Dec 2026: "2,000-3,000 per day. Lucid 50K direct, 40 micro limit -> 10 micro a trade, max loss $2,000 EOD drawdown.
# Nasdaq, last month, profit per day, one big move a day, catch the big waves."
# One trade a day, 10 micro MNQ ($20/pt). Direction = first 1-min close outside the opening range (09:30 + OR minutes), optional:
# must agree with yesterday's daily trend (close vs rising/falling EMA20). Stop: other side of the range (capped) or fixed pts.
# Exit: hold to 16:40, trail T pts from the best price, or take TP pts. Wallet: $2,000 trailing EOD floor (locks at start+$100).
import sys, numpy as np, talib, datetime as dt
sys.path.insert(0,'lib'); import bars
Q=10; PV=2.0; COST=1.5
M=bars.load('nq','1m'); D=bars.load('nq','1d')
t1=M.t; o1=M.o.astype(float); h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float)
mins=(M.hour.astype(int)*60+M.minute.astype(int)-1080)%1440
dc=D.c.astype(float); de=talib.EMA(dc,20); dtr=np.where((dc>de)&(de>np.roll(de,5)),1,np.where((dc<de)&(de<np.roll(de,5)),-1,0)); dpos={str(d):i for i,d in enumerate(D.ny_date)}
uniq,first=np.unique(M.ny_date,return_index=True)
OPEN=(570-1080)%1440; FLAT=(16*60+40-1080)%1440; LASTE=(13*60-1080)%1440
def day(n,OR,FILT,STOP,EXIT):
    ds=str(uniq[n]); k=dpos.get(ds)
    if k is None or k<25 or dt.date.fromisoformat(ds).weekday()>4: return None
    a=first[n]; b=first[n+1] if n+1<len(first) else len(t1); m=mins[a:b]
    s0=a+np.searchsorted(m,OPEN); s1=a+np.searchsorted(m,OPEN+OR); e=a+np.searchsorted(m,FLAT); last=a+np.searchsorted(m,LASTE)
    if s1>=e or s0>=s1: return None
    hi=h1[s0:s1].max(); lo=l1[s0:s1].min()
    for i in range(s1,min(last,e-1)):
        d=1 if c1[i]>hi else -1 if c1[i]<lo else 0
        if d: break
    else: return 0.0
    if FILT and dtr[k-1]!=d: return 0.0
    x=o1[i+1]; sl=(x-lo if d>0 else hi-x) if STOP=='range' else STOP
    if STOP=='range': sl=min(max(sl,20),100)
    best=x; px=None
    for j in range(i+1,e):
        hh,ll=h1[j],l1[j]
        adv=(x-ll) if d>0 else (hh-x)
        if adv>=sl: px=x-sl*d; break
        best=max(best,hh) if d>0 else min(best,ll)
        if EXIT[0]=='tp' and ((hh-x) if d>0 else (x-ll))>=EXIT[1]: px=x+EXIT[1]*d; break
        if EXIT[0]=='trail':
            tr=best-EXIT[1]*d
            if (best-x)*d>=EXIT[1] and ((ll<=tr) if d>0 else (hh>=tr)): px=tr; break
    if px is None: px=c1[e-1]
    return ((px-x)*d-COST)*PV*Q
def wallet(daily,room=2000):
    start=50000; bal=start; eh=start; fl=start-room; burns=[]; closest=1e9
    for d in sorted(daily):
        bal+=daily[d]
        if bal<=fl: burns.append(d); bal=start; eh=start; fl=start-room; continue
        closest=min(closest,bal-fl); eh=max(eh,bal)
        if fl<start+100 and eh-room>fl: fl=min(eh-room,start+100)
    return bal-start,burns,closest
if __name__=='__main__':
    idx={str(d):n for n,d in enumerate(uniq)}
    month=[d for d in idx if '2026-11-11'<=d<='2026-12-11']; six=[d for d in idx if '2026-06-12'<=d<='2026-12-11']; old=[d for d in idx if d<'2026-06-12']
    res=[]
    for OR in (15,30,60):
        for FILT in (0,1):
            for STOP in ('range',40,80):
                for EXIT in (('hold',0),('trail',60),('trail',100),('tp',100),('tp',150),('tp',200)):
                    def run(days):
                        out={}
                        for d in days:
                            u=day(idx[d],OR,FILT,STOP,EXIT)
                            if u is not None: out[d]=u
                        return out
                    m1=run(month); s6=run(six)
                    res.append((sum(m1.values()),OR,FILT,STOP,EXIT,m1,s6))
    res.sort(key=lambda r:-sum(r[6].values()))      # rank on 6 months, not the month
    for tot,OR,FILT,STOP,EXIT,m1,s6 in res[:12]:
        tm=[v for v in m1.values() if v]; t6=[v for v in s6.values() if v]
        _,b1,c1_=wallet(m1); p6,b6,_=wallet(s6)
        print(f"OR {OR:2}m {'trend-filter' if FILT else 'any        '} stop {str(STOP):5} {EXIT[0]} {EXIT[1]:3} | LAST MONTH {len(tm)} tr {100*np.mean([v>0 for v in tm]) if tm else 0:.0f}% ${sum(tm):+,.0f} = ${sum(tm)/len(m1):+,.0f}/day, best ${max(tm or [0]):+,.0f} worst ${min(tm or [0]):+,.0f}, burns {len(b1)} | 6 MONTHS {len(t6)} tr {100*np.mean([v>0 for v in t6]):.0f}% ${sum(t6):+,.0f} = ${sum(t6)/len(s6):+,.0f}/day, burns {len(b6)} {b6[:3]}")
