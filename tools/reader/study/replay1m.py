# The rules that passed (ove.py, NQ 1m, chosen on 2020-24, positive in unseen 2025 and 2026), replayed on the last days
# (Hyperliquid xyz:XYZ100 1m). OBSERVE: London burned the Asia high (or low) only and closed back inside -> look for the
# NY move the other way from 09:30; or in NY a candle burns a key high/low (prior day, Asia, London) and closes back.
# VALIDATE: within 60 candles a 1m swallow candle (body >= 1.5x avg, closes past the last 3 bodies) in that direction.
# ENTER at its close, stop beyond the last 3 candles, target = next liquidity (prior day / Asia / London / first hour).
# 15 micro, max 3/day, skip if stop > $2,000 or if it could take the day past -$2,000, flat 15:55 NY.
import json, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
NY=ZoneInfo('America/New_York'); ATH=ZoneInfo('Europe/Athens'); PV=30
def arr(f):
    C=json.load(open(f)); return (np.array([x['t']//1000 for x in C]),)+tuple(np.array([float(x[k]) for x in C]) for k in 'ohlc')
T5,o5,h5,l5,c5=arr('x5.json'); T,o,h,l,c=arr('x1.json')
def info(TT):
    d=[dt.datetime.fromtimestamp(t,NY) for t in TT]; return np.array([x.hour*60+x.minute for x in d]), np.array([(x+dt.timedelta(hours=6)).date() for x in d])
tod5,td5=info(T5); tod,td=info(T)
def lv(d):
    def s(a,b):
        m=(td5==d)&(((tod5>=a)&(tod5<b)) if a<b else ((tod5>=a)|(tod5<b))); return (h5[m].max(),l5[m].min()) if m.any() else (np.nan,np.nan)
    ds=sorted(set(td5)); k=ds.index(d); pd_=ds[k-1]; pm=td5==pd_
    while pd_.weekday()>=5: k-=1; pd_=ds[k-1]; pm=td5==pd_
    return dict(PDH=h5[pm].max(),PDL=l5[pm].min(),AH=s(18*60,2*60)[0],AL=s(18*60,2*60)[1],LH=s(2*60,8*60)[0],LL=s(2*60,8*60)[1],LO=o5[(td5==d)&(tod5>=120)&(tod5<480)][0],LC=c5[(td5==d)&(tod5>=120)&(tod5<480)][-1])
n=len(c); bd=abs(c-o); ab=np.array([bd[max(0,i-19):i+1].mean() for i in range(n)]); top=np.maximum(o,c); bot=np.minimum(o,c)
trades=[]; obsmarks=[]
for d in sorted(set(td)):
    if d.weekday()>=5 or not ((td==d)&(tod==9*60+30)).any(): continue
    L=lv(d); idx=np.nonzero((td==d)&(tod>=9*60+30)&(tod<15*60))[0]
    fh=h[(td==d)&(tod>=570)&(tod<630)]; fl=l[(td==d)&(tod>=570)&(tod<630)]
    OBS=[]
    if L['LH']>L['AH'] and L['LL']>=L['AL'] and L['LC']<L['AH']: OBS.append((idx[0],-1,'London burned Asia high, back inside'))
    if L['LL']<L['AL'] and L['LH']<=L['AH'] and L['LC']>L['AL']: OBS.append((idx[0],1,'London burned Asia low, back inside'))
    for i in idx:
        for nm,x in (('prior day low',L['PDL']),('Asia low',L['AL']),('London low',L['LL'])):
            if l[i]<x and c[i]>x: OBS.append((i,1,f'NY burned {nm}')); break
        for nm,x in (('prior day high',L['PDH']),('Asia high',L['AH']),('London high',L['LH'])):
            if h[i]>x and c[i]<x: OBS.append((i,-1,f'NY burned {nm}')); break
    OBS.sort(); nT=0; pl=0.0; busy=-1
    for i0,s,why in OBS:
        obsmarks.append((d,i0,s,why))
        if i0<=busy or nT>=3: continue
        j=None
        for q in range(i0+1,min(n,i0+61)):
            if td[q]!=d or tod[q]>=15*60: break
            if (s==1 and c[q]>o[q] and bd[q]>=1.5*ab[q] and c[q]>top[q-3:q].max()) or (s==-1 and c[q]<o[q] and bd[q]>=1.5*ab[q] and c[q]<bot[q-3:q].min()): j=q; break
        if j is None: continue
        st=(l[j-2:j+1].min()-0.25) if s==1 else (h[j-2:j+1].max()+0.25); risk=abs(c[j]-st)
        if (risk+0.5)*PV>2000 or pl-(risk+0.5)*PV<-2000: continue
        cand=[x for x in (L['PDH'],L['AH'],L['LH'],fh.max() if len(fh) and tod[j]>=630 else np.nan) if not np.isnan(x) and x>c[j]] if s==1 else [x for x in (L['PDL'],L['AL'],L['LL'],fl.min() if len(fl) and tod[j]>=630 else np.nan) if not np.isnan(x) and x<c[j]]
        tg=(min(cand) if s==1 else max(cand)) if cand else None
        out=None; q=j+1
        while q<n and td[q]==d and tod[q]<15*60+55:
            if (s==1 and l[q]<=st) or (s==-1 and h[q]>=st): out=st; break
            if tg is not None and ((s==1 and h[q]>=tg) or (s==-1 and l[q]<=tg)): out=tg; break
            q+=1
        q=min(q,n-1); out=c[q] if out is None else out
        usd=((out-c[j])*s-0.5)*PV; nT+=1; pl+=usd; busy=q
        trades.append(dict(d=d,why=why,s=s,i=j,x=q,e=c[j],st=st,tg=tg,out=out,usd=usd))
tot=0
for t in trades:
    tot+=t['usd']
    print(f"{dt.datetime.fromtimestamp(T[t['i']],ATH).strftime('%a %d %b %H:%M')} Athens  {'BUY ' if t['s']==1 else 'SELL'}  observed: {t['why']}, validated by 1m swallow candle | entry {t['e']:.0f} stop {t['st']:.0f} target {t['tg'] if t['tg'] is None else round(t['tg'])} -> out {t['out']:.0f} at {dt.datetime.fromtimestamp(T[t['x']],ATH).strftime('%H:%M')}  ${t['usd']:+,.0f}")
print(f"TOTAL ${tot:+,.0f} on {len(trades)} trades, {sum(t['usd']>0 for t in trades)} wins")
days=sorted(set(t['d'] for t in trades)) or sorted(set(td))[-2:]
fig,axs=plt.subplots(len(days),1,figsize=(16,4.6*len(days)),facecolor='#0d1117')
for ax,d in zip(np.atleast_1d(axs),days):
    m=np.nonzero((td==d)&(tod>=9*60)&(tod<16*60))[0]; x=np.arange(len(m)); pos={i:k for k,i in enumerate(m)}; ax.set_facecolor('#0d1117')
    for xi,i in zip(x,m):
        col='#26a69a' if c[i]>=o[i] else '#ef5350'; ax.vlines(xi,l[i],h[i],color=col,lw=0.5); ax.add_patch(plt.Rectangle((xi-0.35,bot[i]),0.7,max(bd[i],0.25),color=col))
    L=lv(d)
    for nm,k,col in (('Asia high','AH','#ff9800'),('Asia low','AL','#29b6f6'),('London high','LH','#ffb74d'),('London low','LL','#4fc3f7'),('prior day high','PDH','#ce93d8'),('prior day low','PDL','#ce93d8')):
        if not np.isnan(L[k]) and l[m].min()-30<L[k]<h[m].max()+30: ax.axhline(L[k],color=col,lw=0.7,ls='--'); ax.text(x[-1]+3,L[k],nm,color=col,fontsize=7,va='center')
    for t in trades:
        if t['d']!=d: continue
        xi=pos[t['i']]; xe=pos.get(t['x'],x[-1]); col='#00e676' if t['usd']>0 else '#ff1744'
        ax.annotate('',xy=(xi,t['e']),xytext=(xi,t['e']-t['s']*25),arrowprops=dict(arrowstyle='->',color=col,lw=2))
        ax.plot([xi,xe],[t['e'],t['out']],color=col,lw=1.6,ls='--'); ax.hlines(t['st'],xi,xe,color='#9e9e9e',lw=0.8,ls=':')
        ax.text(xi,t['e']-t['s']*32,f"{'BUY' if t['s']==1 else 'SELL'} {dt.datetime.fromtimestamp(T[t['i']],ATH).strftime('%H:%M')}\n{t['why']}\n${t['usd']:+,.0f}",color=col,fontsize=8,fontweight='bold',ha='center',va='top' if t['s']==1 else 'bottom')
    tk=x[::30]; ax.set_xticks(tk); ax.set_xticklabels([dt.datetime.fromtimestamp(T[m[k]],ATH).strftime('%H:%M') for k in tk],color='#8b949e',fontsize=7)
    ax.tick_params(colors='#8b949e',labelsize=7); [sp.set_color('#30363d') for sp in ax.spines.values()]; ax.set_xlim(-2,x[-1]+40)
    dp=sum(t['usd'] for t in trades if t['d']==d)
    ax.set_title(f"{d.strftime('%a %d %b')} — Nasdaq 1m, 16:00–23:00 Athens (New York session)   day ${dp:+,.0f}",color='#e6edf3',fontsize=10,loc='left')
fig.tight_layout(); fig.savefig('/tmp/claude-0/s/243845055370/trade-the-chart-1m.png',dpi=90,facecolor='#0d1117'); print('saved',[str(d) for d in days])
