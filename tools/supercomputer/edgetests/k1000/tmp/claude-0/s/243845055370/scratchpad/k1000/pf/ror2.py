# Risk-of-ruin sizing v2: day-index block bootstrap of the TUNE per-stream daily P&L (keeps cross-stream correlation),
# integer micros per stream (round(w*f)), account cap, soft DLL as a day floor, EOD trailing floor + lock, dynamic DLL.
# Pick the policy with the best MEDIAN $/day subject to P(burn within 131 days) <= 5%, then run it frozen in the real minute sim.
import sys,json; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
from ror import pols
rng=np.random.default_rng(11)
def boot_idx(T, n=1500, H=131, blk=5):
    out=np.empty((n,H),int)
    for i in range(n):
        idx=[]
        while len(idx)<H:
            s=rng.integers(0,T); idx.extend(range(s,min(s+blk,T)))
        out[i]=idx[:H]
    return out
def acct_boot(Xs, idx, w, acc, pol, r41, gold_mask):
    A_=ACC[acc]; n,H=idx.shape; start=A_['start']
    bal=np.full(n,float(start)); peak=bal.copy(); floor=bal-A_['mll']; dll=np.full(n, A_['dll'] or 1e12); dyn=np.zeros(n,bool)
    alive=np.ones(n,bool); tot=np.zeros(n)
    for t in range(H):
        cush=bal-floor
        if pol['kind']=='fixed': f=np.full(n,pol['f'])
        elif pol['kind']=='cushion': f=np.clip(cush/pol['R'],0.05,None)
        else:
            locked=floor>=A_['lock']-1e-6; f=np.where(locked,np.maximum(pol['f0'],cush/pol['R']),pol['f0'])
        N=np.rint(np.outer(f,w))                                   # n x K micros
        if r41: N[:,gold_mask]=np.minimum(N[:,gold_mask],15)
        tot_m=N.sum(1); sc=np.where(tot_m>A_['mx'],A_['mx']/np.maximum(tot_m,1),1.0); N=np.floor(N*sc[:,None])
        day=Xs[idx[:,t]]                                           # n x K per-micro P&L
        d=(N*day).sum(1)
        if r41: d=d-(N[:,gold_mask]*day[:,gold_mask]).sum(1)+np.maximum((N[:,gold_mask]*day[:,gold_mask]).sum(1),-500)
        nqm=~gold_mask
        d=d-(N[:,nqm]*day[:,nqm]).sum(1)+np.maximum((N[:,nqm]*day[:,nqm]).sum(1),-2000)   # rule 42
        d=np.maximum(d,-dll)
        d=np.where(alive,d,0); bal+=d; tot+=d
        burn=alive&(bal<=floor); alive&=~burn
        peak=np.maximum(peak,bal); floor=np.maximum(floor,np.minimum(peak-A_['mll'],A_['lock']))
        if A_['dyn']: dyn|=peak>A_['dyn']; dll=np.where(dyn,np.maximum(dll,0.6*(peak-start)),dll)
    return (~alive).mean(), np.median(tot)/H
if __name__=='__main__':
    out=[]
    for pname,L in PORTS.items():
        w=np.array(weights(L)); Xs=np.array([s['pnl'][TU] for s in L]).T; R=mdd(Xs@w)
        gm=np.array([s['inst']=='gold' for s in L]); idx=boot_idx(len(Xs))
        hasg=gm.any(); P=prep(L)
        for acc in ACC:
            for r41 in ((False,True) if hasg else (False,)):
                best=None
                for pol in pols(R):
                    pr,med=acct_boot(Xs,idx,w,acc,pol,r41,gm)
                    if pr<=0.05 and (best is None or med>best[1]): best=(pol,med,pr)
                if best is None: print(pname,acc,r41,'no policy with ruin<=5%'); continue
                pp=dict(best[0]); pp.setdefault('fmin',0.05)
                rr={win:sim(P,list(w),acc,win,rule41=r41,pol=pp) for win in W}
                out.append(dict(port=pname,acc=acc,rule41=r41,pol=best[0],boot_med=best[1],boot_ruin=best[2],**{f'{k}_{m}':rr[k][m] for k in W for m in ('per_day','burns','dips','worst','passes','win','ntr','burn_days')}))
                print(f"{pname:20} {acc:16} r41={int(r41)} {json.dumps(best[0])[:48]:48} boot med {best[1]:6.0f}/d ruin {best[2]:.3f} | TUNE {rr['tune']['per_day']:6.0f} b{rr['tune']['burns']} | TEST {rr['test']['per_day']:6.0f} b{rr['test']['burns']} dip{rr['test']['dips']} w{rr['test']['worst']:7.0f} pass{rr['test']['passes'][:1]} | 2026 {rr['full2026']['per_day']:6.0f} b{rr['full2026']['burns']} | 2025 {rr['y2025']['per_day']:6.0f} b{rr['y2025']['burns']}",flush=True)
    json.dump(out,open('ror2.json','w'),default=str)
