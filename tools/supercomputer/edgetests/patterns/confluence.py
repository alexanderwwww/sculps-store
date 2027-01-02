# Alex 13 Dec 2026: "only go on the validation candles, wait for direction and validate first. All together: validation candles,
# Fibonacci and FVG." Research only. Nasdaq 2026, 10 micro ($20/pt), Lucid 50K $2,000 EOD drawdown.
# 1 DIRECTION: 15m close beyond the last 4h swing high/low (2-bar pivots, only finished 4h candles) -> leg from that swing to the running extreme.
# 2 FIB: wait until price pulls back into [Z0, Z1] of the leg (0 = leg end, 1 = leg start).
# 3 FVG: the pullback must reach a 15m fair value gap of the leg (bull: low[k] > high[k-2]) that overlaps the fib zone (if NEED_FVG).
# 4 VALIDATION: a 15m candle in the trend colour, body >= 0.3 ATR15, closing beyond the previous candle's high/low -> enter next 15m open.
# Stop = pullback extreme -/+ 0.1 ATR15 (skip if > SLMAX pts). Target = leg start + T x leg (T 1.0 / 1.272 / 1.618) or trail.
# Leg broken (price beyond the leg start) -> no trade on that leg. One position at a time, holds overnight, max 3 days.
import sys, numpy as np, talib, datetime as dt
sys.path.insert(0,'lib'); import bars
Q=10; PV=2.0; COST=1.5
M=bars.load('nq','1m'); B=bars.load('nq','15m'); H4=bars.load('nq','4h')
t1=M.t; h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float); o1=M.o.astype(float)
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; atr=talib.ATR(h,l,c,14); te=np.asarray(B.te)
h4=H4.h.astype(float); l4=H4.l.astype(float); sh=np.full(len(h4),np.nan); sl_=np.full(len(h4),np.nan); ch=cl=np.nan
for i in range(4,len(h4)):
    if h4[i-2]>max(h4[i-4],h4[i-3],h4[i-1],h4[i]): ch=h4[i-2]
    if l4[i-2]<min(l4[i-4],l4[i-3],l4[i-1],l4[i]): cl=l4[i-2]
    sh[i]=ch; sl_[i]=cl
j4=bars.htf_index(B,H4)
def run(Z0,Z1,NEED_FVG,T,SLMAX,FROM='2026-01-01',TO='2026-12-11'):
    I=[i for i in range(len(c)) if FROM<=str(B.ny_date[i])<=TO]
    d=0; start=end=None; fvgs=[]; touched=False; fvg_hit=False; pb=None; busy=0; trades=[]; eodp={}
    for i in I:
        k=j4[i]
        if k<5 or np.isnan(atr[i]): continue
        # direction / leg
        if c[i]>sh[k] and d!=1: d=1; start=sl_[k]; end=h[i]; fvgs=[]; touched=fvg_hit=False; pb=None
        elif c[i]<sl_[k] and d!=-1: d=-1; start=sh[k]; end=l[i]; fvgs=[]; touched=fvg_hit=False; pb=None
        if d==0 or np.isnan(start): continue
        if (l[i]-start)*d<0 if d>0 else (h[i]-start)*d<0: d=0; continue                    # leg start broken
        if d>0 and h[i]>end: end=h[i]; touched=fvg_hit=False; pb=None
        if d<0 and l[i]<end: end=l[i]; touched=fvg_hit=False; pb=None
        if i>=2:
            if d>0 and l[i]>h[i-2]: fvgs.append((h[i-2],l[i]))
            if d<0 and h[i]<l[i-2]: fvgs.append((h[i],l[i-2]))
        leg=(end-start)*d
        if leg<=0: continue
        zA=end-Z0*leg*d; zB=end-Z1*leg*d; zlo,zhi=min(zA,zB),max(zA,zB)
        ext=l[i] if d>0 else h[i]
        if zlo<=ext<=zhi or (ext<zlo if d>0 else ext>zhi): 
            touched=True; pb=ext if pb is None else (min(pb,ext) if d>0 else max(pb,ext))
            for a_,b_ in fvgs:
                if b_>=zlo and a_<=zhi and (ext<=b_ if d>0 else ext>=a_): fvg_hit=True
        # validation candle
        if touched and (fvg_hit or not NEED_FVG) and te[i]>=busy:
            body=(c[i]-o[i])*d
            if body>=0.3*atr[i] and (c[i]-(h[i-1] if d>0 else l[i-1]))*d>0 and i+1<len(c):
                a=np.searchsorted(t1,B.t[i+1])
                if a>=len(t1): continue
                x=o1[a]; sl=(x-pb)*d+0.1*atr[i]
                if 0<sl<=SLMAX:
                    tgt=start+T*leg*d if T else None
                    e=min(len(t1),a+3*1440); best=x; px=None; kk=e-1
                    for k2 in range(a,e):
                        if (x-l1[k2] if d>0 else h1[k2]-x)>=sl: px=x-sl*d; kk=k2; break
                        if tgt is not None and ((h1[k2]>=tgt) if d>0 else (l1[k2]<=tgt)): px=tgt; kk=k2; break
                        best=max(best,h1[k2]) if d>0 else min(best,l1[k2])
                        if T is None and (best-x)*d>=200:
                            trp=best-200*d
                            if (l1[k2]<=trp) if d>0 else (h1[k2]>=trp): px=trp; kk=k2; break
                    if px is None: px=c1[kk]
                    u=((px-x)*d-COST)*PV*Q
                    if T is not None and (tgt-x)*d<=sl*0.5: continue                     # target too close vs the stop: no trade
                    trades.append((str(B.ny_date[i]),u,t1[kk])); busy=t1[kk]
                touched=fvg_hit=False; pb=None
    return trades
def eod_wallet(trades,room=2000):
    daily={}
    for d,u,_ in trades: daily[d]=daily.get(d,0)+u
    start=50000; bal=start; peak=start; fl=start-room; burns=[]
    for d in sorted(daily):
        bal+=daily[d]
        if bal<=fl: burns.append(d); bal=start; peak=start; fl=start-room; continue
        peak=max(peak,bal)
        if fl<start+100 and peak-room>fl: fl=min(peak-room,start+100)
    return burns
if __name__=='__main__':
    D=bars.load('nq','1d'); nd=len({str(x) for x in D.ny_date if '2026-01-01'<=str(x)<='2026-12-11'})
    rows=[]
    for Z0,Z1 in ((0.5,0.786),(0.618,0.786),(0.382,0.618)):
        for NF in (1,0):
            for T in (1.0,1.272,1.618,None):
                for SLMAX in (60,100):
                    tr=run(Z0,Z1,NF,T,SLMAX)
                    if len(tr)<5: continue
                    us=[u for _,u,_ in tr]
                    rows.append((sum(us),Z0,Z1,NF,T,SLMAX,len(us),100*np.mean([u>0 for u in us]),max(us),min(us),len(eod_wallet(tr))))
    rows.sort(key=lambda r:-r[0])
    print(f"2026 = {nd} trading days")
    for r in rows[:16]:
        print(f"fib {r[1]}-{r[2]} {'FVG ' if r[3] else 'noFVG'} target {('trail200' if r[4] is None else r[4])!s:8} stopmax {r[5]:3} | {r[6]} tr {r[7]:.0f}% win ${r[0]:+,.0f} = ${r[0]/nd:+,.0f}/day | best ${r[8]:+,.0f} worst ${r[9]:+,.0f} | burns $2k EOD: {r[10]}")
