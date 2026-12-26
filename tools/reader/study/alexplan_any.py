# Alex 25 Dec 2026, his plan exactly: 16 micro ($32/pt), 2 setups a day, re-enter once if a setup is stopped.
# 1) NY -> Asia: after the NY close (16:00-02:00 NY, no trades 17:00-18:00), NY's high or low gets burned (wick through,
#    close back) -> wait for a 1m swallow candle the other way -> enter. Stop beyond the burn's extreme. Ride to 02:00 NY.
#    If stopped: re-enter once on the next burn + swallow before 02:00.
# 2) London decides: at 08:00 NY (15:00 Athens) enter in London's 02:00->08:00 direction. Stop beyond London's opposite
#    extreme, capped at $2,000. Hold through NY (no NY trades). Exit 15:00 NY (22:00 Athens). If stopped before 12:00 NY:
#    re-enter once in the same direction on the next 5m swallow candle.
# Day loss limit -$2,000 (rule 42): no new entry that could take the day past it. 0.5 pt cost per round trip.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
INST=sys.argv[1]; PV=float(sys.argv[2]); MAXR=float(sys.argv[3]); DAYL=float(sys.argv[4]); COST=float(sys.argv[5])
def sma(x,n):
    c_=np.cumsum(np.r_[0,x]); o_=np.full(len(x),np.nan); o_[n-1:]=(c_[n:]-c_[:-n])/n; return o_
B=bars.load(INST,'1m')
o=B.o.astype(float); h=B.h.astype(float); l=B.l.astype(float); c=B.c.astype(float); tod=B.hour.astype(int)*60+B.minute.astype(int)
dates,di=np.unique(B.ny_date,return_inverse=True); n=len(c); yr=np.array([int(str(x)[:4]) for x in dates])
bd=abs(c-o); ab=sma(bd,20); top=np.maximum(o,c); bot=np.minimum(o,c)
# 5m swallow for the London re-entry
t5=B.t//300; s5=np.r_[0,np.nonzero(np.diff(t5))[0]+1]; e5=np.r_[s5[1:]-1,n-1]
O5=o[s5]; C5=c[e5]; H5=np.maximum.reduceat(h,s5); L5=np.minimum.reduceat(l,s5); BD5=abs(C5-O5); AB5=sma(BD5,20); TOP5=np.maximum(O5,C5); BOT5=np.minimum(O5,C5)
def swal1(q,s): return (s==1 and c[q]>o[q] and bd[q]>=1.5*ab[q] and c[q]>top[q-3:q].max()) or (s==-1 and c[q]<o[q] and bd[q]>=1.5*ab[q] and c[q]<bot[q-3:q].min())
def swal5(k,s): return (s==1 and C5[k]>O5[k] and BD5[k]>=1.5*AB5[k] and C5[k]>TOP5[k-3:k].max()) or (s==-1 and C5[k]<O5[k] and BD5[k]>=1.5*AB5[k] and C5[k]<BOT5[k-3:k].min())
# index ranges per day
first=np.r_[0,np.nonzero(np.diff(di))[0]+1]; last=np.r_[first[1:]-1,n-1]
def walk(j,s,st,end_cond):
    q=j+1
    while q<n and not end_cond(q):
        if (s==1 and l[q]<=st) or (s==-1 and h[q]>=st): return st,q,True
        q+=1
    q=min(q,n-1); return c[q-1] if q>j+1 else c[q],q-1,False
T=[]   # (year, dayindex, setup, usd)
for k in range(1,len(dates)):
    a,b=first[k],last[k]
    # NY session of the PREVIOUS trading day gives the high/low that Asia burns; Asia of day k runs 18:00 -> 02:00 within day k
    pa,pb=first[k-1],last[k-1]; pm=np.arange(pa,pb+1); nym=pm[(tod[pm]>=570)&(tod[pm]<960)]
    if len(nym)==0: continue
    NYH=h[nym].max(); NYL=l[nym].min()
    dayPL=0.0
    # window for setup 1: last part of previous day (16:00-17:00) + day k from 18:00 to 02:00
    w=np.r_[pm[(tod[pm]>=960)&(tod[pm]<1020)], np.arange(a,b+1)[(tod[a:b+1]>=1080)|(tod[a:b+1]<120)]]
    tries=0; i=0
    while tries<2 and i<len(w):
        q0=w[i]; s=0
        if h[q0]>NYH and c[q0]<NYH: s=-1; ext=h[q0]
        elif l[q0]<NYL and c[q0]>NYL: s=1; ext=l[q0]
        if s==0: i+=1; continue
        j=None; ii=i+1
        while ii<len(w) and ii<=i+60:
            q=w[ii]; ext=max(ext,h[q]) if s==-1 else min(ext,l[q])
            if swal1(q,s): j=q; break
            ii+=1
        if j is None: i+=1; continue
        st=ext+0.25*(-s); risk=abs(c[j]-st)
        if (risk+COST)*PV>MAXR or dayPL-(risk+COST)*PV<-DAYL: i=ii+1; continue
        endq=w[-1]
        out,qx,stopped=walk(j,s,st,lambda q: q>endq)
        usd=((out-c[j])*s-COST)*PV; dayPL+=usd; T.append((yr[k],k,'1 NY->Asia burn',usd)); tries+=1
        if not stopped: break
        i=int(np.searchsorted(w,qx))+1
    # setup 2: London direction at 08:00 NY
    dm=np.arange(a,b+1); lon=dm[(tod[dm]>=120)&(tod[dm]<480)]; at8=dm[tod[dm]==480]
    if len(lon)==0 or len(at8)==0: continue
    j=at8[0]; s=1 if c[lon[-1]]>o[lon[0]] else -1 if c[lon[-1]]<o[lon[0]] else 0
    if s==0: continue
    LH=h[lon].max(); LL=l[lon].min(); st=(LL-0.25) if s==1 else (LH+0.25)
    if abs(c[j]-st)*PV>MAXR: st=c[j]-s*(MAXR/PV-COST)
    end15=dm[tod[dm]<=900][-1] if (tod[dm]<=900).any() else b
    for attempt in range(2):
        risk=abs(c[j]-st)
        if dayPL-(risk+COST)*PV<-DAYL: break
        out,qx,stopped=walk(j,s,st,lambda q: q>end15)
        usd=((out-c[j])*s-COST)*PV; dayPL+=usd; T.append((yr[k],k,'2 London direction',usd))
        if not stopped or attempt==1: break
        # re-entry: next 5m swallow in the same direction before 12:00 NY
        k5=int(np.searchsorted(s5,qx))+1; j=None
        while k5<len(s5) and di[s5[k5]]==k and tod[s5[k5]]<720:
            if swal5(k5,s): j=e5[k5]; break
            k5+=1
        if j is None: break
        st=(L5[k5-2:k5+1].min()-0.25) if s==1 else (H5[k5-2:k5+1].max()+0.25)
        if abs(c[j]-st)*PV>MAXR: st=c[j]-s*(MAXR/PV-COST)
u=np.array([x[3] for x in T]); y=np.array([x[0] for x in T]); su=np.array([x[2] for x in T])
D={}
for x in T: D[x[1]]=D.get(x[1],0)+x[3]
dv=np.array(list(D.values())); eq=np.cumsum(u)
print(f"ALL (2020 -> 18 Dec 2026): {len(u)} trades on {len(D)} days, win {100*(u>0).mean():.0f}%, total ${u.sum():+,.0f}, per day ${u.sum()/len(D):+,.0f}, worst day ${dv.min():+,.0f}, best day ${dv.max():+,.0f}, biggest drop ${(eq-np.maximum.accumulate(eq)).min():+,.0f}")
for name in sorted(set(su)):
    m=su==name; print(f"  setup {name}: {m.sum()} trades, win {100*(u[m]>0).mean():.0f}%, ${u[m].sum():+,.0f}")
for Y in sorted(set(y)):
    m=y==Y; line=f"  {Y}: ${u[m].sum():+9,.0f}  ({m.sum()} trades, win {100*(u[m]>0).mean():.0f}%)"
    for name in sorted(set(su)): mm=m&(su==name); line+=f" | {name[:1]}: ${u[mm].sum():+,.0f}"
    print(line)
