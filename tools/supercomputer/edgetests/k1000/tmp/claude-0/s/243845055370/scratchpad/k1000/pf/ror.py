# Risk-of-ruin sizing: block-bootstrap the TUNE daily P&L of each portfolio (1x), simulate each account's EOD floor / lock / DLL
# for a 131-day horizon, pick the policy with the best median $/day subject to P(burn) <= 5%. Then run that frozen policy on the real sim.
import sys,json; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
rng=np.random.default_rng(7)
def micros1x(L): return sum(weights(L))
def boot_paths(x, n=2000, H=131, blk=5):
    T=len(x); out=np.empty((n,H))
    for i in range(n):
        idx=[]
        while len(idx)<H:
            s=rng.integers(0,T); idx.extend(range(s,min(s+blk,T)))
        out[i]=x[np.array(idx[:H])]
    return out
def acct_boot(paths, acc, pol, m1x):
    A_=ACC[acc]; n,H=paths.shape; start=A_['start']
    bal=np.full(n,float(start)); peak=bal.copy(); floor=bal-A_['mll']; dll=np.full(n, A_['dll'] or 1e12); dyn=np.zeros(n,bool)
    alive=np.ones(n,bool); tot=np.zeros(n)
    fcap=A_['mx']/m1x
    for t in range(H):
        cush=bal-floor
        if pol['kind']=='fixed': f=np.full(n,pol['f'])
        elif pol['kind']=='cushion': f=np.clip(cush/pol['R'],0.05,None)
        else:
            locked=floor>=A_['lock']-1e-6; f=np.where(locked,np.maximum(pol['f0'],cush/pol['R']),pol['f0'])
        f=np.minimum(f,fcap)
        d=np.maximum(paths[:,t]*f, -dll)
        d=np.where(alive,d,0); bal+=d; tot+=d
        burn=alive&(bal<=floor); alive&=~burn
        peak=np.maximum(peak,bal); floor=np.maximum(floor,np.minimum(peak-A_['mll'],A_['lock']))
        if A_['dyn']: dyn|=peak>A_['dyn']; dll=np.where(dyn,np.maximum(dll,0.6*(peak-start)),dll)
    return (~alive).mean(), np.median(tot)/H, np.mean(tot)/H
def pols(R):
    g=[dict(kind='fixed',f=f) for f in (0.25,0.5,1,1.5,2,3,4,5,6,8,10,12,15,20,30,40)]
    g+=[dict(kind='cushion',R=b*R) for b in (0.1,0.25,0.5,1,2,3)]
    g+=[dict(kind='cfirst',f0=f0,R=b*R) for f0 in (0.25,0.5,1,2) for b in (0.1,0.25,0.5,1,2)]
    return g
if __name__=='__main__':
    out=[]
    for pname,L in PORTS.items():
        w=np.array(weights(L)); X=np.array([s['pnl'] for s in L]).T@w; x=X[TU]; R=mdd(x)
        paths=boot_paths(x); m1=micros1x(L)
        hasg=any(s['inst']=='gold' for s in L)
        P=prep(L)
        for acc in ACC:
            best=None
            for pol in pols(R):
                pr,med,mean=acct_boot(paths,acc,pol,m1)
                if pr<=0.05 and (best is None or med>best[1]): best=(pol,med,pr,mean)
            if best is None: continue
            for r41 in ((False,True) if hasg else (False,)):
                pp=dict(best[0]); pp.setdefault('fmin',0.05)
                rr={win:sim(P,list(w),acc,win,rule41=r41,pol=pp) for win in W}
                row=dict(port=pname,acc=acc,rule41=r41,pol=best[0],boot_med=best[1],boot_ruin=best[2],**{f'{k}_{m}':rr[k][m] for k in W for m in ('per_day','burns','dips','worst','passes','win','ntr','burn_days')})
                out.append(row)
                print(f"{pname:20} {acc:16} r41={int(r41)} {json.dumps(best[0])[:50]:50} boot med {best[1]:6.0f}/d ruin {best[2]:.3f} | TUNE {rr['tune']['per_day']:6.0f} b{rr['tune']['burns']} | TEST {rr['test']['per_day']:6.0f} b{rr['test']['burns']} dip{rr['test']['dips']} w{rr['test']['worst']:7.0f} pass{rr['test']['passes'][:1]} | 2026 {rr['full2026']['per_day']:6.0f} b{rr['full2026']['burns']} | 2025 {rr['y2025']['per_day']:6.0f} b{rr['y2025']['burns']}",flush=True)
    json.dump(out,open('ror.json','w'),default=str)
