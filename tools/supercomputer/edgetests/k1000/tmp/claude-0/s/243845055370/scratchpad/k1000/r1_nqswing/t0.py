import sys,time; sys.path.insert(0,'.'); sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import eng, sig, numpy as np
t=time.time()
st,pu=sig.f_piv_break('nq','1h','4h',2,hours=(600,960)); sl=sig.stop_pts('nq','fix',100)
print('sig',time.time()-t)
eng.ACCT['BIG']=dict(start=1e7,room=1e6,lock=2e7,dll0=1e9,sw=0.,tgt=0.,cons=0.,maxq=40)
for fl in (0,1):
  t=time.time()
  r=eng.evaluate('nq',st,sl,dict(QFIX=10,TRA=200,TR=200,HD=3,FLAT=fl,REENT=1),'BIG','test',rule_day=1e9,pul=pu); print(fl,r,time.time()-t)
for a in ('A_eval50','B_direct50','C_direct150','D_eval150'):
  r=eng.evaluate('nq',st,sl,dict(QFIX=10,TRA=200,TR=200,HD=3,FLAT=1,REENT=1),a,'test',pul=pu); print(a,{k:(round(v) if isinstance(v,float) else v) for k,v in r.items()})
