# Portfolio construction on TUNE only (Jan 1 - Jun 11 2026). Daily EOD P&L per 1 micro per stream.
import sys,pickle,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from eng import DAYS
from scipy.optimize import linprog
S_=pickle.load(open('/tmp/claude-0/s/243845055370/scratchpad/k1000/pf/streams.pkl','rb'))
def win(a,b): return (DAYS>=a)&(DAYS<=b)
TU=win('2026-01-01','2026-06-11'); TE=win('2026-06-12','2026-12-11'); Y5=win('2025-01-01','2025-12-31')
def mdd(x):
    c=np.cumsum(x); return (np.maximum.accumulate(np.concatenate(([0],c)))[1:]-c).max()
def ntr_in(s,m):
    d0=(s['tr'][:,0]//1380).astype(int); return m[d0].sum() if len(d0) else 0
pool=[s for s in S_ if s['pnl'][TU].sum()>0 and ntr_in(s,TU)>=15]
X=np.array([s['pnl'][TU] for s in pool]).T   # T x K
def lp(X, D=1.0, cap=None, worst=None):
    T,K=X.shape
    # vars: w(K), u(T) ; maximize sum mean*w ; c_t = cumsum(X w); u_t >= c_t, u_t >= u_{t-1}, u_0>=0, u_t - c_t <= D
    C=np.cumsum(X,0)
    c=np.concatenate((-X.mean(0), np.zeros(T)))
    A=[];bb=[]
    for t in range(T):
        r=np.zeros(K+T); r[:K]=C[t]; r[K+t]=-1; A.append(r); bb.append(0)        # c_t - u_t <= 0
        r=np.zeros(K+T); r[:K]=-C[t]; r[K+t]=1; A.append(r); bb.append(D)       # u_t - c_t <= D
        if t>0: r=np.zeros(K+T); r[K+t-1]=1; r[K+t]=-1; A.append(r); bb.append(0)
        if worst: r=np.zeros(K+T); r[:K]=-X[t]; A.append(r); bb.append(worst)  # day loss <= worst
    bounds=[(0,cap)]*K+[(0,None)]*T
    res=linprog(c,A_ub=np.array(A),b_ub=np.array(bb),bounds=bounds,method='highs')
    return res.x[:K]
def report(w, names, label):
    w=np.asarray(w); full=np.array([s['pnl'] for s in pool]).T
    out={}
    for nm,m in (('tune',TU),('test',TE),('y25',Y5)):
        x=full[m]@w; out[nm]=(x.mean(), mdd(x), x.mean()/max(mdd(x),1e-9))
    print(f"{label}: tune {out['tune'][0]:.3f}/d dd {out['tune'][1]:.2f} ratio {out['tune'][2]:.3f} | test {out['test'][0]:.3f} dd {out['test'][1]:.2f} ratio {out['test'][2]:.3f} | y25 {out['y25'][0]:.3f} dd {out['y25'][1]:.2f} ratio {out['y25'][2]:.3f}")
    return out
if __name__=='__main__':
    print('pool',len(pool))
    names=[s['name'] for s in pool]
    # M2 LP unrestricted
    w=lp(X); nz=np.argsort(-w)[:12]
    print('LP weights:',[(names[i],round(w[i]*1000,2)) for i in nz if w[i]>1e-9])
    report(w,names,'LP all')
    for kmax in (3,6,10):
        sel=[i for i in np.argsort(-w)[:kmax] if w[i]>0]
        w2=np.zeros(len(pool)); w2[sel]=lp(X[:,sel])
        report(w2,names,f'LP top{kmax}')
    # M3 greedy ratio
    for maxk in (2,4,6,8):
        sel=[]; cur=np.zeros(X.shape[0])
        for step in range(maxk):
            best=None
            for k in range(len(pool)):
                y=cur+X[:,k]/max(mdd(X[:,k]),1)
                r=y.mean()/max(mdd(y),1e-9)
                if best is None or r>best[0]: best=(r,k)
            sel.append(best[1]); cur=cur+X[:,best[1]]/max(mdd(X[:,best[1]]),1)
        wg=np.zeros(len(pool))
        for k in sel: wg[k]+=1/max(mdd(X[:,k]),1)
        report(wg,names,f'greedy{maxk} '+','.join(names[k] for k in sel))
