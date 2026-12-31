# Liquidity-only system for the eval sim (Alex 31 Dec: "no liquidation only" = liquidity only):
# A) NY->Asia burn (alexplan setup 1): NY high/low burned after the close, 1m swallow back, stop beyond the burn, ride to 02:00 NY.
# B) London burns Asia high/low, 1m close back inside -> enter against the burn, stop = a 15m close beyond entry, exit 16:00 NY.
# Output per trade: date, pnl_pts (per 1 contract, after 0.5 pt cost), mae_pts.
import sys, csv, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m')
o=B.o.astype(float); h=B.h.astype(float); l=B.l.astype(float); c=B.c.astype(float); tod=B.hour.astype(int)*60+B.minute.astype(int)
dates,di=np.unique(B.ny_date,return_inverse=True); n=len(c)
def sma(x,k):
    s=np.cumsum(np.r_[0,x]); r=np.full(len(x),np.nan); r[k-1:]=(s[k:]-s[:-k])/k; return r
bd=abs(c-o); ab=sma(bd,20); top=np.maximum(o,c); bot=np.minimum(o,c)
def swal1(q,s): return (s==1 and c[q]>o[q] and bd[q]>=1.5*ab[q] and c[q]>top[q-3:q].max()) or (s==-1 and c[q]<o[q] and bd[q]>=1.5*ab[q] and c[q]<bot[q-3:q].min())
first=np.r_[0,np.nonzero(np.diff(di))[0]+1]; last=np.r_[first[1:]-1,n-1]
q15=(tod%15==14)
rows=[]
for k in range(1,len(dates)):
    a,b=first[k],last[k]; pm=np.arange(first[k-1],last[k-1]+1); nym=pm[(tod[pm]>=570)&(tod[pm]<960)]
    dm=np.arange(a,b+1)
    if len(nym):
        NYH=h[nym].max(); NYL=l[nym].min()
        w=np.r_[pm[(tod[pm]>=960)&(tod[pm]<1020)], dm[(tod[dm]>=1080)|(tod[dm]<120)]]
        i=0; done=False
        while i<len(w) and not done:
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
            st=ext-0.25*s; mae=0; out=None
            for q in w[ii+1:]:
                adv=(l[q]-c[j]) if s==1 else (c[j]-h[q]); mae=min(mae,adv)
                if (s==1 and l[q]<=st) or (s==-1 and h[q]>=st): out=st; break
            if out is None: out=c[w[-1]]
            rows.append((str(dates[k]),(out-c[j])*s-0.5,mae,'A')); done=True
    # B) London burns Asia
    A_=dm[(tod[dm]>=1080)|(tod[dm]<120)]; L=dm[(tod[dm]>=120)&(tod[dm]<480)]; X=dm[(tod[dm]>=959)&(tod[dm]<=960)]
    if len(A_)<300 or len(L)<300 or not len(X): continue
    aH,aL=h[A_].max(),l[A_].min(); x1=X[-1]; burn=None
    for i in L:
        if h[i]>aH: burn=(i,-1,aH); break
        if l[i]<aL: burn=(i,1,aL); break
    if burn is None: continue
    i0,s,lv=burn; e=None
    for i in L[L>=i0]:
        if (s==-1 and c[i]<aH) or (s==1 and c[i]>aL): e=i; break
    if e is None: continue
    ep=c[e]; mae=0; out=None
    for j in range(e+1,x1+1):
        adv=(l[j]-ep) if s==1 else (ep-h[j]); mae=min(mae,adv)
        if q15[j] and ((s==-1 and c[j]>ep) or (s==1 and c[j]<ep)): out=c[j]; break
    if out is None: out=c[x1]
    rows.append((str(dates[k]),(out-ep)*s-0.5,mae,'B'))
for tag,fn in (('A','trades_liqA.csv'),('B','trades_liqB.csv'),('AB','trades_liqAB.csv')):
    with open('/tmp/claude-0/s/243845055370/scratchpad/evalteam/'+fn,'w',newline='') as f:
        wr=csv.writer(f); wr.writerow(['date','pnl_pts','mae_pts'])
        for d,p,m,t in rows:
            if t in tag: wr.writerow([d,round(p,2),round(m,2)])
    P=np.array([p for d,p,m,t in rows if t in tag]); Y=np.array([d[:4] for d,p,m,t in rows if t in tag])
    print(tag,len(P),'win',round(100*(P>0).mean()),'pts',round(P.sum()),' '.join(f"{y}:{P[Y==y].sum():+.0f}" for y in sorted(set(Y))))
