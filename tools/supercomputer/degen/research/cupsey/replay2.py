import pickle,numpy as np,sys
from replay import run,fwd
D,ev=run('/tmp/cup/rec1.pkl'); coins=D['coins']; mid=np.median([e[1] for e in ev])
for cell in [(30,5e3,2e4,0.6,40,60),(120,3e3,1e4,1.0,20,30),(120,3e3,1e4,1.0,20,60)]:
  amax,mclo,mchi,rmin,nbmin,hold=cell
  for lat in (9,11):
    pick={}
    for m,T,age,mc,rl,r15,nb,vol,bs,uh in ev:
        if age<=amax and mclo<=mc<mchi and rl>=rmin and nb>=nbmin and m not in pick: pick[m]=T
    h={'h1':[],'h2':[]}
    for m,T in pick.items():
        r=fwd(coins[m],T,lat,hold)
        if r is not None: h['h1' if T<mid else 'h2'].append(r)
    s=[]
    for k in('h1','h2'):
        a=sorted(h[k]); s.append('%s n%d mean %+.1f%% win %.0f%% w/o best3 %+.1f%%'%(k,len(a),100*np.mean(a),100*np.mean(np.array(a)>0),100*np.mean(a[:-3])))
    print(cell,'lat',lat,' | '.join(s))
