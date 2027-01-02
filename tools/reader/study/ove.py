# Alex 25 Dec 2026: "test it like a trader: observe, validate, enter".
# OBSERVE (context) -> wait for VALIDATION (price proves it) -> ENTER on the validating candle, stop under/over it.
# Observe: O1 London burned Asia low/high only and closed back inside (look for NY move the other way, from 09:30)
#          O2 in NY a candle sweeps a key level (prior day, Asia, London high/low) and closes back (look for reversal)
#          O3 at 10:30 London went one way and NY is beyond its first-hour high/low (look for continuation)
# Validate within W candles (before 15:00 NY): V1 swallow candle (body>=1.5x avg, closes past the last 3 bodies)
#          V2 retest of a gap that holds (touch, close away)  V3 break of structure (close past last swing, 3)
#          V4 power volume candle (2x volume, body >= 60% of range) - each in the observed direction.
# Enter at the validating candle's close, stop beyond the low/high of the last 3 candles. Exit: 2R, 3R, next level, or 15:55.
# 15 micro ($30/pt), 0.5 pt cost, max 3 trades/day, skip trades risking > $2,000, day stops at -$2,000.
# Choose on 2020-2024 only, then show 2025 and 2026 untouched.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
PV=30
def sma(x,n):
    c_=np.cumsum(np.r_[0,x]); o_=np.full(len(x),np.nan); o_[n-1:]=(c_[n:]-c_[:-n])/n; return o_
B=bars.load('nq','1m')
def make(tf):
    if tf==1:
        return B.o.astype(float),B.h.astype(float),B.l.astype(float),B.c.astype(float),B.v.astype(float),B.hour.astype(int)*60+B.minute.astype(int),B.ny_date
    t=B.t; g=t//(60*tf); idx=np.r_[0,np.nonzero(np.diff(g))[0]+1]; ends=np.r_[idx[1:]-1,len(t)-1]
    return (B.o[idx].astype(float),np.maximum.reduceat(B.h,idx).astype(float),np.minimum.reduceat(B.l,idx).astype(float),B.c[ends].astype(float),
            np.add.reduceat(B.v.astype(float),idx),B.hour[idx].astype(int)*60+B.minute[idx].astype(int),B.ny_date[idx])
def study(tf,W):
    o,h,l,c,v,tod,dd=make(tf); n=len(c); dates,di=np.unique(dd,return_inverse=True); yr=np.array([int(str(x)[:4]) for x in dates])[di]
    bd=abs(c-o); rg=h-l; ab=sma(bd,20); av=sma(v,20); top=np.maximum(o,c); bot=np.minimum(o,c)
    # per-day levels
    nd=len(dates)
    def seg(a,b):
        m=(tod>=a)&(tod<b) if a<b else ((tod>=a)|(tod<b)); O=np.full(nd,np.nan); C=O.copy(); H=O.copy(); L=O.copy()
        ix=np.nonzero(m)[0]; k=di[ix]
        first=np.r_[True,k[1:]!=k[:-1]]; last=np.r_[k[1:]!=k[:-1],True]
        O[k[first]]=o[ix[first]]; C[k[last]]=c[ix[last]]
        np.fmax.at(H,k,h[ix]); np.fmin.at(L,k,l[ix])
        return O,H,L,C
    aO,aH,aL,aC=seg(18*60,2*60); lO,lH,lL,lC=seg(2*60,8*60); fO,fH,fL,fC=seg(9*60+30,10*60+30); dO,dH,dL,dC=seg(18*60,17*60)
    PDH=np.r_[np.nan,dH[:-1]]; PDL=np.r_[np.nan,dL[:-1]]
    # validations per bar
    pmax3=np.r_[np.nan,np.nan,np.nan,np.maximum(np.maximum(top[2:-1],top[1:-2]),top[:-3])]; pmin3=np.r_[np.nan,np.nan,np.nan,np.minimum(np.minimum(bot[2:-1],bot[1:-2]),bot[:-3])]
    V1u=(c>o)&(bd>=1.5*ab)&(c>pmax3); V1d=(c<o)&(bd>=1.5*ab)&(c<pmin3)
    V4u=(v>=2*av)&(c>o)&(bd>=0.6*rg); V4d=(v>=2*av)&(c<o)&(bd>=0.6*rg)
    V2u=np.zeros(n,bool); V2d=np.zeros(n,bool); V3u=np.zeros(n,bool); V3d=np.zeros(n,bool)
    bull=[];bear=[]; lastH=np.nan; lastL=np.nan; sw=3
    for i in range(2,n):
        if l[i]>h[i-2]: bull.append((l[i],h[i-2],i))
        if h[i]<l[i-2]: bear.append((l[i-2],h[i],i))
        nb=[]
        for g in bull:
            if g[2]<i and l[i]<=g[0] and l[i]>=g[1] and c[i]>g[0]: V2u[i]=True
            if l[i]>=g[1]: nb.append(g)
        bull=nb[-8:]; ns=[]
        for g in bear:
            if g[2]<i and h[i]>=g[1] and h[i]<=g[0] and c[i]<g[1]: V2d[i]=True
            if h[i]<=g[0]: ns.append(g)
        bear=ns[-8:]
        j=i-sw
        if j>=sw:
            if h[j]==h[j-sw:j+sw+1].max(): lastH=h[j]
            if l[j]==l[j-sw:j+sw+1].min(): lastL=l[j]
        if not np.isnan(lastH) and c[i]>lastH and c[i-1]<=lastH: V3u[i]=True
        if not np.isnan(lastL) and c[i]<lastL and c[i-1]>=lastL: V3d[i]=True
    VAL={'V1 swallow':(V1u,V1d),'V2 gap retest holds':(V2u,V2d),'V3 break of structure':(V3u,V3d),'V4 power volume':(V4u,V4d)}
    # observations: (bar, side, kind)
    OBS=[]; ny=(tod>=9*60+30)&(tod<15*60)
    first_ny=np.nonzero(ny&np.r_[True,~ny[:-1]])[0]
    for i in first_ny:
        k=di[i]
        if np.isnan(aH[k]+lH[k]): continue
        if lL[k]<aL[k] and lH[k]<=aH[k] and lC[k]>aL[k]: OBS.append((i,1,'O1 London burned Asia low, back inside'))
        if lH[k]>aH[k] and lL[k]>=aL[k] and lC[k]<aH[k]: OBS.append((i,-1,'O1 London burned Asia high, back inside'))
    for i in np.nonzero(ny)[0]:
        k=di[i]
        for lv in (PDL[k],aL[k],lL[k]):
            if not np.isnan(lv) and l[i]<lv and c[i]>lv: OBS.append((i,1,'O2 NY sweep of a key low')); break
        for lv in (PDH[k],aH[k],lH[k]):
            if not np.isnan(lv) and h[i]>lv and c[i]<lv: OBS.append((i,-1,'O2 NY sweep of a key high')); break
    t1030=np.nonzero((tod>=10*60+30)&np.r_[True,tod[:-1]<10*60+30])[0]
    for i in t1030:
        k=di[i]
        if np.isnan(lO[k]+fH[k]): continue
        if lC[k]>lO[k] and c[i]>fH[k]: OBS.append((i,1,'O3 London up + NY above first hour'))
        if lC[k]<lO[k] and c[i]<fL[k]: OBS.append((i,-1,'O3 London down + NY below first hour'))
    OBS.sort()
    def nextlevel(i,s):
        k=di[i]; cand=[x for x in (PDH[k],aH[k],lH[k],fH[k]) if not np.isnan(x) and x>c[i]] if s==1 else [x for x in (PDL[k],aL[k],lL[k],fL[k]) if not np.isnan(x) and x<c[i]]
        return (min(cand) if s==1 else max(cand)) if cand else None
    res=[]
    kinds=sorted(set(x[2] for x in OBS))
    for ok in kinds:
        for vn,(vu,vd) in VAL.items():
            for ex in ('2R','3R','next level','15:55'):
                day={}; busy=-1; T=[]
                for i0,s,kd in OBS:
                    if kd!=ok or i0<=busy: continue
                    vm=vu if s==1 else vd; j=None
                    for q in range(i0+1,min(n,i0+W+1)):
                        if di[q]!=di[i0] or tod[q]>=15*60: break
                        if vm[q]: j=q; break
                    if j is None: continue
                    st=(l[j-2:j+1].min()-0.25) if s==1 else (h[j-2:j+1].max()+0.25); risk=abs(c[j]-st)
                    if (risk+0.5)*PV>2000 or risk<=0: continue
                    dct=day.setdefault(di[j],[0,0.0])
                    if dct[0]>=3 or dct[1]<=-2000: continue
                    tg=c[j]+s*2*risk if ex=='2R' else c[j]+s*3*risk if ex=='3R' else nextlevel(j,s) if ex=='next level' else None
                    out=None; q=j+1
                    while q<n and di[q]==di[j] and tod[q]<15*60+55:
                        if (s==1 and l[q]<=st) or (s==-1 and h[q]>=st): out=-risk; break
                        if tg is not None and ((s==1 and h[q]>=tg) or (s==-1 and l[q]<=tg)): out=(tg-c[j])*s; break
                        q+=1
                    if out is None: q=min(q,n-1); out=(c[q]-c[j])*s
                    busy=q; usd=(out-0.5)*PV; dct[0]+=1; dct[1]+=usd; T.append((yr[j],di[j],usd))
                if len(T)<30: continue
                u=np.array([x[2] for x in T]); y=np.array([x[0] for x in T])
                ins=u[y<=2024]; o25=u[y==2025]; o26=u[y==2026]
                D={}
                for x in T: D[x[1]]=D.get(x[1],0)+x[2]
                res.append((ins.sum(),ok,vn,ex,len(ins),100*(ins>0).mean() if len(ins) else 0,o25.sum(),len(o25),100*(o25>0).mean() if len(o25) else 0,o26.sum(),len(o26),100*(o26>0).mean() if len(o26) else 0,min(D.values()),[ (Y,u[y==Y].sum()) for Y in range(2020,2027)]))
    res.sort(key=lambda r:-r[0])
    print(f"===== NQ {tf}m: {len(res)} observe x validate x exit versions; best 12 chosen on 2020-2024 =====")
    for r in res[:12]:
        print(f"{r[1]} -> {r[2]} -> exit {r[3]}\n   2020-24: {r[4]} trades win {r[5]:.0f}% ${r[0]:+,.0f} | 2025 (unseen): {r[7]} tr win {r[8]:.0f}% ${r[6]:+,.0f} | 2026 (unseen): {r[10]} tr win {r[11]:.0f}% ${r[9]:+,.0f} | worst day ${r[12]:+,.0f}")
        print("   by year: "+"  ".join(f"{Y}:{x:+,.0f}" for Y,x in r[13]))
    pos=[r for r in res if r[0]>0]; both=[r for r in pos if r[6]>0 and r[9]>0]
    print(f"   versions positive 2020-24: {len(pos)} of {len(res)}; of those, positive in BOTH 2025 and 2026: {len(both)}", flush=True)
study(5,24)
study(1,60)
