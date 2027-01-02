# For each portfolio x account x gold-rule: pick the TUNE-best sizing/filter with 0 burns and 0 intraday dips, then run it frozen on TEST / full 2026 / 2025.
import sys,json,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from search import *
res=json.load(open('tune_grid.json'))
best={}
for r in res:
    pname,acc,r41,pol,ec,pd,b,dips,worst,ps=r
    if b or dips: continue
    k=(pname,acc,r41)
    if k not in best or pd>best[k][5]: best[k]=r
out=[]
for k,r in sorted(best.items(), key=lambda kv:-kv[1][5]):
    pname,acc,r41,pol,ec=r[:5]; pol=json.loads(pol); ec=json.loads(ec)
    L=PORTS[pname] if pname in PORTS else ROT[pname][0]
    P=prep(L); w=weights(L) if pname in PORTS else ROT[pname][1]
    pp=dict(pol); pp.update(ec)
    if pname.startswith('ROT'): pp['allow']=ROT[pname][2]
    if pp.get('dowtune'): pp['dow']=[set(d for d in range(5) if s['pnl'][TU & (WD==d)].mean()>0) for s in L]
    rr={win:sim(P,w,acc,win,rule41=r41,pol=pp) for win in W}
    row=dict(port=pname,acc=acc,rule41=r41,pol=pol,ec=ec,**{f'{win}_{m}':rr[win][m] for win in W for m in ('per_day','burns','dips','worst','passes','win','ntr')})
    out.append(row)
    print(f"{pname:20} {acc:16} r41={int(r41)} {json.dumps(pol)[:60]:60} {json.dumps(ec):18} | TUNE {rr['tune']['per_day']:6.0f} | TEST {rr['test']['per_day']:6.0f} b{rr['test']['burns']} dip{rr['test']['dips']} w{rr['test']['worst']:6.0f} pass{rr['test']['passes'][:1]} | 2026 {rr['full2026']['per_day']:6.0f} b{rr['full2026']['burns']} | 2025 {rr['y2025']['per_day']:6.0f} b{rr['y2025']['burns']}")
json.dump(out,open('freeze1.json','w'),default=str)
