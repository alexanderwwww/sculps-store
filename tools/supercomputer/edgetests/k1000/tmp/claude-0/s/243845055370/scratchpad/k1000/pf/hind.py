# HINDSIGHT upper bound (NOT a candidate): best test-window per-day with 0 burns over a wide sizing grid, per portfolio x account.
import sys,json; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
def job(a):
    pname,acc,r41,pol,ec=a
    L=PORTS[pname]; P=prep(L); w=weights(L); pp=dict(pol); pp.update(ec)
    r=sim(P,w,acc,'test',rule41=r41,pol=pp)
    return (pname,acc,r41,json.dumps(pol),json.dumps(ec),r['per_day'],r['burns'],r['dips'],r['worst'])
if __name__=='__main__':
    jobs=[]
    for pname in PORTS:
        L=PORTS[pname]; X=np.array([s['pnl'][TU] for s in L]).T@np.array(weights(L)); R=mdd(X)
        hasg=any(s['inst']=='gold' for s in L)
        G_=[dict(kind='fixed',f=f) for f in (0.5,1,2,3,5,8,12,20,40)]
        G_+=[dict(kind='cushion',R=b*R,fmin=0.05) for b in (0.25,0.5,1,2,3)]
        G_+=[dict(kind='cfirst',f0=f0,R=b*R) for f0 in (0.2,0.5,1,2) for b in (0.25,0.5,1,2)]
        for acc in ACC:
            for r41 in ((False,True) if hasg else (False,)):
                for pol in G_:
                    for ec in ({},{'ecN':2},{'ecN':3}):
                        jobs.append((pname,acc,r41,pol,ec))
    with Pool(4) as p: res=p.map(job,jobs,chunksize=10)
    json.dump(res,open('hindsight_test.json','w'))
    best={}
    for r in res:
        if r[6]: continue
        k=(r[1],r[2])
        if k not in best or r[5]>best[k][5]: best[k]=r
    for k,r in sorted(best.items()): print(k, r[0], r[3], r[4], round(r[5]), 'dips',r[7], 'worst',round(r[8]))
    best={}
    for r in res:
        k=(r[1],r[2])
        if k not in best or r[5]>best[k][5]: best[k]=r
    print('-- best regardless of burns')
    for k,r in sorted(best.items()): print(k, r[0], r[3], r[4], round(r[5]), 'burns',r[6], 'worst',round(r[8]))
