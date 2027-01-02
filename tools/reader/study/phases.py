# Alex 2 Jan 2027: Nasdaq moves in phases (bull/bear, 1 day to a week or more, not small). Find them, box them, learn them, then a live
# monitor. Phase = zigzag swing on daily candles: a phase ends when price reverses K x ATR(20 daily) from the phase extreme.
# Live view: the phase is only CONFIRMED when that reversal happens, so report the lag and what trading confirmed phases makes.
import sys, numpy as np, json
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); nd=np.array([str(x)[:10] for x in B.ny_date])
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
D=[nd[a] for a in first]; O=np.array([o[a] for a in first]); H=np.array([h[a:b].max() for a,b in zip(first,last)])
L=np.array([l[a:b].min() for a,b in zip(first,last)]); C=np.array([c[b-1] for b in last])
TR=np.maximum(H-L,np.maximum(abs(H-np.r_[C[0],C[:-1]]),abs(L-np.r_[C[0],C[:-1]])))
ATR=np.array([TR[max(0,i-20):i].mean() if i>0 else TR[0] for i in range(len(TR))])
def zig(K):
    ph=[]; d=1 if C[5]>C[0] else -1; ext=H[0] if d>0 else L[0]; exi=0; start=0
    for i in range(1,len(C)):
        if d>0:
            if H[i]>ext: ext,exi=H[i],i
            elif ext-L[i]>=K*ATR[i]: ph.append((start,exi,1,i)); d=-1; start=exi; ext,exi=L[i],i
        else:
            if L[i]<ext: ext,exi=L[i],i
            elif H[i]-ext>=K*ATR[i]: ph.append((start,exi,-1,i)); d=1; start=exi; ext,exi=H[i],i
    return ph  # (start_idx, end_idx, dir, confirm_idx)
for K in (2.0,3.0,4.0):
    ph=zig(K)
    dur=np.array([e-s for s,e,d,cf in ph]); mv=np.array([(H[e]-L[s]) if d>0 else (H[s]-L[e]) for s,e,d,cf in ph])
    lag=np.array([cf-e for s,e,d,cf in ph])
    up=np.array([d>0 for s,e,d,cf in ph])
    # live trading: flip at each confirmation close, hold until the next confirmation; 1 NQ-equivalent = 10 MNQ
    pnl=[]
    for k in range(len(ph)-1):
        s,e,d,cf=ph[k]; nxt=ph[k+1][3]; newdir=-d
        pnl.append((D[cf],(C[nxt]-C[cf])*newdir*20))
    P=np.array([p for _,p in pnl]); Y=np.array([x[:4] for x,_ in pnl])
    print(f"== K={K} x ATR: {len(ph)} phases in {len(C)} days | length median {np.median(dur):.0f} days (up {np.median(dur[up]):.0f}, down {np.median(dur[~up]):.0f}), 25-75%: {np.percentile(dur,25):.0f}-{np.percentile(dur,75):.0f}, longest {dur.max()}")
    print(f"   size median {np.median(mv):.0f} pts (up {np.median(mv[up]):.0f}, down {np.median(mv[~up]):.0f}) | confirmed live after the real turn: median {np.median(lag):.0f} days late")
    print(f"   trade confirmed phases (10 MNQ, flip on each confirmation): total ${P.sum():+,.0f}, {100*(P>0).mean():.0f}% phases green | "+" ".join(f"{y[2:]}:{P[Y==y].sum()/1000:+.0f}k" for y in sorted(set(Y))))
    if K==3.0: json.dump(dict(D=D,O=O.tolist(),H=H.tolist(),L=L.tolist(),C=C.tolist(),ph=[list(map(int,p)) for p in ph]),open('phases3.json','w'))
