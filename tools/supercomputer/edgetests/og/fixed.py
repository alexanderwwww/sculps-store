import sys, json; sys.argv=['x']
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/og/fisher_acd'); sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/og/backtest')
import og, importlib.util
src=open('/tmp/claude-0/s/243845055370/scratchpad/og/fisher_acd/run.py').read().split("GRID =")[0]; exec(src)
FX={('nq','lucid50_direct'):2,('nq','lucid50_eval'):2,('nq','lucid150_direct'):6,('gold','lucid50_direct'):1,('gold','lucid50_eval'):1,('gold','lucid150_direct'):3}
out={}
for inst,p in (('nq',(0.1,15,0,0)),('gold',(0.15,30,0,0))):
    D=og.days_for(inst); cfg=og.INST[inst]; sg=make_signals(D,p,None); og.FIXED=FX
    for mode in (['firm'] if inst=='nq' else ['rule41','firm']):
        for acct in og.ACCTS:
            for w,rg in (('test',og.TEST),('y2026',og.Y26),('y2025',og.Y25)):
                out[f'{inst}|{acct}|{mode}|{w}']=r=og.sim_full(D,sg,cfg,inst,acct,*rg,mode); print(inst,acct,mode,w,FX[(inst,acct)],r,flush=True)
json.dump(out,open('/tmp/claude-0/s/243845055370/scratchpad/og/fisher_acd/fixed.json','w'),indent=1)
