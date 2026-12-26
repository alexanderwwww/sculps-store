import json, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
from collections import Counter
A=ZoneInfo('Europe/Athens'); NY=ZoneInfo('America/New_York')
R=np.array(json.load(open('btcwk/btc5m.json')),dtype=float); t=R[:,0].astype(np.int64); o,h,l,c=R[:,1],R[:,2],R[:,3],R[:,4]
def idx(x): return int(np.searchsorted(t,int(x.timestamp())))
rows=[]
d=dt.date(2025,1,2)
while d<dt.date(2026,12,19):
    if d.weekday()<5:
        s0=dt.datetime(d.year,d.month,d.day,9,30,tzinfo=NY); s1=dt.datetime(d.year,d.month,d.day,16,0,tzinfo=NY)
        nxt=d+dt.timedelta(days=1)
        a0=dt.datetime(nxt.year,nxt.month,nxt.day,1,0,tzinfo=A); a1=dt.datetime(nxt.year,nxt.month,nxt.day,10,0,tzinfo=A)
        i0,i1,j0,j1=idx(s0),idx(s1),idx(a0),idx(a1)
        if i1-i0>60 and j1-j0>90:
            sd=np.sign(c[i1-1]-o[i0]); ao=o[j0]
            if sd>0: ag=ao-l[j0:j1].min(); k=j0+int(np.argmin(l[j0:j1])); wi=h[j0:j1].max()-ao
            else: ag=h[j0:j1].max()-ao; k=j0+int(np.argmax(h[j0:j1])); wi=ao-l[j0:j1].min()
            first=sd*(c[min(j1-1,j0+23)]-ao)  # first 2h
            rows.append(dict(d=d,sd=sd,ny=c[i1-1]-o[i0],first=first,asia=sd*(c[j1-1]-ao),ag=ag,wi=wi,px=ao,hr=dt.datetime.fromtimestamp(int(t[k]),A).hour))
    d+=dt.timedelta(days=1)
def rep(name,Rw):
    f=lambda k: np.array([r[k] for r in Rw],dtype=float)
    print(f"{name}: {len(Rw)} nights | first 2h (01:00-03:00) goes AGAINST NY {100*np.mean(f('first')<0):.0f}% | whole Asia (01:00-10:00) ends AGAINST {100*np.mean(f('asia')<0):.0f}% | typical pullback against ${np.median(f('ag')):,.0f} ({np.median(f('ag')/f('px')*100):.2f}%) vs push with ${np.median(f('wi')):,.0f}")
print("BTC: does Asia (01:00-10:00 Athens) go against the US stock session (16:30-23:00 Athens)? weekdays")
rep("2025",[r for r in rows if r['d'].year==2025])
rep("2026",[r for r in rows if r['d'].year==2026])
rep("2026, BTC UP in US session",[r for r in rows if r['d'].year==2026 and r['sd']>0])
rep("2026, BTC DOWN in US session",[r for r in rows if r['d'].year==2026 and r['sd']<0])
rep("2026, big US move (>1.5%)",[r for r in rows if r['d'].year==2026 and abs(r['ny']/r['px'])>0.015])
S=[r for r in rows if r['d']>=dt.date(2026,9,1)]
rep("Sep-Dec 2026",S)
C=Counter(r['hr'] for r in S); n=sum(C.values())
print("Hour (Athens) when the pullback against the US move is deepest, Sep-Dec 2026:")
for hh in sorted(C,key=lambda x:(x-1)%24): print(f"  {hh:02d}:00-{hh:02d}:59  {C[hh]} nights ({100*C[hh]/n:.0f}%)")
