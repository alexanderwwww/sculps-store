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
Ls={s[0] for s in L}
tr=simulate(t,h,l,c,sorted(L+N),50,tp_r=3,trail_r=None)
sig={s[0]:s for s in L+N}
rec=[x for x in tr if x['t']>=int(dt.datetime(2026,10,1,tzinfo=A).timestamp())]
wins=[x for x in rec if x['how']=='tp']; loss=[x for x in rec if x['how']=='stop']
pick=[next(x for x in reversed(wins) if x['i'] in Ls), next(x for x in reversed(wins) if x['i'] not in Ls), loss[-1]]
fig,axs=plt.subplots(2,2,figsize=(15,10)); axs=axs.ravel()
for ax,x in zip(axs[:3],pick):
    i=x['i']; s=sig[i]; e=s[2]; st=s[3]; side=s[1]; dist=abs(e-st); tp=e+side*3*dist
    lon=i in Ls
    n=dt.datetime.fromtimestamp(int(t[i]),NY).date()
    r0=dt.datetime(n.year,n.month,n.day,3 if lon else 9,0 if lon else 30,tzinfo=NY); r1=r0+dt.timedelta(minutes=60)
    a=int(np.searchsorted(t,int((r0-dt.timedelta(hours=1)).timestamp()))); b=min(len(t)-1,x['j']+12)
    # 15m candles for readability
    k=3
    for q in range(a,b,k):
        qq=min(b,q+k); oo=o[q]; cc=c[qq-1]; hh=h[q:qq].max(); ll=l[q:qq].min()
        col='#1a9850' if cc>=oo else '#d73027'
        ax.plot([q,q],[ll,hh],color=col,lw=1); ax.add_patch(plt.Rectangle((q-1,min(oo,cc)),2,abs(cc-oo) or 1,color=col))
    ra=int(np.searchsorted(t,int(r0.timestamp()))); rb=int(np.searchsorted(t,int(r1.timestamp())))
    rh=h[ra:rb].max(); rl=l[ra:rb].min()
    ax.axvspan(ra,rb,color='#ffd54f',alpha=.25); ax.hlines([rh,rl],ra,b,colors='#b8860b',linestyles=':',lw=1)
    ax.scatter([i],[e],marker='^' if side>0 else 'v',s=160,color='#1565c0',zorder=5)
    ax.hlines(st,i,x['j'],colors='#d73027',lw=2); ax.hlines(tp,i,x['j'],colors='#1a9850',lw=2)
    ax.scatter([x['j']],[x['x']],marker='X',s=120,color='black',zorder=5)
    lab=lambda ii: dt.datetime.fromtimestamp(int(t[ii]),A).strftime('%H:%M')
    ticks=list(range(a,b,12)); ax.set_xticks(ticks); ax.set_xticklabels([lab(q) for q in ticks],fontsize=8)
    day=dt.datetime.fromtimestamp(int(t[i]),A).strftime('%a %d %b %Y')
    ax.set_title(f"{day} | {'London' if lon else 'New York'} range {lab(ra)}-{lab(rb)} Athens | {'LONG' if side>0 else 'SHORT'} {e:,.0f} at {lab(i)}\nstop {st:,.0f} (red)  take profit {tp:,.0f} (green)  out {x['x']:,.0f} at {lab(x['j'])}  =  {x["pnl"]:+,.0f} USD",fontsize=10)
    ax.grid(alpha=.2)
# equity curve of evaluations in 2026
ax=axs[3]; T=[x for x in tr if x['t']>=int(dt.datetime(2026,1,1,tzinfo=A).timestamp())]
bal=0; xs=[]; ys=[]; marks=[]
for x in T:
    bal+=x['pnl']; xs.append(dt.datetime.fromtimestamp(x['t'],A)); ys.append(bal)
    if bal>=450 or bal<=-150: marks.append((xs[-1],bal)); bal=0; xs.append(xs[-1]); ys.append(0)
ax.plot(xs,ys,color='#1565c0',lw=1.5); ax.axhline(450,color='#1a9850',ls='--'); ax.axhline(-150,color='#d73027',ls='--'); ax.axhline(0,color='#888',lw=.6)
for m in marks: ax.scatter([m[0]],[m[1]],color='#1a9850' if m[1]>0 else '#d73027',s=50,zorder=5)
p=sum(m[1]>0 for m in marks); f=sum(m[1]<0 for m in marks)
ax.set_title(f"Every 2026 evaluation back to back: {p} passed (green dots, +450 USD), {f} failed (red dots, -150 USD)",fontsize=10); ax.grid(alpha=.2)
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/scratchpad/btc-kraken5k-examples.png',dpi=110); print('ok',[ (x['how'],x['pnl']) for x in pick])
