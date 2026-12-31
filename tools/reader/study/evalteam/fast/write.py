import sys,csv,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter')
exec(open('blind.py').read().split("res=pickle.load")[0])
m=dict(conds(F630))['adrv30>=q0.4(0.14)']; T=build(630,0.4,10,1550)
w=csv.writer(open('trades_filter_best.csv','w')); w.writerow(['date','pnl_pts','mae_pts'])
for d in sorted(T):
    if m[sim.di[d]]:
        p,mae=T[d][0]; w.writerow([d,f'{p:.2f}',f'{mae:.2f}'])
