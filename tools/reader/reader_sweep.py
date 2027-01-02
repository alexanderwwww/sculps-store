# Backtest of tools/reader/reader.pine, same rules bar by bar. Stats count from 2025-01-01 (about the history a
# TradingView chart holds), trades reported for 2026. Entry on the alert bar's close, stop checked before target,
# 30-candle time limit, 0.5 pt cost per round trip (MNQ $2/pt).
import sys, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0,'lib'); import bars
NY=ZoneInfo('America/New_York')
def sma(x,n):
    c=np.cumsum(np.r_[0,x]); o=np.full(len(x),np.nan); o[n-1:]=(c[n:]-c[:-n])/n; return o
def ema(x,n):
    a=2/(n+1); o=np.empty_like(x); o[0]=x[0]
    for i in range(1,len(x)): o[i]=a*x[i]+(1-a)*o[i-1]
    return o
def rma(x,n):
    o=np.empty_like(x); o[:n]=np.nan; o[n-1]=x[:n].mean()
    for i in range(n,len(x)): o[i]=(o[i-1]*(n-1)+x[i])/n
    return o
def prep(tf, fN=4, minN=30, start='2024-07-01'):
    B=bars.load('nq',tf); m=np.array([str(d)>=start for d in B.ny_date]); i0=np.argmax(m)
    o,h,l,c,v=[x[i0:].astype(float) for x in (B.o,B.h,B.l,B.c,B.v)]; t=B.t[i0:]; dates=[str(d) for d in B.ny_date[i0:]]
    n=len(c); bd=abs(c-o); rg=h-l; uw=h-np.maximum(o,c); lw=np.minimum(o,c)-l; ab=sma(bd,14); bu=c>o; be=c<o
    e20=ema(c,20); pc=np.r_[c[0],c[:-1]]; tr=np.maximum(rg,np.maximum(abs(h-pc),abs(l-pc))); atr=rma(tr,14)
    av=sma(v,20); rv=np.where(av>0,v/av,0); bR=np.where(rg>0,bd/rg,0)
    hm=(rg>0)&(bd>=0.05*rg)&(lw>=2*bd)&(uw<=0.15*rg); iv=(rg>0)&(bd>=0.05*rg)&(uw>=2*bd)&(lw<=0.15*rg)
    pid=np.full(n,-1); cls=np.where((rg>0)&(bd<=0.1*rg),2,np.where(bu,np.where(bd>ab,0,1),np.where(bd>ab,4,3)))
    vid=np.where((rv>=2)&bu&(bR>=0.6),0,np.where((rv>=2)&be&(bR>=0.6),1,np.where((rv>=2)&(bR<=0.3),2,3)))
    for i in range(2,n):
        dnT=c[i-1]<e20[i-1]; upT=c[i-1]>e20[i-1]; A=ab[i]
        conds=[be[i-2] and bd[i-2]>A and bd[i-1]<0.3*bd[i-2] and bu[i] and c[i]>(o[i-2]+c[i-2])/2,
          bu[i-2] and bd[i-2]>A and bd[i-1]<0.3*bd[i-2] and be[i] and c[i]<(o[i-2]+c[i-2])/2,
          bu[i] and bu[i-1] and bu[i-2] and c[i]>c[i-1]>c[i-2] and bd[i]>0.5*A and bd[i-1]>0.5*A and bd[i-2]>0.5*A and uw[i]<0.3*bd[i] and uw[i-1]<0.3*bd[i-1],
          be[i] and be[i-1] and be[i-2] and c[i]<c[i-1]<c[i-2] and bd[i]>0.5*A and bd[i-1]>0.5*A and bd[i-2]>0.5*A and lw[i]<0.3*bd[i] and lw[i-1]<0.3*bd[i-1],
          bu[i] and be[i-1] and c[i]>=o[i-1] and o[i]<=c[i-1] and bd[i]>bd[i-1],
          be[i] and bu[i-1] and c[i]<=o[i-1] and o[i]>=c[i-1] and bd[i]>bd[i-1],
          be[i-1] and bd[i-1]>A and bu[i] and o[i]<=c[i-1] and c[i]>(o[i-1]+c[i-1])/2 and c[i]<o[i-1],
          bu[i-1] and bd[i-1]>A and be[i] and o[i]>=c[i-1] and c[i]<(o[i-1]+c[i-1])/2 and c[i]>o[i-1],
          dnT and be[i-1] and bu[i] and abs(l[i]-l[i-1])<=0.05*atr[i],
          upT and bu[i-1] and be[i] and abs(h[i]-h[i-1])<=0.05*atr[i],
          be[i-1] and bd[i-1]>A and bu[i] and max(o[i],c[i])<=o[i-1] and min(o[i],c[i])>=c[i-1] and bd[i]<0.6*bd[i-1],
          bu[i-1] and bd[i-1]>A and be[i] and max(o[i],c[i])<=c[i-1] and min(o[i],c[i])>=o[i-1] and bd[i]<0.6*bd[i-1],
          hm[i] and dnT, hm[i] and upT, iv[i] and dnT, iv[i] and upT,
          bu[i] and rg[i]>0 and bd[i]>=0.9*rg[i] and bd[i]>A, be[i] and rg[i]>0 and bd[i]>=0.9*rg[i] and bd[i]>A,
          rg[i]>0 and bd[i]<=0.1*rg[i], rg[i]>0 and 0.1*rg[i]<bd[i]<=0.3*rg[i] and uw[i]>bd[i] and lw[i]>bd[i],
          h[i]<h[i-1] and l[i]>l[i-1], h[i]>h[i-1] and l[i]<l[i-1]]
        for k,cd in enumerate(conds):
            if cd: pid[i]=k; break
    seq=np.full(n,-1); seq[2:]=cls[:-2]*25+cls[1:-1]*5+cls[2:]
    # sessions (bar open time, NY)
    hm_=np.array([(lambda d:d.hour*60+d.minute)(dt.datetime.fromtimestamp(int(x),NY)) for x in t])
    def ins(a,b): return (hm_>=a)&(hm_<b) if a<b else (hm_>=a)|(hm_<b)
    S=[ins(20*60,0),ins(2*60,5*60),ins(9*60+30,11*60)]
    pC=np.zeros(22);pU=np.zeros(22);sC=np.zeros(125);sU=np.zeros(125);vC=np.zeros(4);vU=np.zeros(4)
    sh=[np.nan]*3; sl=[np.nan]*3; lh=[np.nan]*3; ll=[np.nan]*3
    bull=[];bear=[]; SC=np.zeros(n); TG={1:np.full(n,np.nan),-1:np.full(n,np.nan)}; ST={1:np.full(n,np.nan),-1:np.full(n,np.nan)}
    for i in range(n):
        if i>fN+2:
            up=c[i]>c[i-fN]
            if pid[i-fN]>=0: pC[pid[i-fN]]+=1; pU[pid[i-fN]]+=up
            if seq[i-fN]>=0: sC[seq[i-fN]]+=1; sU[seq[i-fN]]+=up
            vC[vid[i-fN]]+=1; vU[vid[i-fN]]+=up
        for s in range(3):
            a=S[s][i]; b=S[s][i-1] if i>0 else False
            if a and not b: sh[s]=h[i]; sl[s]=l[i]
            elif a: sh[s]=max(sh[s],h[i]); sl[s]=min(sl[s],l[i])
            if (not a) and b: lh[s]=sh[s]; ll[s]=sl[s]
        if i>2 and not np.isnan(atr[i]):
            if l[i]>h[i-2] and l[i]-h[i-2]>=0.3*atr[i]: bull.append((l[i],h[i-2]))
            if h[i]<l[i-2] and l[i-2]-h[i]>=0.3*atr[i]: bear.append((l[i-2],h[i]))
            bull=[g for g in bull if not l[i]<=g[1]][-4:]; bear=[g for g in bear if not h[i]>=g[0]][-4:]
        if np.isnan(atr[i]) or np.isnan(ab[i]): continue
        w=0.0; le=0.0
        for C,U,k,ok in ((pC,pU,pid[i],pid[i]>=0),(sC,sU,seq[i],seq[i]>=0),(vC,vU,vid[i],vid[i]!=3)):
            if ok and C[k]>=minN: ww=min(C[k],200); w+=ww; le+=(100*U[k]/C[k]-50)*ww
        sc=le/w if w>0 else 0; SC[i]=sc
        for cl in (1,-1):
            lv=[x for x in lh+ll if not np.isnan(x)]+[x for g in bull+bear for x in g]
            if cl==1: cand=[p for p in lv if p>c[i]+0.5*atr[i]]; TG[1][i]=min(cand) if cand else c[i]+2*atr[i]; ST[1][i]=min(l[i],l[i-1])-0.1*atr[i]
            else: cand=[p for p in lv if p<c[i]-0.5*atr[i]]; TG[-1][i]=max(cand) if cand else c[i]-2*atr[i]; ST[-1][i]=max(h[i],h[i-1])+0.1*atr[i]
    return dict(c=c,h=h,l=l,dates=dates,SC=SC,TG=TG,ST=ST,n=n)
def trade(D, EDGE, fN, a, b):
    c,h,l,dates,SC,TG,ST,n=D['c'],D['h'],D['l'],D['dates'],D['SC'],D['TG'],D['ST'],D['n']
    calls=np.where(SC>=EDGE,1,np.where(SC<=-EDGE,-1,0))
    acc=[]; trades=[]; busy=-1
    for i in range(1,n-fN):
        if not (a<=dates[i]<b) or calls[i]==0: continue
        acc.append(np.sign(c[i+fN]-c[i])==calls[i])
        if calls[i]!=calls[i-1] and i>busy:
            s=calls[i]; tg=TG[s][i]; st=ST[s][i]; out=None
            for j in range(i+1,min(n,i+31)):
                if (s==1 and l[j]<=st) or (s==-1 and h[j]>=st): out=(st-c[i])*s; busy=j; break
                if (s==1 and h[j]>=tg) or (s==-1 and l[j]<=tg): out=(tg-c[i])*s; busy=j; break
            if out is None: j=min(n-1,i+30); out=(c[j]-c[i])*s; busy=j
            trades.append((dates[i],out-0.5))
    if not trades: return None
    p=np.array([x[1] for x in trades]); days=len(set(d for d in dates if a<=d<b))
    byday={}
    for d,x in trades: byday[d]=byday.get(d,0)+x*2
    return dict(acc=100*np.mean(acc) if acc else 0,n=len(p),win=100*(p>0).mean(),avg=p.mean(),usd=p.sum()*2,perday=p.sum()*2/days,worst=min(byday.values()))
rows=[]
for tf in ('15m','1h'):
    for fN in (4,8,16):
        D=prep(tf,fN)
        for E in (5,10,15,20):
            tr=trade(D,E,fN,'2025-01-01','2026-01-01'); te=trade(D,E,fN,'2026-01-01','2027-01-01')
            if tr and te: rows.append((tf,fN,E,tr,te)); print(tf,fN,E,'| 2025 n%d win %.0f%% avg %+.1f $%+.0f | 2026 n%d read %.0f%% win %.0f%% avg %+.1f $%+.0f ($%+.0f/day) worst $%+.0f'%(tr['n'],tr['win'],tr['avg'],tr['usd'],te['n'],te['acc'],te['win'],te['avg'],te['usd'],te['perday'],te['worst']),flush=True)
best=max(rows,key=lambda r:r[3]['usd'])
print('BEST ON 2025:',best[0],'fN',best[1],'edge',best[2],'-> 2026:',{k:round(v,1) for k,v in best[4].items()})
