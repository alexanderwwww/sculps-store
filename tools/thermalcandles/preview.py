import json, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap as LC
NY=ZoneInfo('America/New_York'); ATH=ZoneInfo('Europe/Athens')
C=json.load(open('x5.json'))
a=int(dt.datetime(2026,12,23,9,30,tzinfo=NY).timestamp()*1000); e=int(dt.datetime(2026,12,24,16,0,tzinfo=NY).timestamp()*1000)
X=[x for x in C if a-100*300000<=x['t']<e and (dt.datetime.fromtimestamp(x['t']/1000,NY).hour*60+dt.datetime.fromtimestamp(x['t']/1000,NY).minute)>=570 and dt.datetime.fromtimestamp(x['t']/1000,NY).hour<16]
T=np.array([x['t'] for x in X]); o=np.array([float(x['o']) for x in X]); h=np.array([float(x['h']) for x in X]); l=np.array([float(x['l']) for x in X]); c=np.array([float(x['c']) for x in X]); v=np.array([float(x['v']) for x in X])
heat=np.array([ (v[max(0,i-99):i+1] < v[i]).mean() for i in range(len(v))])
d=np.sign(c-o); x=d*heat; al=2/(3+1); hs=np.zeros_like(x)
for i in range(len(x)): hs[i]=x[i] if i==0 else al*x[i]+(1-al)*hs[i-1]
hs=np.clip(hs*1.6,-1,1)
gold=LC.from_list('g',[(0,'#1a1410'),(0.33,'#b3410e'),(0.66,'#ffb000'),(1,'#fff6d6')]); ice=LC.from_list('i',[(0,'#10141a'),(0.33,'#1446c8'),(0.66,'#00e5ff'),(1,'#eaffff')])
k=T>=a; T,o,h,l,c,heat,hs=T[k],o[k],h[k],l[k],c[k],heat[k],hs[k]; n=len(c)
fig,ax=plt.subplots(figsize=(18,8),facecolor='#07080c'); ax.set_facecolor('#07080c')
for i in range(n):
    col=gold(hs[i]) if hs[i]>=0 else ice(-hs[i])
    ax.vlines(i,l[i],h[i],color=col,lw=1); ax.add_patch(plt.Rectangle((i-0.38,min(o[i],c[i])),0.76,max(abs(c[i]-o[i]),0.6),color=col))
for i in range(3,n):
    he=hs[i]>hs[i-1]>hs[i-2] and 0.15<hs[i]<0.66 and hs[i-1]<0.66; he1=hs[i-1]>hs[i-2]>hs[i-3] and 0.15<hs[i-1]<0.66 and hs[i-2]<0.66
    co=hs[i]<hs[i-1]<hs[i-2] and -0.66<hs[i]<-0.15 and hs[i-1]>-0.66; co1=hs[i-1]<hs[i-2]<hs[i-3] and -0.66<hs[i-1]<-0.15 and hs[i-2]>-0.66
    if he and not he1: ax.annotate('HEATING',(i,l[i]-4),(i,l[i]-26),color='#ffb000',fontsize=7,ha='center',fontweight='bold',arrowprops=dict(arrowstyle='-|>',color='#ffb000',lw=1))
    if co and not co1: ax.annotate('COOLING',(i,h[i]+4),(i,h[i]+26),color='#00e5ff',fontsize=7,ha='center',fontweight='bold',arrowprops=dict(arrowstyle='-|>',color='#00e5ff',lw=1))
ax.grid(color='#11141c',lw=0.7); ax.set_axisbelow(True)
tk=list(range(0,n,12)); ax.set_xticks(tk); ax.set_xticklabels([dt.datetime.fromtimestamp(T[i]/1000,ATH).strftime('%a %H:%M') for i in tk],color='#8a90a0',fontsize=8)
ax.yaxis.tick_right(); ax.tick_params(colors='#8a90a0',labelsize=8); [s.set_color('#151925') for s in ax.spines.values()]; ax.set_xlim(-1,n)
for j,(cm,name) in enumerate([(ice,'SELL'),(gold,'BUY')]):
    for q in range(40): ax.add_patch(plt.Rectangle((n-26+q*0.5, l.min()+8+j*14),0.5,9,color=cm(q/39),transform=ax.transData))
    ax.text(n-27,l.min()+12+j*14,name,color=cm(0.8),fontsize=9,ha='right',va='center',fontweight='bold')
ax.text(n-26,l.min()+38,'small  ->  big',color='#8a90a0',fontsize=8)
ax.set_title("thermal candles · Nasdaq 5m · Wed 23 + Thu 24 Dec, New York session · buy = gold heat, sell = ice heat, smooth flow",color='#d1d4dc',fontsize=11,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/thermal-candles.png',dpi=110,facecolor='#07080c'); print('ok',n)
