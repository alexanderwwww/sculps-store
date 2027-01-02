# Alex's 1-hour pattern (his two screenshots, 26 Dec 2026):
# BULLISH: candle A red with a LONG LOWER WICK (burned the lows and got rejected), then candle B GREEN that closes above A's open
#          (swallows A's body). BEARISH = mirror: A green with a LONG UPPER WICK, then B RED closing below A's open.
# Does price keep going B's way? Nasdaq 1h, futures hours. Forward move after B's close, and a trade: enter B close,
# stop just past A's wick (+2 pts), exit after N hours or at 2R. MNQ $2/pt/micro, cost 0.5 pt. 2026 + 2025.
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); T=B.t.astype(np.int64)
k=T//3600; s=np.r_[0,np.flatnonzero(np.diff(k))+1]; e=np.r_[s[1:]-1,len(k)-1]
O=B.o[s].astype(float); C=B.c[e].astype(float); H=np.maximum.reduceat(B.h,s).astype(float); L=np.minimum.reduceat(B.l,s).astype(float)
YR=np.array([dt.datetime.utcfromtimestamp(int(T[i])).year for i in s]); n=len(O)
body=np.abs(C-O); low_w=np.minimum(O,C)-L; up_w=H-np.maximum(O,C)
def sig(wk,strong):
    bull=np.zeros(n,bool); bear=np.zeros(n,bool)
    a=np.arange(n-1); b=a+1
    bull[b]=(C[a]<O[a])&(low_w[a]>=wk*np.maximum(body[a],1))&(C[b]>O[b])&((C[b]>H[a]) if strong else (C[b]>O[a]))
    bear[b]=(C[a]>O[a])&(up_w[a]>=wk*np.maximum(body[a],1))&(C[b]<O[b])&((C[b]<L[a]) if strong else (C[b]<O[a]))
    return bull,bear
def stats(bull,bear,yr):
    idx=np.flatnonzero((bull|bear)&(YR==yr)); idx=idx[idx<n-25]
    side=np.where(bull[idx],1,-1)
    fw={hh:side*(C[idx+hh]-C[idx]) for hh in (1,4,8,24)}
    # trade: stop past A's wick, target 2R, max 8h
    P=[]
    for i,sd in zip(idx,side):
        E=C[i]; st=(L[i-1]-2) if sd==1 else (H[i-1]+2); R=abs(E-st); tg=E+2*R*sd; res=None
        for j in range(i+1,min(i+9,n)):
            if (sd==1 and L[j]<=st) or (sd==-1 and H[j]>=st): res=-R; break
            if (sd==1 and H[j]>=tg) or (sd==-1 and L[j]<=tg): res=2*R; break
        P.append((res if res is not None else sd*(C[min(i+8,n-1)]-E))-0.5)
    P=np.array(P)
    return len(idx),{hh:(100*(v>0).mean(),v.mean()) for hh,v in fw.items()},P
print("pattern                                   year |  n  | goes B's way after 1h / 4h / 8h / 24h            | trade stop past wick, 2R, max 8h (1 micro)")
for wk in (1.0,2.0):
    for strong in (False,True):
        bu,be=sig(wk,strong)
        for yr in (2026,2025):
            m,f,P=stats(bu,be,yr)
            print(f"wick>={wk}x body, B closes past A {'HIGH/LOW' if strong else 'open    '}  {yr} | {m:4d} | "+" ".join(f"{f[hh][0]:3.0f}% {f[hh][1]:+5.1f}pt" for hh in (1,4,8,24))+f" | win {100*(P>0).mean():3.0f}% ${2*P.sum():+8,.0f} avg ${2*P.mean():+.0f}")
# baseline: any hour, direction of that hour's candle
idx=np.flatnonzero(YR==2026); idx=idx[idx<n-25]; sd=np.sign(C[idx]-O[idx])
print("baseline 2026: any 1h candle, follow its color: 4h "+f"{100*(sd*(C[idx+4]-C[idx])>0).mean():.0f}%  8h {100*(sd*(C[idx+8]-C[idx])>0).mean():.0f}%")
