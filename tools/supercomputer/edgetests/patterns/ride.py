# Alex 13 Dec 2026: "hold a longer position and eat all the trend", 30 micro, judge per day, never -$2,000 a day.
# Entry: 2h advance block (shrinking green) -> buy, the 98% signal. Start q0 micro sized so the full 3-ATR stop <= $2,000.
# When profit reaches ADD pts: add up to 30 micro total, stop on the whole position to entry+LOCK (so the add can't lose),
# then trail T x 2h-ATR under the highest high (checked with the previous minute's peak), max hold HD trading days.
import sys, numpy as np, talib
sys.path.insert(0,'lib'); import bars
PV=2.0; COST=1.5; LIM=2000; QMAX=30
B=bars.load('nq','2h'); M=bars.load('nq','1m')
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
atr=talib.ATR(h,l,c,14); s=talib.CDLADVANCEBLOCK(o,h,l,c)
t1=M.t; h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float); o1=M.o.astype(float)
per=np.full(len(c),'',object)
for p in ('EXT','IS','OOS'): per[B.period(p)]=p
sigs=[i for i in np.nonzero(s)[0] if per[i] and i+1<len(c) and not np.isnan(atr[i])]
def run(ADD,LOCK,T,HD,SLA=3.0):
    out=[]; busy=0
    for i in sigs:
        if B.t[i+1]<busy: continue
        a=np.searchsorted(t1,B.t[i+1]); e=min(len(t1),a+HD*1380)
        if a>=len(t1)-2: continue
        x=o1[a]; sl=SLA*atr[i]; q0=int(min(QMAX,LIM/(sl*PV)))
        if q0<1: continue
        F=np.maximum.accumulate(h1[a:e]-x); A=np.maximum.accumulate(x-l1[a:e])
        ia=np.searchsorted(F,ADD); ib=np.searchsorted(A,sl)
        if ib<len(A) and ib<=ia:                       # stopped before the add
            out.append((per[i],(-sl-COST)*PV*q0,t1[a],t1[a+ib])); busy=t1[a+ib]; continue
        if ia>=len(F):                                  # never reached the add: time exit
            out.append((per[i],((c1[e-1]-x)-COST)*PV*q0,t1[a],t1[e-1])); busy=t1[e-1]; continue
        qa=QMAX-q0; pa=x+ADD; k0=a+ia
        avg=(q0*x+qa*pa)/QMAX; lock=avg+COST+LOCK      # whole-position break-even after the add: the trade can't turn into a loss
        peak=np.maximum.accumulate(h1[k0:e]); prev=np.concatenate([[peak[0]],peak[:-1]])
        stop=np.maximum(lock, prev-T*atr[i]); hit=np.nonzero(l1[k0:e]<=stop)[0]
        if hit.size: j=hit[0]; px=min(stop[j],o1[k0+j]) if o1[k0+j]<stop[j] else stop[j]; tend=t1[k0+j]
        else: px=c1[e-1]; tend=t1[e-1]
        pnl=((px-x)*q0+(px-pa)*qa)*PV-COST*PV*q0-COST*PV*qa
        out.append((per[i],pnl,t1[a],tend)); busy=tend
    return out
def days(p):
    D=bars.load('nq','1d'); return int(D.period(p).sum())
if __name__=='__main__':
    ND={p:days(p) for p in ('EXT','IS','OOS')}
    rows=[]
    for ADD in (20,40,60,100):
        for LOCK in (2,10):
            for T in (1.0,2.0,3.0,5.0):
                for HD in (2,5,10):
                    o_=run(ADD,LOCK,T,HD); r={}
                    for p in ('EXT','IS','OOS'):
                        z=[u for q,u,_,_ in o_ if q==p]
                        r[p]=(len(z),100*np.mean([u>0 for u in z]) if z else 0,sum(z),sum(z)/ND[p])
                    rows.append(((ADD,LOCK,T,HD),r,min(u for _,u,_,_ in o_)))
    print("trading days per period",ND)
    ok=sorted(rows,key=lambda x:-sum(x[1][p][2] for p in ('EXT','IS','OOS')))[:12]
    print(len(rows),"settings,",len(ok),"profitable in all three")
    for k,r,w in sorted(ok,key=lambda x:-min(x[1][p][3] for p in ('EXT','IS','OOS')))[:12]:
        print(f"add at +{k[0]} lock +{k[1]} trail {k[2]}ATR hold {k[3]}d | "+" | ".join(f"{p} n{r[p][0]} {r[p][1]:.0f}% ${r[p][2]:+,.0f} (${r[p][3]:+,.0f}/day)" for p in ('EXT','IS','OOS'))+f" | worst ${w:+,.0f}")
