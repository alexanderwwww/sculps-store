# Cushion-first then scale, chosen by ROLLING-START survival inside TUNE (fresh account every Monday, Jan..May 2026):
# keep only policies where NO tune start burns, maximise the median $/day over those starts. Then report frozen on TEST (canonical
# start + every Monday start), full 2026 and 2025.
import sys,json; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
from roll import roll
def job(a):
    pname,acc,r41,pol=a
    L=PORTS[pname]; P=prep(L); w=weights(L)
    r1=roll(P,w,acc,'2026-01-01','2026-06-11',r41,pol)
    return (pname,acc,r41,json.dumps(pol),sum(x[2]>0 for x in r1),len(r1),float(np.median([x[1] for x in r1])),float(np.min([x[1] for x in r1])))
if __name__=='__main__':
    jobs=[]
    for pname in ('P8_trendbreak','P1_robust_fams','P2_nq_fams90','P3_gold_fams90','P4_greedy3','P5_greedy5','P6_best_nq_plus_gold'):
        L=PORTS[pname]; X=np.array([s['pnl'][TU] for s in L]).T@np.array(weights(L)); R=mdd(X)
        for acc in ACC:
            for r41 in (False,True):
                if r41 and not any(s['inst']=='gold' for s in L): continue
                for f0 in (0.5,1,1.5,2,3):
                    for b in (0.05,0.1,0.2,0.35,0.5,1):
                        jobs.append((pname,acc,r41,dict(kind='cfirst',f0=f0,R=b*R,fmin=0.05)))
                for f in (0.5,1,1.5,2,3,5,8):
                    jobs.append((pname,acc,r41,dict(kind='fixed',f=f)))
    print(len(jobs),flush=True)
    res=json.load(open('cfroll_tune.json'))
    best={}
    for r in res:
        if r[4]>0: continue
        k=(r[0],r[1],r[2])
        if k not in best or r[6]>best[k][6]: best[k]=r
    out=[]
    for k,r in sorted(best.items(),key=lambda kv:(kv[0][1],-kv[1][6])):
        pname,acc,r41=k; pol=json.loads(r[3]); L=PORTS[pname]; P=prep(L); w=weights(L)
        rr={win:sim(P,w,acc,win,rule41=r41,pol=pol) for win in ('tune','test','full2026','y2025')}
        rt=roll(P,w,acc,'2026-06-12','2026-12-11',r41,pol); r5=roll(P,w,acc,'2025-01-01','2025-12-31',r41,pol)
        row=dict(port=pname,acc=acc,rule41=r41,pol=pol,tune_roll_median=r[6],**{f'{x}_{m}':rr[x][m] for x in ('tune','test','full2026','y2025') for m in ('per_day','burns','dips','worst','passes','win','ntr','burn_days')},
                 test_roll_burned=sum(x[2]>0 for x in rt),test_roll_n=len(rt),test_roll_median=float(np.median([x[1] for x in rt])),y25_roll_burned=sum(x[2]>0 for x in r5),y25_roll_n=len(r5))
        out.append(row)
        print(f"{pname:20} {acc:16} r41={int(r41)} {json.dumps(pol)[:58]:58} | tune-roll med {r[6]:5.0f} | TUNE {rr['tune']['per_day']:6.0f} b{rr['tune']['burns']} | TEST {rr['test']['per_day']:6.0f} b{rr['test']['burns']} dip{rr['test']['dips']} w{rr['test']['worst']:6.0f} pass{rr['test']['passes'][:1]} roll-burn {row['test_roll_burned']}/{len(rt)} med {row['test_roll_median']:.0f} | 2026 {rr['full2026']['per_day']:6.0f} b{rr['full2026']['burns']} pass{rr['full2026']['passes'][:1]} | 2025 {rr['y2025']['per_day']:6.0f} b{rr['y2025']['burns']} roll-burn {row['y25_roll_burned']}/{len(r5)}",flush=True)
    json.dump(out,open('cfroll_final.json','w'),default=str)
