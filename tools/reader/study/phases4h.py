# Same phase finder on 4h candles, so a phase is confirmed hours (not days) after the turn. 10 MNQ, flip on each confirmation.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); c1=B.c.astype(float); h1=B.h.astype(float); l1=B.l.astype(float); o1=B.o.astype(float)
t=B.t if hasattr(B,'t') else None
nd=np.array([str(x)[:10] for x in B.ny_date]); tod=B.hour.astype(int)*60+B.minute.astype(int)
# 4h buckets anchored at 18:00 NY: 18-22, 22-02, 02-06, 06-10, 10-14, 14-17
bk=((tod-1080)%1440)//240
key=np.array([f"{d}{k}" for d,k in zip(nd,bk)]); cut=np.r_[0,np.nonzero(key[1:]!=key[:-1])[0]+1,len(c1)]
O=np.array([o1[a] for a in cut[:-1]]); C=np.array([c1[b-1] for b in cut[1:]]); H=np.array([h1[a:b].max() for a,b in zip(cut[:-1],cut[1:])]); L=np.array([l1[a:b].min() for a,b in zip(cut[:-1],cut[1:])])
Dn=[nd[a] for a in cut[:-1]]
TR=np.maximum(H-L,np.maximum(abs(H-np.r_[C[0],C[:-1]]),abs(L-np.r_[C[0],C[:-1]])))
ATR=np.array([TR[max(0,i-30):i].mean() if i>0 else TR[0] for i in range(len(TR))])
def zig(K):
    ph=[]; d=1; ext=H[0]; exi=0; start=0
    for i in range(1,len(C)):
        if d>0:
            if H[i]>ext: ext,exi=H[i],i
            elif ext-L[i]>=K*ATR[i]: ph.append((start,exi,1,i)); d=-1; start=exi; ext,exi=L[i],i
        else:
            if L[i]<ext: ext,exi=L[i],i
            elif H[i]-ext>=K*ATR[i]: ph.append((start,exi,-1,i)); d=1; start=exi; ext,exi=H[i],i
    return ph
for K in (3,4,5,6,8):
    ph=zig(K); dur=np.array([(e-s)*4/24 for s,e,d,cf in ph]); lag=np.array([(cf-e)*4 for s,e,d,cf in ph])
    mv=np.array([(H[e]-L[s]) if d>0 else (H[s]-L[e]) for s,e,d,cf in ph])
    P=[];Y=[]
    for k in range(len(ph)-1):
        cf=ph[k][3]; nx=ph[k+1][3]; P.append((C[nx]-C[cf])*(-ph[k][2])*20); Y.append(Dn[cf][:4])
    P=np.array(P); Y=np.array(Y)
    print(f"K={K} x ATR(4h): {len(ph)} phases | length median {np.median(dur):.1f} days (25-75% {np.percentile(dur,25):.1f}-{np.percentile(dur,75):.1f}) | size median {np.median(mv):.0f} pts | confirmed {np.median(lag):.0f} h after the turn")
    print(f"   trade it (10 MNQ): total ${P.sum():+,.0f}, {100*(P>0).mean():.0f}% green | "+" ".join(f"{y[2:]}:{P[Y==y].sum()/1000:+.0f}k" for y in sorted(set(Y))))
