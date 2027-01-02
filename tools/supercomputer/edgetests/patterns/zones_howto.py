import sys; sys.argv=['x']
exec(open('zonetest.py').read().split("if __name__")[0])
import numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
B=bars.load('nq','2h'); D,ev=events('2h'); o,h,l,c,atr,N=D
res=[]
for e in ev:
    if e['yr']!=2026 or e['tc']>2: continue
    i,d,zt,zb=e['i'],e['d'],e['t'],e['b']; stop=zb-.1*e['atr'] if d==1 else zt+.1*e['atr']
    px=None
    for j in range(i,min(N,i+6)):
        if (l[j]<=stop if d==1 else h[j]>=stop): break
        if (c[j]>zt and c[j]>o[j]) if d==1 else (c[j]<zb and c[j]<o[j]): px=c[j]; jc=j; break
    if px is None: continue
    risk=abs(px-stop); tp=px+d*2*risk; out=None
    for k in range(jc+1,min(N,jc+41)):
        if (l[k]<=stop if d==1 else h[k]>=stop): out=('stop',k); break
        if (h[k]>=tp if d==1 else l[k]<=tp): out=('target',k); break
    if out: res.append(dict(e=e,jc=jc,px=px,stop=stop,tp=tp,out=out,risk=risk))
wins=[r for r in res if r['out'][0]=='target']
pick=[r for r in wins if r['e']['d']==1][-1], [r for r in wins if r['e']['d']==-1][-1]
fig,axs=plt.subplots(1,2,figsize=(18,8),facecolor='#0b0d12')
for ax,r in zip(axs,pick):
    e=r['e']; d=e['d']; i=e['i']; jc=r['jc']; k=r['out'][1]
    born=i-e['age']; a=max(born-12,jc-28,0); z=min(N,k+10)
    ax.set_facecolor('#0b0d12'); col='#00c853' if d==1 else '#ff1744'
    zs=max(born-3,a); ax.add_patch(Rectangle((zs-a,e['b']),z-zs,e['t']-e['b'],fc=col,alpha=.22,ec=col))
    for q in range(a,z):
        x=q-a; cc='#26a69a' if c[q]>=o[q] else '#ef5350'
        ax.plot([x,x],[l[q],h[q]],color=cc,lw=1); ax.add_patch(Rectangle((x-.3,min(o[q],c[q])),.6,max(abs(c[q]-o[q]),.5),color=cc))
    ax.plot([jc-a,k-a+2],[r['stop']]*2,color='#ff5252',lw=1.5); ax.plot([jc-a,k-a+2],[r['tp']]*2,color='#00e676',lw=1.5)
    ax.text(k-a+2.3,r['stop'],f"STOP {r['stop']:.0f}",color='#ff8a80',va='center',fontsize=10)
    ax.text(k-a+2.3,r['tp'],f"TARGET {r['tp']:.0f}",color='#69f0ae',va='center',fontsize=10)
    bx=max(born-a,0.5); ax.annotate('1  zone is born:\nquiet candles, then\na big candle'+('' if born>=a else ' (earlier)'),(bx,(e['t']+e['b'])/2),xytext=(bx+1,(e['b'] if d==1 else e['t'])-d*0.9*r['risk']),color='w',fontsize=10,arrowprops=dict(color='w',arrowstyle='->'))
    ax.annotate('2  price comes back\ninto the zone',(i-a,l[i] if d==1 else h[i]),xytext=(i-a+3,(l[i] if d==1 else h[i])-d*0.55*r['risk']),color='#ffd54f',fontsize=10,arrowprops=dict(color='#ffd54f',arrowstyle='->'))
    lbl='BUY' if d==1 else 'SELL'
    ax.annotate(f"3  candle CLOSES back out\n→ {lbl} at {r['px']:.0f}",(jc-a,r['px']),xytext=(jc-a+2,r['px']+d*0.9*r['risk']),color='w',fontsize=10,fontweight='bold',
                bbox=dict(fc=col,ec='none',pad=3),arrowprops=dict(color='w',arrowstyle='->'))
    ax.annotate(f"4  target hit\n+{2*r['risk']:.0f} pts = +${2*r['risk']*2:,.0f} per micro",(k-a,r['tp']),xytext=(k-a-14,r['tp']+d*0.3*r['risk']),color='#69f0ae',fontsize=10,arrowprops=dict(color='#69f0ae',arrowstyle='->'))
    lo_=min(l[a:z].min(),r['stop'],r['tp'])-1.1*r['risk']; hi_=max(h[a:z].max(),r['stop'],r['tp'])+0.6*r['risk']; ax.set_ylim(lo_,hi_); ax.set_xlim(-1,z-a+7)
    ax.set_title(f"{lbl} example, real Nasdaq 2h, {str(B.ny_date[jc])}",color='#ddd',fontsize=12)
    ax.tick_params(colors='#888'); ax.set_xticks([])
    for sp in ax.spines.values(): sp.set_color('#333')
fig.suptitle('How to use "zones + FVG" (2h chart): wait for the CLOSE back out of the zone, stop past the zone, target 2x risk',color='w',fontsize=13)
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/zones-how-to.png',dpi=100,facecolor='#0b0d12')
print('ok', [(str(B.ny_date[p['jc']]),p['e']['d'],round(p['risk'])) for p in pick])
