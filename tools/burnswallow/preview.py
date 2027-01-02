# Preview of burn & swallow on real 1m Nasdaq (Hyperliquid XYZ100), same rules as the Pine.
import json, sys, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
NY=ZoneInfo('America/New_York'); ATH=ZoneInfo('Europe/Athens'); DAY=int(sys.argv[1])
C=json.load(open('x1.json')); T=np.array([x['t'] for x in C])
o,h,l,c=[np.array([float(x[k]) for x in C]) for k in 'ohlc']
ts=lambda d,H,M: int(dt.datetime(2026,12,d,H,M,tzinfo=NY).timestamp()*1000)
def rng(a,b): m=(T>=a)&(T<b); return h[m].max(), l[m].min(), c[m][-1]
pdH,pdL,_=rng(ts(DAY-2,18,0),ts(DAY-1,17,0)); aH,aL,_=rng(ts(DAY-1,18,0),ts(DAY,2,0)); lH,lL,lC=rng(ts(DAY,2,0),ts(DAY,8,0))
burned= lH>aH and lL>=aL and lC<aH
i0=np.searchsorted(T,ts(DAY,8,30)); i1=np.searchsorted(T,ts(DAY,12,30)); ny0=np.searchsorted(T,ts(DAY,9,30)); ny1=np.searchsorted(T,ts(DAY,15,0))
bd=abs(c-o); ab=np.convolve(bd,np.ones(20)/20)[:len(bd)]
ev=[]; burnBar=None; done=False; trade=None; trades=0; cnt=0
for i in range(ny0,min(ny1,len(c))):
    cnt+=1
    if trade is None:
        if any(h[i]>lv and c[i]<lv for lv in (pdH,aH,lH)): burnBar=i; ev.append((i,'burn'))
        if any(l[i]<lv and c[i]>lv for lv in (pdL,aL,lL)): ev.append((i,'lowburn'))
    bot3=min(min(o[i-k],c[i-k]) for k in (1,2,3))
    sw=c[i]<o[i] and bd[i]>=1.5*ab[i] and c[i]<bot3
    armed=(burned and not done and cnt<=60) or (burnBar is not None and i-burnBar<=60)
    if trade is None and armed and sw and trades<3:
        st=max(h[i-2:i+1])+0.25; cand=[x for x in (pdL,aL,lL) if x<c[i]]; tg=max(cand) if cand else None
        trade=(i,c[i],st,tg); done=True; burnBar=None; trades+=1; ev.append((i,'sell',st,tg))
    elif trade is not None and i>trade[0]:
        _,e,st,tg=trade
        if h[i]>=st: ev.append((i,'stop',st)); trade=None
        elif tg is not None and l[i]<=tg: ev.append((i,'target',tg)); trade=None
print('burned at open',burned,[e for e in ev if e[1]!='lowburn'][:12])
fig,ax=plt.subplots(figsize=(19,9),facecolor='#131722'); ax.set_facecolor('#131722')
X=range(i0,min(i1,len(c)))
for i in X:
    col='#089981' if c[i]>=o[i] else '#f23645'; x=i-i0
    ax.vlines(x,l[i],h[i],color=col,lw=0.6); ax.add_patch(plt.Rectangle((x-0.35,min(o[i],c[i])),0.7,max(abs(c[i]-o[i]),0.3),color=col))
N=i1-i0
for v,name,col in ((pdH,'prior day high','#ffb000'),(aH,'Asia high','#ffb000'),(lH,'London high','#ffb000'),(pdL,'prior day low','#00e5ff'),(aL,'Asia low','#00e5ff'),(lL,'London low','#00e5ff')):
    taken=(v<=h[ny0:i1].max()) if 'high' in name else (v>=l[ny0:i1].min())
    if not (l[i0:i1].min()-60<v<h[i0:i1].max()+60): continue
    ax.axhline(v,color=col,lw=1 if taken else 2,ls=':' if taken else '-',alpha=0.5 if taken else 0.9)
    ax.text(N+2,v,('taken · ' if taken else 'LIQUIDITY · ')+name+('  (burn -> look down)' if 'high' in name and not taken else ''),color=col,fontsize=9,va='center')
if burned: ax.annotate('LONDON BURNED\nASIA HIGH',(ny0-i0,h[ny0]),(ny0-i0,h[ny0]+25),color='#ffb000',ha='center',fontsize=8,fontweight='bold',arrowprops=dict(arrowstyle='->',color='#ffb000'))
for e in ev:
    x=e[0]-i0
    if x<0 or x>=N: continue
    if e[1]=='burn': ax.text(x,h[e[0]]+4,'BURNED\n▼ next: down',color='#ffb000',fontsize=7,ha='center',va='bottom')
    if e[1]=='sell':
        ax.annotate(f"SELL\nstop {e[2]:.0f}"+(f"\ntarget {e[3]:.0f}" if e[3] else ''),(x,h[e[0]]),(x,h[e[0]]+45),color='white',ha='center',fontsize=9,fontweight='bold',
                    bbox=dict(boxstyle='round',fc='#ff2bd6',ec='none',alpha=0.85),arrowprops=dict(arrowstyle='->',color='#ff2bd6',lw=2))
        ax.plot([x,x+60],[e[2],e[2]],color='#ff5252',lw=2)
        if e[3]: ax.plot([x,x+60],[e[3],e[3]],color='#00e676',lw=2)
    if e[1] in ('stop','target'): ax.text(x+1,e[2],' '+e[1].upper(),color='#ff5252' if e[1]=='stop' else '#00e676',fontsize=9,fontweight='bold',va='center')
ax.axvline(ny0-i0,color='#363a45',ls='--'); ax.text(ny0-i0+1,ax.get_ylim()[0] if False else l[i0:i1].min()-15,'New York open',color='#787b86',fontsize=8)
tk=list(range(0,N,30)); ax.set_xticks(tk); ax.set_xticklabels([dt.datetime.fromtimestamp(T[i0+k]/1000,ATH).strftime('%H:%M') for k in tk],color='#b2b5be',fontsize=8)
ax.yaxis.tick_right(); ax.tick_params(colors='#b2b5be',labelsize=8); ax.grid(color='#1e222d',lw=0.7); [s_.set_color('#2a2e39') for s_ in ax.spines.values()]
ax.set_xlim(-2,N+70); ax.set_ylim(l[i0:i1].min()-30,h[i0:i1].max()+70)
ax.set_title(f"burn & swallow · Nasdaq 1m · {DAY} Dec, 15:30–19:30 Athens · liquidity lines, burns, next direction, SELL with stop/target",color='#d1d4dc',fontsize=11,loc='left')
fig.tight_layout(); fig.savefig(f'/tmp/claude-0/s/243845055370/burn-swallow-{DAY}dec.png',dpi=110,facecolor='#131722')
