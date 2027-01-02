import numpy as np
src=open('/tmp/claude-0/s/243845055370/scratchpad/og/oops/oops.py').read().replace('\nmain()\n','\n')
g={}; exec(compile(src,'oops','exec'),g)
b,S,SIG=g['signals']('gold'); cfg=g['INST']['gold']; sigs=SIG['sunday']
for sg in sigs.values():
  sg['stop']=g['init_stop'](b,sg); i=sg['path'][sg['j']]
  sg['entry_bar_safe']=not ((sg['side']==1 and b.l[i]<sg['stop']) or (sg['side']==-1 and b.h[i]>sg['stop']))
for k,sg in sigs.items():
  if S[k]['date']>='2026-10-01': print(S[k]['date'], sg['side'], sg['px'], sg['stop'], S[k]['rth'] is not None)
# replicate sim for 2026 with prints
A=g['ACCTS']['lucid50_direct']
#(b,S,sigs,cfg,'gold','lucid50_direct','2026-01-01','2026-12-11','firm'))
print(g['sim'](b,S,sigs,cfg,'gold','lucid50_direct','2026-06-12','2026-12-11','firm'))

src2=src.replace("        dayp.append(pnl); st['days']","        if d['date'] in ('2026-11-02','2026-11-16'): print('DBG',d['date'],round(st['bal']),round(st['floor']),round(room),pnl)\n        dayp.append(pnl); st['days']")
g2={}; exec(compile(src2,'o2','exec'),g2)
g2['sim'](b,S,sigs,cfg,'gold','lucid50_direct','2026-01-01','2026-12-11','firm')
