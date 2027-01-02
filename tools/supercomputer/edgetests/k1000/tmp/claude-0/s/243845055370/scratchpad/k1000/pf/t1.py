import sys,pickle; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from acct import *
import time
S_=pickle.load(open('streams.pkl','rb')); by={s['name']:s for s in S_}
P=prep([by['nq|sw4hT|NY|sl100|tr200|h1'],by['nq|orb30|tr|sl50|tp0']])
t=time.time()
for acc in ACC:
  for win in W:
    r=sim(P,[5,5],acc,win); print(acc,win,{k:(round(v,1) if isinstance(v,float) else v) for k,v in r.items() if k!='burn_days'})
print(time.time()-t)
