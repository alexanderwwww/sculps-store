# Alex 12 Dec: after New York's extreme, wait for the 30-min validation (a 30-min candle closes beyond the candle that made
# the extreme), trade that way, and when price reverses and validates the other way, close and flip. 2 MGC, real costs.
import sys, json, numpy as np, datetime as dt
sys.argv=[sys.argv[0]]; exec(open('gold_two_v2.py').read().split("if __name__")[0])
a=load('/tmp/claude-0/s/243845055370/scratchpad/gold-asia/duka1m'); C=thirty(a)
PT=20.0; COST=(0.25+0.16+0.10)*2  # per contract round trip in points-ish -> use $: spread+comm+slip per contract
def run(d0,d1,start_h=16.5,end_h=16.0,cap=None):
    out=[]; days={}
    for day in sorted({dt.datetime.fromtimestamp(c[0]/1000,ATH).date() for c in C}):
        if not (d0<=str(day)<=d1) or day.weekday()>=5: continue
        prev=day-dt.timedelta(days=3 if day.weekday()==0 else 1)
        t0=dt.datetime.combine(prev,dt.time(16,30),ATH).timestamp()*1000
        t1=dt.datetime.combine(day,dt.time(16,0),ATH).timestamp()*1000
        K=[c for c in C if t0<=c[0]<t1]
        if len(K)<10: continue
        pos=0; e=None; hi=K[0]; lo=K[0]; legs=[]; stop=None
        for c in K[1:]:
            tm,o,h,l,cl=c
            if pos!=0 and cap and ((pos>0 and l<=e-cap) or (pos<0 and h>=e+cap)):
                x=e-cap if pos>0 else e+cap; legs.append((pos,e,x,tm,'cap')); pos=0; hi=c; lo=c; continue
            if h>hi[2]: hi=c
            if l<lo[3]: lo=c
            if pos>=0 and hi is not c and cl<hi[3] and hi[2]-cl>=SW:      # validation down: close below the low of the swing-high candle
                if pos>0: legs.append((pos,e,cl,tm,'flip'))
                pos=-1; e=cl; lo=c; hi=c
            elif pos<=0 and lo is not c and cl>lo[2] and cl-lo[3]>=SW:    # validation up
                if pos<0: legs.append((pos,e,cl,tm,'flip'))
                pos=1; e=cl; hi=c; lo=c
        if pos: legs.append((pos,e,K[-1][4],K[-1][0],'end'))
        usd=[ (x-en)*pos_*10*2 - 2*(0.25+0.16+0.10)*10*2/2 for pos_,en,x,_,_ in legs]
        days[str(day)]=(sum(usd),len(legs),legs)
    return days
SW=0
for lab,(d0,d1) in {"last6":("2026-06-12","2026-12-11"),"prev6":("2025-12-12","2026-06-11")}.items():
  for SW in (15,25,35,50):
    for cap in (None,):
        D=run(d0,d1,cap=cap); v=[x[0] for x in D.values()]; L=sum(x[1] for x in D.values())
        eq=np.cumsum(v); dd=float((eq-np.maximum.accumulate(eq)).min()) if len(eq) else 0
        wins=sum(1 for x in v if x>0)
        print(lab,"swing",SW,"total",round(sum(v)),"days",len(v),"win days",wins,"trades",L,"worst day",round(min(v)),"worst run",round(dd))
    if lab=="last6":
        SW=35; D=run(d0,d1); print("2 Jul:",round(D['2026-07-02'][0]),[(p,round(e),round(x),dt.datetime.fromtimestamp(t/1000,ATH).strftime('%d %H:%M')) for p,e,x,t,_ in D['2026-07-02'][2]])
        json.dump({k:[v[0],v[1]] for k,v in D.items()},open('flip30_last6.json','w'))
