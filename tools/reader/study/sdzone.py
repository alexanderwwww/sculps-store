# paulmarcusfx reel (Alex 26 Dec 2026: "automate this ... on the current zone on the current move").
# Method in the reel: 15m trend (BOS) -> wait for price to return to the 15m supply (bearish) / demand (bullish) zone ->
# 1m CHoCH inside the zone -> mark the 5m order block -> enter on the retest of that order block, stop just beyond it, target 5R.
# Here: 15m pivots (3 each side), BOS = 15m close through the last swing; zone = from the swing extreme to the last opposite
# 15m candle before the move (its far side); only the CURRENT zone of the CURRENT move is live.
# 1m pivots (2 each side) for the CHoCH; 5m order block = last opposite 5m candle between the touch and the CHoCH.
# Entry limit at the order block's near edge, stop 1 pt beyond its far edge, targets 2R/3R/5R, flat at 16:00 NY.
# Cost 0.5 pt per round trip. MNQ: 15 micro = $30 per point.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); t=B.t; o,h,l,c=B.o,B.h,B.l,B.c; hr=B.hour; n=len(c); yr=np.array([d.year for d in B.ny_date]) if hasattr(B.ny_date[0],'year') else np.array([int(str(d)[:4]) for d in B.ny_date])
def agg(sec):
    k=t//sec; uk,idx=np.unique(k,return_index=True); end=np.r_[idx[1:],n]
    O=o[idx]; C=c[end-1]; H=np.maximum.reduceat(h,idx); L=np.minimum.reduceat(l,idx)
    return O,H,L,C,idx,end
O15,H15,L15,C15,s15,e15=agg(900); O5,H5,L5,C5,s5,e5=agg(300)
m5=np.searchsorted(s5,np.arange(n),side='right')-1
TG=(2,3,5); P=3
trades=[]
# walk 15m bars; between 15m closes walk the 1m bars of the next 15m bar
SH=None; SL=None; zone=None   # zone: dict(side, top, bot)
n15=len(C15)
for b in range(P*2, n15-1):
    # confirm pivot at b-P with the close of bar b
    j=b-P
    if H15[j]==H15[j-P:j+P+1].max(): SH=(H15[j],j)
    if L15[j]==L15[j-P:j+P+1].min(): SL=(L15[j],j)
    # BOS on bar b close
    if SL and C15[b]<SL[0] and SH and SH[1]<b:
        k=None
        for q in range(b-1,SH[1]-1,-1):
            if C15[q]>O15[q]: k=q; break
        bot=min(O15[k],C15[k]) if k is not None else min(O15[SH[1]],C15[SH[1]])
        if SH[0]-bot>2: zone=dict(side=-1,top=SH[0],bot=bot,state=0)
        SL=None
    elif SH and C15[b]>SH[0] and SL and SL[1]<b:
        k=None
        for q in range(b-1,SL[1]-1,-1):
            if C15[q]<O15[q]: k=q; break
        top=max(O15[k],C15[k]) if k is not None else max(O15[SL[1]],C15[SL[1]])
        if top-SL[0]>2: zone=dict(side=1,top=top,bot=SL[0],state=0)
        SH=None
    if zone is None: continue
    z=zone
    # zone dies on a 15m close beyond its outer edge
    if (z['side']<0 and C15[b]>z['top']) or (z['side']>0 and C15[b]<z['bot']): zone=None; continue
    # walk the 1m bars of the NEXT 15m bar
    for i in range(s15[b+1],e15[b+1]):
        if z['state']==9: break
        s=z['side']
        if z['state']==0:      # waiting for the touch
            if (s<0 and h[i]>=z['bot']) or (s>0 and l[i]<=z['top']): z['state']=1; z['touch']=i; z['piv']=None
            continue
        if z['state']==1:      # inside zone: look for 1m CHoCH
            if (s<0 and h[i]>z['top']) or (s>0 and l[i]<z['bot']): z['state']=9; break   # ran through
            jj=i-2
            if jj-2>=z['touch']:
                if s<0 and l[jj]==l[jj-2:jj+3].min(): z['piv']=l[jj]
                if s>0 and h[jj]==h[jj-2:jj+3].max(): z['piv']=h[jj]
            if z['piv'] is not None and ((s<0 and c[i]<z['piv']) or (s>0 and c[i]>z['piv'])):
                # 5m order block: last opposite closed 5m candle between touch and now
                ob=None
                for q in range(m5[i]-1, m5[z['touch']]-1, -1):
                    if (s<0 and C5[q]>O5[q]) or (s>0 and C5[q]<O5[q]): ob=q; break
                if ob is None: z['state']=9; break
                if s<0: ent=L5[ob]; stp=H5[ob]+1
                else: ent=H5[ob]; stp=L5[ob]-1
                risk=abs(stp-ent)
                if risk<3 or risk>60: z['state']=9; break
                z.update(state=2, ent=ent, stp=stp, risk=risk, ci=i)
            continue
        if z['state']==2:      # waiting for the retest fill (max 120 min)
            ent,stp,rk=z['ent'],z['stp'],z['risk']
            if i-z['ci']>120 or hr[i]>=16 or (s<0 and l[i]<=ent-2*rk) or (s>0 and h[i]>=ent+2*rk): z['state']=9; break
            if (s<0 and h[i]>=ent) or (s>0 and l[i]<=ent):
                # manage the trade from this bar on
                res={}; jdx=i
                while jdx<n:
                    hit_stop=(s<0 and h[jdx]>=stp) or (s>0 and l[jdx]<=stp)
                    for tg in TG:
                        if tg in res: continue
                        if hit_stop: res[tg]=-1.0
                        elif (s<0 and l[jdx]<=ent-tg*rk) or (s>0 and h[jdx]>=ent+tg*rk): res[tg]=float(tg)
                    if len(res)==len(TG): break
                    if hr[jdx]>=16 and jdx>i:
                        for tg in TG:
                            if tg not in res: res[tg]=(c[jdx]-ent)*s/rk
                        break
                    jdx+=1
                trades.append((i,s,rk,res)); z['state']=9
            continue
print("trades",len(trades))
yrs=sorted(set(yr[[x[0] for x in trades]]))
for tg in TG:
    print(f"\nTARGET {tg}R (cost 0.5pt in), 15 micro = $30/pt")
    tot=0
    for Y in yrs:
        T=[x for x in trades if yr[x[0]]==Y]
        r=np.array([x[3][tg]-0.5/x[2] for x in T]); pts=np.array([(x[3][tg])*x[2]-0.5 for x in T])
        eq=np.cumsum(pts)*30; dd=(eq-np.maximum.accumulate(np.r_[0,eq])[1:]).min() if len(eq) else 0
        tot+=pts.sum()*30
        print(f"  {Y}: n{len(T):4d} win {100*(r>0).mean():3.0f}%  {r.sum():+7.1f}R  {pts.sum():+7.0f} pts  ${pts.sum()*30:+9,.0f}  worst run ${dd:+9,.0f}")
    print(f"  ALL: ${tot:+,.0f}")
print("\nmedian risk pts",np.median([x[2] for x in trades]))
