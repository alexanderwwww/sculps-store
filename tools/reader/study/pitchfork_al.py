# Alex 26 Dec 2026: reel DhXO31eN5MU (Pitchfork + CHoCH + retest) applied to Asia/London. Nasdaq 5m, 15 micro.
# LONG day: A = Asia low (18:00-02:00 NY), B = highest high after A until London ends (08:00), C = lowest low after B
# until 08:00 (C above A). Pitchfork: median from A to the middle of B-C, upper line through B, lower through C.
# CHoCH = a 5m candle closes above B (after 08:00, until the cutoff). Then retest: a candle dips into the old-resistance
# zone [B - z*(B-C), B] and closes back above it -> LONG at that close. Stop under the zone. Target = upper line.
# Out at 16:00 NY. SHORT day = the mirror (A = Asia high, B = lowest low after it, C = highest high after B).
# One trade a day (the first that triggers). Cost 0.5 pt. Skip if the stop is more than 66 pts (15 micro = $2,000 day stop).
import sys, itertools; sys.path.insert(0,'lib'); import bars, numpy as np
B_=bars.load('nq','1m'); tod=B_.hour.astype(int)*60+B_.minute.astype(int)
o,h,l,c=[x.astype(float) for x in (B_.o,B_.h,B_.l,B_.c)]; N=len(c)
days,dayid=np.unique(B_.ny_date,return_inverse=True); mins=(tod-18*60)%1440
k5=dayid.astype(np.int64)*1000+mins//5
s=np.r_[0,np.flatnonzero(np.diff(k5))+1]; e=np.r_[s[1:]-1,N-1]
O=o[s]; H=np.maximum.reduceat(h,s); L=np.minimum.reduceat(l,s); C=c[e]; D=dayid[s]; MN=mins[s]  # minutes since 18:00 at bar start
YR=np.array([int(str(d)[:4]) for d in days])
starts=np.r_[0,np.flatnonzero(np.diff(D))+1]; ends=np.r_[starts[1:],len(D)]
def day_trades(z,cut,mode,tgt):
    out=[]
    for a,b in zip(starts,ends):
        mn=MN[a:b]; hh=H[a:b]; ll=L[a:b]; cc=C[a:b]; oo=O[a:b]
        asia=mn<480; lon=(mn>=480)&(mn<840); ny=(mn>=840)&(mn<1320)
        if asia.sum()<50 or lon.sum()<40 or ny.sum()<40: continue
        cands=[]
        for side in (1,-1):
            ia=np.flatnonzero(asia)
            iA=ia[np.argmin(ll[ia])] if side==1 else ia[np.argmax(hh[ia])]
            rng=np.arange(iA+1,np.flatnonzero(lon)[-1]+1)
            if len(rng)<3: continue
            iB=rng[np.argmax(hh[rng])] if side==1 else rng[np.argmin(ll[rng])]
            r2=np.arange(iB+1,np.flatnonzero(lon)[-1]+1)
            if len(r2)<2: continue
            iC=r2[np.argmin(ll[r2])] if side==1 else r2[np.argmax(hh[r2])]
            pA=ll[iA] if side==1 else hh[iA]; pB=hh[iB] if side==1 else ll[iB]; pC=ll[iC] if side==1 else hh[iC]
            if (pC-pA)*side<=0 or (pB-pC)*side<=0: continue
            tM=(iB+iC)/2; pM=(pB+pC)/2; slope=(pM-pA)/(tM-iA) if tM>iA else 0
            upper=lambda t: pB+slope*(t-iB)
            zt=pB; zb=pB-side*z*(pB-pC)
            choch=None; ent=None
            for i in np.flatnonzero(ny):
                if mn[i]>=cut: break
                if choch is None:
                    if (cc[i]-pB)*side>0:
                        choch=i
                        if mode=='choch': ent=i; break
                else:
                    dip=ll[i]<=zt if side==1 else hh[i]>=zt
                    back=(cc[i]-zt)*side>0 and (cc[i]-oo[i])*side>0
                    broke=(cc[i]-zb)*side<0
                    if broke: break
                    if dip and back: ent=i; break
            if ent is None: continue
            stp=zb-side*2 if mode!='choch' else pC-side*2
            cands.append((ent,side,stp,upper,pM,slope,iB))
        if not cands: continue
        ent,side,stp,upper,pM,slope,iB=min(cands,key=lambda x:x[0])
        pe=cc[ent]; risk=(pe-stp)*side
        if risk<2 or risk>66: continue
        res=None
        for j in range(ent+1,len(mn)):
            tp=upper(j) if tgt=='upper' else pe+side*tgt*risk
            if (ll[j]<=stp if side==1 else hh[j]>=stp): res=stp; break
            if (tp-pe)*side>0 and (hh[j]>=tp if side==1 else ll[j]<=tp): res=tp; break
            if mn[j]>=1320-5: res=cc[j]; break
        if res is None: res=cc[-1]
        out.append((YR[D[a]],side*(res-pe)-0.5))
    return out
rows=[]
for z,cut,mode,tgt in itertools.product((0.15,0.3,0.5),(17*60+0-18*60+1440 if False else 1020,1320),('retest','choch'),('upper',1.5,2.0,3.0)):
    if mode=='choch' and z!=0.3: continue
    T=day_trades(z,cut,mode,tgt)
    if len(T)<30: continue
    Y=np.array([t[0] for t in T]); P=np.array([t[1] for t in T])
    rows.append((P[Y<=2024].sum(),P[Y==2025].sum(),P[Y==2026].sum(),z,cut,mode,tgt,len(P),100*(P>0).mean(),
                 [round(30*P[Y==y].sum()) for y in range(2020,2027)], round(30*P.min())))
rows.sort(key=lambda r:-r[0])
print("ranked by 2020-24; $ at 15 micro ($30/pt). cut 1020 = 11:00 NY, 1320 = 16:00 NY")
for r in rows:
    print(f"zone {r[3]} cut {r[4]} {r[5]:6s} tgt {r[6]!s:5} | n{r[7]} win {r[8]:.0f}% | pts 20-24 {r[0]:+.0f} 2025 {r[1]:+.0f} 2026 {r[2]:+.0f} | $/yr {r[9]} | worst ${r[10]}")
