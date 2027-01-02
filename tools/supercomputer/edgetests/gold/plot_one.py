import sys, json, numpy as np, datetime as dt
DAY=sys.argv[1]; OUT=sys.argv[2]
sys.argv=[sys.argv[0]]; exec(open('gold_two_v2.py').read().split("if __name__")[0])
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
r=[x for x in json.load(open('watch2_results.json'))['last6 | reverse_ny | ride | reverse | 0']['records'] if x['day']==DAY][0]
a=load('/tmp/claude-0/s/243845055370/scratchpad/gold-asia/duka1m'); C=thirty(a)
legs=r['legs']; t0=min(l['t_in'] for l in legs)-20*1800000; t1=max(l['t_out'] for l in legs)+6*1800000
K=[c for c in C if t0<=c[0]<=t1]; kt=[c[0] for c in K]
def X(tm):
    n=int(np.searchsorted(kt,tm,side='right'))-1; return n+min(1,(tm-kt[max(n,0)])/1800000)
hm=lambda t: dt.datetime.fromtimestamp(t/1000,ATH).strftime("%d %b %H:%M")
fig,ax=plt.subplots(figsize=(15,8),dpi=130); fig.patch.set_facecolor('white')
for n,(tm,o,h,l,c) in enumerate(K):
    col='#16a34a' if c>=o else '#dc2626'
    ax.plot([n+.5,n+.5],[l,h],color=col,lw=1,zorder=3); ax.add_patch(Rectangle((n+.15,min(o,c)),.7,max(abs(c-o),.1),color=col,zorder=4))
ax.axhline(r['lvl1'],color='#7c3aed',ls='--',lw=1.2); ax.text(1,r['lvl1']+1.5,f"New York's last high {r['lvl1']:.0f} = the stop",color='#7c3aed',fontsize=10,weight='bold')
for lg in legs:
    x0,x1=X(lg['t_in']),X(lg['t_out']); e,xx=lg['e'],lg['x']; win=lg['usd']>0
    ax.add_patch(Rectangle((x0,min(e,xx)),max(x1-x0,.6),abs(xx-e),color='#16a34a' if win else '#dc2626',alpha=.18,zorder=1))
    ax.plot([x0,x1],[e,e],color='#111',lw=1.3,zorder=5); ax.plot([x1],[xx],marker='x',ms=9,color='#111',zorder=6)
    ax.annotate(f"{'BUY' if lg['side']=='buy' else 'SELL'} {hm(lg['t_in'])} @ {e:.0f}\nout {hm(lg['t_out'])} @ {xx:.0f}  {lg['usd']:+,.0f}$",(x0,e),xytext=(6,-34 if lg['side']=='sell' else 10),textcoords='offset points',fontsize=10,weight='bold')
tk=list(range(0,len(K),2)); ax.set_xticks(tk); ax.set_xticklabels([hm(K[n][0])[7:] if n%8 else hm(K[n][0]) for n in tk],fontsize=8,rotation=45)
tot=sum(l['usd'] for l in legs); ax.set_title(f"Gold {DAY}, 30-min candles, Athens time   total {tot:+,.0f}$ (2 MGC)",fontsize=14,weight='bold',loc='left')
ax.grid(color='#eee',zorder=0)
for sp in ax.spines.values(): sp.set_visible(False)
fig.tight_layout(); fig.savefig(OUT); print("ok")
