# EXITS AND RISK family (48 variants) on the noise-area base (step30 x1.0 vwap start600)
import sys,itertools,pickle,numpy as np
exec(open('noise_opt.py').read().split("res=[]")[0])
INF=float('inf')
def runx(k,lock,cap,LE,X):
    out=[]
    for d,(mm,idx,cv,o,pc,sig) in pre.items():
        pos=0;e=None;mae=0.0;last=None;st=None;W=0;real=0.0;done=False
        cps=[T for T in range(600,X,30)]+[X]
        for T in cps:
            bi=T-1
            if bi not in mm or (bi not in sig and T!=X): continue
            j=mm[bi];p=C[j];pi=idx.index(j)
            # walk 1m bars since last checkpoint for stops / lock / cap
            if pos:
                for q in range(last+1,pi+1):
                    i=idx[q]
                    cs_=(e+COST-cap-real) if pos>0 else (e-COST+cap+real)  # cap as price stop
                    if pos>0:
                        eff=max(st if st is not None else -INF, cs_ if cap else -INF)
                        if L[i]<=eff:
                            x=min(O[i],eff);mae=max(mae,e-x);pnl=x-e-COST
                            out.append((d,pnl,max(mae,0)));real+=pnl;pos=0
                            if cap and real<=-cap+1e-9: done=True
                            break
                        mae=max(mae,e-L[i])
                        if lock and H[i]>=e+W: st=max(st if st is not None else -INF,e)
                    else:
                        eff=min(st if st is not None else INF, cs_ if cap else INF)
                        if H[i]>=eff:
                            x=max(O[i],eff);mae=max(mae,x-e);pnl=e-x-COST
                            out.append((d,pnl,max(mae,0)));real+=pnl;pos=0
                            if cap and real<=-cap+1e-9: done=True
                            break
                        mae=max(mae,H[i]-e)
                        if lock and L[i]<=e-W: st=min(st if st is not None else INF,e)
            if done: break
            s=sig.get(bi,0)
            UB,LB=max(o,pc)*(1+s),min(o,pc)*(1-s);v=cv[pi]
            up=max(UB,v); dn=min(LB,v)
            ex=T==X or (pos>0 and p<up) or (pos<0 and p>dn)
            if pos and ex:
                pnl=(p-e)*pos-COST;out.append((d,pnl,max(mae,0)));real+=pnl;pos=0
                if cap and real<=-cap+1e-9: break
            if T==X: break
            if not pos and T<=LE:
                if p>up: pos=1;W=s*max(o,pc)
                elif p<dn: pos=-1;W=s*min(o,pc)
                if pos:
                    e=p;mae=0.0
                    st=None if k is None else (e-k*W if pos>0 else e+k*W)
            last=pi
    return out
def daystats(rows,lo=None,hi=None):
    dp={}
    for d,p,m in rows:
        if (lo is None or d>=lo) and (hi is None or d<hi): dp[d]=dp.get(d,0)+p
    dd=0;pk=0;eq=0
    for d in sorted(dp): eq+=dp[d];pk=max(pk,eq);dd=min(dd,eq-pk)
    return eq,dd,(min(dp.values()) if dp else 0)
if __name__=='__main__' or True:
    V48=[(k,lk,cap,LE,X) for k in (0.5,1.0,1.5,None) for lk in (True,False) for cap in (0,60,120) for (LE,X) in ((930,960),(840,900))]
    # sanity: base reproduction
    b=run(30,1.0,True,600); bx=runx(None,False,0,930,960)
    print('base check',round(sum(p for _,p,_ in b),2),round(sum(p for _,p,_ in bx),2),len(b),len(bx),flush=True)
    from multiprocessing import Pool
    def f(v): return v,runx(*v)
    with Pool(4) as P: R=P.map(f,V48)
    pickle.dump((b,R),open('exits_res.pkl','wb'))
