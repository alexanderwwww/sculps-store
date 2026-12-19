# Alex 13 Dec 2026 (his chart: EMA 9/21/50 + VWAP + MACD + RSI, FVG): "create rules with all the logic so the bot gets blocked on the
# shit trades, and it is mandatory to catch the good runs with all the validations". Research only. Nasdaq, 10 micro ($20/pt).
# GATE (all, finished 2h candles + the 15m close): EMA9 > EMA21 > EMA50 (2h) | MACD(12,26,9) line > signal (2h) | 50 < RSI14(2h) < 75 |
#   15m close > session VWAP (from 18:00 NY, Dukascopy volume). Shorts mirror. CHOP BLOCK: |EMA9-EMA21| < CHOP x ATR14(2h) -> no trade.
# ENTRY = 15m validation candle (trend colour, body >= 0.3 ATR15, close beyond the previous candle) AND
#   E1 pullback since the gate opened: touched EMA21(2h), or the 0.382-0.618 fib of the leg, or a 15m FVG of the leg; or
#   E2 (MANDATORY catch, if FRESH): the gate opened within the last 2 x 2h candles -> first validation candle, no pullback needed.
# STOP = lowest low of the last 4 x 15m - 0.1 ATR15, capped at SLMAX pts. EXIT = a 2h close back beyond EMA21 (or EMA9), or the stop,
# or the Lucid daily loss limit. Holds overnight. Lucid 50K Direct: DLL $1,200 until EOD balance > $52,100, then 60% of peak EOD profit;
# MLL $2,000 end-of-day trailing, locks at $50,100.
import sys, numpy as np, talib, datetime as dt
sys.path.insert(0,'lib'); import bars
Q=10; PV=2.0; COST=1.5
M=bars.load('nq','1m'); B=bars.load('nq','15m'); H=bars.load('nq','2h'); D=bars.load('nq','1d')
t1=M.t; o1=M.o.astype(float); h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float); v1=M.v.astype(float)
# session VWAP per minute (reset at each NY trading day)
tp=(h1+l1+c1)/3; vw=np.empty_like(tp); dates=M.ny_date; cv=cp=0.0; last=None
for i in range(len(tp)):
    if dates[i]!=last: cv=cp=0.0; last=dates[i]
    w=max(v1[i],1e-9); cv+=w; cp+=w*tp[i]; vw[i]=cp/cv
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; a15=talib.ATR(h,l,c,14); te=np.asarray(B.te)
hc=H.c.astype(float); hh=H.h.astype(float); hl=H.l.astype(float)
e9,e21,e50=talib.EMA(hc,9),talib.EMA(hc,21),talib.EMA(hc,50); mac,sig,_=talib.MACD(hc,12,26,9); rsi=talib.RSI(hc,14); a2=talib.ATR(hh,hl,hc,14)
g2=np.zeros(len(hc),int)
for k in range(len(hc)):
    if np.isnan(e50[k]) or np.isnan(sig[k]): continue
    if e9[k]>e21[k]>e50[k] and mac[k]>sig[k] and 50<rsi[k]<75: g2[k]=1
    elif e9[k]<e21[k]<e50[k] and mac[k]<sig[k] and 25<rsi[k]<50: g2[k]=-1
j2=bars.htf_index(B,H)
def run(FROM,TO,CHOP,FRESH,SLMAX,EXITEMA,E1=True):
    I=[i for i in range(5,len(c)) if FROM<=str(B.ny_date[i])<=TO]
    pos=None; trades=[]; daily={}; eodbal={}
    start=50000; bal=start; peakp=0; fl=start-2000; dll=1200; burns=[]; dayreal=0; curday=None
    gate_since=None; gd=0; leg_lo=leg_hi=None; pulled=False; fvgs=[]
    for i in I:
        ds=str(B.ny_date[i])
        if ds!=curday:
            if curday is not None:                         # end of day: EOD balance incl. open trade
                eq=bal+((c[i-1]-pos['x'])*pos['d']*PV*Q if pos else 0)
                if eq<=fl: burns.append(curday); bal=start; peakp=0; fl=start-2000; dll=1200; pos=None
                else:
                    peakp=max(peakp,eq-start)
                    if fl<start+100 and eq-2000>fl: fl=min(eq-2000,start+100)
                    if eq>52100: dll=max(dll,0.6*peakp)
            curday=ds; dayreal=0.0
        k=j2[i]
        if k<60: continue
        # 1) manage the open trade minute by minute inside this 15m candle
        if pos:
            a=np.searchsorted(t1,B.t[i]); b=np.searchsorted(t1,te[i])
            for m in range(a,b):
                d=pos['d']; x=pos['x']
                stop_hit=(l1[m]<=pos['s']) if d>0 else (h1[m]>=pos['s'])
                worst=(l1[m]-x)*d*PV*Q if d>0 else (x-h1[m])*-1*PV*Q
                unreal=((l1[m] if d>0 else h1[m])-x)*d*PV*Q
                if stop_hit or dayreal+unreal-COST*PV*Q<=-dll:
                    px=pos['s'] if stop_hit else x+d*(-(dll+dayreal)/(PV*Q)+COST)
                    u=((px-x)*d-COST)*PV*Q; bal+=u; dayreal+=u; trades.append((ds,u,pos['t'])); pos=None; break
        # gate state
        G=g2[k]
        if G!=0 and abs(e9[k]-e21[k])<CHOP*a2[k]: G=0
        if G!=gd:
            gd=G; gate_since=k; leg_lo=l[i]; leg_hi=h[i]; pulled=False; fvgs=[]; legdone=False
        if gd==0: 
            if pos: u=((c[i]-pos['x'])*pos['d']-COST)*PV*Q; bal+=u; dayreal+=u; trades.append((ds,u,pos['t'])); pos=None
            continue
        d=gd
        leg_lo=min(leg_lo,l[i]); leg_hi=max(leg_hi,h[i])
        if (d>0 and l[i]>h[i-2]) or (d<0 and h[i]<l[i-2]): fvgs.append((min(h[i-2],l[i]),max(h[i-2],l[i])) if d>0 else (min(h[i],l[i-2]),max(h[i],l[i-2])))
        # pullback touched EMA21(2h) / fib 0.382-0.618 / FVG
        ext=l[i] if d>0 else h[i]; leg=leg_hi-leg_lo
        f1=leg_hi-0.382*leg if d>0 else leg_lo+0.382*leg; f2=leg_hi-0.618*leg if d>0 else leg_lo+0.618*leg
        if (ext<=e21[k] if d>0 else ext>=e21[k]) or (min(f1,f2)<=ext<=max(f1,f2)) or any(lo_<=ext<=hi_ for lo_,hi_ in fvgs[:-1]): pulled=True
        # exit on a 2h close back beyond the exit EMA (checked when a 2h candle has just finished)
        if pos and i+1<len(c) and j2[i+1]!=k:
            ee=e21[k] if EXITEMA==21 else e9[k]
            if (hc[k]-ee)*pos['d']<0:
                u=((c[i]-pos['x'])*pos['d']-COST)*PV*Q; bal+=u; dayreal+=u; trades.append((ds,u,pos['t'])); pos=None
        if pos or dayreal<=-dll*0.999 or legdone: continue
        # entry: validation candle + (pullback or fresh gate) + 15m close on the right side of VWAP
        mi=np.searchsorted(t1,te[i])-1
        if (c[i]-vw[mi])*d<=0: continue
        if not ((c[i]-o[i])*d>=0.3*a15[i] and (c[i]-(h[i-1] if d>0 else l[i-1]))*d>0): continue
        fresh=FRESH and (k-gate_since)<=2
        if not ((E1 and pulled) or fresh): continue
        if i+1>=len(c): continue
        x=o[i+1]; stp=(min(l[i-3:i+1]) if d>0 else max(h[i-3:i+1]))-0.1*a15[i]*d
        if abs(x-stp)>SLMAX: stp=x-SLMAX*d
        pos=dict(d=d,x=x,s=stp,t=te[i]); pulled=False
    tot=sum(u for _,u,_ in trades); return tot,trades,burns
def runp(FROM,TO,CHOP,FRESH,SLMAX,EXITEMA,ADDPTS,STOPMODE,ADDQ=30,E1=True,LEGLOCK=False):
    legdone=False
    I=[i for i in range(5,len(c)) if FROM<=str(B.ny_date[i])<=TO]
    pos=None; trades=[]; daily={}; eodbal={}
    start=50000; bal=start; peakp=0; fl=start-2000; dll=1200; burns=[]; dayreal=0; curday=None
    gate_since=None; gd=0; leg_lo=leg_hi=None; pulled=False; fvgs=[]
    for i in I:
        ds=str(B.ny_date[i])
        if ds!=curday:
            if curday is not None:                         # end of day: EOD balance incl. open trade
                eq=bal+((c[i-1]-pos['x'])*pos['d']*PV*pos['q'] if pos else 0)
                if eq<=fl: burns.append(curday); bal=start; peakp=0; fl=start-2000; dll=1200; pos=None
                else:
                    peakp=max(peakp,eq-start)
                    if fl<start+100 and eq-2000>fl: fl=min(eq-2000,start+100)
                    if eq>52100: dll=max(dll,0.6*peakp)
            curday=ds; dayreal=0.0
        k=j2[i]
        if k<60: continue
        # 1) manage the open trade minute by minute inside this 15m candle
        if pos:
            a=np.searchsorted(t1,B.t[i]); b=np.searchsorted(t1,te[i])
            for m in range(a,b):
                d=pos['d']; x=pos['x']
                stop_hit=(l1[m]<=pos['s']) if d>0 else (h1[m]>=pos['s'])
                worst=(l1[m]-x)*d*PV*Q if d>0 else (x-h1[m])*-1*PV*Q
                unreal=((l1[m] if d>0 else h1[m])-x)*d*PV*pos['q']
                if stop_hit or dayreal+unreal-COST*PV*pos['q']<=-dll:
                    px=pos['s'] if stop_hit else x+d*(-(dll+dayreal)/(PV*pos['q'])+COST)
                    u=((px-x)*d-COST)*PV*pos['q']; bal+=u; dayreal+=u; trades.append((ds,u,pos['t'],pos['q']))
                    if pos.get('added') and LEGLOCK: legdone=True
                    pos=None; break
        # gate state
        G=g2[k]
        if G!=0 and abs(e9[k]-e21[k])<CHOP*a2[k]: G=0
        if G!=gd:
            gd=G; gate_since=k; leg_lo=l[i]; leg_hi=h[i]; pulled=False; fvgs=[]; legdone=False
        if gd==0: 
            if pos: u=((c[i]-pos['x'])*pos['d']-COST)*PV*pos['q']; bal+=u; dayreal+=u; trades.append((ds,u,pos['t'],pos['q'])); pos=None
            continue
        d=gd
        leg_lo=min(leg_lo,l[i]); leg_hi=max(leg_hi,h[i])
        if (d>0 and l[i]>h[i-2]) or (d<0 and h[i]<l[i-2]): fvgs.append((min(h[i-2],l[i]),max(h[i-2],l[i])) if d>0 else (min(h[i],l[i-2]),max(h[i],l[i-2])))
        # pullback touched EMA21(2h) / fib 0.382-0.618 / FVG
        ext=l[i] if d>0 else h[i]; leg=leg_hi-leg_lo
        f1=leg_hi-0.382*leg if d>0 else leg_lo+0.382*leg; f2=leg_hi-0.618*leg if d>0 else leg_lo+0.618*leg
        if (ext<=e21[k] if d>0 else ext>=e21[k]) or (min(f1,f2)<=ext<=max(f1,f2)) or any(lo_<=ext<=hi_ for lo_,hi_ in fvgs[:-1]): pulled=True
        # exit on a 2h close back beyond the exit EMA (checked when a 2h candle has just finished)
        if pos and i+1<len(c) and j2[i+1]!=k:
            ee=e21[k] if EXITEMA==21 else e9[k]
            if (hc[k]-ee)*pos['d']<0:
                u=((c[i]-pos['x'])*pos['d']-COST)*PV*pos['q']; bal+=u; dayreal+=u; trades.append((ds,u,pos['t'],pos['q']))
                if pos.get('added') and LEGLOCK: legdone=True
                pos=None
        if pos and not pos.get('added') and i+1<len(c):
            dd_=pos['d']; run_=(c[i]-pos['x0'])*dd_
            pos['mx']=max(pos.get('mx',0),(h[i]-pos['x0'] if dd_>0 else pos['x0']-l[i]))
            if pos['mx']>=ADDPTS:
                if (c[i-1]-o[i-1])*dd_<0: pos['dip']=True; pos['dipx']=min(pos.get('dipx',1e18),l[i-1]) if dd_>0 else max(pos.get('dipx',-1e18),h[i-1])
                if pos.get('dip') and (c[i]-o[i])*dd_>=0.3*a15[i] and (c[i]-(h[i-1] if dd_>0 else l[i-1]))*dd_>0 and (c[i]-pos['x0'])*dd_>0:
                    xa=o[i+1]; q0=pos['q']; q1=q0+ADDQ; avg=(pos['x']*q0+xa*ADDQ)/q1
                    if STOPMODE=='be': ns=avg+COST*dd_
                    else: ns=(min(l[i-1],l[i]) if dd_>0 else max(h[i-1],h[i]))-0.1*a15[i]*dd_
                    ns=max(ns,pos['s']) if dd_>0 else min(ns,pos['s'])
                    if (xa-ns)*dd_>0:
                        pos.update(x=avg,q=q1,s=ns,added=True)
        if pos or dayreal<=-dll*0.999 or legdone: continue
        # entry: validation candle + (pullback or fresh gate) + 15m close on the right side of VWAP
        mi=np.searchsorted(t1,te[i])-1
        if (c[i]-vw[mi])*d<=0: continue
        if not ((c[i]-o[i])*d>=0.3*a15[i] and (c[i]-(h[i-1] if d>0 else l[i-1]))*d>0): continue
        fresh=FRESH and (k-gate_since)<=2
        if not ((E1 and pulled) or fresh): continue
        if i+1>=len(c): continue
        x=o[i+1]; stp=(min(l[i-3:i+1]) if d>0 else max(h[i-3:i+1]))-0.1*a15[i]*d
        if abs(x-stp)>SLMAX: stp=x-SLMAX*d
        pos=dict(d=d,x=x,x0=x,s=stp,t=te[i],q=Q); pulled=False
    tot=sum(t_[1] for t_ in trades); return tot,trades,burns
if __name__=='__main__':
    nd=len({str(x) for x in D.ny_date if '2026-01-01'<=str(x)<='2026-12-11'})
    tot,tr,bu=run('2026-01-01','2026-12-11',0.0,0,100,21)
    print(f"BASE 10 micro (no add): {len(tr)} tr ${tot:+,.0f} = ${tot/nd:+,.0f}/day, burns {len(bu)}")
    rows=[]
    for ADD in (40,80,150):
        for SM in ('be','dip'):
            for SL in (60,100):
                tot,tr,bu=runp('2026-01-01','2026-12-11',0.0,0,SL,21,ADD,SM)
                us=[t_[1] for t_ in tr]; added=[t_ for t_ in tr if t_[3]>Q]
                rows.append((tot,ADD,SM,SL,len(us),100*np.mean([u>0 for u in us]),len(added),sum(t_[1] for t_ in added),max(us),min(us),len(bu)))
    rows.sort(key=lambda r:-r[0])
    for r in rows: print(f"add 30 at +{r[1]} pts then dip, stop after add: {r[2]:3}, first stop <= {r[3]} | 2026: {r[4]} tr {r[5]:.0f}% ${r[0]:+,.0f} = ${r[0]/nd:+,.0f}/day | trades with the add {r[6]} (${r[7]:+,.0f}) | best ${r[8]:+,.0f} worst ${r[9]:+,.0f} | Lucid 50K burns {r[10]}")
