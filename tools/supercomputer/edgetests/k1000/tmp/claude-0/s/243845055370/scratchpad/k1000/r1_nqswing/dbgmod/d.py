import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing/dbgmod'); sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import eng, sig, numpy as np
st,pu=sig.f_daily_struct('nq',2); sl=sig.stop_pts('nq','fix',40)
X=eng.data('nq')
for w in ('full2026',):
  a,b=eng.WIN[w]; m=(X['date']>=np.datetime64(a))&(X['date']<=np.datetime64(b)); ix=np.nonzero(m)[0]; s0,s1=ix[0],ix[-1]+1
  A=eng.ACCT['D_eval150']; stw=st[s0:s1].copy(); stw[0]=0
  r=eng.run(X['o'][s0:s1],X['h'][s0:s1],X['l'][s0:s1],X['c'][s0:s1],X['sm'][s0:s1],X['dayid'][s0:s1],stw,pu[s0:s1].copy(),sl[s0:s1],2.0,1.5,A['start'],A['room'],A['lock'],A['dll0'],A['sw'],A['tgt'],A['cons'],float(A['maxq']),2000.,0.,0.1,1.,300.,300.,5,150.,2,1.0,150.,1,0,1)
  days=np.unique(X['dayid'][s0:s1]); dp=r[0][days-X['dayid'][s0]]; dd=np.datetime64('2020-01-01')+days.astype('timedelta64[D]')
  for i in np.nonzero(dp<-2100)[0]: print(w,dd[i], round(dp[i]))
  for i in np.nonzero(dp<-2100)[0]:
    mm=X['date']==dd[i]; print(' bars',mm.sum(),'first sm',X['sm'][mm][0], 'open',X['o'][mm][0],'prev close',X['c'][np.nonzero(mm)[0][0]-1])
