import json, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
NY=ZoneInfo("America/New_York"); AT=ZoneInfo("Europe/Athens")
u="https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval=5m&range=60d"
j=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"user-agent":"Mozilla/5.0"}),timeout=30))["chart"]["result"][0]
q=j["indicators"]["quote"][0]; B=[]
for i,t in enumerate(j["timestamp"]):
    if None in (q["open"][i],q["high"][i],q["low"][i],q["close"][i]): continue
    B.append((dt.datetime.fromtimestamp(t,NY),q["open"][i],q["high"][i],q["low"][i],q["close"][i]))
days=sorted({b[0].date() for b in B if b[0].weekday()<5}); ex=[]
for d in days:
    D=[b for b in B if b[0].date()==d]
    p4=[b for b in D if 2<=b[0].hour<6]; pre=[b for b in D if 6<=b[0].hour and (b[0].hour,b[0].minute)<(9,45)]
    c945=[b for b in D if (b[0].hour,b[0].minute)==(9,40)]  # the 5m candle closing at 9:45
    post=[b for b in D if (b[0].hour,b[0].minute)>=(9,45) and b[0].hour<16]
    if len(p4)<40 or len(pre)<40 or not post or not c945: continue
    H,L=max(b[2] for b in p4),min(b[3] for b in p4); ph,pl=max(b[2] for b in pre+c945),min(b[3] for b in pre+c945)
    if (pl<L)==(ph>H): continue
    cl=c945[0][4]
    if not (L<cl<H): continue   # Alex's rule: the 9:45 candle closes back INSIDE
    side=1 if pl<L else -1; stop=pl if side>0 else ph; tgt=H if side>0 else L; e=post[0][1]
    risk=(e-stop)*side
    if risk<=0 or (tgt-e)*side<=0: continue
    out=None; xt=None
    for b in post:
        if (b[3]<=stop if side>0 else b[2]>=stop): out=-1.0; xt=b[0]; xp=stop; break
        if (b[2]>=tgt if side>0 else b[3]<=tgt): out=(tgt-e)*side/risk; xt=b[0]; xp=tgt; break
    if out is None: out=(post[-1][4]-e)*side/risk; xt=post[-1][0]; xp=post[-1][4]
    out-=1.0/risk
    ex.append(dict(d=d,D=D,H=H,L=L,side=side,stop=stop,tgt=tgt,e=e,out=out,xt=xt,xp=xp,pts=(xp-e)*side))
print(len(ex),"setups in",len(days),"days")
E=ex[-10:]
fig,axs=plt.subplots(5,2,figsize=(10,17),dpi=110); fig.patch.set_facecolor('#0b0d14')
for ax,x in zip(axs.flat,E):
    ax.set_facecolor('#0b0d14'); D=[b for b in x['D'] if 2<=b[0].hour and b[0].hour<13]
    t0=D[0][0]
    for b in D:
        i=(b[0]-t0).total_seconds()/300; o,h,l,c=b[1:]; col='#2ee07a' if c>=o else '#ff4d5e'
        ax.plot([i,i],[l,h],color=col,lw=.6); ax.add_patch(Rectangle((i-.35,min(o,c)),.7,max(abs(c-o),.5),color=col))
    i945=(D[0][0].replace(hour=9,minute=45)-t0).total_seconds()/300; ix=(x['xt']-t0).total_seconds()/300
    ax.axhline(x['H'],color='#a020f0',lw=1,ls='--'); ax.axhline(x['L'],color='#1f6bff',lw=1,ls='--')
    ax.axvspan(0,(D[0][0].replace(hour=6,minute=0)-t0).total_seconds()/300,color='#1f6bff',alpha=.07)
    ax.axvline(i945,color='#ffcc4d',lw=.8,ls=':')
    ax.plot([i945,ix],[x['e'],x['xp']],color='white',lw=1.2,ls='--')
    ax.scatter([i945],[x['e']],color='#2ee07a' if x['side']>0 else '#ff4d5e',s=40,zorder=5,marker='^' if x['side']>0 else 'v')
    ax.axhline(x['stop'],xmin=i945/len(D),color='#ff4d5e',lw=.8)
    win=x['out']>0; col='#2ee07a' if win else '#ff4d5e'
    ax.set_title(f"{x['d'].strftime('%a %d %b')} · {'LONG' if x['side']>0 else 'SHORT'} · {'WIN' if win else 'LOSS'} {x['pts']:+.0f} pts ({x['out']:+.1f}R)",color=col,fontsize=10,weight='bold',loc='left')
    lo=min(b[3] for b in D); hi=max(b[2] for b in D); ax.set_ylim(lo-(hi-lo)*.05,hi+(hi-lo)*.05); ax.set_xlim(-1,len(D))
    ax.set_xticks([]); ax.tick_params(colors='#666',labelsize=7); [s.set_color('#222') for s in ax.spines.values()]
for ax in list(axs.flat)[len(E):]: ax.axis('off')
n=len(ex); w=sum(1 for x in ex if x['out']>0); avg=sum(x['out'] for x in ex)/n if n else 0
fig.suptitle(f"Nasdaq futures (NQ) · the 16:45 candle trade · last {len(E)} real setups\nall {n} setups in 60 days: {w} wins, {n-w} losses, avg {avg:+.2f}R after costs",color='white',fontsize=13,weight='bold',x=.02,ha='left')
fig.text(.02,.005,"shaded = the 4-hour range (09:00-13:00 Athens) · purple/blue dashed = range high/low · yellow dotted = 16:45 Athens · arrow = entry · red = stop · white dashed = entry to exit",color='#aaa',fontsize=8)
plt.tight_layout(rect=(0,.015,1,.95)); plt.savefig('crt10.png',facecolor=fig.get_facecolor())
for x in ex: print(x['d'],x['side'],round(x['out'],2),round(x['pts']))
