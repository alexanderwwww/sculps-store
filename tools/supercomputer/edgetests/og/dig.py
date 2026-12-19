import sys, runpy, numpy as np
sys.argv=['x']; src=open('/tmp/claude-0/s/243845055370/scratchpad/og/oops/oops.py').read().replace('\nmain()\n','\n')
g={}; exec(compile(src,'oops','exec'),g)
for inst in ('gold','nq'):
  b,S,SIG=g['signals'](inst); cfg=g['INST'][inst]
  for ver in ('rth','sunday'):
    sigs=SIG[ver]
    for sg in sigs.values():
      sg['stop']=g['init_stop'](b,sg); i=sg['path'][sg['j']]
      sg['entry_bar_safe']=not ((sg['side']==1 and b.l[i]<sg['stop']) or (sg['side']==-1 and b.h[i]>sg['stop']))
    rows=[]
    for k,sg in sigs.items():
      if '2026-01-01'<=S[k]['date']<='2026-12-11':
        dist=abs(sg['px']-sg['stop'])+cfg['cost']; r=g['run'](b,sg,1,cfg,None)
        N=int(min(40,400//(dist*cfg['pt']))); rows.append((S[k]['date'],sg['side'],round(dist,2),N,round(r),round(r*N)))
    rows.sort(key=lambda x:-abs(x[5]))
    print(inst,ver,'2026 top |$| at 50K risk sizing:',rows[:5])
    print('   median stop dist pts',np.median([x[2] for x in rows]) if rows else None, 'sum',sum(x[5] for x in rows),'sum ex top1',sum(x[5] for x in rows[1:]) if rows else 0)
