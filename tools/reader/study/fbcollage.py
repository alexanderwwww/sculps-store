# Collage of every trade of the final-burn rule in 2025-2026 (same rule as finalburn.py winner).
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
src=open('finalburn.py').read().split('rows=[]')[0]
TR=[]
src=src.replace("                e=c[i]; st=ext+buf*(-side); tries+=1; res=None","                e=c[i]; st=ext+buf*(-side); tries+=1; res=None; TR.append(dict(day=d,i=i,e=e,st=st,side=side,ext=ext))")
src=src.replace("                if res is None: pnl+=(c[x]-e)*side-0.5; break","                if res is None: pnl+=(c[x]-e)*side-0.5; TR[-1].update(out=x,pts=(c[x]-e)*side-0.5); break")
src=src.replace("                pnl+=res\n","                pnl+=res; TR[-1].update(out=nxt,pts=res)\n")
exec(src)
run(15,2,10,10*60+30,0.1,True,2.0)
T=[t for t in TR if t['day']['yr']>=2025]
ATH=ZoneInfo('Europe/Athens')
n=len(T); cols=8; rows=int(np.ceil(n/cols))
fig,axs=plt.subplots(rows,cols,figsize=(cols*3.2,rows*2.5),facecolor='#0e1117')
tot=0
for ax,tr in zip(axs.flat,T):
    d=tr['day']; a,b=d['a'],d['b']; t=tod[a:b]; idx=np.arange(a,b)
    W=idx[(t>=60)&(t<=16*60)]
    g=(W-W[0])//15; s=np.r_[0,np.flatnonzero(np.diff(g))+1]; e_=np.r_[s[1:]-1,len(W)-1]
    O=B.o[W[s]].astype(float); C=c[W[e_]]; Hh=np.maximum.reduceat(h[W],s); Ll=np.minimum.reduceat(l[W],s)
    ax.set_facecolor('#0e1117')
    for k in range(len(s)):
        col='#26a69a' if C[k]>=O[k] else '#ef5350'
        ax.vlines(k,Ll[k],Hh[k],color=col,lw=0.6); ax.add_patch(plt.Rectangle((k-0.3,min(O[k],C[k])),0.6,max(abs(C[k]-O[k]),0.5),color=col))
    ax.axhline(d['aH'],color='#ffb000',lw=0.8,ls='--'); ax.axhline(d['aL'],color='#00e5ff',lw=0.8,ls='--')
    ke=np.searchsorted(W,tr['i'])//15; ko=min(np.searchsorted(W,tr['out'])//15,len(s)-1)
    win=tr['pts']>0; tot+=tr['pts']
    ax.plot(ke,tr['e'],marker='v' if tr['side']==-1 else '^',color='#ff2bd6',ms=7)
    ax.plot([ke,ko],[tr['st'],tr['st']],color='#ff5252',lw=1)
    ax.plot([ke,ko],[tr['e'],c[tr['out']]],color='#00e676' if win else '#ff5252',lw=1.4)
    day=dt.datetime.fromtimestamp(B.t[tr['i']],ATH)
    ax.set_title(f"{day:%d %b %y} {('SHORT' if tr['side']==-1 else 'LONG')} {day:%H:%M}  {tr['pts']:+.0f} pts",color='#00e676' if win else '#ff5252',fontsize=8)
    ax.set_xticks([]); ax.set_yticks([]); [sp.set_color('#222') for sp in ax.spines.values()]
for ax in list(axs.flat)[n:]: ax.axis('off')
w=sum(1 for x in T if x['pts']>0)
fig.suptitle(f"Final-burn rule, every trade 2025-2026 ({n} trades, {w} wins, {tot:+.0f} pts = ${2*tot:+,.0f} on 1 micro)  ·  15m candles 08:00-23:00 Athens  ·  gold/cyan dashed = Asia high/low  ·  pink arrow = entry, red = stop, line = trade",color='#e0e0e0',fontsize=12)
fig.tight_layout(rect=(0,0,1,0.98)); fig.savefig('/tmp/claude-0/s/243845055370/final-burn-collage-2025-2026.png',dpi=80,facecolor='#0e1117'); print('ok',n,w,round(tot))
