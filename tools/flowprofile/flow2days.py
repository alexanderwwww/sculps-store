# The flow numbers on the last 2 Nasdaq days, drawn like a TradingView dark chart: 15m candles, New York sessions of
# 23 and 24 Dec, out-of-10 buy/sell on top of every candle from the 1m candles inside it (Hyperliquid XYZ100 data).
import json, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
NY=ZoneInfo('America/New_York'); ATH=ZoneInfo('Europe/Athens')
C1=json.load(open('x1.json'))
t1=np.array([x['t'] for x in C1]); o1=np.array([float(x['o']) for x in C1]); h1=np.array([float(x['h']) for x in C1]); l1=np.array([float(x['l']) for x in C1]); c1=np.array([float(x['c']) for x in C1]); v1=np.array([float(x['v']) for x in C1])
bars=[]
for day in (23,24):
    a=int(dt.datetime(2026,12,day,9,30,tzinfo=NY).timestamp()*1000); e=int(dt.datetime(2026,12,day,16,0,tzinfo=NY).timestamp()*1000)
    for t in range(a,e,900000):
        m=(t1>=t)&(t1<t+900000)
        if not m.any(): continue
        up=c1[m]>o1[m]; dn=c1[m]<o1[m]; eq=~up&~dn
        b=v1[m][up].sum()+v1[m][eq].sum()/2; s=v1[m][dn].sum()+v1[m][eq].sum()/2
        bars.append((t,o1[m][0],h1[m].max(),l1[m].min(),c1[m][-1],b,s,day))
B=np.array(bars)
fig,ax=plt.subplots(figsize=(18,8),facecolor='#131722'); ax.set_facecolor('#131722')
n=len(B)
for i,(t,o,h,l,c,b,s,d) in enumerate(B):
    col='#089981' if c>=o else '#f23645'
    ax.vlines(i,l,h,color=col,lw=1); ax.add_patch(plt.Rectangle((i-0.32,min(o,c)),0.64,max(abs(c-o),0.5),color=col))
    nb=int(round(10*b/(b+s))) if b+s>0 else 5
    ax.text(i,h+4,f"{nb}/{10-nb}",color='#26c6da' if nb>=5 else '#ff4fd8',fontsize=8.5,fontweight='bold',ha='center',va='bottom')
sep=[i for i in range(1,n) if B[i,7]!=B[i-1,7]]
for i in sep: ax.axvline(i-0.5,color='#363a45',lw=1,ls='--')
ax.grid(color='#1e222d',lw=0.8); ax.set_axisbelow(True)
tk=list(range(0,n,4)); ax.set_xticks(tk); ax.set_xticklabels([dt.datetime.fromtimestamp(B[i,0]/1000,ATH).strftime('%a %H:%M') for i in tk],color='#b2b5be',fontsize=8)
ax.yaxis.tick_right(); ax.tick_params(colors='#b2b5be',labelsize=8); [s.set_color('#2a2e39') for s in ax.spines.values()]
ax.set_xlim(-1,n); ax.set_ylim(B[:,3].min()-20,B[:,2].max()+30)
ax.set_title("Nasdaq 15m · Wed 23 + Thu 24 Dec, New York session (16:30–23:00 Athens) · on every candle: out of 10, how many bought / sold",color='#d1d4dc',fontsize=11,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/flow-last-2-days.png',dpi=110,facecolor='#131722'); print('ok',n)
