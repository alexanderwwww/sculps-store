# dexfy reel: CPI straddle. At 08:29 NY close place buy stop +30 and sell stop -30 on NQ; first fill cancels the other;
# take profit TP pts; stop loss SL pts from entry; flat by 09:30 if neither. 1m bars: if TP and SL touch in the same bar -> count SL
# (worst case); if both entry stops touch in the 08:30 bar -> worst case: filled on the wrong side and stopped (loss SL).
# Slippage SLIP pts on the stop entry (news fills slip), 0.5 pt cost.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
D=[l.strip() for l in open('cpi_dates.txt') if l.strip()]
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
idx={}
for d in D:
    m=np.where(nd==d)[0]
    if len(m): idx[d]=m
def run(off,TP,SL,SLIP):
    res=[]
    for d,m in idx.items():
        t=tod[m]; k=np.where(t==509)[0]
        if not len(k): continue
        i0=m[k[0]]; ref=c[i0]; up=ref+off; dn=ref-off; side=0; ent=None; j=i0+1; end=i0+62
        while j<end and side==0:
            hu=h[j]>=up; hd=l[j]<=dn
            if hu and hd: res.append((d,-SL-SLIP-0.5)); side=9; break
            if hu: side=1; ent=up+SLIP
            elif hd: side=-1; ent=dn-SLIP
            j+=1
        if side in (0,9):
            if side==0: res.append((d,0.0))
            continue
        tp=ent+side*TP; sl=ent-side*SL; out=None
        # same entry bar: check against rest of the bar conservatively
        for q in range(j-1,end):
            hitS=(l[q]<=sl) if side==1 else (h[q]>=sl)
            hitT=(h[q]>=tp) if side==1 else (l[q]<=tp)
            if hitS: out=-SL; break
            if hitT and q>j-1: out=TP; break
        if out is None: out=(c[end-1]-ent)*side
        res.append((d,out-0.5))
    return res
print('CPI days with data:',len(idx))
for off in (30,):
  for TP,SL in ((30,30),(60,30),(120,30),(60,60),(120,60)):
    for SLIP in (0,5):
        r=run(off,TP,SL,SLIP); P=np.array([x[1] for x in r]); Y=np.array([x[0][:4] for x in r])
        print(f"stop+-{off} TP{TP} SL{SL} slip{SLIP}: n{len(P)} win {100*(P>0).mean():.0f}% total {P.sum():+.0f} pts = ${20*P.sum():+,.0f}/NQ | "+" ".join(f"{y}:{P[Y==y].sum():+.0f}" for y in sorted(set(Y))))
