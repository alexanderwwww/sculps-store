import sys, pickle, json, numpy as np
sys.argv=['x']; exec(open('nq_indep.py').read().split("res = {}")[0])
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
import core
d=core.build()
S=pickle.load(open('/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/s6.pkl','rb'))
p={'T': 330, 'x': 0.2, 'stop': 20, 'trail': 30, 'filt': 'tr'}
tr=S['trades'][json.dumps(['power_hour',p],sort_keys=True)]
eng={str(d['dates'][t[0]]):t[1] for t in tr}
T=power_hour(); me={dates[k]:T[k]['pnl'] for k in T}
ks=sorted(set(eng)|set(me)); n=0
for x in ks:
  if x<'2025-01-01': continue
  a,b2=eng.get(x),me.get(x)
  if a is None or b2 is None or abs(a-b2)>0.5: n+=1; print(x,a,b2)
print('mismatch',n, len([x for x in eng if x>='2025']), len([x for x in me if x>='2025']))
print(len(d['dates']), len(dates), set(map(str,d['dates']))^set(dates))
