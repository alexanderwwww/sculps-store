# Final frozen candidates, run on all four Lucid models (+ D without DLL), gold rule 41 on/off where gold is present.
import sys,json; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
from roll import roll
CANDS=[('C1 NQ family portfolio, cushion-first','P2_nq_fams90',dict(kind='cfirst',f0=0.5,R=2292.540609796182,fmin=0.05)),
       ('C2 NQ+gold robust families, cushion-first','P1_robust_fams',dict(kind='cfirst',f0=1.5,R=2384.9362422230342,fmin=0.05)),
       ('C3 trend-break portfolio, fixed 1.5x','P8_trendbreak',dict(kind='fixed',f=1.5))]
out=[]
for label,pname,pol in CANDS:
    L=PORTS[pname]; P=prep(L); w=weights(L)
    print('##',label,[ (s['name'],round(x,2)) for s,x in zip(L,w)])
    hasg=any(s['inst']=='gold' for s in L)
    for acc in ACC:
        for r41 in ((False,True) if hasg else (False,)):
            rr={win:sim(P,w,acc,win,rule41=r41,pol=pol) for win in ('tune','test','full2026','y2025')}
            rt=roll(P,w,acc,'2026-06-12','2026-12-11',r41,pol)
            row=dict(cand=label,port=pname,acc=acc,rule41=r41,pol=pol,streams=[s['name'] for s in L],weights=w,
                     **{f'{x}_{m}':rr[x][m] for x in rr for m in ('per_day','burns','dips','worst','passes','win','ntr','burn_days')},
                     test_roll_burned=sum(x[2]>0 for x in rt),test_roll_n=len(rt))
            out.append(row)
            print(f"{acc:16} gold={'rule41' if r41 else 'firm'} | TUNE {rr['tune']['per_day']:6.0f} b{rr['tune']['burns']} | TEST {rr['test']['per_day']:6.0f} b{rr['test']['burns']} dip{rr['test']['dips']} worst {rr['test']['worst']:7.0f} win {rr['test']['win']:.0f}% tr {rr['test']['ntr']} pass {rr['test']['passes'][:1]} roll {row['test_roll_burned']}/{len(rt)} | 2026 {rr['full2026']['per_day']:6.0f} b{rr['full2026']['burns']} pass {rr['full2026']['passes'][:1]} | 2025 {rr['y2025']['per_day']:6.0f} b{rr['y2025']['burns']}  burns(test): {rr['test']['burn_days']}")
json.dump(out,open('final_results.json','w'),default=str)
