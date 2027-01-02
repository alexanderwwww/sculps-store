# Robustness of "0 burns": start a FRESH account every Monday of the test window (and of 2025), run to the window end.
import sys,json; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
import acct
def roll(P,w,acc,a,b,r41,pol):
    starts=[d for d in DAYS if a<=d<=b and WD[list(DAYS).index(d)]==0]
    starts=starts[:-4]
    res=[]
    for s in starts:
        acct.W['_r']=(s,b); r=sim(P,w,acc,'_r',rule41=r41,pol=pol); res.append((s,r['per_day'],r['burns']))
    return res
if __name__=='__main__':
    L=PORTS[sys.argv[1]]; P=prep(L); w=weights(L)
    for acc in sys.argv[2].split(','):
        for f in [float(x) for x in sys.argv[3].split(',')]:
            for r41 in (False,True):
                pol=dict(kind='fixed',f=f)
                rr={win:sim(P,w,acc,win,rule41=r41,pol=pol) for win in ('tune','test','full2026','y2025')}
                rt=roll(P,w,acc,'2026-06-12','2026-12-11',r41,pol); r5=roll(P,w,acc,'2025-01-01','2025-12-31',r41,pol); r1=roll(P,w,acc,'2026-01-01','2026-06-11',r41,pol)
                print(f"{sys.argv[1]} {acc:16} f{f:<4} r41={int(r41)} | tune {rr['tune']['per_day']:6.0f} b{rr['tune']['burns']} | TEST {rr['test']['per_day']:6.0f} b{rr['test']['burns']} dip{rr['test']['dips']} w{rr['test']['worst']:7.0f} | 2026 {rr['full2026']['per_day']:6.0f} b{rr['full2026']['burns']} | 2025 {rr['y2025']['per_day']:6.0f} b{rr['y2025']['burns']} || rolling starts burned>=1: tune {sum(x[2]>0 for x in r1)}/{len(r1)} test {sum(x[2]>0 for x in rt)}/{len(rt)} 2025 {sum(x[2]>0 for x in r5)}/{len(r5)} | test-start median $/d {np.median([x[1] for x in rt]):.0f}",flush=True)
