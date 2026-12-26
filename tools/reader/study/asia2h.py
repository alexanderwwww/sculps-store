# 2-hour chart, one week (last full week in data), Asia high/low marked when Asia closes + a vertical line at Asia close.
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); ATH=ZoneInfo('Europe/Athens'); NY=ZoneInfo('America/New_York')
days=np.unique(B.ny_date)[-5:]
W=np.flatnonzero(np.isin(B.ny_date,days))
# 2h buckets aligned to NY even hours
tny=np.array([dt.datetime.fromtimestamp(x,NY) for x in B.t[W[[0,-1]]]])
key=(B.t[W]+5*3600*0)//7200  # aligned to UTC even hours (NY 18:00 = 23:00 UTC -> buckets 22-24,00-02...)
s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,len(W)-1]
O=B.o[W[s]].astype(float); C=B.c[W[e]].astype(float); H=np.maximum.reduceat(B.h[W],s).astype(float); L=np.minimum.reduceat(B.l[W],s).astype(float)
T=[dt.datetime.fromtimestamp(B.t[W[k]],ATH) for k in s]
fig,ax=plt.subplots(figsize=(18,9),facecolor='white'); ax.set_facecolor('white')
for k in range(len(s)):
    col='#089981' if C[k]>=O[k] else '#f23645'
    ax.vlines(k,L[k],H[k],color=col,lw=1.2); ax.add_patch(plt.Rectangle((k-0.35,min(O[k],C[k])),0.7,max(abs(C[k]-O[k]),1),color=col))
pos=lambda i: np.searchsorted(B.t[W[s]],B.t[i],side='right')-1
for d in days:
    ix=np.flatnonzero(B.ny_date==d); t=tod[ix]; A=ix[(t>=18*60)|(t<120)]; Dz=ix[(t>=120)&(t<16*60)]
    if len(A)==0 or len(Dz)==0: continue
    aH,aL=B.h[A].max(),B.l[A].min()
    xc=pos(Dz[0])-0.5; xe=pos(Dz[-1])+0.5
    ax.axvline(xc,color='#7b1fa2',lw=1.5,ls='--')
    ax.text(xc,ax.get_ylim()[1] if False else H.max()+15,'Asia closes\n'+dt.datetime.fromtimestamp(B.t[Dz[0]],ATH).strftime('%a %H:%M'),color='#7b1fa2',fontsize=9,ha='center',va='bottom')
    ax.hlines(aH,xc,xe,color='#e69500',lw=2.2); ax.hlines(aL,xc,xe,color='#0097a7',lw=2.2)
    ax.text(xc+0.2,aH,f' {aH:.0f}',color='#e69500',fontsize=9,va='bottom',fontweight='bold')
    ax.text(xc+0.2,aL,f' {aL:.0f}',color='#0097a7',fontsize=9,va='top',fontweight='bold')
tk=list(range(0,len(s),3)); ax.set_xticks(tk); ax.set_xticklabels([T[k].strftime('%a\n%H:%M') for k in tk],fontsize=8)
ax.grid(color='#eee'); ax.set_xlim(-1,len(s)); ax.yaxis.tick_right(); ax.set_ylim(L.min()-40,H.max()+80)
ax.plot([],[],color='#e69500',lw=2.2,label='Asia high'); ax.plot([],[],color='#0097a7',lw=2.2,label='Asia low'); ax.plot([],[],color='#7b1fa2',ls='--',label='Asia close (09:00 Athens)')
ax.legend(loc='upper left',fontsize=9,frameon=False)
ax.set_title(f"Nasdaq 2h · week {str(days[0])} to {str(days[-1])} · Athens time · Asia high/low drawn from the moment Asia closes",fontsize=13,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/asia-2h-week.png',dpi=110); print('ok',days)
