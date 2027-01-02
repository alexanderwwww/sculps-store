# Alex 22 Dec 2026: when MNQ closes (17:00 NY = 00:00 Athens) and reopens (18:00 NY = 01:00 Athens), does it reverse the day's direction, and then follow?
import sys; sys.path.insert(0,'lib'); import bars, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York')
B=bars.load('nq','15m')
ny=[dt.datetime.fromtimestamp(int(x),NY) for x in B.t]
print('check hour field vs NY:',B.hour[1000],ny[1000].hour)
idx={(d.date(),d.hour,d.minute):i for i,d in enumerate(ny)}
def px_open(day,h,m):
    i=idx.get((day,h,m)); return None if i is None else B.o[i]
def px_close_before(day,h,m):
    # close of the bar that ends at h:m
    t=dt.datetime(day.year,day.month,day.day,h,m)-dt.timedelta(minutes=15)
    i=idx.get((t.date(),t.hour,t.minute)); return None if i is None else B.c[i]
days=sorted(set(d.date() for d in ny))
rows=[]
for k,day in enumerate(days):
    if day.weekday()>3: continue          # Mon-Thu closes only (Friday close reopens Sunday)
    o930=px_open(day,9,30); c17=(lambda i: None if i is None else B.c[i])(idx.get((day,16,0))); c16=px_close_before(day,16,0)
    nxt=day+dt.timedelta(days=1)
    r18=px_open(day,18,0); c19=px_close_before(day,19,0); c20=px_close_before(day,20,0)
    c03=px_close_before(nxt,3,0); c930=px_close_before(nxt,9,30); c17n=(lambda i: None if i is None else B.c[i])(idx.get((nxt,16,0)))
    if None in (o930,c17,r18,c19,c20,c03,c930,c17n): continue
    rows.append(dict(day=day,D=c17-o930,gap=r18-c17,R1=c19-c17,R2=c20-c17,N=c03-c17,PRE=c930-c17,ND=c17n-c17))
print('days',len(rows),rows[0]['day'],'->',rows[-1]['day'])
def rep(name,R):
    D=np.array([r['D'] for r in R]); s=np.sign(D)
    f=lambda k: np.array([r[k] for r in R])
    R1,R2,N,PRE,ND=f('R1'),f('R2'),f('N'),f('PRE'),f('ND')
    rev1=np.sign(R1)==-s; rev2=np.sign(R2)==-s; revN=np.sign(N)==-s
    print(f"\n{name}: {len(R)} days")
    print(f"  first hour after reopen (01:00-02:00 Athens) goes AGAINST the day: {100*rev1.mean():.0f}%   (first 2 h: {100*rev2.mean():.0f}%)")
    print(f"  overnight to 10:00 Athens goes against the day: {100*revN.mean():.0f}%")
    fol=np.sign(ND[rev1])==s[rev1]
    print(f"  when it reversed after reopen, the NEXT full day still followed the old direction: {100*fol.mean():.0f}% ({fol.sum()}/{rev1.sum()})")
    fol2=np.sign(ND[~rev1])==s[~rev1]
    print(f"  when it did NOT reverse after reopen, next day followed the old direction: {100*fol2.mean():.0f}%")
    print(f"  size: median first-hour move {np.median(abs(R1)):.0f} pts, median day move {np.median(abs(D)):.0f} pts, median reversal size when reversed {np.median(abs(R1[rev1])):.0f} pts")
rep('2026 (Jan to now)',[r for r in rows if r['day'].year==2026])
rep('2026, big days only (day move 150+ pts)',[r for r in rows if r['day'].year==2026 and abs(r['D'])>=150])
rep('Sep-Dec 2026',[r for r in rows if r['day']>=dt.date(2026,9,1)])
