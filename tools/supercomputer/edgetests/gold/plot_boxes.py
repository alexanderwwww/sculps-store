import sys, json, numpy as np, datetime as dt
sys.argv=[sys.argv[0]]; exec(open('gold_two_v2.py').read().split("if __name__")[0])
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
D=json.load(open('watch2_results.json'))['last6 | reverse_ny | ride | reverse | 0']['records']
days=[(sum(l['usd'] for l in r['legs']), r) for r in D if r['legs']]
days.sort(key=lambda x:x[0])
pick=[x for x in days[-3:][::-1]]+[x for x in days[:3]]
a=load('/tmp/claude-0/s/243845055370/scratchpad/gold-asia/duka1m'); C=thirty(a); T=a[:,0].astype(np.int64)
def hm(t): return dt.datetime.fromtimestamp(t/1000,ATH).strftime("%H:%M")
fig,axs=plt.subplots(3,2,figsize=(16,17),dpi=110); fig.patch.set_facecolor('white')
order=[(0,0),(1,0),(2,0),(0,1),(1,1),(2,1)]
for (tot,r),(i,j) in zip(pick,order):
    ax=axs[i][j]; legs=r['legs']
    t0=min(l['t_in'] for l in legs)-8*1800000; t1=max(l['t_out'] for l in legs)+4*1800000
    K=[c for c in C if t0<=c[0]<=t1]; kt=[c[0] for c in K]
    X=lambda tm: int(np.searchsorted(kt,tm,side='right'))-1+min(1,(tm-kt[max(int(np.searchsorted(kt,tm,side='right'))-1,0)])/1800000)
    for n,(tm,o,h,l,c) in enumerate(K):
        col='#16a34a' if c>=o else '#dc2626'
        ax.plot([n+.5,n+.5],[l,h],color=col,lw=1,zorder=3); ax.add_patch(Rectangle((n+.15,min(o,c)),.7,max(abs(c-o),.1),color=col,zorder=4))
    for k,lg in enumerate(legs):
        s=a[np.searchsorted(T,lg['t_in']):np.searchsorted(T,lg['t_out'])+1]
        worst=float(s[:,3].min() if lg['side']=='buy' else s[:,2].max())
        x0,x1=X(lg['t_in']),X(lg['t_out']); e,xx=lg['e'],lg['x']
        stop = r['lvl1'] if k==0 and r.get('lvl1') else worst
        ax.add_patch(Rectangle((x0,min(e,stop)),max(x1-x0,.6),abs(e-stop),color='#dc2626',alpha=.16,zorder=1))
        win=lg['usd']>0
        ax.add_patch(Rectangle((x0,min(e,xx)),max(x1-x0,.6),abs(xx-e),color='#16a34a' if win else '#dc2626',alpha=.30 if win else .10,zorder=2))
        ax.plot([x0,x1],[e,e],color='#111',lw=1.2,zorder=5)
        ax.annotate(f"{'BUY' if lg['side']=='buy' else 'SELL'} {hm(lg['t_in'])}\n{lg['usd']:+,.0f}$",(x0,e),xytext=(4,8 if lg['side']=='buy' else -26),textcoords='offset points',fontsize=9,weight='bold',color='#111',zorder=6)
        ax.plot([x1],[xx],marker='x',color='#111',ms=7,zorder=6)
    ax.set_title(f"{r['day']}   {'WIN' if tot>0 else 'LOSS'} {tot:+,.0f}$ (2 MGC)",fontsize=13,weight='bold',color='#16a34a' if tot>0 else '#dc2626',loc='left')
    tk=list(range(0,len(K),4)); ax.set_xticks(tk); ax.set_xticklabels([hm(K[n][0]) for n in tk],fontsize=8)
    ax.grid(color='#eee',zorder=0); ax.tick_params(labelsize=8)
    for sp in ax.spines.values(): sp.set_visible(False)
fig.suptitle("Gold, best version (last 6 months): reverse after New York, let it run, flip on a 30-min close against\nRed box = risk to the stop · Green box = profit taken · X = exit · times Athens",fontsize=13,y=.995)
fig.tight_layout(); fig.savefig('/home/user/sculps-store/gold-best-3win-3loss.png'); print([ (r['day'],round(t)) for t,r in pick])
