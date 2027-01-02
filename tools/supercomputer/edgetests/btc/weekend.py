import json, sys, datetime as dt, statistics as S
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York')
R=json.load(open(sys.argv[1])); idx={r[0]:r for r in R}
def at(d,h):  # open price of NY hour candle
    t=int(dt.datetime(d.year,d.month,d.day,h,tzinfo=NY).timestamp()); return t
rows=[]
d=dt.date(2011,9,2)
while d<dt.date(2026,12,19):
    if d.weekday()==4:
        t0=at(d,17); s=d+dt.timedelta(days=2); t1=at(s,18)
        m=d-dt.timedelta(days=4); tm=at(m,9)  # Monday 09:00 of that week
        if t0 in idx and t1 in idx and tm in idx:
            p0=idx[t0][1]; p1=idx[t1][1]; pm=idx[tm][1]
            hs=[idx[t][2] for t in range(t0,t1,3600) if t in idx]; ls=[idx[t][3] for t in range(t0,t1,3600) if t in idx]
            if len(hs)>40 and p0>0:
                # Monday after: Sun 18:00 -> Mon 17:00
                t2=at(s+dt.timedelta(days=1),17)
                p2=idx[t2][4] if t2 in idx else None
                rows.append(dict(d=d,p0=p0,p1=p1,mv=100*(p1/p0-1),up=100*(max(hs)/p0-1),dn=100*(min(ls)/p0-1),wk=100*(p0/pm-1),mon=(100*(p2/p1-1) if p2 else None)))
    d+=dt.timedelta(days=1)
def rep(L,lab):
    n=len(L); mv=[r['mv'] for r in L]
    up=sum(m>0 for m in mv)
    big=[r for r in L if abs(r['mv'])>=3]
    swing=[max(r['up'],-r['dn']) for r in L]
    cont=sum(1 for r in L if r['wk']*r['mv']>0 and abs(r['wk'])>3)/max(1,sum(1 for r in L if abs(r['wk'])>3))
    print(f"{lab}: {n} weekends | ended UP {100*up/n:.0f}% DOWN {100*(n-up)/n:.0f}% | avg {S.mean(mv):+.2f}% median {S.median(mv):+.2f}% | median end move {S.median([abs(m) for m in mv]):.1f}% | biggest swing inside median {S.median(swing):.1f}% | >=3% end move {100*len(big)/n:.0f}% of weekends (up {sum(r['mv']>0 for r in big)} / down {sum(r['mv']<0 for r in big)}) | >=5% {100*sum(abs(m)>=5 for m in mv)/n:.0f}% | follows the week's direction (week >3%) {100*cont:.0f}%")
rep(rows,"ALL 2011-2026")
for y in range(2012,2027): rep([r for r in rows if r['d'].year==y],str(y))
rep([r for r in rows if r['d']>=dt.date(2024,1,1)],"2024-2026")
L=[r for r in rows if r['d'].year==2026]
print("\n2026 weekends (Fri 17:00 NY -> Sun 18:00 NY):")
for r in L: print(f"  {r['d']:%d %b} {r['p0']:>8,.0f} -> {r['p1']:>8,.0f} {r['mv']:+5.1f}%  high {r['up']:+.1f}% low {r['dn']:+.1f}% | week before {r['wk']:+.1f}% | Monday after {r['mon'] if r['mon'] is None else round(r['mon'],1)}%")
# monday reaction after big weekend
for lab,f in (("after weekend >=+3%",lambda r:r['mv']>=3),("after weekend <=-3%",lambda r:r['mv']<=-3)):
    z=[r['mon'] for r in rows if f(r) and r['mon'] is not None and r['d']>=dt.date(2018,1,1)]
    print(f"Monday {lab} (2018+): n {len(z)}, Monday continues {100*sum((m>0)==(lab.find('+')>0) for m in z)/len(z):.0f}%, avg {S.mean(z):+.2f}%")
