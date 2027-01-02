# Alex 13 Dec 2026 (gold): "fibonacci + new york to asia + vwap + fvg + 9 ema + candle watch + you go out on 200 loss and then enter again".
# BIAS: New York -> Asia reverses. NY session move (09:30 open -> 16:00 close) of the previous trading day; Asia trades the OPPOSITE side
#   (REV). FOLLOW kept only as a check. Moves smaller than K x ATR14(daily) -> no bias, no trade.
# ENTRY (15m candles, Asia window 18:00 NY -> ENDH): all of
#   - VWAP: 15m close on the bias side of the session VWAP (from 18:00, Dukascopy volume)
#   - 9 EMA: 15m close on the bias side of EMA9(15m)
#   - pullback (PB): FIB = the pullback reached the 0.382-0.618 retracement of the Asia leg in the bias direction; FVG = it touched a
#     15m fair value gap of that leg; 'or' / 'and' / 'none'
#   - CANDLE WATCH: a validation candle = bias colour, body >= 0.3 ATR14(15m), close beyond the previous candle's extreme
#   enter at the next 15m open.
# STOP: price loss of $200 (stop distance = 200 / ($10 x micros)); costs come on top. After a stop: enter again on the next full signal.
# Rule 41: day down $450+ (closed) -> no new trade. EXIT: 'ema9' = 15m close back across EMA9; 't1272'/'t1618' = fib extension of the
#   Asia leg; 'hold' = flat at 09:25 NY. Everything is flat at 09:25 NY.
import sys, numpy as np, talib, itertools, datetime as dt
sys.path.insert(0,'lib'); import bars
PV=10.0; COST=0.71
M=bars.load('gold','1m'); B=bars.load('gold','15m'); D=bars.load('gold','1d')
t1=M.t; h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float); v1=M.v.astype(float)
tp=(h1+l1+c1)/3; vw=np.empty_like(tp); cv=cp=0.0; last=None; md=M.ny_date
for i in range(len(tp)):
    if md[i]!=last: cv=cp=0.0; last=md[i]
    w=max(v1[i],1e-9); cv+=w; cp+=w*tp[i]; vw[i]=cp/cv
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; te=np.asarray(B.te); bt=np.asarray(B.t)
a15=talib.ATR(h,l,c,14); e9=talib.EMA(c,9); hm=B.hour.astype(int)*60+B.minute.astype(int); bd=B.ny_date.astype(str)
dd_=D.ny_date.astype(str); datr=talib.ATR(D.h.astype(float),D.l.astype(float),D.c.astype(float),14)
# NY session move per trading date
nymove={}
for ds in np.unique(bd):
    ii=np.where(bd==ds)[0]
    a=[i for i in ii if hm[i]==570]; b=[i for i in ii if hm[i]==945]
    if a and b: nymove[ds]=c[b[0]]-o[a[0]]
dates=sorted(np.unique(bd)); prevd={dates[k]:dates[k-1] for k in range(1,len(dates))}
atrd={dd_[k]:datr[k] for k in range(len(dd_))}
def run(FROM,TO,Q,K,MODE,PB,EXIT,ENDH):
    SLP=200/(PV*Q); out=[]; daypnl={}
    for ds in dates:
        if not (FROM<=ds<=TO) or ds not in prevd: continue
        pd_=prevd[ds]; mv=nymove.get(pd_); A=atrd.get(pd_)
        if mv is None or A is None or np.isnan(A) or abs(mv)<K*A: continue
        d=-np.sign(mv) if MODE=='rev' else np.sign(mv)
        ii=np.where(bd==ds)[0]
        win=[i for i in ii if hm[i]>=1080 or hm[i]<570]     # manage until the 09:15 flat; entries only before ENDH (checked below)
        if not win: continue
        flat=[i for i in ii if hm[i]==555]                    # 09:15 bar -> flat at 09:30 open... use its open as the 09:15 mark
        tflat=te[flat[0]]-15*60 if flat else te[ii[-1]]
        lo_=hi_=None; ext=None; fvgs=[]; pulled_f=pulled_v=False; pos=None; realized=0.0
        for i in win:
            if i<2: continue
            # manage open trade on 1m path of this candle
            if pos:
                a=np.searchsorted(t1,bt[i]); b=np.searchsorted(t1,min(te[i],tflat))
                for m in range(a,b):
                    if (l1[m]<=pos['s']) if d>0 else (h1[m]>=pos['s']):
                        u=((pos['s']-pos['x'])*d-COST)*PV*Q; realized+=u; out.append((ds,u)); pos=None; break
                    if pos['tg'] is not None and ((h1[m]>=pos['tg']) if d>0 else (l1[m]<=pos['tg'])):
                        u=((pos['tg']-pos['x'])*d-COST)*PV*Q; realized+=u; out.append((ds,u)); pos=None; break
                if pos and EXIT=='ema9' and (c[i]-e9[i])*d<0:
                    u=((c[i]-pos['x'])*d-COST)*PV*Q; realized+=u; out.append((ds,u)); pos=None
            # Asia leg in the bias direction
            if lo_ is None: lo_,hi_=l[i],h[i]
            if d>0:
                if h[i]>=hi_: hi_=h[i]; pulled_f=pulled_v=False
                start,end=lo_,hi_
            else:
                if l[i]<=lo_: lo_=l[i]; pulled_f=pulled_v=False
                start,end=hi_,lo_
            if d>0: lo_=min(lo_,l[i]) if h[i]<hi_ else lo_
            else:   hi_=max(hi_,h[i]) if l[i]>lo_ else hi_
            if (d>0 and l[i]>h[i-2]) or (d<0 and h[i]<l[i-2]): fvgs.append((min(h[i-2],l[i]),max(h[i-2],l[i])) if d>0 else (min(h[i],l[i-2]),max(h[i],l[i-2])))
            leg=abs(end-start)
            if leg>0:
                f1=end-0.382*leg*d; f2=end-0.618*leg*d; px=l[i] if d>0 else h[i]
                if min(f1,f2)<=px<=max(f1,f2): pulled_f=True
                if any(a_<=px<=b_ for a_,b_ in fvgs[:-1]): pulled_v=True
            if pos or realized<=-450 or te[i]>=tflat: continue
            if not (hm[i]>=1080 or hm[i]<ENDH*60): continue
            mi=np.searchsorted(t1,te[i])-1
            if (c[i]-vw[mi])*d<=0 or (c[i]-e9[i])*d<=0: continue
            if not ((c[i]-o[i])*d>=0.3*a15[i] and (c[i]-(h[i-1] if d>0 else l[i-1]))*d>0): continue
            ok={'fib':pulled_f,'fvg':pulled_v,'or':pulled_f or pulled_v,'and':pulled_f and pulled_v,'none':True}[PB]
            if not ok or i+1>=len(c): continue
            x=o[i+1]; tg=None
            if EXIT in ('t1272','t1618') and leg>0: tg=end+(0.272 if EXIT=='t1272' else 0.618)*leg*d
            if tg is not None and (tg-x)*d<=0: tg=None
            pos=dict(x=x,s=x-SLP*d,tg=tg); pulled_f=pulled_v=False
        if pos:
            m=np.searchsorted(t1,tflat)-1; u=((c1[m]-pos['x'])*d-COST)*PV*Q; out.append((ds,u))
    for ds,u in out: daypnl[ds]=daypnl.get(ds,0)+u
    return out,daypnl
def burns(daypnl,room=2000):
    start=50000; bal=start; fl=start-room; n=0
    for ds in sorted(daypnl):
        bal+=daypnl[ds]
        if bal<=fl: n+=1; bal=start; fl=start-room; continue
        if fl<start+100 and bal-room>fl: fl=min(bal-room,start+100)
    return n
if __name__=='__main__':
    FROM,TO='2026-01-01','2026-12-11'
    nd=len([x for x in dates if FROM<=x<=TO])
    rows=[]
    for Q,K,MODE,PB,EXIT,ENDH in itertools.product((5,10,15),(0.0,0.25),('rev',),('fib','fvg','or','and'),('ema9','t1618','hold'),(3,6)):
        tr,dp=run(FROM,TO,Q,K,MODE,PB,EXIT,ENDH)
        if not tr: continue
        us=[u for _,u in tr]; tot=sum(us)
        rows.append(dict(Q=Q,K=K,MODE=MODE,PB=PB,EXIT=EXIT,ENDH=ENDH,perday=tot/nd,tot=tot,n=len(us),win=100*np.mean([u>0 for u in us]),
                         up=sum(v>0 for v in dp.values()),days=len(dp),burns=burns(dp),worst=min(dp.values()),best=max(dp.values()),
                         last3=sum(v for k,v in dp.items() if k>='2026-09-11')))
    print("2026 trading days",nd)
    for MODE in ('rev',):
        z=sorted([r for r in rows if r['MODE']==MODE],key=lambda r:-r['perday'])
        print(f"== {MODE}: {sum(r['perday']>0 for r in z)}/{len(z)} versions positive")
        for r in z[:10]: print(f"  {r['Q']}mic K{r['K']} {r['PB']:4} exit {r['EXIT']:5} until {r['ENDH']:02d}:00 | ${r['perday']:+,.0f}/day {r['n']}tr {r['win']:.0f}% | days up {r['up']}/{r['days']} | burns {r['burns']} | worst ${r['worst']:+,.0f} best ${r['best']:+,.0f} | last 3 mo ${r['last3']:+,.0f}")
    import json; json.dump(rows,open('results/gold_combo.json','w'),default=float)
