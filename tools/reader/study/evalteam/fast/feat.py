# Pre-entry day features for NQ (all known at 10:00 NY unless named *_60 = known at 10:30). No lookahead: averages use prior days only.
import sys,collections,pickle,datetime as dt,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars
B=bars.load('nq','1m'); O,H,L,C,V=B.o,B.h,B.l,B.c,B.v
M=B.hour.astype(np.int32)*60+B.minute.astype(np.int32); dates=B.ny_date.astype(str)
# group indices per trading date
bounds=np.flatnonzero(np.r_[True,dates[1:]!=dates[:-1],True])
rows=[]
for a,b in zip(bounds[:-1],bounds[1:]):
    d=dates[a]; m=M[a:b]; ix=np.arange(a,b)
    on=ix[(m>=1080)|(m<570)]; rth=ix[(m>=570)&(m<960)]
    if len(rth)<380 or m[(m>=570)&(m<960)][0]!=570: continue
    mm=dict(zip(M[rth].tolist(),rth.tolist()))
    if 959 not in mm or 599 not in mm or 629 not in mm: continue
    f30=rth[(M[rth]<600)]; f60=rth[(M[rth]<630)]
    rows.append(dict(d=d,o=O[mm[570]],c=C[mm[959]],h=H[rth].max(),l=L[rth].min(),
      onh=H[on].max() if len(on) else np.nan,onl=L[on].min() if len(on) else np.nan,onv=V[on].sum() if len(on) else np.nan,
      h30=H[f30].max(),l30=L[f30].min(),c30=C[mm[599]],v30=V[f30].sum(),
      h60=H[f60].max(),l60=L[f60].min(),c60=C[mm[629]],v60=V[f60].sum(),wd=dt.date.fromisoformat(d).weekday()))
F={k:np.array([r[k] for r in rows]) for k in rows[0]}
n=len(rows)
def pavg(x,w=20):
    out=np.full(n,np.nan)
    for i in range(w,n): out[i]=np.nanmean(x[i-w:i])
    return out
rng=F['h']-F['l']; atr=pavg(rng); onr=F['onh']-F['onl']; r30=F['h30']-F['l30']; r60=F['h60']-F['l60']
pc=np.r_[np.nan,F['c'][:-1]]; ph=np.r_[np.nan,F['h'][:-1]]; pl=np.r_[np.nan,F['l'][:-1]]; prng=np.r_[np.nan,rng[:-1]]
X=dict(d=F['d'],wd=F['wd'],atr=atr,
  on_x=onr/pavg(onr), onv_x=F['onv']/pavg(F['onv']),
  gap=(F['o']-pc)/atr, agap=np.abs(F['o']-pc)/atr,
  prev_x=prng/atr,
  r30_x=r30/pavg(r30), v30_x=F['v30']/pavg(F['v30']), r30_atr=r30/atr,
  drv30=(F['c30']-F['o'])/atr, clv30=(F['c30']-F['l30'])/np.maximum(r30,1e-9),
  r60_x=r60/pavg(r60), v60_x=F['v60']/pavg(F['v60']), drv60=(F['c60']-F['o'])/atr,
  o_vs_ph=(F['o']-ph)/atr, o_vs_pl=(F['o']-pl)/atr,
  c30_out=np.where(F['c30']>ph,1,np.where(F['c30']<pl,-1,0)),   # 10:00 price outside prior day range
  o_in_on=((F['o']<=F['onh'])&(F['o']>=F['onl'])).astype(int),
  # outcomes (NOT features)
  Y_trend=np.abs(F['c']-F['o'])/np.maximum(rng,1e-9), Y_move=(F['c']-F['c30'])/atr, Y_rng=rng/atr,
  o=F['o'],c=F['c'],c30=F['c30'],c60=F['c60'],h30=F['h30'],l30=F['l30'],h60=F['h60'],l60=F['l60'])
pickle.dump(X,open('feat.pkl','wb')); print(n,X['d'][0],X['d'][-1])
