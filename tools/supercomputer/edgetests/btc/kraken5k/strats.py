import numpy as np, datetime as dt
from zoneinfo import ZoneInfo
from eng import agg, ema, atr
NY=ZoneInfo('America/New_York')
def ctx(t,o,h,l,c):
    H=agg(t,o,h,l,c,3600); F=agg(t,o,h,l,c,14400); D=agg(t,o,h,l,c,86400)
    H['atr']=atr(H['h'],H['l'],H['c']); H['e20']=ema(H['c'],20); H['e50']=ema(H['c'],50)
    F['e20']=ema(F['c'],20); F['e50']=ema(F['c'],50); F['atr']=atr(F['h'],F['l'],F['c'])
    # index of last COMPLETED bar for each 5m bar
    def last_done(A,sec):
        k=t//sec; pos=np.searchsorted(A['t']//sec,k)  # bar containing i
        return pos-1
    return dict(H=H,F=F,D=D,hi=last_done(H,3600),fi=last_done(F,14400),di=last_done(D,86400))
def trend(X,i,mode):
    if mode=='none': return 0
    f=X['F']; k=X['fi'][i]
    if k<1: return 0
    return 1 if f['e20'][k]>f['e50'][k] and f['c'][k]>f['e20'][k] else (-1 if f['e20'][k]<f['e50'][k] and f['c'][k]<f['e20'][k] else 0)
def ok(side,tr,mode): return mode=='none' or side==tr
def pdhl(t,o,h,l,c,X,sm=1.0,tf='4h'):
    S=[]; D=X['D']; H=X['H']; done=set()
    for i in range(1,len(c)):
        k=X['di'][i]
        if k<0: continue
        d=t[i]//86400; hk=X['hi'][i]
        if hk<1: continue
        a=H['atr'][hk]; tr=trend(X,i,tf)
        if c[i]>D['h'][k] and c[i-1]<=D['h'][k] and (d,1) not in done and ok(1,tr,tf):
            S.append((i,1,c[i],c[i]-sm*a)); done.add((d,1))
        if c[i]<D['l'][k] and c[i-1]>=D['l'][k] and (d,-1) not in done and ok(-1,tr,tf):
            S.append((i,-1,c[i],c[i]+sm*a)); done.add((d,-1))
    return S
def orb(t,o,h,l,c,X,start=(9,30),mins=30,until=(12,0),stopmode='range',tf='4h',sm=1.0):
    S=[]; byday={}
    for i in range(len(t)):
        n=dt.datetime.fromtimestamp(int(t[i]),NY); byday.setdefault(n.date(),[]).append((i,n))
    for d,L in byday.items():
        if d.weekday()>=5 and start!=(0,0): pass
        s0=dt.datetime(d.year,d.month,d.day,*start,tzinfo=NY); s1=s0+dt.timedelta(minutes=mins)
        u=dt.datetime(d.year,d.month,d.day,*until,tzinfo=NY)
        R=[i for i,n in L if s0<=n<s1]
        if len(R)<mins//5-1: continue
        hi=max(h[R]); lo=min(l[R]); taken=False
        for i,n in L:
            if n<s1 or n>=u or taken: continue
            tr=trend(X,i,tf); a=X['H']['atr'][max(0,X['hi'][i])]
            if c[i]>hi and ok(1,tr,tf):
                st=lo if stopmode=='range' else ((hi+lo)/2 if stopmode=='mid' else c[i]-sm*a)
                S.append((i,1,c[i],st)); taken=True
            elif c[i]<lo and ok(-1,tr,tf):
                st=hi if stopmode=='range' else ((hi+lo)/2 if stopmode=='mid' else c[i]+sm*a)
                S.append((i,-1,c[i],st)); taken=True
    return S
def pullback(t,o,h,l,c,X,sm=1.0,tf='4h'):
    S=[]; H=X['H']; last=-999
    for i in range(1,len(c)):
        k=X['hi'][i]
        if k<50 or i-last<12: continue
        tr=trend(X,i,'4h' if tf=='none' else tf)
        e20=H['e20'][k]; a=H['atr'][k]
        if tr>0 and H['c'][k]>e20 and l[i]<=e20 and c[i]>e20 and c[i]>o[i]:
            S.append((i,1,c[i],c[i]-sm*a)); last=i
        elif tr<0 and H['c'][k]<e20 and h[i]>=e20 and c[i]<e20 and c[i]<o[i]:
            S.append((i,-1,c[i],c[i]+sm*a)); last=i
    return S
def wkbreak(t,o,h,l,c,X,sm=1.0,tf='none',look=7):
    S=[]; D=X['D']; done=set()
    for i in range(1,len(c)):
        k=X['di'][i]
        if k<look: continue
        lo=D['l'][k-look+1:k+1].min(); hi=D['h'][k-look+1:k+1].max()
        fk=X['fi'][i]; a=X['F']['atr'][max(0,fk)]; d=t[i]//86400; tr=trend(X,i,tf)
        if c[i]<lo and c[i-1]>=lo and (d,-1) not in done and ok(-1,tr,tf): S.append((i,-1,c[i],c[i]+sm*a)); done.add((d,-1))
        if c[i]>hi and c[i-1]<=hi and (d,1) not in done and ok(1,tr,tf): S.append((i,1,c[i],c[i]-sm*a)); done.add((d,1))
    return S
