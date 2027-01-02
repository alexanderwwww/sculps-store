import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); ATH=ZoneInfo('Europe/Athens')
days=[np.datetime64('2026-12-16'),np.datetime64('2026-12-17'),np.datetime64('2026-12-18')]
W=np.flatnonzero(np.isin(B.ny_date,days)); W=W[(tod[W]>=18*60)|(tod[W]<16*60)]
g=(B.t[W]-B.t[W[0]])//900; s=np.r_[0,np.flatnonzero(np.diff(g))+1]; e=np.r_[s[1:]-1,len(W)-1]
O=B.o[W[s]].astype(float); C=B.c[W[e]].astype(float); H=np.maximum.reduceat(B.h[W],s).astype(float); L=np.minimum.reduceat(B.l[W],s).astype(float)
T=[dt.datetime.fromtimestamp(B.t[W[k]],ATH) for k in s]; dd=B.ny_date[W[s]]; tt=tod[W[s]]
fig,ax=plt.subplots(figsize=(18,8),facecolor='#131722'); ax.set_facecolor('#131722')
for d in days:
    ks=np.flatnonzero(dd==d); a=ks[(tt[ks]>=18*60)|(tt[ks]<120)]; z=ks[tt[ks]<16*60+0]
    aH,aL=H[a].max(),L[a].min(); x0,x1=a[0]-0.5,ks[-1]+0.5
    ax.add_patch(plt.Rectangle((x0,aL),x1-x0,aH-aL,facecolor='#ffb000',alpha=0.12,edgecolor='#ffb000',lw=2))
    ax.text(x0+1,aH,f'ASIA HIGH {aH:.0f}',color='#ffb000',fontsize=10,fontweight='bold',va='bottom')
    ax.text(x0+1,aL,f'ASIA LOW {aL:.0f}',color='#00b8d4',fontsize=10,fontweight='bold',va='top')
for k in range(len(s)):
    col='#26a69a' if C[k]>=O[k] else '#ef5350'
    ax.vlines(k,L[k],H[k],color=col,lw=0.8); ax.add_patch(plt.Rectangle((k-0.35,min(O[k],C[k])),0.7,max(abs(C[k]-O[k]),0.5),color=col))
tk=list(range(0,len(s),8)); ax.set_xticks(tk); ax.set_xticklabels([T[k].strftime('%a %H:%M') for k in tk],fontsize=8,color='#aaa',rotation=0)
ax.tick_params(colors='#aaa'); ax.yaxis.tick_right(); ax.grid(color='#2a2e39'); [sp.set_color('#2a2e39') for sp in ax.spines.values()]
ax.set_xlim(-1,len(s)+1); ax.set_title('asia box · Nasdaq 15m · Athens time · box = Asia high to Asia low (01:00-09:00), stretched to the close',color='#ddd',loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/asia-box-preview.png',dpi=110,facecolor='#131722'); print('ok')
