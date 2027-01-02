# tradingelder reel: "value building higher" = today's (overnight 18:00-09:30) POC above yesterday's RTH VAH -> long at 09:30.
# Mirror: overnight POC below yesterday's VAL -> short. Reel trade: 10 NQ, stop $4,500 (22.5 pts), target $7,000 (35 pts).
# Versions: entry at 09:30 open | entry on pullback to prior VAH/VAL by 11:30. Exit target/stop/16:14 NY. Tick volume (Dukascopy).
# Stop first if both in one bar. Cost 0.5 pt. Reported in NQ points and $ per 1 NQ (= 10 MNQ).
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
o,h,l,c,v=[x.astype(float) for x in (B.o,B.h,B.l,B.c,B.v)]
first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
def profile(ix,tick=2.0):
    px=np.round(((h[ix]+l[ix]+c[ix])/3)/tick)*tick; lv,inv=np.unique(px,return_inverse=True); vol=np.bincount(inv,weights=v[ix])
    k=int(np.argmax(vol)); poc=lv[k]; tot=vol.sum(); lo=hi=k; acc=vol[k]
    while acc<0.7*tot and (lo>0 or hi<len(lv)-1):
        a=vol[lo-1] if lo>0 else -1; b=vol[hi+1] if hi<len(lv)-1 else -1
        if b>=a: hi+=1; acc+=vol[hi]
        else: lo-=1; acc+=vol[lo]
    return poc,lv[hi],lv[lo]
prev=None; rows=[]
for a,b in zip(first,last):
    t=tod[a:b]; ix=np.arange(a,b)
    on=ix[(t>=1080)|(t<570)]; rth=ix[(t>=570)&(t<960)]
    if len(rth)<300 or len(on)<300: prev=None; continue
    if prev is not None:
        pvah,pval=prev; poc,_,_=profile(on)
        s=1 if poc>pvah else -1 if poc<pval else 0
        if s:
            i930=rth[0]; endi=ix[np.where(t<=974)[0][-1]]
            for mode in ('open','pullback'):
                if mode=='open': e=o[i930]; i0=i930
                else:
                    lvl=pvah if s>0 else pval; win=rth[tod[rth]<690]
                    hit=win[(l[win]<=lvl) if s>0 else (h[win]>=lvl)]
                    if not len(hit): rows.append((nd[a],mode,s,0.0)); continue
                    i0=hit[0]; e=lvl if ((s>0 and o[i0]>=lvl) or (s<0 and o[i0]<=lvl)) else o[i0]
                for SL,TP in ((22.5,35),(50,75)):
                    st=e-s*SL; tp=e+s*TP; res=None
                    for q in range(i0,endi+1):
                        if (l[q]<=st) if s>0 else (h[q]>=st): res=-SL; break
                        if (h[q]>=tp) if s>0 else (l[q]<=tp): res=TP; break
                    if res is None: res=(c[endi]-e)*s
                    rows.append((nd[a],f"{mode} SL{SL}/TP{TP}",s,res-0.5))
    poc,vah,val=profile(rth); prev=(vah,val)
import collections
G=collections.defaultdict(list)
for d,m,s,r in rows: G[m].append((d,r))
for m,rr in G.items():
    if m=='pullback': continue
    P=np.array([r for _,r in rr]); Y=np.array([d[:4] for d,_ in rr])
    print(f"{m:22s}: trades {len(P)} win {100*(P>0).mean():.0f}% total {P.sum():+,.0f} pts = ${20*P.sum():+,.0f} per 1 NQ | "+" ".join(f"{y[2:]}:{P[Y==y].sum():+.0f}" for y in sorted(set(Y))))
