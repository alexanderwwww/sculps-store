# Replay "Cupsey-like" trigger on the chain recordings: fresh pump.fun coin, early momentum, crowd of buyers.
import pickle,sys,numpy as np,itertools,json
def run(pk):
    D=pickle.load(open(pk,'rb')); coins=D['coins']; born=D['born']; sol=D['sol'][-1][1] if D['sol'] else 70
    ev=[]
    for m,A in coins.items():
        b=born.get(m)
        if b is None: continue
        t=A[:,0]; px=A[:,4]; buy=A[:,1]; s=A[:,2]; u=A[:,6]
        mc=A[:,5]*sol
        # evaluate every 2 s from age 5..120 s
        for age in range(5,121,3):
            T=b+age; i=np.searchsorted(t,T,side='right')-1
            if i<5: continue
            if t[i]<T-60: continue
            j60=np.searchsorted(t,T-60); j15=np.searchsorted(t,T-15)
            p=px[i]; p0=px[max(j60-1,0)] if j60>0 else px[0]
            w=slice(min(j60,i),i+1)
            nb=len(set(u[w][buy[w]==1])); vol=s[w].sum(); bs=s[w][buy[w]==1].sum()/max(vol,1e-9)
            hi=px[w].max()
            ev.append((m,T,age,mc[i],p/px[0]-1,p/px[max(j15-1,0)]-1,nb,vol*sol,bs,p/hi-1))
    return D,ev
def fwd(A,T,lat,hold,tp=None,sl=None,cost=0.07):
    t=A[:,0];px=A[:,4]
    i=np.searchsorted(t,T+lat)
    if i>=len(t): return None
    p0=px[i]; end=T+lat+hold
    j=np.searchsorted(t,end)
    seg=px[i:j+1]; ts=t[i:j+1]
    for k in range(len(seg)):
        r=seg[k]/p0-1
        if (tp and r>=tp) or (sl and r<=-sl):
            jj=np.searchsorted(t,ts[k]+9); jj=min(jj,len(px)-1); return px[jj]/p0-1-cost
    jj=min(np.searchsorted(t,end+9),len(px)-1)
    return px[jj]/p0-1-cost
if __name__=='__main__':
    for pk in sys.argv[1:]:
        D,ev=run(pk); coins=D['coins']
        ts=[e[1] for e in ev]; mid=np.median(ts)
        print(pk,'moments',len(ev))
        res=[]
        for amax,mclo,mchi,rmin,nbmin,hold in itertools.product([30,60,120],[3e3,5e3],[1e4,2e4],[0.3,0.6,1.0],[20,40,60],[30,60,180]):
            pick={}
            for e in ev:
                m,T,age,mc,rl,r15,nb,vol,bs,uh=e
                if age<=amax and mclo<=mc<mchi and rl>=rmin and nb>=nbmin and m not in pick: pick[m]=T
            out={'h1':[],'h2':[]}
            for m,T in pick.items():
                r=fwd(coins[m],T,9,hold)
                if r is not None: out['h1' if T<mid else 'h2'].append(r)
            if len(out['h1'])>=10 and len(out['h2'])>=10:
                res.append(((amax,mclo,mchi,rmin,nbmin,hold),len(out['h1']),np.mean(out['h1']),np.median(out['h1']),len(out['h2']),np.mean(out['h2']),np.median(out['h2'])))
        res.sort(key=lambda r:-r[2])
        print('cells',len(res),'h1>0',sum(r[2]>0 for r in res),'both>0',sum(r[2]>0 and r[5]>0 for r in res))
        for r in res[:5]+[r for r in res if r[2]>0 and r[5]>0][:12]: print(r[0],'h1 n%d mean %+.1f%% med %+.1f%% | h2 n%d mean %+.1f%% med %+.1f%%'%(r[1],100*r[2],100*r[3],r[4],100*r[5],100*r[6]))
