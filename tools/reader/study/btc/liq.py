# BTC liquidity-only system (Alex 26 Dec 2026): "only liquidity. Liquidity forms, put the sell there or the buy, then the next target."
# Liquidity = untouched swing highs (buy stops above) and swing lows (sell stops below): a pivot with P bars each side, not yet traded through.
# A) LIMIT: rest a SELL at the nearest untouched swing high above price / a BUY at the nearest untouched swing low below.
#    Stop = beyond the level by k*ATR. Target = the next untouched liquidity on the other side (nearest opposite pool).
# B) SWEEP: wait for a candle to trade through the level and CLOSE back on the other side, then enter; stop beyond the sweep wick, same target.
# $100 risk per trade, 0.10% round-trip cost (limit entry still pays taker on the stop), pick on 2025, judge 2026.
import json, numpy as np, datetime as dt, sys
a=np.array(json.load(open(sys.argv[1])),dtype=float); COST=0.001
def bars(sec):
    k=(a[:,0]//sec).astype(np.int64); uk,idx=np.unique(k,return_index=True)
    o=a[idx,1]; c=np.r_[a[idx[1:]-1,4],a[-1,4]]; h=np.maximum.reduceat(a[:,2],idx); l=np.minimum.reduceat(a[:,3],idx)
    t=uk*sec; y=np.array([dt.datetime.fromtimestamp(int(x),dt.UTC).year for x in t]); return o,h,l,c,t,y
def ema(x,p):
    e=np.empty_like(x); al=2/(p+1); e[0]=x[0]
    for i in range(1,len(x)): e[i]=al*x[i]+(1-al)*e[i-1]
    return e
rows=[]
for tfn,sec in (("15m",900),("1h",3600),("4h",14400)):
    o,h,l,c,t,y=bars(sec); n=len(c)
    tr=np.maximum(h-l,np.maximum(abs(h-np.r_[c[0],c[:-1]]),abs(l-np.r_[c[0],c[:-1]]))); atr=ema(tr,14)
    for P in (3,5,10):
        for mode in ("limit","sweep"):
            for kst in (0.25,0.5,1.0):
                for minR in (1.0,1.5,2.0):
                    hi=[];lo=[]   # live pools: [price, born_index]
                    out=[]; pos=None
                    for i in range(2*P,n):
                        # confirm pivot at i-P
                        j=i-P
                        if h[j]==h[j-P:j+P+1].max(): hi.append(h[j])
                        if l[j]==l[j-P:j+P+1].min(): lo.append(l[j])
                        if pos:
                            s,e,st,tg,ei,sd=pos
                            if (s>0 and l[i]<=st) or (s<0 and h[i]>=st): out.append((ei,(st-e)*s/sd-COST*e/sd)); pos=None
                            elif (s>0 and h[i]>=tg) or (s<0 and l[i]<=tg): out.append((ei,(tg-e)*s/sd-COST*e/sd)); pos=None
                        # pools touched this bar
                        tH=[p for p in hi if h[i]>=p]; tL=[p for p in lo if l[i]<=p]
                        hi=[p for p in hi if h[i]<p]; lo=[p for p in lo if l[i]>p]
                        if pos or i+1>=n: continue
                        cand=None
                        if mode=="limit":
                            # filled at the level when the bar reaches it (nearest pool), only if only one side touched
                            if tH and not tL:
                                lv=min(tH); st=lv+kst*atr[i]; tg=max(lo) if lo else None
                                if tg and c[i]<st and h[i]<st: cand=(-1,lv,st,tg)
                                elif tg and h[i]>=st: out.append((i,-1-COST*lv/(st-lv)))
                            elif tL and not tH:
                                lv=max(tL); st=lv-kst*atr[i]; tg=min(hi) if hi else None
                                if tg and l[i]>st: cand=(1,lv,st,tg)
                                elif tg and l[i]<=st: out.append((i,-1-COST*lv/(lv-st)))
                        else:
                            if tH and c[i]<min(tH) and not tL:
                                st=h[i]+kst*atr[i]; tg=max(lo) if lo else None
                                if tg: cand=(-1,o[i+1],st,tg)
                            elif tL and c[i]>max(tL) and not tH:
                                st=l[i]-kst*atr[i]; tg=min(hi) if hi else None
                                if tg: cand=(1,o[i+1],st,tg)
                        if cand:
                            s,e,st,tg=cand; sd=abs(e-st)
                            if sd<=0 or (tg-e)*s<minR*sd: continue
                            pos=(s,e,st,tg,i,sd)
                    r=np.array([x[1] for x in out]); yy=y[[x[0] for x in out]] if out else np.array([])
                    row=[tfn,P,mode,kst,minR]
                    for Y in (2025,2026):
                        m=r[yy==Y] if len(r) else r
                        eq=np.cumsum(m)*100 if len(m) else np.array([0])
                        row+=[len(m),(100*(m>0).mean() if len(m) else 0),m.sum()*100 if len(m) else 0,(eq-np.maximum.accumulate(np.r_[0,eq])[1:]).min() if len(m) else 0]
                    rows.append(row)
rows=[r for r in rows if r[5]>=20]
rows.sort(key=lambda r:-r[7])
print("picked on 2025 -> 2026 unseen. $100 risk per trade, costs in")
for r in rows[:15]: print(f"{r[0]:3s} pivot{r[1]:2d} {r[2]:5s} stop+{r[3]}ATR minR{r[4]} | 2025 n{r[5]:4d} {r[6]:3.0f}% ${r[7]:+6.0f} dd{r[8]:+6.0f} | 2026 n{r[9]:4d} {r[10]:3.0f}% ${r[11]:+6.0f} dd{r[12]:+6.0f}")
b=[r for r in rows if r[7]>0 and r[11]>0]
print("positive both years:",len(b),"of",len(rows))
for r in sorted(b,key=lambda r:-min(r[7],r[11]))[:10]: print(f"  {r[0]:3s} pivot{r[1]:2d} {r[2]:5s} stop+{r[3]}ATR minR{r[4]} | 2025 n{r[5]:4d} {r[6]:3.0f}% ${r[7]:+6.0f} dd{r[8]:+6.0f} | 2026 n{r[9]:4d} {r[10]:3.0f}% ${r[11]:+6.0f} dd{r[12]:+6.0f}")
