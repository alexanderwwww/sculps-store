# Alex 13 Dec 2026: "only enter with validated candles, never reverse trades, build a system to win" (research only).
# Direction (never against it): yesterday's finished daily close vs daily EMA20 AND EMA20 slope (5 days) agree -> up/down; else no trade.
#   'd+4h' also needs the last finished 4h close on the same side of the 4h EMA20.
# Setup on TF: >= PULL candles against the trend, then a VALIDATION candle: trend colour, body >= 0.5 ATR(TF), close beyond the previous
#   candle's extreme. Entry = next candle open (NQ 09:30-15:30 NY; gold 03:00-15:30 NY). Stop = pullback extreme -/+ 0.1 ATR.
# NQ: size = min(30, $2,000 / stop$) and SKIP if < 20 micro (Alex: 20-30 micro). Targets R = 1, 2, 3, 5 (R = stop distance).
# Gold (rule 41): take = 5 x stop, size = min(15, $500 / stop$). One position at a time, day stop NQ -$2,000 / gold -$500, flat 16:40.
import sys, numpy as np, talib, datetime as dt, json
sys.path.insert(0,'lib'); import bars
from collections import defaultdict
TEST0='2026-06-12'
INST={'nq':dict(pv=2.0,cost=1.5,qmin=20,qmax=30,lim=2000,win=(570,930),RS=(1,2,3,5)),
      'gold':dict(pv=10.0,cost=0.71,qmin=1,qmax=15,lim=500,win=(180,930),RS=(5,))}
def setups(inst,tf,PULL,TREND):
    C=INST[inst]; B=bars.load(inst,tf); D=bars.load(inst,'1d'); H4=bars.load(inst,'4h'); M=bars.load(inst,'1m')
    o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; atr=talib.ATR(h,l,c,14)
    dc=D.c.astype(float); de=talib.EMA(dc,20); dtr=np.where((dc>de)&(de>np.roll(de,5)),1,np.where((dc<de)&(de<np.roll(de,5)),-1,0))
    j=bars.htf_index(B,D)                                       # last CLOSED daily candle (no lookahead)
    hc=H4.c.astype(float); he=talib.EMA(hc,20); j4=bars.htf_index(B,H4); h4s=np.where(hc>he,1,-1)
    mins=(B.hour.astype(int)*60+B.minute.astype(int))           # bar START, NY clock
    t1=M.t; h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float); o1=M.o.astype(float); m1=(M.hour.astype(int)*60+M.minute.astype(int)-1080)%1440
    out=[]
    for i in range(PULL+1,len(c)-1):
        if j[i]<25 or np.isnan(atr[i]): continue
        d=dtr[j[i]]
        if d==0: continue
        if TREND=='d+4h' and (j4[i]<0 or h4s[j4[i]]!=d): continue
        body=(c[i]-o[i])*d
        if body<0.5*atr[i]: continue
        if (c[i]-(h[i-1] if d>0 else l[i-1]))*d<=0: continue
        pb=[(c[k]-o[k])*d<0 for k in range(i-PULL,i)]
        if not all(pb): continue
        em=(mins[i+1]) ; 
        if not (C['win'][0]<=em<=C['win'][1]): continue
        ext=min(l[i-PULL:i+1]) if d>0 else max(h[i-PULL:i+1])
        a=np.searchsorted(t1,B.t[i+1])
        if a>=len(t1): continue
        x=o1[a]; sl=(x-ext)*d+0.1*atr[i]
        if sl<=0: continue
        q=int(min(C['qmax'],C['lim']/(sl*C['pv']+C['cost']*C['pv'])))
        if q<C['qmin']: continue
        e=a+np.searchsorted(m1[a:a+1440],(16*60+40-1080)%1440)
        if e<=a+1: continue
        F=np.maximum.accumulate((h1[a:e]-x) if d>0 else (x-l1[a:e])); A=np.maximum.accumulate((x-l1[a:e]) if d>0 else (h1[a:e]-x))
        isl=np.searchsorted(A,sl); res={}
        for R in C['RS']:
            it=np.searchsorted(F,R*sl)
            if isl<len(A) and isl<=it: g=-sl; k=isl
            elif it<len(F): g=R*sl; k=it
            else: g=(c1[e-1]-x)*d; k=len(F)-1
            res[R]=((g-C['cost'])*C['pv']*q,t1[a+k])
        out.append((str(B.ny_date[i]),t1[a],d,q,res))
    return out
def play(S,R,lim):
    daily=defaultdict(float); busy=0; tr=[]
    for ds,t0,d,q,res in S:
        if t0<busy or daily[ds]<0: continue          # one full stop is ~the whole day limit: no new trade once the day is red (rule 41/42)
        u,tend=res[R]; daily[ds]+=u; busy=tend; tr.append((ds,u))
    return tr,daily
def lucid(daily):
    start=150000; bal=start; eh=start; fl=start-5000; close=1e9
    for d in sorted(daily):
        bal+=max(daily[d],-3000)
        if bal<=fl: return bal-start,d,0
        close=min(close,bal-fl); eh=max(eh,bal)
        if fl<start+100 and eh-5000>fl: fl=min(eh-5000,start+100)
    return bal-start,None,close
if __name__=='__main__':
    for inst in ('nq','gold'):
        C=INST[inst]; print(f"===== {inst.upper()}")
        rows=[]
        for tf in ('15m','30m','1h'):
            for PULL in (2,3):
                for TREND in ('d','d+4h'):
                    S=setups(inst,tf,PULL,TREND)
                    for R in C['RS']:
                        tr,daily=play(S,R,C['lim'])
                        L=[u for d,u in tr if d<TEST0]; T=[u for d,u in tr if d>=TEST0]
                        dT={d:v for d,v in daily.items() if d>=TEST0}
                        if len(L)<20 or not T: continue
                        lp,lb,lc=lucid(dT)
                        rows.append((sum(L),tf,PULL,TREND,R,len(L),100*np.mean([u>0 for u in L]),sum(L)/max(1,len({d for d,_ in tr if d<TEST0})),len(T),100*np.mean([u>0 for u in T]),sum(T),lp,lb,lc,min(dT.values())))
        rows.sort(key=lambda r:-r[0])
        for r in rows[:14]:
            print(f"{r[1]:>3} pull {r[2]} trend {r[3]:4} R{r[4]} | LEARN {r[5]} tr {r[6]:.0f}% ${r[0]:+,.0f} | TEST(6m) {r[8]} tr {r[9]:.0f}% ${r[10]:+,.0f}, worst day ${r[14]:+,.0f} | Lucid150K {'BURNED '+r[12] if r[12] else f'ok +${r[11]:,.0f}, closest ${r[13]:,.0f}'}")
        json.dump([list(map(str,r)) for r in rows],open(f'results/validated_{inst}.json','w'))
