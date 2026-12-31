# Sizing family (48 variants). Entries/exits = base run(30,1.0,True,600). Size set once per day before the open.
import itertools, numpy as np
exec(open('noise_opt.py').read().split("res=[]")[0])
base=run(30,1.0,True,600)
alld=list(pre.keys())                      # every eligible day (incl. no-trade days)
dayp={}
for d,p,m in base: dayp[d]=dayp.get(d,0)+p
# 14-day sigma of RTH close-to-close returns x price (points), known before the open of day d
cl=np.array([C[days[x][959]] for x in dl]); pos_={x:i for i,x in enumerate(dl)}
sigpts={}
for d in alld:
    k=pos_[d]; r=cl[k-14:k]/cl[k-15:k-1]-1; sigpts[d]=r.std()*cl[k-1]
raw={d:1/sigpts[d] for d in alld}
tdays=sorted(set(d for d,_,_ in base))
norm=np.mean([raw[d] for d in tdays if d<'2025'])   # average size on 2020-24 trade days = 1
# shadow 1-lot daily equity (before day d) for filter / throttle / new-high
eqb={};eq=0;hist=[];pk=0;state={}
for d in alld:
    state[d]=(eq,pk,list(hist[-100:]))
    eq+=dayp.get(d,0); pk=max(pk,eq); hist.append(eq)
VOL={'none':None,'c0.5-2':(0.5,2),'c0.25-3':(0.25,3),'uncap':(0,1e9)}
FIL={'nofilt':None,'N50->0':(50,0.0),'N100->0.5':(100,0.5)}
THR={'nothr':None,'dd1000':1000}
SCL={'x1.0':1.0,'x1.25':1.25}
def size(d,v,f,t,s):
    z=1.0
    if VOL[v]: lo,hi=VOL[v]; z=min(max(raw[d]/norm,lo),hi)
    e,p,h=state[d]
    if FIL[f]:
        N,low=FIL[f]
        if len(h)>=N and e<=np.mean(h[-N:]): z*=low
    if THR[t] and e-p<=-THR[t]: z*=0.5
    if SCL[s]!=1.0 and len(h) and e>=p and e>0: z*=SCL[s]
    return z
def stat(rows,lo=None,hi=None):
    dp={}
    for d,p,m in rows:
        if (lo is None or d>=lo) and (hi is None or d<hi): dp[d]=dp.get(d,0)+p
    eq=pk=dd=0
    for d in sorted(dp): eq+=dp[d]; pk=max(pk,eq); dd=min(dd,eq-pk)
    return eq,dd,(min(dp.values()) if dp else 0)
V48=[]
for v,f,t,s in itertools.product(VOL,FIL,THR,SCL):
    sz={d:size(d,v,f,t,s) for d in tdays}
    rows=[(d,p*sz[d],m*sz[d]) for d,p,m in base]
    V48.append(((v,f,t,s),rows,sz))
print("norm",round(norm,5),"base",[round(x) for x in stat(base)])
print("variant | full pts / maxDD / worstday | avg size | 2025 2026")
for i,(k,rows,sz) in enumerate(V48):
    tot,dd,wd=stat(rows); y=lambda Y:stat(rows,f'{Y}',f'{Y+1}')[0]
    print(f"{i:2d} {'/'.join(k):32s} {tot:+7.0f} / {dd:6.0f} / {wd:5.0f} | {np.mean(list(sz.values())):.2f} | {y(2025):+.0f} {y(2026):+.0f}")
print("WALK-FORWARD")
wf=0;wb=0;wins={};pick_rows=[]
for Y in range(2022,2027):
    best=max(range(48),key=lambda i:(lambda t:t[0]/abs(t[1]) if t[1] else 0)(stat(V48[i][1],None,f'{Y}')))
    wins[best]=wins.get(best,0)+1
    r=stat(V48[best][1],f'{Y}',f'{Y+1}'); b=stat(base,f'{Y}',f'{Y+1}')
    wf+=r[0]; wb+=b[0]
    print(Y,best,'/'.join(V48[best][0]),f"var {r[0]:+.0f} dd {r[1]:.0f} wd {r[2]:.0f} | base {b[0]:+.0f} dd {b[1]:.0f} wd {b[2]:.0f}")
    pick_rows+=[x for x in V48[best][1] if f'{Y}'<=x[0]<f'{Y+1}']
print("WF sum",round(wf),"base sum",round(wb),"wins",wins)
print("WF stitched",[round(x) for x in stat(pick_rows)],"base 22-26",[round(x) for x in stat(base,'2022')])
import pickle; pickle.dump((V48,wins,pick_rows),open('sizing.pkl','wb'))
