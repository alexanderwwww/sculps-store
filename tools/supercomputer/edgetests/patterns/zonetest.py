# Alex 21 Dec 2026: "Test entry rules" for the zones + FVG indicator. Nasdaq, real costs (1 pt round trip).
# Learn on 2025, check on 2026. Zones exactly as zones.pine builds them.
import sys, numpy as np, itertools, datetime as dt
sys.path.insert(0,'lib'); import bars
COST=1.0
def ema(x,n):
    out=np.empty_like(x); a=2/(n+1); out[0]=x[0]
    for i in range(1,len(x)): out[i]=a*x[i]+(1-a)*out[i-1]
    return out
def events(tf, impM=1.5):
    B=bars.load('nq',tf); o,h,l,c=B.o,B.h,B.l,B.c; N=len(c)
    yr=np.array([d.astype('datetime64[Y]').astype(int)+1970 for d in B.ny_date])
    tr=np.r_[h[0]-l[0],np.maximum(h[1:]-l[1:],np.maximum(abs(h[1:]-c[:-1]),abs(l[1:]-c[:-1])))]
    atr=np.zeros(N); atr[0]=tr[0]
    for i in range(1,N): atr[i]=(atr[i-1]*13+tr[i])/14
    e50=ema(c,50); e200=ema(c,200)
    st=np.argmax(yr>=2025)-300
    zones=[]; gaps=[]; ev=[]
    for i in range(st,N):
        for g in gaps[:]:
            if g[0]==1 and l[i]<g[1]: g[1]=max(l[i],g[2])
            if g[0]==-1 and h[i]>g[2]: g[2]=min(h[i],g[1])
            if g[1]-g[2]<=0: gaps.remove(g)
        gd=1 if l[i]>h[i-2] and l[i]-h[i-2]>=.2*atr[i] else -1 if h[i]<l[i-2] and l[i-2]-h[i]>=.2*atr[i] else 0
        if gd:
            gaps.append([gd, l[i] if gd==1 else l[i-2], h[i-2] if gd==1 else h[i]])
            if sum(x[0]==gd for x in gaps)>6: gaps.remove([x for x in gaps if x[0]==gd][0])
        for z in zones[:]:
            d,zt,zb=z['d'],z['t'],z['b']
            inn=h[i]>=zb and l[i]<=zt and i>z['born']+1
            if inn and not z['in']:
                z['tc']+=1
                fvg=any(g[0]==d and g[1]>=zb and g[2]<=zt for g in gaps)
                ev.append(dict(i=i,d=d,t=zt,b=zb,tc=z['tc'],p=z['p'],fvg=fvg,yr=yr[i],atr=atr[i],
                               trend=(e50[i]>e50[i-10]) if d==1 else (e50[i]<e50[i-10]),
                               big=(c[i]>e200[i]) if d==1 else (c[i]<e200[i]), age=i-z['born']))
            z['in']=inn
            if (c[i]<zb if d==1 else c[i]>zt): zones.remove(z)
        if abs(c[i]-o[i])>impM*atr[i]:
            n=0
            for k in range(1,4):
                if abs(c[i-k]-o[i-k])<=.5*atr[i-k]: n+=1
                else: break
            if n:
                hi=h[i-n:i].max();lo=l[i-n:i].min();bh=np.maximum(o,c)[i-n:i].max();bl=np.minimum(o,c)[i-n:i].min()
                d=1 if c[i]>o[i] and c[i]>hi else -1 if c[i]<o[i] and c[i]<lo else 0
                if d:
                    zt,zb=(bh,lo) if d==1 else (hi,bl)
                    if not any(x['d']==d and zt>=x['b'] and zb<=x['t'] for x in zones):
                        zones.append(dict(d=d,t=zt,b=zb,born=i,tc=0,p=abs(c[i]-o[i])/atr[i],**{'in':False}))
                        if sum(x['d']==d for x in zones)>8: zones.remove([x for x in zones if x['d']==d][0])
    return (o,h,l,c,atr,N),ev
def trade(D,e,entry,stopk,tgt,hold):
    o,h,l,c,atr,N=D; i=e['i']; d=e['d']; zt,zb=e['t'],e['b']; a=e['atr']
    stop = zb-stopk*a if d==1 else zt+stopk*a
    if entry=='edge':   # limit at the zone edge, filled on the touch bar
        px = min(zt,o[i]) if d==1 else max(zb,o[i]); j0=i
        if (l[i]<=stop if d==1 else h[i]>=stop): return (stop-px)*d-COST   # same-bar stop, counted as loss
        j0=i+1
    elif entry=='mid':
        mid=(zt+zb)/2
        if not (l[i]<=mid if d==1 else h[i]>=mid): return None
        px=min(mid,o[i]) if d==1 else max(mid,o[i])
        if (l[i]<=stop if d==1 else h[i]>=stop): return (stop-px)*d-COST
        j0=i+1
    else:  # confirm: first close back out of the zone in our direction within 6 bars
        px=None
        for j in range(i,min(N,i+6)):
            if (l[j]<=stop if d==1 else h[j]>=stop): return None
            if (c[j]>zt and c[j]>o[j]) if d==1 else (c[j]<zb and c[j]<o[j]): px=c[j]; j0=j+1; break
        if px is None: return None
    risk=abs(px-stop)
    if risk<=0: return None
    tp=px+d*tgt*risk
    for j in range(j0,min(N,j0+hold)):
        if (l[j]<=stop if d==1 else h[j]>=stop): return (stop-px)*d-COST
        if (h[j]>=tp if d==1 else l[j]<=tp): return (tp-px)*d-COST
    return (c[min(N-1,j0+hold-1)]-px)*d-COST
if __name__=='__main__':
    rows=[]
    for tf in ('15m','30m','1h','2h'):
        D,ev=events(tf); print(tf,'touch events',len(ev),flush=True)
        for entry,stopk,tgt,hold,fresh,filt in itertools.product(('edge','mid','confirm'),(0.1,0.5),(1,1.5,2,3),(40,),
                                                                    ('first','<=2'),('none','fvg','trend','big','trend+big','fvg+trend','power2')):
            out={2025:[],2026:[]}
            for e in ev:
                if e['yr'] not in out: continue
                if fresh=='first' and e['tc']!=1: continue
                if fresh=='<=2' and e['tc']>2: continue
                if filt=='fvg' and not e['fvg']: continue
                if 'trend' in filt and not e['trend']: continue
                if 'big' in filt and not e['big']: continue
                if filt=='fvg+trend' and not e['fvg']: continue
                if filt=='power2' and e['p']<2: continue
                r=trade(D,e,entry,stopk,tgt,hold)
                if r is not None: out[e['yr']].append(r)
            a,b=np.array(out[2025]),np.array(out[2026])
            if len(a)<20 or len(b)<15: continue
            rows.append((tf,entry,stopk,tgt,fresh,filt,len(a),(a>0).mean()*100,a.sum(),len(b),(b>0).mean()*100,b.sum()))
    import json; json.dump(rows,open('zonetest.json','w'))
    good=[r for r in rows if r[8]>0]
    good.sort(key=lambda r:-r[8])
    print('versions',len(rows),'profitable in 2025 (learning)',len(good))
    print('TOP 15 by 2025 points, then how they did in 2026 (unseen):')
    for r in good[:15]:
        print(f"{r[0]:>3} {r[1]:7} stop{r[2]} tgt{r[3]}R {r[4]:5} {r[5]:10} | 2025 n{r[6]} {r[7]:.0f}% {r[8]:+.0f}pts | 2026 n{r[9]} {r[10]:.0f}% {r[11]:+.0f}pts")
    both=[r for r in rows if r[8]>0 and r[11]>0]
    print('profitable in BOTH years:',len(both),'of',len(rows))
    for r in sorted(both,key=lambda r:-min(r[8],r[11]))[:15]:
        print(f"{r[0]:>3} {r[1]:7} stop{r[2]} tgt{r[3]}R {r[4]:5} {r[5]:10} | 2025 n{r[6]} {r[7]:.0f}% {r[8]:+.0f}pts | 2026 n{r[9]} {r[10]:.0f}% {r[11]:+.0f}pts")
