# Alex 13 Dec 2026: "full move per single day should make at least 1k on 20 micros". One trade a day, 20 micro ($40/pt),
# take 25 pts (+$1,000 gross), stop 48 pts (full loss incl. cost ~ -$2,000, rule 42). Flat 16:45 NY. Which direction rule wins?
import sys, numpy as np, talib, datetime as dt
sys.path.insert(0,'lib'); import bars
Q=20; PV=2.0; COST=1.5; TP=25.0; SL=48.0
M=bars.load('nq','1m'); D=bars.load('nq','1d'); H1=bars.load('nq','1h')
t1=M.t; o1=M.o.astype(float); h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float)
mins=(M.hour.astype(int)*60+M.minute.astype(int)-1080)%1440; dates=M.ny_date   # minutes since the 18:00 session open
dc=D.c.astype(float); de=talib.EMA(dc,20); dd=list(D.ny_date)
per={}
for p in ('EXT','IS','OOS'):
    for x in D.ny_date[D.period(p)]: per[x]=p
uniq,first=np.unique(dates,return_index=True)
def day_idx(d):
    k=np.searchsorted(uniq,d); a=first[k]; b=first[k+1] if k+1<len(first) else len(dates); return a,b
def trade(a,b,ENT,d):
    m=mins[a:b]; s=np.searchsorted(m,(ENT-1080)%1440)
    if s>=len(m): return None
    i=a+s; e=a+np.searchsorted(m,(16*60+45-1080)%1440)
    if e<=i: return None
    x=o1[i]; F=np.maximum.accumulate((h1[i:e]-x)*d); A=np.maximum.accumulate((x-l1[i:e])*d) if d>0 else np.maximum.accumulate(h1[i:e]-x)
    if d<0: F=np.maximum.accumulate(x-l1[i:e])
    it=np.searchsorted(F,TP); isl=np.searchsorted(A,SL)
    if isl<len(A) and isl<=it: g=-SL
    elif it<len(F): g=TP
    else: g=(c1[e-1]-x)*d
    return (g-COST)*PV*Q
def direction(rule,d0,a,b,ENT):
    k=dd.index(d0)
    if k<21: return 0
    if rule=='prevday': return 1 if dc[k-1]>D.o[k-1] else -1
    if rule=='prevday_fade': return -direction('prevday',d0,a,b,ENT)
    if rule=='daily_ema': return 1 if dc[k-1]>de[k-1] else -1
    if rule=='overnight':                    # 18:00 open -> price at entry
        m=mins[a:b]; s=np.searchsorted(m,(ENT-1080)%1440); 
        if s>=len(m): return 0
        return 1 if o1[a+s]>o1[a] else -1
    if rule=='overnight_fade': return -direction('overnight',d0,a,b,ENT)
    if rule=='first_hour':                   # 09:30 -> entry move (entry >= 10:30)
        m=mins[a:b]; s0=np.searchsorted(m,(570-1080)%1440); s=np.searchsorted(m,(ENT-1080)%1440)
        if s>=len(m) or s0>=len(m) or s<=s0: return 0
        return 1 if o1[a+s]>o1[a+s0] else -1
    if rule=='first_hour_fade': return -direction('first_hour',d0,a,b,ENT)
    if rule=='ema_and_overnight':
        x=direction('daily_ema',d0,a,b,ENT); y=direction('overnight',d0,a,b,ENT); return x if x==y else 0
    return 0
if __name__=='__main__':
    RULES=['prevday','prevday_fade','daily_ema','overnight','overnight_fade','first_hour','first_hour_fade','ema_and_overnight']
    for ENT in (570,600,630,690):
        for rule in RULES:
            if rule.startswith('first_hour') and ENT<630: continue
            r={p:[] for p in ('EXT','IS','OOS')}
            for d0 in uniq:
                p=per.get(d0)
                if not p or dt.date.fromisoformat(str(d0)).weekday()>4: continue
                a,b=day_idx(d0); di=direction(rule,d0,a,b,ENT)
                if not di: continue
                u=trade(a,b,ENT,di)
                if u is not None: r[p].append(u)
            print(f"{ENT//60:02d}:{ENT%60:02d} {rule:18}| "+" | ".join(f"{p} n{len(z)} {100*np.mean([u>0 for u in z]):.0f}% ${sum(z)/max(1,len(z)):+,.0f}/day" for p,z in r.items() if z),flush=True)
