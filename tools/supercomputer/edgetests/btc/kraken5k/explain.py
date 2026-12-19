import sys, datetime as dt, numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/btceval')
from zoneinfo import ZoneInfo
from eng import load, simulate
import strats as S
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
A=ZoneInfo('Europe/Athens'); NY=ZoneInfo('America/New_York')
t,o,h,l,c=load(sys.argv[1]); X=S.ctx(t,o,h,l,c)
L=S.orb(t,o,h,l,c,X,start=(3,0),mins=60,until=(8,0),stopmode='range',tf='4h')
N=S.orb(t,o,h,l,c,X,start=(9,30),mins=60,until=(12,0),stopmode='range',tf='4h')
Ls={s[0] for s in L}; sig={s[0]:s for s in L+N}
tr=simulate(t,h,l,c,sorted(L+N),50,tp_r=3,trail_r=None)
idx=lambda d: int(np.searchsorted(t,int(d.timestamp())))
def panel(ax,day,title):
    a=idx(dt.datetime(day.year,day.month,day.day,9,0,tzinfo=A)); b=idx(dt.datetime(day.year,day.month,day.day,23,30,tzinfo=A))
    T=[x for x in tr if a<=x['i']<b]
    b=max([b]+[min(len(t)-1,x['j']+6) for x in T])
    k=3
    for q in range(a,b,k):
        qq=min(b,q+k); oo=o[q]; cc=c[qq-1]; hh=h[q:qq].max(); ll=l[q:qq].min()
        col='#1a9850' if cc>=oo else '#d73027'
        ax.plot([q,q],[ll,hh],color=col,lw=1); ax.add_patch(plt.Rectangle((q-1,min(oo,cc)),2,abs(cc-oo) or 1,color=col))
    lo_all=l[a:b].min(); hi_all=h[a:b].max(); pad=(hi_all-lo_all)*0.18
    for name,(H0,M0) in (('LONDON box\n10:00-11:00',(10,0)),('NEW YORK box\n16:30-17:30',(16,30))):
        r0=dt.datetime(day.year,day.month,day.day,H0,M0,tzinfo=A); ra=idx(r0); rb=idx(r0+dt.timedelta(hours=1))
        rh=h[ra:rb].max(); rl=l[ra:rb].min()
        ax.add_patch(plt.Rectangle((ra,rl),rb-ra,rh-rl,facecolor='#ffd54f',alpha=.45,edgecolor='#b8860b',lw=1.5))
        ax.text((ra+rb)/2,hi_all+pad*0.75,name,ha='center',va='top',fontsize=10,fontweight='bold',color='#7a5a00')
    for x in T:
        i=x['i']; e,side,st=x['e'],x['side'],sig[i][3]; dist=abs(e-st); tp=e+side*3*dist
        ax.hlines(st,i,x['j'],colors='#d73027',lw=2.5); ax.hlines(tp,i,x['j'],colors='#1a9850',lw=2.5)
        ax.text(x['j']+1,st,' STOP (lose about $50 + fees)',color='#d73027',fontsize=9,va='center')
        ax.text(x['j']+1,tp,' TAKE PROFIT (win about $150)',color='#1a9850',fontsize=9,va='center')
        word='LONG = bet UP\n(broke ABOVE the box)' if side>0 else 'SHORT = bet DOWN\n(broke BELOW the box)'
        ax.annotate(word+f'\nin at {e:,.0f}',xy=(i,e),xytext=(i+8,e-side*(hi_all-lo_all)*0.28),fontsize=10,fontweight='bold',color='#1565c0',
                    arrowprops=dict(arrowstyle='->',color='#1565c0',lw=2))
        res=f"{'WON' if x['pnl']>0 else 'LOST'} ${abs(x['pnl']):,.0f}"
        ax.scatter([x['j']],[x['x']],marker='X',s=140,color='black',zorder=6)
        ax.annotate(res,xy=(x['j'],x['x']),xytext=(x['j']-14,x['x']+side*(hi_all-lo_all)*0.12),fontsize=11,fontweight='bold',color='#1a9850' if x['pnl']>0 else '#d73027')
    ticks=list(range(a,b,12)); ax.set_xticks(ticks); ax.set_xticklabels([dt.datetime.fromtimestamp(int(t[q]),A).strftime('%H:%M') for q in ticks],fontsize=8)
    ax.set_ylim(lo_all-pad*0.6,hi_all+pad); ax.set_title(title,fontsize=12,fontweight='bold'); ax.set_ylabel('Bitcoin price $'); ax.grid(alpha=.2)
fig,axs=plt.subplots(2,1,figsize=(15,12))
panel(axs[0],dt.date(2026,9,20),"Sun 20 Sep 2026: Bitcoin trend UP, so the bot only bets UP (LONG). Times = Athens")
panel(axs[1],dt.date(2026,12,16),"Wed 16 Dec 2026: Bitcoin trend DOWN, so the bot only bets DOWN (SHORT). Times = Athens")
fig.text(0.5,0.005,"Each day: draw the box (highest and lowest price in that hour). Price leaves the box in the trend's direction -> enter. Stop = other side of the box. Take profit = 3x what you risk.",ha='center',fontsize=11)
fig.tight_layout(rect=(0,0.02,1,1)); fig.savefig('/tmp/claude-0/s/243845055370/scratchpad/btc-boxes-explained.png',dpi=110); print('ok')
