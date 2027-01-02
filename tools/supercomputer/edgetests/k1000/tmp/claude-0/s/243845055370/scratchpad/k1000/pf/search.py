# Round 1, PORTFOLIO and SIZING family. Everything chosen on TUNE (2026-01-01..06-11) only, then frozen.
import sys,re,json,itertools,pickle,numpy as np
from multiprocessing import Pool
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from port import S_,TU,TE,Y5,mdd
from acct import sim, prep, ACC, W, WD
from eng import DAYS, ND
by={s['name']:s for s in S_}
fam={}
for s in S_:
    k=re.sub(r'\|(sl|tr|h|tp)[^|]*','',s['name']); fam.setdefault(k,[]).append(s)
def tstats(s): x=s['pnl'][TU]; return x.mean(), mdd(x)
def best_var(L):
    return max(L,key=lambda s: tstats(s)[0]/max(tstats(s)[1],1))
def fam_ok(k,minpos):
    L=fam[k]; tu=np.array([tstats(s)[0] for s in L]); return (tu>0).mean()>=minpos and len(L)>=6
PORTS={}
# P1: best variant of every family with 100% tune-positive variants (n>=6)
PORTS['P1_robust_fams']=[best_var(fam[k]) for k in fam if fam_ok(k,1.0)]
# P2: same, families >= 90% positive, NQ only
PORTS['P2_nq_fams90']=[best_var(fam[k]) for k in fam if fam_ok(k,0.9) and k.startswith('nq')]
# P3: gold only families >=90%
PORTS['P3_gold_fams90']=[best_var(fam[k]) for k in fam if fam_ok(k,0.9) and k.startswith('gold')]
# P4: greedy diversified: one stream per family, families >= 90% positive, greedy on tune mean/maxDD, up to 5
cands=[best_var(fam[k]) for k in fam if fam_ok(k,0.9)]
def greedy(cands,maxk):
    sel=[]; cur=np.zeros(TU.sum())
    for _ in range(maxk):
        best=None
        for s in cands:
            if s in sel: continue
            y=cur+s['pnl'][TU]*1000/max(tstats(s)[1],1); r=y.mean()/max(mdd(y),1e-9)
            if best is None or r>best[0]: best=(r,s)
        sel.append(best[1]); cur=cur+best[1]['pnl'][TU]*1000/max(tstats(best[1])[1],1)
    return sel
PORTS['P4_greedy3']=greedy(cands,3)
PORTS['P5_greedy5']=greedy(cands,5)
# P6: single best NQ stream and single best gold stream (tune ratio), together
nqb=max([s for s in S_ if s['inst']=='nq' and (s['tr'][:,0]//1380<ND).sum()>0 and TU[(s['tr'][:,0]//1380).astype(int)].sum()>=15],key=lambda s:tstats(s)[0]/max(tstats(s)[1],1))
gdb=max([s for s in S_ if s['inst']=='gold' and TU[(s['tr'][:,0]//1380).astype(int)].sum()>=15],key=lambda s:tstats(s)[0]/max(tstats(s)[1],1))
PORTS['P6_best_nq_plus_gold']=[nqb,gdb]
PORTS['P7_best_nq']=[nqb]
# P8: trend-filtered breakout families only (names with 'T|'), both instruments, >=90%
PORTS['P8_trendbreak']=[best_var(fam[k]) for k in fam if fam_ok(k,0.9) and re.search(r'(sw4hT|pdhlT)',k)]
def weights(L):  # each stream sized so its own tune maxDD = $1,000 (micros, fractional)
    return [1000/max(tstats(s)[1],50) for s in L]
# rotation (adaptive) allow-mask: every Monday keep the top-K streams of the whole positive pool by trailing L-day P&L/DD
POOL=[s for s in S_ if TU[(s['tr'][:,0]//1380).astype(int)].sum()>=15 and s['pnl'][TU].sum()>0]
def rot_mask(L_, K, Lw):
    X=np.array([s['pnl'] for s in L_]).T; m=np.zeros((ND,len(L_)),bool); cur=np.zeros(len(L_),bool)
    for di in range(ND):
        if WD[di]==0 or di==0:
            lo=max(0,di-Lw); seg=X[lo:di]
            if len(seg)<5: cur[:]=False
            else:
                c=np.cumsum(seg,0); dd=(np.maximum.accumulate(np.vstack([np.zeros(len(L_)),c]),0)[1:]-c).max(0)
                sc=seg.sum(0)/np.maximum(dd,50); order=np.argsort(-sc); cur[:]=False
                for k in order[:K]:
                    if sc[k]>0: cur[k]=True
        m[di]=cur
    return m
def pols(R):
    out=[]
    for a in (0.1,0.2,0.35,0.5,0.75,1.0): out.append(dict(kind='fixed',f=a))                     # f in units of "$1,000 DD per stream"
    for b in (1,1.5,2,3,4,6): out.append(dict(kind='cushion',R=b*R,fmin=0.05))
    for f0 in (0.1,0.2,0.35):
        for b in (1.5,2,3,4): out.append(dict(kind='cfirst',f0=f0,R=b*R))
    return out
def job(args):
    pname, acc, r41, pol, ec = args
    L=PORTS[pname] if not pname.startswith('ROT') else ROT[pname][0]
    P=prep(L); w=weights(L) if not pname.startswith('ROT') else ROT[pname][1]
    pp=dict(pol); pp.update(ec)
    if pname.startswith('ROT'): pp['allow']=ROT[pname][2]
    if pp.get('dowtune'):
        pp['dow']=[set(d for d in range(5) if s['pnl'][TU & (WD==d)].mean()>0) for s in L]
    r=sim(P,w,acc,'tune',rule41=r41,pol=pp)
    return (pname,acc,r41,json.dumps(pol),json.dumps(ec),r['per_day'],r['burns'],r['dips'],r['worst'],r['passes'][:1])
ROT={}
for K,Lw in ((1,40),(3,40),(5,60),(3,20)):
    ROT[f'ROT_k{K}_L{Lw}']=(POOL,[1000/max(tstats(s)[1],50) for s in POOL],rot_mask(POOL,K,Lw))
if __name__=='__main__':
    for k,L in PORTS.items(): print(k,[s['name'] for s in L])
    ECS=[{},{'ecN':2},{'ecN':3},{'ecL':10},{'ecL':20},{'dowtune':1},{'brake':(1000,0.5)}]
    jobs=[]
    for pname in list(PORTS)+list(ROT):
        L=PORTS[pname] if pname in PORTS else ROT[pname][0]
        hasgold=any(s['inst']=='gold' for s in L)
        if pname in PORTS:
            X=np.array([s['pnl'][TU] for s in L]).T@np.array(weights(L)); R=mdd(X)
        else: R=3000
        for acc in ACC:
            for r41 in ((True,False) if hasgold else (False,)):
                for pol in pols(R):
                    for ec in ECS:
                        if pname.startswith('ROT') and ec.get('dowtune'): continue
                        jobs.append((pname,acc,r41,pol,ec))
    print('jobs',len(jobs),flush=True)
    with Pool(4) as p: res=p.map(job,jobs,chunksize=20)
    json.dump(res,open('/tmp/claude-0/s/243845055370/scratchpad/k1000/pf/tune_grid.json','w'))
    print('done')
