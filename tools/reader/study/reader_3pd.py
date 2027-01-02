# Alex: "only take 3 trades per day, 15 micro". Same signals as reader_trades.py (A London burn, B NY strength,
# C gap touch with 2x stop), first 3 signals of each day in time order, one position at a time, 15 MNQ = $30/pt,
# 0.5 pt cost, and rule 42: the day stops at -$2,000 (closed trades).
import sys, numpy as np
exec(open('reader_trades.py').read().split('# A\n')[0])
PV=30
def signals():
    S=[]
    for k in range(len(dates)):
        if not np.isnan(aH[k]+lH[k]) and lL[k]<aL[k] and lH[k]<=aH[k] and lC[k]>aL[k]:
            ii=first(k,9*60+30)
            if len(ii): i=ii[0]; st=min(lL[k],l[i])-0.25; S.append((i,'A',1,st,c[i]+2*(c[i]-st),16*60-5,None))
        if not np.isnan(lO[k]+fH[k]) and lC[k]>lO[k]:
            ii=first(k,10*60+30)
            if len(ii) and c[ii[0]]>fH[k]: S.append((ii[0],'B',1,fL[k],None,16*60-5,None))
    for i in range(2,n-6):
        if np.isnan(atr[i]): continue
        if l[i]>h[i-2] and l[i]-h[i-2]>=0.2*atr[i]: side=-1; tg=l[i]
        elif h[i]<l[i-2] and l[i-2]-h[i]>=0.2*atr[i]: side=1; tg=h[i]
        else: continue
        d=abs(c[i]-tg)
        if d>=1.0: S.append((i,'C',side,c[i]-side*2*d,tg,24*60,5))
    S.sort(); return S
def sim(S, kinds, nyonly=False):
    day={}; busy=-1; T=[]
    for i,kd,side,st,tg,lt,mb in S:
        if kd not in kinds or i<=busy: continue
        if nyonly and not (9*60+30<=tod[i]<16*60): continue
        k=di[i]; dct=day.setdefault(k,[0,0.0])
        if dct[0]>=3 or dct[1]<=-2000: continue
        r,j=run(i,side,st,tg,last_tod=lt,maxbars=mb); busy=j
        usd=r*PV; dct[0]+=1; dct[1]+=usd; T.append((yr[i],k,kd,usd))
    return T
def rep(name,T):
    if not T: print(name,'none'); return
    u=np.array([x[3] for x in T]); y=np.array([x[0] for x in T])
    D={}
    for x in T: D[x[1]]=D.get(x[1],0)+x[3]
    dv=np.array(list(D.values())); eq=np.cumsum(u); dd=(eq-np.maximum.accumulate(eq)).min()
    print(f"{name}\n   {len(u)} trades on {len(D)} days, win {100*(u>0).mean():.0f}%, total ${u.sum():+,.0f}, per trading day ${u.sum()/len(D):+,.0f}, worst day ${dv.min():+,.0f}, best day ${dv.max():+,.0f}, biggest drop ${dd:+,.0f}")
    for Y in sorted(set(y)):
        q=u[y==Y]; nd=len({x[1] for x in T if x[0]==Y}); print(f"   {Y}: {len(q):4} trades  win {100*(q>0).mean():3.0f}%  ${q.sum():+9,.0f}  (${q.sum()/max(nd,1):+,.0f}/day)")
S=signals()
#rep("A + B + C, first 3 per day, 15 micro, -$2,000 day stop",sim(S,{'A','B','C'}))
#rep("A + B + C, New York hours only",sim(S,{'A','B','C'},nyonly=True))
rep("A + B only (no gap trades)",sim(S,{'A','B'}))
rep("A only",sim(S,{'A'}))
# risk cap: skip a trade whose stop costs more than $2,000 at 15 micro (> 66.67 pts incl. cost)
def sim_cap(S,kinds):
    day={}; busy=-1; T=[]
    for i,kd,side,st,tg,lt,mb in S:
        if kd not in kinds or i<=busy: continue
        if (abs(c[i]-st)+0.5)*PV>2000: continue
        k=di[i]; dct=day.setdefault(k,[0,0.0])
        if dct[0]>=3 or dct[1]<=-2000: continue
        r,j=run(i,side,st,tg,last_tod=lt,maxbars=mb); busy=j; usd=r*PV; dct[0]+=1; dct[1]+=usd; T.append((yr[i],k,kd,usd))
    return T
print('---- with the $2,000 per-trade cap ----')
rep("A + B, 15 micro, stop <= $2,000",sim_cap(S,{'A','B'}))
rep("A only, 15 micro, stop <= $2,000",sim_cap(S,{'A'}))
