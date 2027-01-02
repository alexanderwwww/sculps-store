# Per-day 1m favourable/adverse paths after the opening-drive entry (entry = close of the bar ending at G, direction of G-close vs 9:30 open).
import os,sys,pickle,numpy as np
os.chdir('/tmp/claude-0/s/243845055370/scratchpad/evalteam'); sys.argv=['x']
exec(open('fe_sys.py').read().split("if __name__")[0])
P={}
for G in (600,630):
    out={}
    for d,mm in days.items():
        if G-1 not in mm or 570 not in mm: continue
        o=O[mm[570]]; c=C[mm[G-1]]
        if c==o: continue
        s=1 if c>o else -1
        idx=np.array([mm[k] for k in range(G,960) if k in mm])
        fav=(H[idx]-c) if s>0 else (c-L[idx]); adv=(c-L[idx]) if s>0 else (H[idx]-c); cl=(C[idx]-c)*s
        out[d]=(s,fav.astype(np.float32),adv.astype(np.float32),cl.astype(np.float32))
    P[G]=out
pickle.dump(P,open('/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter/paths.pkl','wb')); print('ok')
