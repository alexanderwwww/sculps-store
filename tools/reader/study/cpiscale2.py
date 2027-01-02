# CPI straddle with scale-out: 10 MNQ total: 3 out at TP1, 3 out at TP2, 4 out at TP3 (final). Stop 60 from entry on what is left
# (option: move stop to breakeven after TP1). Entry stop +-30 from 08:29 close, 5 pt slippage, 0.5 pt cost per contract, flat 09:30.
# Worst case inside a 1m bar: stop before targets.
import sys, numpy as np
exec(open('cpistraddle.py').read().split("def run")[0])
def scale(TP1,TP2,TP3,SL=60,SLIP=5,BE=False,Q=(3,3,4)):
    out=[]
    for d,m in idx.items():
        t=tod[m]; k=np.where(t==509)[0]
        if not len(k): continue
        i0=m[k[0]]-1; ref=c[i0]; up,dn=ref+30,ref-30; end=i0+62; side=0; j=i0+1
        while j<end:
            hu=h[j]>=up; hd=l[j]<=dn
            if hu and hd: side=9; break
            if hu: side=1; ent=up+SLIP; break
            if hd: side=-1; ent=dn-SLIP; break
            j+=1
        if side==0: out.append((d,0.0)); continue
        if side==9: out.append((d,-(SL+SLIP+0.5)*10*2)); continue
        tgts=[(TP1,Q[0]),(TP2,Q[1]),(TP3,Q[2])]; left=list(tgts); st=ent-side*SL; pnl=0.0
        for q in range(j,end):
            hitS=(l[q]<=st) if side==1 else (h[q]>=st)
            if hitS:
                pnl+=sum(n for _,n in left)*((st-ent)*side); left=[]; break
            for tp,n in list(left):
                if (h[q]>=ent+side*tp) if side==1 else (l[q]<=ent+side*tp):
                    if q==j: continue
                    pnl+=n*tp; left.remove((tp,n))
                    if BE and tp==TP1: st=ent
            if not left: break
        if left: pnl+=sum(n for _,n in left)*((c[end-1]-ent)*side)
        out.append((d,(pnl-0.5*10)*2))   # $ at MNQ $2/pt
    return out
print("10 MNQ = 3/3/4, stop 60, 5-pt slippage, $ per CPI")
for TP1,TP2 in ((20,60),(30,60),(40,80),(30,90)):
    for BE in (False,True):
        r=scale(TP1,TP2,120,BE=BE); P=np.array([x[1] for x in r]); Y=np.array([x[0][:4] for x in r])
        print(f"TP {TP1}/{TP2}/120 {'BE after TP1' if BE else 'no BE      '}: win {100*(P>0).mean():.0f}% total ${P.sum():+,.0f} avg ${P.mean():+.0f} worst ${P.min():+,.0f} best ${P.max():+,.0f} | "+" ".join(f"{y}:{P[Y==y].sum():+,.0f}" for y in sorted(set(Y))))
r=scale(120,120,120); P=np.array([x[1] for x in r]); print(f"reference all 10 at 120: total ${P.sum():+,.0f}")
