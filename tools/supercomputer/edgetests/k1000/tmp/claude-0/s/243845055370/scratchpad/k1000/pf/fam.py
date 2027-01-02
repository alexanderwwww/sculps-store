import sys,re,numpy as np; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from port import S_,TU,TE,Y5,mdd
fam={}
for s in S_:
    k=re.sub(r'\|(sl|tr|h|tp)[^|]*','',s['name']); fam.setdefault(k,[]).append(s)
rows=[]
for k,L in fam.items():
    tu=np.array([s['pnl'][TU].mean() for s in L]); dd=np.array([mdd(s['pnl'][TU]) for s in L])
    te=np.array([s['pnl'][TE].mean() for s in L]); y=np.array([s['pnl'][Y5].mean() for s in L])
    rows.append((k,len(L),(tu>0).mean(),np.median(tu),np.median(tu/np.maximum(dd,1)),np.median(te),(te>0).mean(),np.median(y)))
rows.sort(key=lambda r:-r[4])
print(f"{'family':32} n  tune%pos tune_med ratio_med | test_med test%pos | y25_med")
for r in rows: print(f"{r[0]:32} {r[1]:3} {r[2]:5.2f} {r[3]:7.1f} {r[4]:7.4f} | {r[5]:7.1f} {r[6]:5.2f} | {r[7]:7.1f}")
