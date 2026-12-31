# FILTERS family: 48 variants on base noise system run(30,1.0,True,600). Walk-forward selection.
import sys,itertools,datetime,numpy as np
exec(open('noise_opt.py').read().split("res=[]")[0])
dl=list(days.keys()); dc=np.array([C[days[d][959]] for d in dl]); pos_of={d:k for k,d in enumerate(dl)}
ret=np.r_[np.nan, dc[1:]/dc[:-1]-1]
sig14=np.array([np.std(ret[k-14:k]) if k>=15 else np.nan for k in range(len(dl))])  # uses returns up to yesterday
def trend(d,n):  # +1 up, -1 down, using closes before today
    k=pos_of[d]
    if k<n: return 0
    s=dc[k-n:k].mean(); return 1 if dc[k-1]>s else -1
def volrank(d):  # percentile of today's (yesterday-known) sigma vs last 250 days
    k=pos_of[d]; h=sig14[max(15,k-250):k]
    if len(h)<60: return 0.5
    return (h<sig14[k]).mean()
def runf(tr,vol,wk,maxe,step=30,mult=1.0,vw=True,start=600):
    out=[]
    for d,(mm,idx,cv,o,pc,sig) in pre.items():
        wd=datetime.date.fromisoformat(d).weekday()
        if wk and wd in (0,4): continue
        if vol:
            r=volrank(d)
            if vol=='top' and r>=0.8: continue
            if vol=='bot' and r<0.2: continue
        t=trend(d,tr) if tr else 0
        pos=0;e=None;mae=0.0;last=None;ne=0
        for T in list(range(start,960,step))+[960]:
            bi=T-1
            if bi not in mm or (bi not in sig and T!=960): continue
            j=mm[bi];p=C[j];pi=idx.index(j)
            s=sig.get(bi,0)*mult
            UB,LB=max(o,pc)*(1+s),min(o,pc)*(1-s);v=cv[pi]
            up=max(UB,v) if vw else UB; dn=min(LB,v) if vw else LB
            if pos:
                seg=idx[last+1:pi+1]
                if seg: mae=max(mae,(e-L[seg].min()) if pos>0 else (H[seg].max()-e))
            ex=T==960 or (pos>0 and p<up) or (pos<0 and p>dn)
            if pos and ex: out.append((d,(p-e)*pos-COST,max(mae,0)));pos=0
            if T==960: break
            if not pos and (maxe is None or ne<maxe):
                if p>up and (not tr or t>0): pos=1
                elif p<dn and (not tr or t<0): pos=-1
                if pos: e=p;mae=0.0;ne+=1
            last=pi
    return out
def daily(rows,lo='0',hi='9'):
    dp={}
    for d,p,m in rows:
        if lo<=d<hi: dp[d]=dp.get(d,0)+p
    return dp
def tdd(dp):
    eq=pk=dd=0
    for d in sorted(dp): eq+=dp[d]; pk=max(pk,eq); dd=min(dd,eq-pk)
    return eq,dd
V=[]
for tr,vol,wk,maxe in itertools.product((0,20,50,100),(None,'top','bot'),(False,True),(1,None)):
    r=runf(tr,vol,wk,maxe); V.append(((tr,vol,wk,maxe),r))
base=run(30,1.0,True,600)
def name(k): tr,vol,wk,maxe=k; return f"sma{tr or '-'} vol{vol or '-'} {'noMonFri' if wk else 'allDays'} max{maxe or 'unl'}"
for k,r in [(('BASE',),base)]+V:
    dp=daily(r); tot,dd=tdd(dp); y={}
    for d,p in dp.items(): y[d[:4]]=y.get(d[:4],0)+p
    nm='BASE' if k==('BASE',) else name(k)
    print(f"{nm:38s} tot {tot:+6.0f} DD {dd:6.0f} worst {min(dp.values()):5.0f} ratio {tot/abs(dd):5.2f} n{len(r)} | "+" ".join(f"{a[2:]}:{b:+.0f}" for a,b in sorted(y.items())))
print("WALK-FORWARD")
wins={};wf=0;wb=0
for Y in range(2022,2027):
    best=max(V,key=lambda x:(lambda t:t[0]/abs(t[1]) if t[1] else -9)(tdd(daily(x[1],hi=f'{Y}'))))
    yv=sum(daily(best[1],f'{Y}',f'{Y+1}').values()); bv=sum(daily(base,f'{Y}',f'{Y+1}').values())
    ydd=tdd(daily(best[1],f'{Y}',f'{Y+1}'))[1]; bdd=tdd(daily(base,f'{Y}',f'{Y+1}'))[1]
    wf+=yv;wb+=bv;wins[best[0]]=wins.get(best[0],0)+1
    print(f"{Y}: pick {name(best[0])} -> {yv:+.0f} (yrDD {ydd:.0f}) | base {bv:+.0f} (yrDD {bdd:.0f})")
print(f"WF total {wf:+.0f} vs base {wb:+.0f}")
top=max(wins,key=wins.get); print("most often:",name(top),wins[top])
import pickle; pickle.dump({name(k):r for k,r in V},open('filt_rows.pkl','wb'))
