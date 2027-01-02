# thermal tube (BB20/2, fibs inside) + live FVG + 12 gates, NY 09:30-15:30 entries, flat by 16:00. Pick on 2020-24.
import sys,os,itertools; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars, numpy as np
W_=os.path.dirname(os.path.abspath(__file__))
B=bars.load('nq','1m'); tod=B.hour.astype(np.int32)*60+B.minute.astype(np.int32)
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; N=len(c)
ud,dayid=np.unique(B.ny_date,return_inverse=True); dayid=dayid.astype(np.int64); mins=(tod-18*60)%1440
dstr=np.array([str(d) for d in ud])
TFS=[1,3,5,10,15,30,45,60,120,240,480,720]
cf=W_+'/ST.npy'
if os.path.exists(cf) and np.load(cf).shape[1]==N: ST=np.load(cf)
else:   # same gate math as tools/reader/study/ladder.py
    ST=np.zeros((12,N),np.int8)
    for ti,tf in enumerate(TFS):
        key=dayid*10000+mins//tf; s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,N-1]
        H=np.maximum.reduceat(h,s); L=np.minimum.reduceat(l,s); C=c[e]
        up=np.r_[False,C[1:]>H[:-1]]; dn=np.r_[False,C[1:]<L[:-1]]
        sig=np.where(up,1,np.where(dn,-1,0)).astype(np.int8); idx=np.where(sig!=0,np.arange(len(s)),0); idx=np.maximum.accumulate(idx); st=sig[idx]
        kid=np.repeat(np.arange(len(s)),e-s+1); last=np.zeros(N,bool); last[e]=True
        ST[ti]=np.where(last,st[kid],np.r_[0,st][kid])
    np.save(cf,ST)
def sma(x,n):
    cs=np.cumsum(np.r_[0,x]); r=np.full(len(x),np.nan); r[n-1:]=(cs[n:]-cs[:-n])/n; return r
FIB=np.array([0,.236,.382,.5,.618,.786,1.0])
def build(tf):
    key=dayid*10000+mins//tf; s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,N-1]
    O=o[s]; H=np.maximum.reduceat(h,s); L=np.minimum.reduceat(l,s); C=c[e]; M=len(C)
    bas=sma(C,20); sd=np.sqrt(np.maximum(sma(C*C,20)-bas**2,0))*np.sqrt(20/19)  # Pine ta.stdev is population? see note
    sd=np.sqrt(np.maximum(sma(C*C,20)-bas**2,0))   # Pine ta.stdev = population stdev (biased) -> use this
    UP=bas+2*sd; DN=bas-2*sd
    G=ST[:,e]; endt=tod[e]+1; st0=tod[s]   # bar end minute (NY), bar start
    # live FVG state as of each bar close (most recent open gap each side, as in the Pine)
    ft=np.full((M,4),np.nan); ut=ub=dt_=db=np.nan
    for i in range(2,M):
        if dayid[s[i]]!=dayid[s[i-2]]: pass
        if ub==ub and L[i]<=ub: ut=ub=np.nan
        if dt_==dt_ and H[i]>=dt_: dt_=db=np.nan
        if L[i]>H[i-2]: ut,ub=L[i],H[i-2]
        if H[i]<L[i-2]: dt_,db=L[i-2],H[i]
        ft[i]=(ut,ub,dt_,db)
    return dict(O=O,H=H,L=L,C=C,M=M,UP=UP,DN=DN,G=G,endt=endt,st0=st0,day=dayid[s],ft=ft)
CACHE={}
def run(tf,gmin,stopm,tgt,needF=True,levels=(1,2,3)):
    if tf not in CACHE: CACHE[tf]=build(tf)
    D=CACHE[tf]; O,H,L,C,M,UP,DN,G,endt,st0,day,ft=[D[k] for k in 'O H L C M UP DN G endt st0 day ft'.split()]
    TR=[]; i=21
    while i<M-1:
        if not (st0[i]>=570 and endt[i]<=930) or not (UP[i]>DN[i]): i+=1; continue
        Wd=UP[i]-DN[i]; lv=DN[i]+FIB*Wd; tol=0.05*Wd; sig=0
        nu=(G[:,i]==1).sum(); nd=(G[:,i]==-1).sum()
        if nu>=gmin and C[i]>O[i]:
            gt,gb=ft[i-1,0],ft[i-1,1]
            for k in levels:
                if L[i]<=lv[k]+tol and C[i]>lv[k]:
                    if needF and not (gt==gt and L[i]<=gt and C[i]>gb and gb<=lv[k]+tol and gt>=lv[k]-tol): continue
                    sig=1; stp=(min(gb,L[i]) if needF else L[i])-1 if stopm=='fvg' else min(DN[i],L[i])-1; break
        if not sig and nd>=gmin and C[i]<O[i]:
            gt,gb=ft[i-1,2],ft[i-1,3]
            for k in levels:
                j=6-k
                if H[i]>=lv[j]-tol and C[i]<lv[j]:
                    if needF and not (gt==gt and H[i]>=gb and C[i]<gt and gt>=lv[j]-tol and gb<=lv[j]+tol): continue
                    sig=-1; stp=(max(gt,H[i]) if needF else H[i])+1 if stopm=='fvg' else max(UP[i],H[i])+1; break
        if not sig: i+=1; continue
        ent=C[i]; risk=abs(ent-stp)
        if risk<3 or risk>80: i+=1; continue
        tp=(lv[5] if sig==1 else lv[1]) if tgt=='fib' else ent+sig*tgt*risk
        if (tp-ent)*sig<risk: i+=1; continue
        mae=0; out=None; j=i
        while j+1<M and day[j+1]==day[i] and endt[j+1]<=960:
            j+=1
            adv=(ent-L[j]) if sig==1 else (H[j]-ent)
            if (L[j]<=stp if sig==1 else H[j]>=stp): out=stp; mae=max(mae,risk); break
            mae=max(mae,adv)
            if (H[j]>=tp if sig==1 else L[j]<=tp): out=tp; break
        if out is None: out=C[j]
        TR.append((dstr[day[i]],sig*(out-ent)-0.5,mae)); i=j+1
    return TR
def yr(TR):
    y={}
    for d,p,m in TR: y[d[:4]]=y.get(d[:4],0)+p
    return y
if __name__=='__main__':
    res=[]
    for tf,gm,sm,tg in itertools.product((5,15),(7,9),('fvg','wall'),(2.0,3.0,'fib')):
        TR=run(tf,gm,sm,tg); y=yr(TR); a=sum(v for k,v in y.items() if k<='2024'); n=sum(1 for t in TR if t[0]<'2025')
        res.append((a,tf,gm,sm,tg,len(TR),y)); print(f"{tf}m g>={gm} stop={sm:4s} tgt={tg!s:4s} n{len(TR):4d} 20-24 {a:+7.0f} | "+" ".join(f"{k}:{v:+.0f}" for k,v in sorted(y.items())),flush=True)
