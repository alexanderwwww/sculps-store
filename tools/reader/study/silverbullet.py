# ICT Silver Bullet (Alex 27 Dec 2026). Standard rules:
# Windows (NY time): 03:00-04:00, 10:00-11:00 (the main one), 14:00-15:00.
# Liquidity = the range just before the window (00:00-03:00 / 09:30-10:00 / 13:00-14:00).
# Inside the window: price sweeps that range's high (or low) -> then a fair value gap forms in the OTHER direction (displacement)
# -> limit entry at the near edge of the FVG, stop 1 pt beyond the sweep extreme, target 1R/2R/3R, or flat 60 min after the window.
# FVG on 1m and on 5m bars. One trade per window per day. Cost 0.5 pt. 15 micro = $30/pt.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); t,o,h,l,c=B.t,B.o,B.h,B.l,B.c; hr,mi=B.hour,B.minute; n=len(c)
yr=np.array([int(str(d)[:4]) for d in B.ny_date]); day=B.ny_date
mins=hr.astype(np.int32)*60+mi.astype(np.int32)
WIN={'03-04':(180,240,0),'10-11':(600,660,570),'14-15':(840,900,780)}
# day start index
dstart=np.r_[0,np.where(day[1:]!=day[:-1])[0]+1]; dend=np.r_[dstart[1:],n]
def run(wname,fvgtf):
    w0,w1,pre=WIN[wname]; out=[]
    for a,b in zip(dstart,dend):
        m=mins[a:b]
        pr=np.where((m>=pre)&(m<w0))[0]+a; wi=np.where((m>=w0)&(m<w1))[0]+a
        if len(pr)<10 or len(wi)<30: continue
        rH,rL=h[pr].max(),l[pr].min()
        side=0; ext=None; trade=None
        # build bars for FVG detection inside the window
        step=fvgtf
        for k in range(len(wi)):
            i=wi[k]
            if side==0:
                if h[i]>rH: side=-1; ext=h[i]
                elif l[i]<rL: side=1; ext=l[i]
                continue
            ext=max(ext,h[i]) if side<0 else min(ext,l[i])
            # FVG check at the close of a fvgtf-bar ending at i
            if (mins[i]+1)%step: continue
            j3=i; 
            def bar(endi):
                s=endi-step+1
                if s<wi[0]: return None
                return h[s:endi+1].max(),l[s:endi+1].min()
            b3=bar(j3); b1=bar(j3-2*step)
            if b3 is None or b1 is None: continue
            if side<0 and b3[0]<b1[1]:   # bearish FVG: candle3 high < candle1 low
                ent=b3[0]; stp=ext+1
            elif side>0 and b3[1]>b1[0]: # bullish FVG
                ent=b3[1]; stp=ext-1
            else: continue
            rk=abs(stp-ent)
            if rk<2 or rk>80: break
            trade=(i,ent,stp,rk); break
        if not trade: continue
        i0,ent,stp,rk=trade; s=side; filled=None
        last=np.where((mins[a:b]<w1+60))[0]
        endi=a+last[-1] if len(last) else b-1
        for j in range(i0+1,endi+1):
            if mins[j]>=w1: break          # must fill inside the window
            if (s<0 and h[j]>=ent) or (s>0 and l[j]<=ent): filled=j; break
        if filled is None: continue
        res={}
        for j in range(filled,endi+1):
            hs=(s<0 and h[j]>=stp) or (s>0 and l[j]<=stp)
            for tg in (1,2,3):
                if tg in res: continue
                if hs: res[tg]=-1.0
                elif (s<0 and l[j]<=ent-tg*rk) or (s>0 and h[j]>=ent+tg*rk): res[tg]=float(tg)
            if len(res)==3: break
        for tg in (1,2,3):
            if tg not in res: res[tg]=(c[endi]-ent)*s/rk
        out.append((yr[filled],rk,res))
    return out
for wname in ('10-11','03-04','14-15'):
    for tf in (1,5):
        T=run(wname,tf)
        print(f"\nWINDOW {wname} NY ({'%02d'%((WIN[wname][0]//60+7)%24)}:00 Athens), FVG on {tf}m: {len(T)} trades")
        for tg in (1,2,3):
            row=[]; tot=0
            for Y in range(2020,2027):
                R=[x for x in T if x[0]==Y]
                pts=sum(x[2][tg]*x[1]-0.5 for x in R); tot+=pts
                row.append(f"{Y%100}:{pts*30/1000:+5.1f}k")
            wr=np.mean([x[2][tg]>0 for x in T])*100 if T else 0
            print(f"  {tg}R win {wr:3.0f}% | "+" ".join(row)+f" | ALL ${tot*30:+,.0f}")
