import sys,itertools,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/evalteam/fast_filter'); from sim import *
n=len(X['d']); IS=(X['d']<'2025')
X['adrv30']=np.abs(X['drv30']); X['adrv60']=np.abs(X['drv60']); X['aout']=np.abs(X['c30_out'])
up=X['c30']>X['o']; X['clal']=np.where(up,X['clv30'],1-X['clv30'])
up60=X['c60']>X['o']; r60=X['h60']-X['l60']; X['clal60']=np.where(up60,(X['c60']-X['l60']),(X['h60']-X['c60']))/np.maximum(r60,1e-9)
X['long']=up.astype(float); X['long60']=up60.astype(float)
risk={'drive_g600_ext':np.where(up,X['c30']-X['l30'],X['h30']-X['c30']),'drive_g600_mid':np.abs(X['c30']-(X['h30']+X['l30'])/2),
      'drive_g630_ext':np.where(up60,X['c60']-X['l60'],X['h60']-X['c60']),'drive_g630_mid':np.abs(X['c60']-(X['h60']+X['l60'])/2)}
F600=['wd','on_x','onv_x','gap','agap','prev_x','r30_x','v30_x','r30_atr','adrv30','clal','o_vs_ph','o_vs_pl','aout','long']
F630=F600+['r60_x','v60_x','adrv60','clal60','long60']
def conds(fl):
    C=[('all',np.ones(n,bool))]
    for f in fl:
        x=np.nan_to_num(X[f],nan=-9e9)
        if f=='wd':
            for w in range(5): C.append((f'wd!={w}',X['wd']!=w))
            C.append(('wd in 2-4',X['wd']>=2)); continue
        if f in('long','long60','aout'): C.append((f'{f}=1',x==1)); C.append((f'{f}=0',x==0)); continue
        qs=np.nanquantile(X[f][IS],[.2,.4,.6,.8])
        for q,v in zip((.2,.4,.6,.8),qs): C.append((f'{f}>=q{q}({v:.2f})',x>=v)); C.append((f'{f}<q{q}({v:.2f})',(x<v)&(x>-9e8)))
    return C
def sizes(sysn):
    S=[(f'fix{k}',np.full(n,k)) for k in (3,4,5,6,8,10,12,15)]
    if sysn in risk:
        rk=np.maximum(risk[sysn],1)
        for R in (500,750,1000,1250,1500): S.append((f'risk${R}',np.minimum(np.floor(R/(2*rk)),20)))
    return S
res=[]
for sysn in T:
    fl=F630 if 'g630' in sysn or 's630' in sysn else F600
    C1=conds(fl); SZ=sizes(sysn)
    # single conditions first
    sc=[]
    for cn,cm in C1:
        for sn,sz in SZ:
            tab=daytab(sysn,cm,sz); p,f,md=stats(tab,'IS',10); sc.append((p,-f,cn,sn)); res.append((p,f,md,sysn,cn,sn))
    # pairs among the 12 best single conditions (by best pass over sizes)
    bestc={}
    for p,nf,cn,sn in sc: bestc[cn]=max(bestc.get(cn,0),p)
    top=[c for c,_ in sorted(bestc.items(),key=lambda x:-x[1]) if c!='all'][:12]; cd=dict(C1)
    for a,b in itertools.combinations(top,2):
        if a.split('>=')[0].split('<')[0]==b.split('>=')[0].split('<')[0]: continue
        m=cd[a]&cd[b]
        for sn,sz in SZ:
            p,f,md=stats(daytab(sysn,m,sz),'IS',10); res.append((p,f,md,sysn,a+' & '+b,sn))
    print(sysn,'done',max(r[0] for r in res if r[3]==sysn),flush=True)
res.sort(key=lambda r:(-r[0],r[1]))
import pickle; pickle.dump(res,open('search_res.pkl','wb'))
for r in res[:40]: print(f"IS pass10 {r[0]:5.1f} fail {r[1]:5.1f} med {r[2]} | {r[3]} | {r[4]} | {r[5]}")
