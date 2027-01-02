import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars, numpy as np
B=bars.load('nq','1m'); h,l,c,v=[x.astype(float) for x in (B.h,B.l,B.c,B.v)]; tod=B.hour.astype(np.int32)*60+B.minute.astype(np.int32); dd=B.ny_date
days,di=np.unique(dd,return_inverse=True); starts=np.r_[0,np.flatnonzero(np.diff(di))+1]; ends=np.r_[starts[1:],len(c)]
D=[]; prevH=prevL=np.nan
for k,(a,b) in enumerate(zip(starts,ends)):
    t=tod[a:b]; ix=np.arange(a,b); A=ix[(t>=18*60)|(t<120)]; X=ix[(t>=15*60+59)&(t<=16*60)]
    dH,dL=h[a:b].max(),l[a:b].min()
    if len(A)>=300 and len(X):
        D.append(dict(a=a,b=b,aH=h[A].max(),aL=l[A].min(),x=X[-1],pH=prevH,pL=prevL,day=str(days[k])[:10]))
    prevH,prevL=dH,dL
avgv=np.convolve(v,np.ones(60)/60)[:len(v)]
def run(ctf=15,R=2,buf=10,deadline=10*60+30,minsz=0.0,needprev=True,volx=2.0,tgt=None):
    out=[]
    for d in D:
        a,b,aH,aL,x=d['a'],d['b'],d['aH'],d['aL'],d['x']; rng=aH-aL
        if rng<=0: continue
        t=tod[a:b]; idx=np.arange(a,b); W=idx[(t>=120)&(t<deadline)]
        if len(W)==0: continue
        side=0; ext=None; tries=0; armed=False; burnv=0; i_list=W; j=0
        while j<len(i_list):
            i=i_list[j]
            if side==0:
                if h[i]>aH: side=-1; ext=h[i]; armed=True; burnv=v[i]/max(avgv[i],1e-9)
                elif l[i]<aL: side=1; ext=l[i]; armed=True; burnv=v[i]/max(avgv[i],1e-9)
                j+=1; continue
            ext=max(ext,h[i]) if side==-1 else min(ext,l[i])
            if side==-1: burnv=max(burnv,v[i]/max(avgv[i],1e-9)) if h[i]>=ext else burnv
            else: burnv=max(burnv,v[i]/max(avgv[i],1e-9)) if l[i]<=ext else burnv
            endc=(tod[i]%ctf)==(ctf-1)
            back=(side==-1 and c[i]<aH) or (side==1 and c[i]>aL)
            size=(ext-aH if side==-1 else aL-ext)/rng
            prevok=(not needprev) or (side==-1 and not np.isnan(d['pH']) and ext>d['pH']) or (side==1 and not np.isnan(d['pL']) and ext<d['pL'])
            if armed and endc and back and size>=minsz and prevok and burnv>=volx and tries<R:
                e=c[i]; st=ext+buf*(-side); risk=abs(e-st); tp=e+side*tgt*risk if tgt else None
                tries+=1; res=None; mae=0.0
                for q in range(i+1,x+1):
                    adv=(e-l[q]) if side==1 else (h[q]-e)
                    if (side==-1 and h[q]>=st) or (side==1 and l[q]<=st):
                        mae=max(mae,risk); res=(st-e)*side-0.5; kind='stop'; break
                    mae=max(mae,adv)
                    if tp is not None and ((side==1 and h[q]>=tp) or (side==-1 and l[q]<=tp)):
                        res=tgt*risk-0.5; kind='tgt'; break
                if res is None: out.append((d['day'],(c[x]-e)*side-0.5,mae)); break
                out.append((d['day'],res,mae))
                if kind=='tgt': break
                j=np.searchsorted(i_list,q)
                if j>=len(i_list): break
                continue
            j+=1
    return out
def rep(o,lab):
    yrs={}
    for dday,p,m in o: yrs.setdefault(dday[:4],[]).append(p)
    ins=sum(sum(yrs.get(str(y),[])) for y in range(2020,2025))
    dayp={}
    for dday,p,m in o: dayp[dday]=dayp.get(dday,0)+p
    print(f"{lab}: n{len(o)} days{len(dayp)} 2020-24 {ins:+.0f} | "+" ".join(f"{y}:{sum(yrs.get(str(y),[])):+.0f}(n{len(yrs.get(str(y),[]))})" for y in range(2020,2027))+f" | best day {max(dayp.values()):+.0f} worst {min(dayp.values()):+.0f}")
def save(o,f):
    with open(f,'w') as fh:
        fh.write('date,pnl_pts,mae_pts\n')
        for dday,p,m in o: fh.write(f"{dday},{p:.2f},{m:.2f}\n")
if __name__=='__main__':
    E='/tmp/claude-0/s/243845055370/scratchpad/evalteam/'
    for ms in (0.0,0.1,0.25):
        rep(run(minsz=ms),f'base minsz{ms}')
    base=run(); save(base,E+'trades_finalburn.csv')
    for tg in (2,3):
        rep(run(tgt=tg),f'target {tg}R')
