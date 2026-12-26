import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
DAY=np.datetime64(sys.argv[1]); B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int)
ix=np.flatnonzero(B.ny_date==DAY); t=tod[ix]
W=ix[(t>=18*60)|(t<16*60)]; g=(B.t[W]-B.t[W[0]])//900; s=np.r_[0,np.flatnonzero(np.diff(g))+1]; e=np.r_[s[1:]-1,len(W)-1]
O=B.o[W[s]].astype(float); C=B.c[W[e]].astype(float); H=np.maximum.reduceat(B.h[W],s).astype(float); L=np.minimum.reduceat(B.l[W],s).astype(float)
A=ix[(t>=18*60)|(t<120)]; aH=B.h[A].max(); aL=B.l[A].min()
ATH=ZoneInfo('Europe/Athens'); T=[dt.datetime.fromtimestamp(B.t[W[k]],ATH) for k in s]
fig,ax=plt.subplots(figsize=(18,9),facecolor='white'); ax.set_facecolor('white')
for k in range(len(s)):
    col='#089981' if C[k]>=O[k] else '#f23645'
    ax.vlines(k,L[k],H[k],color=col,lw=1); ax.add_patch(plt.Rectangle((k-0.35,min(O[k],C[k])),0.7,max(abs(C[k]-O[k]),0.5),color=col))
na=int(np.searchsorted(B.t[W[s]],B.t[A[-1]]))+1
ax.axvspan(-0.5,na-0.5,color='#fff4d6',zorder=0); ax.text(na/2,H.max()+8,'ASIA',ha='center',color='#b07800',fontsize=12,fontweight='bold')
ax.axhline(aH,color='#e69500',lw=2); ax.axhline(aL,color='#0097a7',lw=2)
ax.text(len(s)+0.5,aH,f' ASIA HIGH {aH:.2f}',va='center',color='#e69500',fontsize=12,fontweight='bold')
ax.text(len(s)+0.5,aL,f' ASIA LOW {aL:.2f}',va='center',color='#0097a7',fontsize=12,fontweight='bold')
tk=list(range(0,len(s),4)); ax.set_xticks(tk); ax.set_xticklabels([T[k].strftime('%H:%M') for k in tk],fontsize=9)
ax.grid(color='#eee'); ax.set_xlim(-1,len(s)+12); ax.yaxis.tick_right()
ax.set_title(f"Nasdaq 15m · {DAY} · Athens time · Asia high and low marked",fontsize=13,loc='left')
fig.tight_layout(); fig.savefig(f'/tmp/claude-0/s/243845055370/clean-asia-{DAY}.png',dpi=110); print('ok',aH,aL)
