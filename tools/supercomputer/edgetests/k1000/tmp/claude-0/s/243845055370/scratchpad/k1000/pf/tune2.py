# Wider sizing grid (big fixed sizes, aggressive cushion-first), chosen on TUNE only, then frozen on TEST / 2026 / 2025.
import sys,json; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
def G_(R):
    g=[dict(kind='fixed',f=f) for f in (0.5,1,2,3,5,8,12,20,30,40,60)]
    g+=[dict(kind='cushion',R=b*R,fmin=0.05) for b in (0.1,0.25,0.5,1,2)]
    g+=[dict(kind='cfirst',f0=f0,R=b*R) for f0 in (0.2,0.5,1,2,4) for b in (0.1,0.25,0.5,1)]
    return g
ECS=({},{'ecN':2},{'ecN':3},{'ecL':20},{'dowtune':1})
def run(a, wins=('tune',)):
    pname,acc,r41,pol,ec=a
    L=PORTS[pname]; P=prep(L); w=weights(L); pp=dict(pol); pp.update(ec)
    if pp.get('dowtune'): pp['dow']=[set(d for d in range(5) if s['pnl'][TU & (WD==d)].mean()>0) for s in L]
    return {win:sim(P,w,acc,win,rule41=r41,pol=pp) for win in wins}
def job(a):
    r=run(a)['tune']; pname,acc,r41,pol,ec=a
    return (pname,acc,r41,json.dumps(pol),json.dumps(ec),r['per_day'],r['burns'],r['dips'],r['worst'])
if __name__=='__main__':
    jobs=[]
    for pname in PORTS:
        L=PORTS[pname]; X=np.array([s['pnl'][TU] for s in L]).T@np.array(weights(L)); R=mdd(X)
        hasg=any(s['inst']=='gold' for s in L)
        for acc in ACC:
            for r41 in ((False,True) if hasg else (False,)):
                for pol in G_(R):
                    for ec in ECS: jobs.append((pname,acc,r41,pol,ec))
    print(len(jobs),flush=True)
    with Pool(4) as p: res=p.map(job,jobs,chunksize=10)
    json.dump(res,open('tune_grid2.json','w'))
    best={}
    for r in res:
        if r[6] or r[7]: continue
        k=(r[0],r[1],r[2])
        if k not in best or r[5]>best[k][5]: best[k]=r
    out=[]
    for k,r in sorted(best.items(), key=lambda kv:(kv[0][1],-kv[1][5])):
        a=(r[0],r[1],r[2],json.loads(r[3]),json.loads(r[4]))
        rr=run(a,wins=tuple(W))
        out.append(dict(port=r[0],acc=r[1],rule41=r[2],pol=a[3],ec=a[4],**{f'{w}_{m}':rr[w][m] for w in W for m in ('per_day','burns','dips','worst','passes','win','ntr','burn_days')}))
        print(f"{r[0]:20} {r[1]:16} r41={int(r[2])} {r[3][:55]:55} {r[4]:16} | TUNE {rr['tune']['per_day']:6.0f} | TEST {rr['test']['per_day']:6.0f} b{rr['test']['burns']} dip{rr['test']['dips']} w{rr['test']['worst']:7.0f} pass{rr['test']['passes'][:1]} | 2026 {rr['full2026']['per_day']:6.0f} b{rr['full2026']['burns']} | 2025 {rr['y2025']['per_day']:6.0f} b{rr['y2025']['burns']}",flush=True)
    json.dump(out,open('freeze2.json','w'),default=str)
