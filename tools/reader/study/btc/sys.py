# BTC system search (Alex 26 Dec 2026: "trade BTC and find a system").
# Data: Bitstamp BTC/USD 5m, Jan 2025 -> 26 Dec 2026, built into 15m bars.
# Every trade risks $100 (size = 100 / stop distance). Costs 0.10% of notional round trip (Kraken taker 0.04%/side + slippage).
# Signals on a closed 15m bar, entry next bar open, stop/target on 15m highs/lows (stop first if both), time exit.
# Pick parameters on 2025, judge on 2026 (never seen). Report both.
import json, numpy as np, datetime as dt, itertools, sys
R=json.load(open(sys.argv[1])); a=np.array(R,dtype=float)
t5=a[:,0].astype(np.int64)
k=t5//900; uk,idx=np.unique(k,return_index=True); n=len(uk)
o=a[idx,1]; c=np.r_[a[idx[1:]-1,4],a[-1,4]]
h=np.maximum.reduceat(a[:,2],idx); l=np.minimum.reduceat(a[:,3],idx)
t=uk*900; hr=(t//3600)%24; day=t//86400; yr=np.array([dt.datetime.fromtimestamp(int(x),dt.UTC).year for x in t])
wd=((day+3)%7)  # 0=Mon
COST=0.001
def ema(x,p):
    e=np.empty_like(x); al=2/(p+1); e[0]=x[0]
    for i in range(1,len(x)): e[i]=al*x[i]+(1-al)*e[i-1]
    return e
tr=np.maximum(h-l,np.maximum(abs(h-np.r_[c[0],c[:-1]]),abs(l-np.r_[c[0],c[:-1]])))
atr=ema(tr,56)  # ~14h ATR on 15m
def sim(sig, stopd, tgtR, maxbars, trail=None):
    # sig: list of (i, side); stopd: array/func distance
    out=[]; busy=-1
    for i,s,sd in sig:
        if i<=busy or i+1>=n: continue
        e=o[i+1]; st=e-s*sd; tg=e+s*sd*tgtR if tgtR else None; best=e
        res=None
        for j in range(i+1,min(n,i+1+maxbars)):
            if trail:
                if s>0: best=max(best,h[j-1] if j>i+1 else e); st=max(st,best-trail*sd)
                else: best=min(best,l[j-1] if j>i+1 else e); st=min(st,best+trail*sd)
            if (s>0 and l[j]<=st) or (s<0 and h[j]>=st): res=(st-e)*s/sd; busy=j; break
            if tg is not None and ((s>0 and h[j]>=tg) or (s<0 and l[j]<=tg)): res=tgtR; busy=j; break
        if res is None: j=min(n-1,i+maxbars); res=(c[j]-e)*s/sd; busy=j
        out.append((i,res-COST*e/sd))
    return out
def stats(tr_):
    if not tr_: return dict(n=0)
    r=np.array([x[1] for x in tr_]); y=yr[[x[0] for x in tr_]]
    D={}
    for Y in (2025,2026):
        m=r[y==Y]
        if len(m)==0: D[Y]=(0,0,0,0); continue
        eq=np.cumsum(m)*100; dd=(eq-np.maximum.accumulate(np.r_[0,eq])[1:]).min()
        D[Y]=(len(m),100*(m>0).mean(),m.sum()*100,dd)
    return D
# ---- signal families ----
def asia_box(i):
    return None
# precompute daily Asia (00-08 UTC) range up to each bar
asH=np.full(n,np.nan); asL=np.full(n,np.nan); cur=None
for i in range(n):
    if hr[i]==0 and (i==0 or hr[i-1]!=0): hh,ll=h[i],l[i]
    if hr[i]<8: hh=max(hh,h[i]) if i else h[i]; ll=min(ll,l[i]) if i else l[i]
    else: asH[i]=hh; asL[i]=ll
fam={}
def F_asia_break(startH,endH,stopmode):
    S=[]; done=set()
    for i in range(1,n):
        if not(startH<=hr[i]<endH) or np.isnan(asH[i]) or day[i] in done: continue
        rng=asH[i]-asL[i]
        if rng<=0: continue
        if c[i]>asH[i] and c[i-1]<=asH[i]: s=1
        elif c[i]<asL[i] and c[i-1]>=asL[i]: s=-1
        else: continue
        sd = rng if stopmode=='range' else (rng/2 if stopmode=='mid' else 1.5*atr[i])
        S.append((i,s,sd)); done.add(day[i])
    return S
def F_sweep(startH,endH):
    # price takes the Asia high/low (wick beyond) then closes back inside -> fade
    S=[]; done=set()
    for i in range(1,n):
        if not(startH<=hr[i]<endH) or np.isnan(asH[i]) or day[i] in done: continue
        if h[i]>asH[i] and c[i]<asH[i] and c[i]<o[i]: s=-1; sd=h[i]-c[i]+0.2*atr[i]
        elif l[i]<asL[i] and c[i]>asL[i] and c[i]>o[i]: s=1; sd=c[i]-l[i]+0.2*atr[i]
        else: continue
        S.append((i,s,max(sd,0.3*atr[i]))); done.add(day[i])
    return S
# hourly/4h Donchian trend breakout
def F_donch(N, filt):
    S=[]; e200=ema(c,800)
    hiN=np.array([h[max(0,i-N):i].max() if i>=N else np.inf for i in range(n)])
    loN=np.array([l[max(0,i-N):i].min() if i>=N else -np.inf for i in range(n)])
    for i in range(N,n):
        if c[i]>hiN[i] and c[i-1]<=hiN[i-1] and (not filt or c[i]>e200[i]): S.append((i,1,2*atr[i]))
        elif c[i]<loN[i] and c[i-1]>=loN[i-1] and (not filt or c[i]<e200[i]): S.append((i,-1,2*atr[i]))
    return S
def F_pullback(fast,slow):
    S=[]; ef=ema(c,fast); es=ema(c,slow)
    for i in range(1,n):
        up=ef[i]>es[i]; 
        if up and l[i]<=ef[i] and c[i]>ef[i] and c[i]>o[i]: S.append((i,1,1.5*atr[i]))
        elif (not up) and h[i]>=ef[i] and c[i]<ef[i] and c[i]<o[i]: S.append((i,-1,1.5*atr[i]))
    return S
rows=[]
def run(name,S,grid):
    for tg,mb,trl in grid:
        st=stats(sim(S,None,tg,mb,trl)); 
        if st.get(2025): rows.append((name,f"tgt{tg} max{mb} trail{trl}",st))
G_day=[(tg,mb,None) for tg in (1,1.5,2,3) for mb in (16,32,64)]
G_trend=[(None,mb,trl) for mb in (96,192,384) for trl in (2,3)]+[(tg,mb,None) for tg in (2,3,5) for mb in (96,192)]
for sH,eH in ((8,12),(8,16),(13,17),(13,21)):
    for sm in ('range','mid','atr'): run(f"Asia breakout {sH}-{eH}UTC stop={sm}",F_asia_break(sH,eH,sm),G_day)
    run(f"Asia sweep-fade {sH}-{eH}UTC",F_sweep(sH,eH),G_day)
for N in (16,32,96,192):
    for f in (0,1): run(f"Donchian {N}x15m filter200={f}",F_donch(N,f),G_trend)
for fa,sl in ((20,50),(50,200),(34,144)):
    run(f"EMA pullback {fa}/{sl}",F_pullback(fa,sl),G_day)
# rank on 2025 only, need >=40 trades
cand=[r for r in rows if r[2][2025][0]>=40]
cand.sort(key=lambda r:-r[2][2025][2])
print("TOP 15 picked on 2025, then 2026 (unseen). $ at $100 risk per trade, costs included")
for nm,p,st in cand[:15]:
    a,b=st[2025],st[2026]
    print(f"{nm:38s} {p:24s} | 2025 n{a[0]:4d} {a[1]:3.0f}% ${a[2]:+7.0f} dd${a[3]:+6.0f} | 2026 n{b[0]:4d} {b[1]:3.0f}% ${b[2]:+7.0f} dd${b[3]:+6.0f}")
both=[r for r in cand if r[2][2025][2]>0 and r[2][2026][2]>0]
print("\npositive in BOTH years:",len(both),"of",len(cand))
both.sort(key=lambda r:-(min(r[2][2025][2],r[2][2026][2])))
for nm,p,st in both[:12]:
    a,b=st[2025],st[2026]
    print(f"{nm:38s} {p:24s} | 2025 n{a[0]:4d} {a[1]:3.0f}% ${a[2]:+7.0f} dd${a[3]:+6.0f} | 2026 n{b[0]:4d} {b[1]:3.0f}% ${b[2]:+7.0f} dd${b[3]:+6.0f}")
json.dump([(r[0],r[1],{str(k):v for k,v in r[2].items()}) for r in rows],open('rows.json','w'))
