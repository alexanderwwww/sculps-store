import sys; sys.path.insert(0,'.'); sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import eng, sig, grid1, numpy as np
st,pu=sig.f_ema('nq','4h',9,21); sl=sig.stop_pts('nq','fix',100)
X=eng.data('nq'); a,b=eng.WIN['full2026']; m=(X['date']>=np.datetime64(a))&(X['date']<=np.datetime64(b)); ix=np.nonzero(m)[0]; s0,s1=ix[0],ix[-1]+1
A=eng.ACCT['D_eval150']; stw=st[s0:s1].copy(); stw[0]=0
r=eng.run(X['o'][s0:s1],X['h'][s0:s1],X['l'][s0:s1],X['c'][s0:s1],X['sm'][s0:s1],X['dayid'][s0:s1],stw,pu[s0:s1].copy(),sl[s0:s1],2.0,1.5,A['start'],A['room'],A['lock'],A['dll0'],A['sw'],A['tgt'],A['cons'],float(A['maxq']),2000.,3.,0.5,1.,300.,300.,5,100.,3,0.5,50.,1,0,1)
days=np.unique(X['dayid'][s0:s1]); dp=r[0][days-X['dayid'][s0]]
dd=np.datetime64('2020-01-01')+days.astype('timedelta64[D]')
for i in np.nonzero(dp<-2100)[0]: print(dd[i], round(dp[i]), 'burn',r[1][days[i]-X['dayid'][s0]], 'pass', r[2][days[i]-X['dayid'][s0]])
