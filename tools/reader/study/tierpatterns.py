# Alex 26 Dec 2026: "trace all the bullish and bearish candles, the exact 2 or 3, on all timeframes, on all Nasdaq".
# Every classic 2- and 3-candle pattern, bull + bear, on 5m 15m 30m 1h 4h 1D, Nasdaq futures 1m data 2020 -> 18 Dec 2026.
# For each: how often price goes the pattern's way 4 bars later, and a trade: enter at the pattern's close, stop 1 tick past
# the pattern's extreme, target 2x risk, max 8 bars. Points per trade after 0.5 pt cost. Periods: 2020-24 / 2025 / 2026.
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); T=B.t.astype(np.int64); tod=B.hour.astype(int)*60+B.minute.astype(int)
o1,h1,l1,c1=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
dayid=np.unique(B.ny_date,return_inverse=True)[1]; mins=(tod-18*60)%(1440)
yr1=np.array([int(str(d)[:4]) for d in B.ny_date]) if False else None
yrs_day=np.array([int(str(d)[:4]) for d in np.unique(B.ny_date)])
def agg(tf):
    key=dayid.astype(np.int64)*10000+(mins//tf if tf<1440 else 0)
    s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,len(key)-1]
    return o1[s],np.maximum.reduceat(h1,s),np.minimum.reduceat(l1,s),c1[e],yrs_day[dayid[s]]
def patterns(O,H,L,C):
    n=len(O); body=np.abs(C-O); rng=np.maximum(H-L,0.25); up=C>O; dn=C<O
    lw=np.minimum(O,C)-L; uw=H-np.maximum(O,C); mid=(O+C)/2
    S=lambda x,k: np.r_[np.full(k,np.nan if x.dtype==float else False),x[:-k]] if k else x
    o1_,h1_,l1_,c1_=S(O,1),S(H,1),S(L,1),S(C,1); o2,h2,l2,c2=S(O,2),S(H,2),S(L,2),S(C,2)
    up1,dn1,up2,dn2=S(up,1),S(dn,1),S(up,2),S(dn,2); b1,b2=S(body,1),S(body,2); lw1,uw1=S(lw,1),S(uw,1); r1=S(rng,1)
    P={}
    # 2-candle
    P['engulfing']=( dn1&up&(C>=o1_)&(O<=c1_)&(body>b1),  up1&dn&(C<=o1_)&(O>=c1_)&(body>b1), 2)
    P['harami (inside)']=( dn1&up&(C<o1_)&(O>c1_)&(b1>2*body), up1&dn&(C>o1_)&(O<c1_)&(b1>2*body), 2)
    P['piercing / dark cloud']=( dn1&up&(O<c1_)&(C>(o1_+c1_)/2)&(C<o1_), up1&dn&(O>c1_)&(C<(o1_+c1_)/2)&(C>o1_), 2)
    P['tweezer bottom / top']=( dn1&up&(np.abs(L-l1_)<=0.05*r1), up1&dn&(np.abs(H-h1_)<=0.05*r1), 2)
    P["Alex wick + swallow"]=( dn1&(lw1>=2*np.maximum(b1,1))&up&(C>o1_), up1&(uw1>=2*np.maximum(b1,1))&dn&(C<o1_), 2)
    P['outside bar close past range']=( (H>h1_)&(L<l1_)&(C>h1_), (H>h1_)&(L<l1_)&(C<l1_), 2)
    # 3-candle
    small1=b1<0.3*S(rng,1)
    P['morning / evening star']=( dn2&(b2>0.6*S(rng,2))&small1&up&(C>(o2+c2)/2), up2&(b2>0.6*S(rng,2))&small1&dn&(C<(o2+c2)/2), 3)
    P['three soldiers / crows']=( up2&up1&up&(c1_>c2)&(C>c1_)&(b2>0.5*S(rng,2))&(b1>0.5*r1)&(body>0.5*rng), dn2&dn1&dn&(c1_<c2)&(C<c1_)&(b2>0.5*S(rng,2))&(b1>0.5*r1)&(body>0.5*rng), 3)
    P['three inside up / down']=( dn2&up1&(c1_<o2)&(o1_>c2)&up&(C>o2), up2&dn1&(c1_>o2)&(o1_<c2)&dn&(C<o2), 3)
    P['three outside up / down']=( dn2&up1&(c1_>=o2)&(o1_<=c2)&up&(C>c1_), up2&dn1&(c1_<=o2)&(o1_>=c2)&dn&(C<c1_), 3)
    P['sweep low + close back (3 bar)']=( (l1_<np.minimum(l2,L))&up&(C>h1_), (h1_>np.maximum(h2,H))&dn&(C<l1_), 3)
    return P
def evaluate(O,H,L,C,Y,bull,bear,nb):
    n=len(O); idx=np.flatnonzero((bull|bear)); idx=idx[(idx>=3)&(idx<n-9)]
    out={}
    if len(idx)==0: return None
    sd=np.where(bull[idx],1,-1)
    lo=np.min(np.stack([L[idx-k] for k in range(nb)]),0); hi=np.max(np.stack([H[idx-k] for k in range(nb)]),0)
    E=C[idx]; st=np.where(sd==1,lo-0.25,hi+0.25); R=np.abs(E-st); tg=E+2*R*sd
    res=np.full(len(idx),np.nan)
    for j in range(1,9):
        hj=H[idx+j]; lj=L[idx+j]; open_=np.isnan(res)
        stop=open_&(((sd==1)&(lj<=st))|((sd==-1)&(hj>=st)))
        res[stop]=-R[stop]; open_=np.isnan(res)
        tgt=open_&(((sd==1)&(hj>=tg))|((sd==-1)&(lj<=tg)))
        res[tgt]=2*R[tgt]
    left=np.isnan(res); res[left]=(sd*(C[idx+8]-E))[left]; res-=0.5
    f4=sd*(C[idx+4]-E)>0
    for lab,m in (("2020-24",Y[idx]<=2024),("2025",Y[idx]==2025),("2026",Y[idx]==2026)):
        out[lab]=(m.sum(),100*f4[m].mean() if m.sum() else 0,res[m].mean() if m.sum() else 0,res[m].sum())
    return out
ROWS=[]
for tf,nm in ((1,'1m'),(3,'3m'),(5,'5m'),(10,'10m'),(15,'15m'),(30,'30m'),(45,'45m'),(60,'1h'),(120,'2h'),(240,'4h'),(480,'8h'),(720,'12h')):
    O,H,L,C,Y=agg(tf); P=patterns(O,H,L,C)
    for pname,(bu,be,nb) in P.items():
        for side,mask in (('BULL',bu),('BEAR',be)):
            z=np.zeros(len(O),bool)
            r=evaluate(O,H,L,C,Y,mask if side=='BULL' else z, mask if side=='BEAR' else z, nb)
            if r: ROWS.append((nm,pname,side,r))
print(f"{'tf':4s} {'pattern':32s} side | 2020-24: n  way4 pts/trade | 2025: n way4 pts/tr | 2026: n way4 pts/tr | 2026 $ 1 micro")
for tf,p,sd,r in ROWS:
    a,b,c_=r['2020-24'],r['2025'],r['2026']
    flag=' <== works all 3 periods' if a[2]>0 and b[2]>0 and c_[2]>0 and a[0]>=100 else ''
    print(f"{tf:4s} {p:32s} {sd} | {a[0]:6d} {a[1]:3.0f}% {a[2]:+5.1f} | {b[0]:5d} {b[1]:3.0f}% {b[2]:+5.1f} | {c_[0]:5d} {c_[1]:3.0f}% {c_[2]:+5.1f} | ${2*c_[3]:+8,.0f}{flag}")
