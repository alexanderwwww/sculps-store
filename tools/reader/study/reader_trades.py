# Trade the designed real-time reader on NQ 5m (2020 -> Dec 2026), 1 MNQ micro ($2/pt), 0.5 pt cost per round trip.
# A) London burned Asia low only + closed 08:00 back above it -> BUY at the 09:35 close (first NY 5m candle).
# B) NY strength after London up: London 02->08 up, at 10:30 price above the NY first-hour (09:30-10:30) high -> BUY.
# C) FVG touch: when a gap forms, trade back toward its near edge (the 68%-within-5-candles touch).
# Stops/targets as printed. Exits by 16:00 NY at the latest for A and B.
import sys, numpy as np, talib
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); t=B.t; g=t//300; idx=np.r_[0,np.nonzero(np.diff(g))[0]+1]; ends=np.r_[idx[1:]-1,len(t)-1]
o=B.o[idx].astype(float); c=B.c[ends].astype(float); h=np.maximum.reduceat(B.h,idx).astype(float); l=np.minimum.reduceat(B.l,idx).astype(float)
tod=B.hour[idx].astype(int)*60+B.minute[idx].astype(int); dd=B.ny_date[idx]; dates,di=np.unique(dd,return_inverse=True)
yr=np.array([int(str(x)[:4]) for x in dd]); atr=talib.ATR(h,l,c,14); n=len(c)
def seg(a,b):
    m=(tod>=a)&(tod<b) if a<b else ((tod>=a)|(tod<b)); O=np.full(len(dates),np.nan); C=O.copy(); H=O.copy(); L=O.copy()
    for i in np.nonzero(m)[0]:
        k=di[i]
        if np.isnan(O[k]): O[k]=o[i]; H[k]=h[i]; L[k]=l[i]
        C[k]=c[i]; H[k]=max(H[k],h[i]); L[k]=min(L[k],l[i])
    return O,H,L,C
aO,aH,aL,aC=seg(18*60,2*60); lO,lH,lL,lC=seg(2*60,8*60); fO,fH,fL,fC=seg(9*60+30,10*60+30)
first=lambda k,tm: np.nonzero((di==k)&(tod==tm))[0]
def run(i,side,stop,tgt,last_tod=16*60-5,maxbars=None):
    risk=abs(c[i]-stop)
    j=i+1
    while j<n and di[j]==di[i] and tod[j]<=last_tod and (maxbars is None or j-i<=maxbars):
        if (side==1 and l[j]<=stop) or (side==-1 and h[j]>=stop): return (stop-c[i])*side-0.5, j
        if tgt is not None and ((side==1 and h[j]>=tgt) or (side==-1 and l[j]<=tgt)): return (tgt-c[i])*side-0.5, j
        j+=1
    j=min(j-1,n-1); return (c[j]-c[i])*side-0.5, j
def report(name,T):
    if not T: print(name,'no trades'); return
    p=np.array([x[1] for x in T]); y=np.array([x[0] for x in T])
    line=f"{name}\n   all years: {len(p)} trades, win {100*(p>0).mean():.0f}%, avg {p.mean():+.1f} pts, total ${p.sum()*2:+,.0f}/micro"
    for Y in sorted(set(y)):
        q=p[y==Y]; line+=f"\n   {Y}: {len(q):3} trades  win {100*(q>0).mean():3.0f}%  ${q.sum()*2:+7,.0f}"
    print(line, flush=True)
# A
for tgtR in (None,1.0,2.0):
    T=[]
    for k in range(len(dates)):
        if np.isnan(aH[k]+lH[k]): continue
        if lL[k]<aL[k] and lH[k]<=aH[k] and lC[k]>aL[k]:
            ii=first(k,9*60+30)
            if len(ii)==0: continue
            i=ii[0]; st=min(lL[k],l[i])-0.25; tg=None if tgtR is None else c[i]+tgtR*(c[i]-st)
            r,_=run(i,1,st,tg); T.append((yr[i],r))
    report(f"A) London burned Asia low + back inside -> buy NY open, stop under London low, target {'16:00 close' if tgtR is None else str(tgtR)+'R'}",T)
# B
for stopmode in ('first-hour low','first-hour mid'):
    T=[]
    for k in range(len(dates)):
        if np.isnan(lO[k]+fH[k]) or not lC[k]>lO[k]: continue
        ii=first(k,10*60+30)
        if len(ii)==0: continue
        i=ii[0]
        if c[i]>fH[k]:
            st=fL[k] if stopmode=='first-hour low' else (fH[k]+fL[k])/2
            r,_=run(i,1,st,None); T.append((yr[i],r))
    report(f"B) London up + above NY first-hour high at 10:35 -> buy, stop {stopmode}, exit 16:00",T)
# C
for stopx in (1.0,2.0):
    T=[]; busy=-1
    for i in range(2,n-6):
        if i<=busy or np.isnan(atr[i]): continue
        if l[i]>h[i-2] and l[i]-h[i-2]>=0.2*atr[i]: side=-1; tgt=l[i]
        elif h[i]<l[i-2] and l[i-2]-h[i]>=0.2*atr[i]: side=1; tgt=h[i]
        else: continue
        dist=abs(c[i]-tgt)
        if dist<1.0: continue
        st=c[i]-side*stopx*dist
        r,j=run(i,side,st,tgt,last_tod=24*60,maxbars=5); busy=j; T.append((yr[i],r))
    report(f"C) FVG touch: trade back to the gap edge, stop {stopx}x the distance, max 5 candles",T)
