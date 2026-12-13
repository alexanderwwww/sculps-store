# Alex 13 Dec 2026: "we have to play different, don't trade the same rules". Walk-forward: every Monday, rank every candle
# reading (entry time x key x side x exit, from bigmoves.py) by its results over the last LOOK weeks; next week trade only the
# TOP readings that are positive over that window (and fired >= MINN times). Test 12 Jun - 11 Dec 2026, 1 trade/day/instrument.
import sys, os, numpy as np, datetime as dt
sys.argv=['x']; exec(open('bigmoves.py').read().split("if __name__")[0])
from collections import defaultdict
def run(rows, LOOK, TOP, MINN):
    byday=defaultdict(list)
    for ds,ENT,keys,out in rows:
        for kn,kv in keys.items():
            for (side,name),u in out.items(): byday[ds].append(((ENT,kn,kv,side,name),u))
    days=sorted(byday); test=[d for d in days if d>=TEST0]
    daily={}; picks=None; week=None
    for d in test:
        wk=dt.date.fromisoformat(d).isocalendar()[:2]
        if wk!=week:
            week=wk; start=(dt.date.fromisoformat(d)-dt.timedelta(weeks=LOOK)).isoformat()
            agg=defaultdict(list)
            for dd in days:
                if start<=dd<d:
                    for k,u in byday[dd]: agg[k].append(u)
            sc=[(sum(v),k) for k,v in agg.items() if len(v)>=MINN and sum(v)>0 and np.mean([x>0 for x in v])>=0.5]
            picks=[k for _,k in sorted(sc,key=lambda x:-x[0])[:TOP]]
        today=dict(byday[d])
        for k in picks:
            if k in today: daily[d]=today[k]; break
    return daily,len(test)
if __name__=='__main__':
    for inst in ('nq','gold'):
        rows=prep(inst); print(f"===== {inst.upper()} (test 12 Jun - 11 Dec 2026)")
        best=[]
        for LOOK in (4,8,13,26):
            for TOP in (1,3,10):
                for MINN in (3,5):
                    daily,nd=run(rows,LOOK,TOP,MINN)
                    if not daily: continue
                    v=list(daily.values()); b2,mdd=wallet(daily,2000); b5,_=wallet(daily,5000)
                    best.append((sum(v),f"look {LOOK:2}w top {TOP:2} min {MINN}: {len(v)} trades, {100*np.mean([x>0 for x in v]):.0f}% win, ${sum(v):+,.0f} = ${sum(v)/nd:+,.0f}/day, worst day ${min(v):+,.0f}, max dd ${mdd:,.0f}, burns $2k {b2} / $5k {b5}"))
        for _,line in sorted(best,key=lambda x:-x[0]): print("  "+line)
