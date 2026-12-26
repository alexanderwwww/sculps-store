# Alex: "we hunt Asia and take position in London". Final-burn rule (London burns Asia high/low, 15m close back inside ->
# enter against the burn, stop 10 pts past the burn, hold to 16:00 NY, 2 tries, until 10:30 NY), with and without the
# 12-gates validation (1m 3m 5m 10m gates agree with the turn at entry), with/without the prior-day + volume filters.
exec(open('ladder.py').read().split('score=ST.sum(0)')[0])
src=open('finalburn.py').read().split('rows=[]')[0]
src=src.replace("B=bars.load('nq','1m'); h,l,c,v=[x.astype(float) for x in (B.h,B.l,B.c,B.v)]","h,l,c,v=[x.astype(float) for x in (B.h,B.l,B.c,B.v)]")
src=src.replace("tod=B.hour.astype(int)*60+B.minute.astype(int); dd=B.ny_date","dd=B.ny_date")
src=src.replace("            if armed and endc and back and size>=minsz and prevok and burnv>=volx and tries<R:","            valok=(not NEEDVAL) or all(ST[q,i]==-side*-1 if False else ST[q,i]==side for q in range(4))\n            if armed and endc and back and size>=minsz and prevok and burnv>=volx and tries<R and valok:")
exec(src)
for needval in (False,True):
    for args,nm in (((15,2,10,630,0.1,True,2.0),"with prior-day + volume filters"),((15,2,10,630,0.0,False,0.0),"no filters")):
        NEEDVAL=needval; o_=run(*args)
        Y=np.array([z[0] for z in o_]); P=np.array([z[1] for z in o_])
        print(f"validation gates {'ON ' if needval else 'OFF'} | {nm:32s} | days {len(P):4d} win {100*(P>0).mean():3.0f}% | "+" ".join(f"{y}:{P[Y==y].sum():+5.0f}" for y in range(2020,2027))+f" | 2026 $ 1 micro {2*P[Y==2026].sum():+,.0f}")
