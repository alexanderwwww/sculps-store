# Find recent real days (NQ 1m, Dukascopy) where burn & swallow hit TARGET, same rules as the Pine; draw the best one.
import sys; MODE=int(sys.argv[1]) if len(sys.argv)>1 else 1
sys.path.insert(0,'lib'); import bars, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
B=bars.load('nq','1m'); o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; tod=B.hour.astype(int)*60+B.minute.astype(int); dd=B.ny_date
days=np.unique(dd); days=days[days>=np.datetime64('2026-09-01')]
bd=abs(c-o); ab=np.convolve(bd,np.ones(20)/20)[:len(bd)]
ATH=ZoneInfo('Europe/Athens'); res=[]
prev=None
for D in np.unique(dd):
    ix=np.flatnonzero(dd==D)
    if len(ix)<600: prev=ix; continue
    if prev is None: prev=ix; continue
    pdH,pdL=h[prev].max(),l[prev].min(); prev=ix
    t=tod[ix]; A=ix[(t>=18*60)|(t<120)]; L=ix[(t>=120)&(t<480)]; NYw=ix[(t>=570)&(t<900)]
    if len(A)==0 or len(L)==0 or len(NYw)==0: continue
    aH,aL=h[A].max(),l[A].min(); lH,lL,lC=h[L].max(),l[L].min(),c[L[-1]]
    burned=lH>aH and lL>=aL and lC<aH; burnBar=None; done=False; trade=None; cnt=0; trades=0
    for i in NYw:
        cnt+=1
        if trade is None and any(h[i]>lv and c[i]<lv for lv in (pdH,aH,lH)): burnBar=i
        sw=c[i]<o[i] and bd[i]>=1.5*ab[i] and c[i]<min(min(o[i-k],c[i-k]) for k in (1,2,3))
        armed=(burned and not done and cnt<=60) or (MODE==2 and burnBar is not None and i-burnBar<=60)
        if trade is None and armed and sw and trades<3:
            st=h[i-2:i+1].max()+0.25; cand=[x for x in (pdL,aL,lL) if x<c[i]]; tg=max(cand) if cand else None
            trade=[i,c[i],st,tg]; done=True; burnBar=None; trades+=1
        elif trade is not None and i>trade[0]:
            j,e,st,tg=trade
            if h[i]>=st: res.append((D,j,i,e,st,tg,'STOP',-(st-e))); trade=None
            elif tg is not None and l[i]<=tg: res.append((D,j,i,e,st,tg,'TARGET',e-tg)); trade=None
            elif tod[i]>=955: res.append((D,j,i,e,st,tg,'OUT',e-c[i])); trade=None
    if trade is not None: j,e,st,tg=trade; i=NYw[-1]; res.append((D,j,i,e,st,tg,'OUT',e-c[i]))
r=np.array([x[7] for x in res]); yy=np.array([str(x[0])[:4] for x in res]); print('ALL trades',len(r),'win',f'{100*(r>0).mean():.0f}%','pts',round(r.sum()))
for Y in sorted(set(yy)): m=yy==Y; print(Y,m.sum(),f'{100*(r[m]>0).mean():.0f}%',round(r[m].sum()),'pts'); 
raise SystemExit
for x in res[-15:]: print(x[0],dt.datetime.fromtimestamp(B.t[x[1]],ATH).strftime('%H:%M'),x[6],round(x[7],1))
W=[x for x in res if x[6]=='TARGET']; best=max(W[-8:],key=lambda x:x[7]); print('draw',best[0])
D,j,k,e,st,tg,_,_=best; a=j-90; b=k+30
fig,ax=plt.subplots(figsize=(18,8.5),facecolor='#131722'); ax.set_facecolor('#131722')
for i in range(a,b):
    col='#089981' if c[i]>=o[i] else '#f23645'; x=i-a
    ax.vlines(x,l[i],h[i],color=col,lw=0.7); ax.add_patch(plt.Rectangle((x-0.35,min(o[i],c[i])),0.7,max(abs(c[i]-o[i]),0.3),color=col))
ix=np.flatnonzero(dd==D); t=tod[ix]; A=ix[(t>=18*60)|(t<120)]; L=ix[(t>=120)&(t<480)]
for v,nm,col in ((h[A].max(),'Asia high','#ffb000'),(h[L].max(),'London high','#ffb000'),(l[A].min(),'Asia low','#00e5ff'),(l[L].min(),'London low','#00e5ff')):
    if l[a:b].min()-40<v<h[a:b].max()+40: ax.axhline(v,color=col,lw=1.2,alpha=0.8); ax.text(b-a+1,v,nm,color=col,fontsize=9,va='center')
x=j-a
ax.annotate('① SELL here\n(big red candle\nswallows the last 3)',(x,h[j]),(x-25,h[j]+30),color='white',fontsize=10,fontweight='bold',ha='center',bbox=dict(boxstyle='round',fc='#ff2bd6',alpha=0.9,ec='none'),arrowprops=dict(arrowstyle='->',color='#ff2bd6',lw=2))
ax.plot([x,k-a],[st,st],color='#ff5252',lw=2); ax.text(x+2,st+2,f'② stop {st:.2f}  (above the last 3 candles)',color='#ff5252',fontsize=10,va='bottom')
ax.plot([x,k-a],[tg,tg],color='#00e676',lw=2); ax.text(x+2,tg-2,f'③ target {tg:.2f}  (next liquidity below)',color='#00e676',fontsize=10,va='top')
ax.text(k-a+1,tg,' TARGET HIT',color='#00e676',fontsize=11,fontweight='bold',va='center')
tk=list(range(0,b-a,15)); ax.set_xticks(tk); ax.set_xticklabels([dt.datetime.fromtimestamp(B.t[a+q],ATH).strftime('%H:%M') for q in tk],color='#b2b5be',fontsize=8)
ax.yaxis.tick_right(); ax.tick_params(colors='#b2b5be',labelsize=8); ax.grid(color='#1e222d',lw=0.7); [s.set_color('#2a2e39') for s in ax.spines.values()]
ax.set_xlim(-2,b-a+18)
ax.set_title(f"How to trade burn & swallow · real Nasdaq 1m · {D} · times in Athens · +{e-tg:.0f} pts = ${(e-tg)*2*10:,.0f} on 10 micro",color='#d1d4dc',fontsize=11,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/how-to-trade-burn-swallow.png',dpi=110,facecolor='#131722')
