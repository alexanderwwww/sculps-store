# Alex 12 Dec: New York closes with a clean move up -> SHORT at 23:30 Athens; clean move down -> LONG at 23:30. Take profit ~03:30.
# "Clean move" = NY session move (16:30 open -> 23:00 close, Athens) of at least MIN points. Optional $ stop. 2 MGC, real costs.
import sys, numpy as np, datetime as dt
sys.argv=[sys.argv[0]]; exec(open('gold_two_v2.py').read().split("if __name__")[0])
a=load('/tmp/claude-0/s/243845055370/scratchpad/gold-asia/duka1m'); C=thirty(a); CT={c[0]:c for c in C}
def at(day,h,m):
    t=dt.datetime.combine(day,dt.time(h,m),ATH).timestamp()*1000; return CT.get(int(t))
def run(d0,d1,MIN,stop_usd,exit_hm=(3,30)):
    res={}
    for day in sorted({dt.datetime.fromtimestamp(c[0]/1000,ATH).date() for c in C}):
        if not(d0<=str(day)<=d1) or day.weekday()>=4: continue   # NY Mon-Thu evenings (Fri evening = weekend gap)
        o=at(day,16,30); c23=at(day,23,0)
        if not o or not c23: continue
        move=c23[4]-o[1]
        if abs(move)<MIN: continue
        side=-1 if move>0 else 1
        ent=at(day,23,30)
        if not ent: continue
        e=ent[1]; nxt=day+dt.timedelta(days=1)
        tend=dt.datetime.combine(nxt,dt.time(*exit_hm),ATH).timestamp()*1000
        K=[c for c in C if ent[0]<=c[0]<tend]
        if not K: continue
        x=K[-1][4]; how='time'
        if stop_usd:
            sp=stop_usd/20
            for c in K:
                if (side>0 and c[3]<=e-sp) or (side<0 and c[2]>=e+sp): x=e-sp if side>0 else e+sp; how='stop'; break
        res[str(day)]=(x-e)*side*20-10.2
    return res
for lab,(d0,d1) in {"last6":("2026-06-12","2026-12-11"),"prev6":("2025-12-12","2026-06-11")}.items():
    for MIN in (0,15,30,50):
        for st in (None,400):
            R=run(d0,d1,MIN,st); v=list(R.values())
            if not v: continue
            eq=np.cumsum(v); dd=float((eq-np.maximum.accumulate(eq)).min())
            print(lab,"NY move>=",MIN,"stop",st,"total",round(sum(v)),"trades",len(v),"win%",round(100*sum(1 for x in v if x>0)/len(v)),"worst",round(min(v)),"worst run",round(dd))
