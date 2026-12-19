import sys, numpy as np, datetime as dt
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars
def ema(x,n):
    a=2/(n+1); y=np.empty_like(x); y[0]=x[0]
    for i in range(1,len(x)): y[i]=a*x[i]+(1-a)*y[i-1]
    return y
for inst,pv,lab in (('nq',2*10,'MNQ'),('gold',10*10,'MGC')):
    d=bars.load(inst,'1d'); b=bars.load(inst,'30m')
    e20=ema(d.c,20); e50=ema(d.c,50)
    print(f"\n=== {lab}, 10 micros = ${pv} per point. Mondays since Sep 2026 (times NY; NY session 09:30-16:00 = 16:30-23:00 Athens) ===")
    rows=[]
    for k in range(len(d.c)):
        nd=d.ny_date[k].astype(object)
        if nd<dt.date(2026,9,1) or d.weekday[k]!=0 or k<1: continue
        up = d.c[k-1]>e20[k-1]>e50[k-1]; dn=d.c[k-1]<e20[k-1]<e50[k-1]
        wk=d.c[k-1]-d.c[max(0,k-5)]
        m=(b.ny_date==d.ny_date[k])
        ny=m&(((b.hour==9)&(b.minute>=30))|((b.hour>=10)&(b.hour<16)))
        nyo=b.o[ny][0] if ny.any() else np.nan; nyc=b.c[ny][-1] if ny.any() else np.nan
        full=d.c[k]-d.o[k]; nys=nyc-nyo
        rows.append((nd,'UP' if up else ('DOWN' if dn else 'mixed'),wk,full,nys,d.h[k]-d.l[k]))
        print(f"{nd:%a %d %b} trend {rows[-1][1]:5} | last week {wk:+7.1f} | whole Monday {full:+7.1f} pts (${full*pv:+8,.0f}) | NY session {nys:+7.1f} pts (${nys*pv:+8,.0f}) | range {d.h[k]-d.l[k]:6.1f}")
    for tr in ('UP','DOWN','mixed'):
        z=[r for r in rows if r[1]==tr]
        if z: print(f"  trend {tr}: {len(z)} Mondays, whole day up {sum(r[3]>0 for r in z)}/{len(z)}, avg {np.mean([r[3] for r in z]):+.1f} pts; NY session up {sum(r[4]>0 for r in z)}/{len(z)}, avg {np.mean([r[4] for r in z]):+.1f} pts (${np.mean([r[4] for r in z])*pv:+,.0f})")
    print(f"  buy NY open, sell NY close, ONLY on UP-trend Mondays: total ${sum(r[4] for r in rows if r[1]=='UP')*pv:+,.0f} on {sum(r[1]=='UP' for r in rows)} Mondays")
