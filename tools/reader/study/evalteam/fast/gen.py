# Build candidate trade sets (per day lists of (pnl_pts, mae_pts), 1 contract, cost 0.5 incl.). No lookahead.
import os,sys,pickle,numpy as np
os.chdir('/tmp/claude-0/s/243845055370/scratchpad/evalteam'); sys.argv=['x']
exec(open('noise_opt.py').read().split("res=[]")[0])
T={}
for st in (600,630):
    for step in (30,15):
        r=run(step,1.0,True,st); dd={}
        for d,p,m in r: dd.setdefault(d,[]).append((p,m))
        T[f'noise_s{st}_st{step}']=dd
# Opening drive: at gate G (600 or 630) enter in direction of (close - 9:30 open); stop = opposite extreme of opening range
# (variant 'mid' = OR midpoint); exit 15:59 close. MAE from 1m bars.
for G in (600,630):
    for stp in ('ext','mid'):
        dd={}
        for d,mm in days.items():
            if G-1 not in mm or 570 not in mm: continue
            f=[mm[k] for k in range(570,G) if k in mm]; o=O[mm[570]]; c=C[mm[G-1]]
            if c==o: continue
            s=1 if c>o else -1; h,l=H[f].max(),L[f].min()
            stop=(l if s>0 else h) if stp=='ext' else (h+l)/2
            if (c-stop)*s<=0: continue
            idx=[mm[k] for k in range(G,960) if k in mm]
            x,mae=walk(idx,s,c,stop,None)
            dd[d]=[((x-c)*s-COST,mae)]
        T[f'drive_g{G}_{stp}']=dd
pickle.dump(T,open('/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter/trades.pkl','wb'))
for k,v in T.items(): print(k,len(v),round(sum(p for l in v.values() for p,m in l)))
