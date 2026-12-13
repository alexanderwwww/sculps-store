import sys; sys.path.insert(0,'.'); sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import eng, sig, numpy as np
st,pu=sig.f_ema('nq','4h',9,21); sl=sig.stop_pts('nq','fix',40)
X=eng.data('nq'); a,b=eng.WIN['tune']; m=(X['date']>=np.datetime64(a))&(X['date']<=np.datetime64(b)); ix=np.nonzero(m)[0]; s0,s1=ix[0],ix[-1]+1
eng.ACCT['BIG']=dict(start=1e7,room=1e6,lock=2e7,dll0=1e9,sw=0.,tgt=0.,cons=0.,maxq=1000)
for acc in ('BIG','B_direct50'):
  A=eng.ACCT[acc]; stw=st[s0:s1].copy(); stw[0]=0
  r=eng.run(X['o'][s0:s1],X['h'][s0:s1],X['l'][s0:s1],X['c'][s0:s1],X['sm'][s0:s1],X['dayid'][s0:s1],stw,pu[s0:s1].copy(),sl[s0:s1],2.0,1.5,A['start'],A['room'],A['lock'],A['dll0'],A['sw'],A['tgt'],A['cons'],float(A['maxq']),2000.,3.,0.5,1.,100.,100.,1,0.,0,1.,0.,1,0,1)
  dp=r[0]; days=np.unique(X['dayid'][s0:s1])-X['dayid'][s0]; dp=dp[days]; cum=np.cumsum(dp)
  print(acc,'total',cum[-1],'maxDD',(np.maximum.accumulate(cum)-cum).max(),'burn days',np.nonzero(r[1][days])[0], 'trades',r[4])
  if acc=='B_direct50': print(np.round(cum[:40]))
