import sys, numpy as np, datetime as dt
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars
for inst,lab in (('nq','NASDAQ'),('gold','GOLD')):
    b=bars.load(inst,'30m'); D=sorted(set(b.ny_date.tolist()))
    rows=[]
    for i in range(1,len(D)):
        prev,cur=D[i-1],D[i]
        mp=(b.ny_date==prev)&(((b.hour==9)&(b.minute>=30))|((b.hour>=10)&(b.hour<16)))
        if not mp.any(): continue
        nyo=b.o[mp][0]; nyc=b.c[mp][-1]; nyd=nyc-nyo
        # close of the day 17:00 NY
        mc=(b.ny_date==prev); close=b.c[mc][-1]
        ma=(b.ny_date==cur)&((b.hour>=18)|(b.hour<3))
        if ma.sum()<8: continue
        ao=b.o[ma][0]; A_c=b.c[ma][-1]
        m2=(b.ny_date==cur)&(b.hour>=18)&(b.hour<20)
        f2=b.c[m2][-1]-ao if m2.any() else np.nan
        s=np.sign(nyd)
        against=(s*(ao-b.l[ma].min()) if s>0 else (b.h[ma].max()-ao))  # biggest move against NY direction during Asia
        withd=(b.h[ma].max()-ao) if s>0 else (ao-b.l[ma].min())
        rows.append(dict(d=cur,y=cur.year,nyd=nyd,nyp=nyd/nyo*100,first2=s*f2,asia=s*(A_c-ao),gap=s*(ao-close),against=against,withd=withd,px=ao))
    def rep(name,R):
        if not R: return
        f=lambda k: np.array([r[k] for r in R],dtype=float)
        a2=f('first2'); aa=f('asia'); ag=f('against'); wd=f('withd'); px=f('px')
        print(f"{name}: {len(R)} days | first 2h of Asia goes AGAINST New York {100*np.mean(a2<0):.0f}% | whole Asia (01:00-10:00 Athens) AGAINST {100*np.mean(aa<0):.0f}% | typical pullback against NY {np.median(ag/px*100):.2f}% vs typical push with NY {np.median(wd/px*100):.2f}%")
    print(f"\n=== {lab}: does Asia flip the New York move? (NY session 16:30-23:00 Athens; Asia 01:00-10:00 Athens) ===")
    rep("All days 2020-2026",rows)
    rep("2026 only",[r for r in rows if r['y']==2026])
    rep("2026, New York UP day",[r for r in rows if r['y']==2026 and r['nyd']>0])
    rep("2026, New York DOWN day",[r for r in rows if r['y']==2026 and r['nyd']<0])
    rep("2026, BIG New York day (1%+)",[r for r in rows if r['y']==2026 and abs(r['nyp'])>=1])
    rep("Sep-Dec 2026",[r for r in rows if r['d']>=dt.date(2026,9,1)])
