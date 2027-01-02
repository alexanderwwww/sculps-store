# Last 3 weeks of 2026 (7-25 Dec): the Wednesday turn rule drawn on the chart, entries/exits, $ on 1 and 15 micros.
# Rule: at Wednesday 16:00 NY close go AGAINST Monday open -> Wednesday close. Stop 200 pts. Exit next Monday 16:00 NY close.
# Data: Nasdaq futures 1m (Dukascopy) to 18 Dec; after that Hyperliquid XYZ100 5m (+6 pts basis, measured on overlap).
import sys, json, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; plt.rcParams['text.usetex']=False; plt.rcParams['text.parse_math']=False
NY=ZoneInfo('America/New_York'); ATH=ZoneInfo('Europe/Athens')
B=bars.load('nq','1m'); t0=int(dt.datetime(2026,12,6,18,0,tzinfo=NY).timestamp())
m=B.t>=t0; T=B.t[m].astype(np.int64); O,H,L,C=[x[m].astype(float) for x in (B.o,B.h,B.l,B.c)]
k=T//300; s=np.r_[0,np.flatnonzero(np.diff(k))+1]; e=np.r_[s[1:]-1,len(k)-1]
bars5=[(int(k[a]*300),O[a],H[a:b+1].max(),L[a:b+1].min(),C[b]) for a,b in zip(s,e)]
last=bars5[-1][0]
for r in json.load(open('../trade/x5.json')):
    t=r['t']//1000
    if t>last: bars5.append((t,float(r['o'])+6,float(r['h'])+6,float(r['l'])+6,float(r['c'])+6))
t5=np.array([b[0] for b in bars5]); o5,h5,l5,c5=[np.array([b[i] for b in bars5]) for i in (1,2,3,4)]
nyt=[dt.datetime.fromtimestamp(x,NY) for x in t5]
def at(y,mo,d,hh,mm):  # last 5m bar closing at/before that NY time
    ts=int(dt.datetime(y,mo,d,hh,mm,tzinfo=NY).timestamp())-300; i=np.searchsorted(t5,ts,side='right')-1; return i
def opn(y,mo,d,hh,mm):
    ts=int(dt.datetime(y,mo,d,hh,mm,tzinfo=NY).timestamp()); return np.searchsorted(t5,ts)
TR=[]
for (ms,we,xm) in (((12,6),(12,9),(12,14)),((12,13),(12,16),(12,21)),((12,20),(12,23),(12,28))):
    io=opn(2026,*ms,18,0); ie=at(2026,*we,16,0); ix=at(2026,*xm,16,0) if dt.datetime(2026,*xm,16,0,tzinfo=NY).timestamp()<=t5[-1] else len(t5)-1
    side=-int(np.sign(c5[ie]-o5[io])); E=c5[ie]; st=E-200*side; out=ix; reason='exit Monday close'
    if ix==len(t5)-1 and dt.datetime(2026,*xm,16,0,tzinfo=NY).timestamp()>t5[-1]: reason='STILL OPEN (exit Mon 28 Dec)'
    for j in range(ie+1,ix+1):
        if (side==1 and l5[j]<=st) or (side==-1 and h5[j]>=st): out=j; reason='STOP 200 pts'; break
    X=st if reason.startswith('STOP') else c5[out]; pts=side*(X-E)-0.5
    TR.append(dict(io=io,ie=ie,out=out,side=side,E=E,X=X,st=st,pts=pts,reason=reason,mo=o5[io],wk=f"{ms[1]+1} Dec week"))
# hourly candles for the chart
hk=t5//3600; s=np.r_[0,np.flatnonzero(np.diff(hk))+1]; e=np.r_[s[1:]-1,len(hk)-1]
HO=o5[s]; HC=c5[e]; HH=np.maximum.reduceat(h5,s); HL=np.minimum.reduceat(l5,s); HT=t5[s]
pos=lambda i: int(np.searchsorted(HT,t5[i],side='right')-1)
fig,ax=plt.subplots(figsize=(22,10),facecolor='white'); ax.set_facecolor('white')
for q in range(len(s)):
    col='#089981' if HC[q]>=HO[q] else '#f23645'
    ax.vlines(q,HL[q],HH[q],color=col,lw=0.7); ax.add_patch(plt.Rectangle((q-0.35,min(HO[q],HC[q])),0.7,max(abs(HC[q]-HO[q]),1),color=col))
ENT=[(-20,-90),(-30,-110),(-40,-170)]
EXT=[(15,-90),(-170,-150),(-60,-180)]
tot=0
for n,tr in enumerate(TR,1):
    a,b,x=pos(tr['io']),pos(tr['ie']),pos(tr['out'])
    ax.hlines(tr['mo'],a,b,color='#555',lw=1.5,ls=':'); ax.text(a,tr['mo'],' Monday open',fontsize=9,color='#555',va='bottom')
    ax.axvspan(b,x,color='#00c853' if tr['pts']>0 else '#ff1744',alpha=0.08)
    up=tr['side']==1
    ax.annotate(f"#{n} WED CLOSE\n{'LONG' if up else 'SHORT'} {tr['E']:.0f}\n(week went {'down' if up else 'up'} Mon->Wed)",(b,tr['E']),xytext=ENT[n-1],textcoords='offset points',ha='right',fontsize=10,fontweight='bold',color='#00a152' if up else '#d50000',arrowprops=dict(arrowstyle='->',color='#333'))
    ax.hlines(tr['st'],b,x,color='#ff1744',lw=1.5,ls='--'); ax.text(b+1,tr['st'],'stop',fontsize=8,color='#ff1744',va='bottom' if not up else 'top')
    ax.plot([b,x],[tr['E'],tr['X']],color='#00c853' if tr['pts']>0 else '#ff1744',lw=2.5)
    ax.plot(x,tr['X'],'o',color='#000',ms=7)
    ax.annotate(f"{tr['reason']} {tr['X']:.0f}\n{tr['pts']:+.0f} pts\n1 micro ${2*tr['pts']:+,.0f}\n15 micro ${30*tr['pts']:+,.0f}",(x,tr['X']),xytext=EXT[n-1],textcoords='offset points',fontsize=10,fontweight='bold',color='#00a152' if tr['pts']>0 else '#d50000',bbox=dict(boxstyle='round',fc='white',ec='#ccc'))
    if not tr['reason'].startswith('STILL'): tot+=tr['pts']
days_=sorted(set((dt.datetime.fromtimestamp(t,NY).date()) for t in HT))
ticks=[];labs=[]
for d in days_:
    i=np.searchsorted(HT,int(dt.datetime(d.year,d.month,d.day,9,0,tzinfo=NY).timestamp()))
    if i<len(HT): ticks.append(i); labs.append(d.strftime('%a %d'))
ax.set_xticks(ticks); ax.set_xticklabels(labs,fontsize=9); ax.grid(color='#eee'); ax.yaxis.tick_right(); ax.set_xlim(-2,len(s)+18)
op=[t for t in TR if t['reason'].startswith('STILL')]
ax.set_title(f"Nasdaq 1h · last 3 weeks of 2026 · Wednesday turn rule: at Wednesday's close go AGAINST Monday open -> Wednesday close, stop 200 pts, exit next Monday close",fontsize=12,loc='left')
txt=f"Closed trades: {tot:+.0f} pts  =  1 micro ${2*tot:+,.0f}  |  15 micro ${30*tot:+,.0f}"
if op: txt+=f"\nOpen trade #3 now {op[0]['pts']:+.0f} pts = 1 micro ${2*op[0]['pts']:+,.0f} | 15 micro ${30*op[0]['pts']:+,.0f}"
ax.text(0.01,0.97,txt,transform=ax.transAxes,fontsize=13,fontweight='bold',va='top',bbox=dict(boxstyle='round',fc='#fffde7',ec='#e0c200'))
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/wednesday-turn-last-3-weeks.png',dpi=105)
for tr in TR: print({k:(round(v,1) if isinstance(v,float) else v) for k,v in tr.items() if k in ('wk','side','E','X','pts','reason')})
print('closed total pts',round(tot,1))
