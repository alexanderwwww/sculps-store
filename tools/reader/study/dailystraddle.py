# Alex: straddle EVERY day to pass an eval. Same rules as the CPI version: stops +-30 from the close of the bar before T,
# 10 MNQ = 3/3/4 at 40/80/120, stop 60, stop to entry after TP1, 5 pt slip, flat 61 min later. T = 08:29 and 09:29 NY.
import sys, numpy as np, csv
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
def trade(i0,SLIP=5,Q=(3,3,4),T=(40,80,120),SL=60,OFF=30):
    ref=c[i0]; up,dn=ref+OFF,ref-OFF; end=min(i0+62,len(c)); side=0; j=i0+1
    while j<end:
        hu=h[j]>=up; hd=l[j]<=dn
        if hu and hd: return -(SL+SLIP+0.5)*10*2,-(SL+SLIP)
        if hu: side=1; ent=up+SLIP; break
        if hd: side=-1; ent=dn-SLIP; break
        j+=1
    if side==0: return 0.0,0.0
    left=list(zip(T,Q)); st=ent-side*SL; pnl=0.0; mae=0.0
    for q in range(j,end):
        mae=min(mae,((l[q]-ent) if side==1 else (ent-h[q])))
        if (l[q]<=st) if side==1 else (h[q]>=st): pnl+=sum(n for _,n in left)*((st-ent)*side); left=[]; break
        for tp,n in list(left):
            if q>j and ((h[q]>=ent+side*tp) if side==1 else (l[q]<=ent+side*tp)):
                pnl+=n*tp; left.remove((tp,n))
                if tp==T[0]: st=ent
        if not left: break
    if left: pnl+=sum(n for _,n in left)*((c[end-1]-ent)*side)
    return (pnl-0.5*10)*2, mae
for T0,lab in ((509,'08:29 NY (15:29 Athens)'),(569,'09:29 NY (16:29 Athens, the open)')):
    rows=[]
    for a,b in zip(first,last):
        k=np.where(tod[a:b]==T0)[0]
        if len(k): p,mae=trade(a+k[0]); rows.append((nd[a],p,mae))
    P=np.array([r[1] for r in rows]); Y=np.array([r[0][:4] for r in rows])
    print(f"== straddle every day at {lab}: {len(P)} days, win {100*(P>0).mean():.0f}%, total ${P.sum():+,.0f}, avg ${P.mean():+.0f}/day")
    print("   by year: "+"  ".join(f"{y}: ${P[Y==y].sum():+,.0f}" for y in sorted(set(Y))))
    with open(f'/tmp/claude-0/s/243845055370/scratchpad/evalteam/trades_straddle_{T0}.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow(['date','pnl_pts','mae_pts'])
        for d,p,mae in rows: w.writerow([d,round(p/20,3),round(mae,2)])   # pnl in pts per 1 MNQ-equivalent of the 10-lot package /10
