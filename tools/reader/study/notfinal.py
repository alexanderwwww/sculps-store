# One clean chart: London burns Asia, price comes back inside (entry), but it is NOT the final burn: it burns again past the stop.
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
src=open('finalburn.py').read().split('rows=[]')[0]
TR=[]
src=src.replace("                e=c[i]; st=ext+buf*(-side); tries+=1; res=None","                e=c[i]; st=ext+buf*(-side); tries+=1; res=None; TR.append(dict(d=d,i=i,e=e,side=side,ext=ext,st=st,try_=tries))")
src=src.replace("                if res is None: pnl+=(c[x]-e)*side-0.5; break","                if res is None: pnl+=(c[x]-e)*side-0.5; TR[-1].update(held=1,out=x); break")
src=src.replace("                pnl+=res\n","                pnl+=res; TR[-1].update(held=0,out=nxt)\n")
exec(src)
run(15,2,10,10*60+30,0.1,True,2.0)
# pick a 2026 first-try loss where price then ran far past the stop (clear "not final")
best=None
for t in TR:
    if t.get('held')!=0 or t['d']['yr']<2026 or t['try_']!=1: continue
    d=t['d']; x=d['x']; s=t['side']
    seg=np.arange(t['out'],x+1); run_=(h[seg].max()-t['st']) if s==-1 else (t['st']-l[seg].min())
    if best is None or run_>best[0]: best=(run_,t)
t=best[1]; d=t['d']; a,b=d['a'],d['b']; s=t['side']
idx=np.arange(a,b); tt=tod[a:b]; W=idx[(tt>=18*60)|(tt<16*60)]
g=(B.t[W]-B.t[W[0]])//900; st_=np.r_[0,np.flatnonzero(np.diff(g))+1]; en=np.r_[st_[1:]-1,len(W)-1]
O=B.o[W[st_]].astype(float); C=c[W[en]]; H=np.maximum.reduceat(h[W],st_); L=np.minimum.reduceat(l[W],st_)
ATH=ZoneInfo('Europe/Athens'); T=[dt.datetime.fromtimestamp(B.t[W[k]],ATH) for k in st_]
K=lambda i:int(np.searchsorted(W[st_],i,side='right'))-1
fig,ax=plt.subplots(figsize=(18,9),facecolor='white'); ax.set_facecolor('white')
for k in range(len(st_)):
    col='#089981' if C[k]>=O[k] else '#f23645'
    ax.vlines(k,L[k],H[k],color=col,lw=1); ax.add_patch(plt.Rectangle((k-0.35,min(O[k],C[k])),0.7,max(abs(C[k]-O[k]),0.5),color=col))
A=idx[(tt>=18*60)|(tt<120)]; na=K(A[-1])+1
ax.axvspan(-0.5,na-0.5,color='#fff4d6',zorder=0); ax.text(na/2,max(H)+10,'ASIA',ha='center',color='#b07800',fontsize=12,fontweight='bold')
ax.axhline(d['aH'],color='#e69500',lw=2); ax.axhline(d['aL'],color='#0097a7',lw=2)
ax.text(len(st_)+0.5,d['aH'],f" ASIA HIGH {d['aH']:.0f}",va='center',color='#e69500',fontsize=11,fontweight='bold')
ax.text(len(st_)+0.5,d['aL'],f" ASIA LOW {d['aL']:.0f}",va='center',color='#0097a7',fontsize=11,fontweight='bold')
ke=K(t['i']); ko=K(t['out'])
up=s==-1
ax.annotate('1) London burns '+('Asia HIGH' if up else 'Asia LOW'),(K(np.argmax(h[a:t['i']+1])+a) if up else K(np.argmin(l[a:t['i']+1])+a), t['ext']),xytext=(0,40 if up else -40),textcoords='offset points',ha='center',fontsize=11,fontweight='bold',color='#7b1fa2',arrowprops=dict(arrowstyle='->',color='#7b1fa2'))
ax.annotate('2) 15m candle closes back inside\n= ENTRY '+('SHORT' if up else 'LONG'),(ke,t['e']),xytext=(60,-60 if up else 60),textcoords='offset points',fontsize=11,fontweight='bold',color='#d50000' if up else '#00a152',arrowprops=dict(arrowstyle='->'))
ax.plot([ke,ko],[t['st'],t['st']],color='#ff1744',lw=2,ls='--'); ax.text(ke,t['st'],'  stop',va='bottom' if up else 'top',color='#ff1744',fontsize=10)
seg=np.arange(t['out'],d['x']+1); jx=seg[np.argmax(h[seg])] if up else seg[np.argmin(l[seg])]
ax.annotate('3) NOT the final burn:\nprice burns again, stop hit',(K(jx),h[jx] if up else l[jx]),xytext=(-40,30 if up else -50),textcoords='offset points',ha='right',fontsize=11,fontweight='bold',color='#7b1fa2',arrowprops=dict(arrowstyle='->',color='#7b1fa2'))
tk=list(range(0,len(st_),4)); ax.set_xticks(tk); ax.set_xticklabels([T[k].strftime('%H:%M') for k in tk],fontsize=9)
ax.grid(color='#eee'); ax.set_xlim(-1,len(st_)+12); ax.yaxis.tick_right()
day=dt.datetime.fromtimestamp(B.t[t['i']],ATH)
ax.set_title(f"Nasdaq 15m · {day:%a %d %b %Y} · Athens time · a burn that was NOT the final one",fontsize=13,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/not-final-burn.png',dpi=110); print('ok',day,s,round(t['e']),round(t['st']),round(best[0]))
