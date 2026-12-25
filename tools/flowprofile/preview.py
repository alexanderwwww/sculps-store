import json, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
NY=ZoneInfo('America/New_York'); ATH=ZoneInfo('Europe/Athens')
C5=json.load(open('x5.json')); C1=json.load(open('x1.json'))
t1=np.array([x['t'] for x in C1]); o1=np.array([float(x['o']) for x in C1]); c1=np.array([float(x['c']) for x in C1]); v1=np.array([float(x['v']) for x in C1])
day=dt.datetime(2026,12,24,9,30,tzinfo=NY); a=int(day.timestamp()*1000); b=a+int(3.5*3600*1000)
S=[x for x in C5 if a<=x['t']<b]
T=np.array([x['t'] for x in S]); o=np.array([float(x['o']) for x in S]); h=np.array([float(x['h']) for x in S]); l=np.array([float(x['l']) for x in S]); c=np.array([float(x['c']) for x in S]); v=np.array([float(x['v']) for x in S])
buy=np.zeros(len(S)); sell=np.zeros(len(S))
for k,t in enumerate(T):
    m=(t1>=t)&(t1<t+300000); up=c1[m]>o1[m]; dn=c1[m]<o1[m]; eq=~up&~dn
    buy[k]=v1[m][up].sum()+v1[m][eq].sum()/2; sell[k]=v1[m][dn].sum()+v1[m][eq].sum()/2
av=np.array([v[max(0,i-19):i+1].mean() for i in range(len(v))])
def rt(bb,ss): return "ALL BUY" if ss<=0 and bb>0 else "ALL SELL" if bb<=0 and ss>0 else (f"{round(bb/ss)}/1" if bb>=ss else f"1/{round(ss/bb)}")
CY='#00f0ff'; MG='#ff2bd6'; BG='#05070d'
fig,ax=plt.subplots(figsize=(17,8.5),facecolor=BG); ax.set_facecolor(BG)
for y in np.linspace(l.min(),h.max(),14): ax.axhline(y,color='#0f1a2a',lw=0.6)
n=len(c)
for i in range(n):
    sh=buy[i]/max(v[i],1e-9); col=CY if sh>=0.5 else MG; alpha=0.35+0.65*abs(sh-0.5)*2
    ax.vlines(i,l[i],h[i],color=col,lw=0.9,alpha=alpha)
    ax.add_patch(plt.Rectangle((i-0.33,min(o[i],c[i])),0.66,max(abs(c[i]-o[i]),0.3),facecolor=col,alpha=alpha,edgecolor=col,lw=0.6))
    big=max(buy[i],sell[i]); sm=max(min(buy[i],sell[i]),1e-9)
    if big/sm>=2 and v[i]>=av[i]:
        b_=buy[i]>=sell[i]; y=l[i]-6 if b_ else h[i]+6
        ax.text(i,y,rt(buy[i],sell[i]),color=col,fontsize=8,fontweight='bold',ha='center',va='top' if b_ else 'bottom',
                bbox=dict(boxstyle='round,pad=0.25',fc=BG,ec=col,lw=0.8,alpha=0.9))
# profile
rows=40; bot=l.min(); top=h.max(); step=(top-bot)/rows; rb=np.zeros(rows); rs=np.zeros(rows)
for i in range(n):
    r0=int(min(rows-1,max(0,(l[i]-bot)//step))); r1=int(min(rows-1,max(0,(h[i]-bot)//step))); k=r1-r0+1
    rb[r0:r1+1]+=buy[i]/k; rs[r0:r1+1]+=sell[i]/k
tot=(rb+rs).sum(); mx=(rb+rs).max(); poc=int(np.argmax(rb+rs))
inside=mx; va0=va1=poc
while inside<tot*0.7:
    up=(rb+rs)[va1+1] if va1<rows-1 else -1; dn=(rb+rs)[va0-1] if va0>0 else -1
    if up>=dn: va1+=1; inside+=up
    else: va0-=1; inside+=dn
x0=n+3; W=26
for r in range(rows):
    y0=bot+r*step; hgt=step*0.86; wb=W*rb[r]/mx; ws=W*rs[r]/mx; va=va0<=r<=va1
    ax.add_patch(plt.Rectangle((x0,y0),wb,hgt,facecolor=CY,alpha=0.55 if va else 0.22,edgecolor=CY,lw=0.6))
    ax.add_patch(plt.Rectangle((x0+wb,y0),ws,hgt,facecolor=MG,alpha=0.55 if va else 0.22,edgecolor=MG,lw=0.6))
    if rb[r]+rs[r]>=0.35*mx: ax.text(x0+wb+ws+0.6,y0+hgt/2,f"{100*(rb[r]+rs[r])/tot:.1f}%  {rt(rb[r],rs[r])}",color=CY if rb[r]>=rs[r] else MG,fontsize=7,va='center')
py=bot+(poc+0.43)*step; ax.plot([0,x0+W],[py,py],color='#fff200',lw=1.6,alpha=0.85); ax.text(x0-0.6,py,'POC',color='#fff200',fontsize=8,va='center',ha='right',fontweight='bold')
ax.set_xlim(-1,x0+W+9); ax.set_ylim(bot-15,top+15)
tk=list(range(0,n,6)); ax.set_xticks(tk); ax.set_xticklabels([dt.datetime.fromtimestamp(T[i]/1000,ATH).strftime('%H:%M') for i in tk],color='#5f7a99',fontsize=8)
ax.tick_params(colors='#5f7a99',labelsize=8); [s.set_color('#0f1a2a') for s in ax.spines.values()]; ax.yaxis.tick_right()
ax.set_title("flow profile  ·  Nasdaq 5m  ·  Thu 24 Dec, 16:30–20:00 Athens   (buyers cyan / sellers magenta, from the 1m candles inside each 5m)",color='#cfe8ff',fontsize=11,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/flow-profile-preview.png',dpi=110,facecolor=BG); print('ok',n,'candles')
