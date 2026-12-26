import sys, pickle, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0,'lib'); import bars
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
A=ZoneInfo('Europe/Athens'); B=bars.load('nq','1m'); t,o,h,l,c=B.t,B.o,B.h,B.l,B.c
T=pickle.load(open('sd_trades.pkl','rb'))
sup=[x for x in T if x[1]<0]
win=[x for x in sup if x[3][5]>0]; los=[x for x in sup if x[3][5]<0]
pick=[(win or [None])[-1],(los or [None])[-1]]
for x in T: print(dt.datetime.fromtimestamp(int(t[x[0]]),A).strftime('%d %b %H:%M'),'SELL' if x[1]<0 else 'BUY',round(x[2],1),{k:round(v,1) for k,v in x[3].items()})
fig,axs=plt.subplots(1,2,figsize=(17,7.5),facecolor='#131722')
for ax,x in zip(axs,pick):
    ax.set_facecolor('#131722')
    if x is None: ax.text(.5,.5,'no example',color='w',ha='center'); continue
    i,s,rk,res,d=x
    a=max(0,d['touch']-180); 
    # find exit index
    e=i
    while e<len(c)-1 and e<i+600:
        if (h[e]>=d['stp']) or (l[e]<=d['ent']-5*rk) or B.hour[e]>=16: break
        e+=1
    b=min(len(c)-1,e+40)
    # 5m candles for readability
    k=(t[a:b]//300); uk,idx=np.unique(k,return_index=True); idx=idx+a; end=np.r_[idx[1:],b]
    for j,(s0,e0) in enumerate(zip(idx,end)):
        O,C,H,L=o[s0],c[e0-1],h[s0:e0].max(),l[s0:e0].min(); col='#ffb000' if C>=O else '#00e5ff'
        ax.plot([j,j],[L,H],color=col,lw=.8); ax.add_patch(Rectangle((j-.35,min(O,C)),.7,max(abs(C-O),.3),color=col))
    X=lambda ii:(ii-a)/5.0
    ax.add_patch(Rectangle((0,d['bot']),len(idx),d['top']-d['bot'],color='#b39ddb',alpha=.18)); ax.text(1,d['top'],'15m SUPPLY ZONE',color='#b39ddb',fontsize=10,va='bottom')
    ax.axvline(X(d['touch']),color='#888',ls=':',lw=1); ax.text(X(d['touch']),d['top'],' touch',color='#aaa',fontsize=9)
    ax.axvline(X(d['ci']),color='#ff7ad9',ls=':',lw=1); ax.text(X(d['ci']),d['bot'],' 1m CHoCH',color='#ff7ad9',fontsize=9,va='top')
    ax.hlines(d['ent'],X(d['ci']),len(idx),color='w',lw=1.2); ax.text(len(idx)-1,d['ent'],f"SELL {d['ent']:.0f}",color='w',fontsize=9,ha='right',va='bottom')
    ax.hlines(d['stp'],X(d['ci']),len(idx),color='#00e5ff',lw=1,ls='--'); ax.text(len(idx)-1,d['stp'],f"stop {d['stp']:.0f}",color='#00e5ff',fontsize=9,ha='right',va='bottom')
    tg=d['ent']-5*rk; ax.hlines(tg,X(d['ci']),len(idx),color='#ffb000',lw=1,ls='--'); ax.text(len(idx)-1,tg,f"5R target {tg:.0f}",color='#ffb000',fontsize=9,ha='right',va='top')
    ax.axvline(X(i),color='w',lw=.6,alpha=.5)
    r5=res[5]; ax.set_title(f"{dt.datetime.fromtimestamp(int(t[i]),A).strftime('%a %d %b %H:%M Athens')}  SELL at 5m order block  ->  {'WIN +5R' if r5>0 else ('LOSS -1R' if r5<0 else f'{r5:+.1f}R')} (${r5*rk*30:+,.0f} at 15 micro)",color='w',fontsize=11)
    ax.tick_params(colors='#888'); [sp.set_color('#333') for sp in ax.spines.values()]
    lo=min(l[a:b].min(),tg)-5; hi=max(h[a:b].max(),d['stp'],d['top'])+5; ax.set_ylim(lo,hi)
fig.suptitle('The reel\'s supply-zone trade, exactly as tested (Nasdaq, 5m candles)',color='w',fontsize=13)
plt.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/supply-zone-examples.png',dpi=100,facecolor='#131722')
