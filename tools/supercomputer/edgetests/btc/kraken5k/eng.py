# Kraken Prop Advanced 5K evaluation simulator for BTC (Alex 19 Dec 2026: "train on BTC, try to win the evaluation").
# Rules: start $5,000, pass at +$450 (9%), fail at -$150 (3% static), fee 0.04%/side on notional, BTC max 10x ($50,000).
import json, numpy as np, datetime as dt, sys
FEE=0.0004; START=5000; TARGET=450; FLOOR=-150; MAXN=50000
def load(path):
    R=np.array(json.load(open(path)),dtype=float)
    t=R[:,0].astype(np.int64); o,h,l,c=R[:,1],R[:,2],R[:,3],R[:,4]
    return t,o,h,l,c
def agg(t,o,h,l,c,sec):
    k=t//sec; idx=np.flatnonzero(np.r_[True,k[1:]!=k[:-1]])
    end=np.r_[idx[1:],len(t)]
    return dict(t=k[idx]*sec,o=o[idx],h=np.maximum.reduceat(h,idx),l=np.minimum.reduceat(l,idx),c=c[end-1],first=idx,last=end-1)
def ema(x,n):
    a=2/(n+1); y=np.empty_like(x); y[0]=x[0]
    for i in range(1,len(x)): y[i]=a*x[i]+(1-a)*y[i-1]
    return y
def atr(h,l,c,n=14):
    pc=np.r_[c[0],c[:-1]]; tr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)))
    return ema(tr,n)
def simulate(t,h,l,c,signals,risk,tp_r,trail_r=None,max_hold=288,max_trades_day=2,max_loss_day=2):
    """signals: list of (i, side, entry, stop) at 5m index i (enter at entry = close of bar i).
    Exits: stop, take profit at tp_r*R (None = no TP), optional trail after trail_r R, time max_hold bars. One position at a time."""
    trades=[]; busy_until=-1; day_n={}; day_loss={}
    for (i,side,e,s) in signals:
        if i<=busy_until: continue
        d=t[i]//86400
        if day_n.get(d,0)>=max_trades_day or day_loss.get(d,0)>=max_loss_day: continue
        dist=abs(e-s)
        if dist<=0: continue
        q=risk/dist; notional=q*e
        if notional>MAXN: q=MAXN/e; notional=MAXN
        tp=e+side*tp_r*dist if tp_r else None
        st=s; best=e; j=i+1; x=None; how='time'
        while j<len(c) and j<=i+max_hold:
            if side>0:
                if l[j]<=st: x=st; how='stop'; break
                if tp is not None and h[j]>=tp: x=tp; how='tp'; break
                best=max(best,h[j])
                if trail_r and best-e>=trail_r*dist: st=max(st,best-trail_r*dist)
            else:
                if h[j]>=st: x=st; how='stop'; break
                if tp is not None and l[j]<=tp: x=tp; how='tp'; break
                best=min(best,l[j])
                if trail_r and e-best>=trail_r*dist: st=min(st,best+trail_r*dist)
            j+=1
        if x is None: j=min(j,len(c)-1); x=c[j]
        pnl=side*(x-e)*q - FEE*q*(e+x)
        trades.append(dict(i=i,j=j,t=int(t[i]),side=side,e=e,x=x,pnl=pnl,how=how))
        busy_until=j; day_n[d]=day_n.get(d,0)+1
        if pnl<0: day_loss[d]=day_loss.get(d,0)+1
    return trades
def evals(trades,t0,t1):
    """Run back-to-back evaluations through the trade list (each new account starts after the last one ended)."""
    T=[x for x in trades if t0<=x['t']<t1]
    res=[]; bal=0; start=None; n=0
    for x in T:
        if start is None: start=x['t']; bal=0; n=0
        bal+=x['pnl']; n+=1
        if bal>=TARGET or bal<=FLOOR:
            res.append(('PASS' if bal>=TARGET else 'FAIL', (x['t']-start)/86400, n)); start=None
    if start is not None: res.append(('OPEN',(T[-1]['t']-start)/86400 if T else 0,n))
    return res
def summary(trades,t0,t1):
    T=[x for x in trades if t0<=x['t']<t1]
    E=evals(trades,t0,t1); p=sum(r[0]=='PASS' for r in E); f=sum(r[0]=='FAIL' for r in E)
    pn=[x['pnl'] for x in T]
    days=[r[1] for r in E if r[0]=='PASS']
    return dict(n=len(T),win=round(100*np.mean([v>0 for v in pn]),0) if pn else 0,net=round(sum(pn)),fees=round(sum(FEE*abs(x['pnl'])*0 for x in T)),
                passes=p,fails=f,passrate=round(100*p/max(1,p+f)),days_to_pass=round(float(np.median(days)),1) if days else None)
