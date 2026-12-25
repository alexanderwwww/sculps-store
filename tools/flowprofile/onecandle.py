# One candle, footprint made simple: the big 15m candle at Thu 24 Dec 16:30 Athens.
# Each 5-point price row inside it: out of 10, how many bought / sold there (from the 1m candles inside).
import json, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
NY=ZoneInfo('America/New_York')
C1=json.load(open('x1.json'))
t0=int(dt.datetime(2026,12,24,9,30,tzinfo=NY).timestamp()*1000)
K=[x for x in C1 if t0<=x['t']<t0+900000]
o=float(K[0]['o']); c=float(K[-1]['c']); H=max(float(x['h']) for x in K); L=min(float(x['l']) for x in K)
STEP=10; lo=np.floor(L/STEP)*STEP; hi=np.ceil(H/STEP)*STEP; rows=np.arange(lo,hi,STEP)
B=np.zeros(len(rows)); S=np.zeros(len(rows))
for x in K:
    xo,xc,xh,xl,v=float(x['o']),float(x['c']),float(x['h']),float(x['l']),float(x['v'])
    m=(rows+STEP>xl)&(rows<xh); n=max(m.sum(),1)
    if xc>xo: B[m]+=v/n
    elif xc<xo: S[m]+=v/n
    else: B[m]+=v/2/n; S[m]+=v/2/n
fig,ax=plt.subplots(figsize=(7,10),facecolor='#131722'); ax.set_facecolor('#131722')
ax.vlines(0,L,H,color='#089981',lw=2); ax.add_patch(plt.Rectangle((-0.5,min(o,c)),1,abs(c-o),color='#089981',alpha=0.25))
for y,b,s in zip(rows,B,S):
    if b+s<=0: continue
    nb=int(round(10*b/(b+s))); ns=10-nb; strong=nb>=8 or ns>=8
    col='#26c6da' if nb>ns else '#ff4fd8' if ns>nb else '#b2b5be'
    ax.text(0,y+STEP/2,f"{nb} / {ns}",color=col,fontsize=14,fontweight='bold',ha='center',va='center',
            bbox=dict(boxstyle='round,pad=0.2',fc='#131722',ec='#fff200' if strong else 'none',lw=2))
ax.text(1.6,H,"each row:\nout of 10 people\nhow many BOUGHT / SOLD\nat that price",color='#d1d4dc',fontsize=10,va='top')
ax.text(1.6,L+60,"yellow box =\n8 or more on one side\n(a big player there)",color='#fff200',fontsize=10,va='top')
ax.set_xlim(-1.2,4.2); ax.set_ylim(L-15,H+15); ax.set_xticks([]); ax.yaxis.tick_right()
ax.tick_params(colors='#b2b5be'); [s.set_color('#2a2e39') for s in ax.spines.values()]
ax.set_title("Nasdaq · ONE 15m candle · Thu 24 Dec 16:30 Athens (New York open)",color='#d1d4dc',fontsize=11,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/one-candle-footprint.png',dpi=110,facecolor='#131722'); print('ok',o,c,H,L,len(rows))
