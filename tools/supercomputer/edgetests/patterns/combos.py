# Alex 13 Dec 2026: "there are no infinite candle combinations, only a few specific types" -> enumerate them all.
# Candle type (21): doji (body<10% range) x wick{top,bottom,none} | up/down x body{small<0.3ATR, mid, large>0.8ATR} x wick{top,bottom,none}
# (wick = that side's wick > 45% of range). Key = types of the last N completed candles (+ above/below EMA20).
# Trade: one per day, 20 micro, take 25 / stop 48 pts, flat 16:45 NY. Learn on IS, check OOS (last 6m) and EXT (2020+).
import sys, numpy as np, talib, datetime as dt, json, itertools
sys.path.insert(0,'lib'); import bars
sys.argv=['x']; exec(open('daily1k.py').read().split("if __name__")[0])
def ctype(o,h,l,c,atr):
    rng=np.maximum(h-l,1e-9); body=np.abs(c-o); up=h-np.maximum(o,c); dn=np.minimum(o,c)-l
    wick=np.where(up>0.45*rng,1,np.where(dn>0.45*rng,2,0))
    size=np.where(body<0.3*atr,0,np.where(body>0.8*atr,2,1))
    dirn=np.where(body<0.1*rng,0,np.where(c>o,1,2))
    return np.where(dirn==0, wick, 3+ (dirn-1)*9 + size*3 + wick).astype(int)   # 0-2 doji, 3-11 up, 12-20 down
TF={}
for tf in ('1h','2h','1d'):
    B=bars.load('nq',tf); o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
    atr=talib.ATR(h,l,c,14); ema=talib.EMA(c,20)
    TF[tf]=(B,ctype(o,h,l,c,atr),(c>ema).astype(int),B.t)
def key_at(tf,t_entry,N,ctx):
    B,ty,ab,tt=TF[tf]; end=tt+ {'1h':3600e3,'2h':7200e3,'1d':0}[tf]
    if tf=='1d':
        k=np.searchsorted(tt,t_entry,side='right')-2   # FIX 13 Dec: -1 was TODAY's unfinished session (lookahead); -2 = yesterday
    else:
        k=np.searchsorted(end,t_entry,side='right')-1 # last bar closed by entry time
    if k<N: return None
    return tuple(ty[k-N+1:k+1])+((ab[k],) if ctx else ())
rows=[]   # (period, entry, key per variant, outcome long, outcome short)
VARS=[('1h',2,0),('1h',2,1),('1h',3,0),('2h',2,0),('2h',2,1),('2h',3,0),('1d',1,1),('1d',2,0),('1d',2,1),('1d',3,0)]
for ENT in (600,630,690,750):
    for d0 in uniq:
        p=per.get(d0)
        if not p or dt.date.fromisoformat(str(d0)).weekday()>4: continue
        a,b=day_idx(d0); m=mins[a:b]; s=np.searchsorted(m,(ENT-1080)%1440)
        if s>=len(m): continue
        te=t1[a+s]; L=trade(a,b,ENT,1); S=trade(a,b,ENT,-1)
        if L is None: continue
        rows.append((p,ENT,[key_at(tf,te,N,cx) for tf,N,cx in VARS],L,S))
print("samples",len(rows))
res=[]
for vi,(tf,N,cx) in enumerate(VARS):
  for ENT in (600,630,690,750):
    st={}
    for p,e,ks,L,S in rows:
        if e!=ENT or ks[vi] is None: continue
        st.setdefault(ks[vi],{'IS':[],'OOS':[],'EXT':[]})[p].append((L,S))
    for k,v in st.items():
        z=v['IS']
        if len(z)<12: continue
        for side,j in (('LONG',0),('SHORT',1)):
            w=np.mean([x[j]>0 for x in z])
            if w<0.8: continue
            o_=[x[j] for x in v['OOS']]; e_=[x[j] for x in v['EXT']]
            res.append(dict(tf=tf,N=N,ctx=cx,ent=ENT,key=[int(x) for x in k],side=side,is_n=len(z),is_w=round(100*w),is_usd=round(np.mean([x[j] for x in z])),
                oos_n=len(o_),oos_w=round(100*np.mean([x>0 for x in o_])) if o_ else None,oos_usd=round(np.mean(o_)) if o_ else None,
                ext_n=len(e_),ext_w=round(100*np.mean([x>0 for x in e_])) if e_ else None,ext_usd=round(np.mean(e_)) if e_ else None))
json.dump(res,open('results/combos.json','w'))
print("combos with >=80% in the tuning year (n>=12):",len(res))
good=[r for r in res if r['oos_n']>=5 and r['ext_n']>=15 and r['oos_w']>=75 and r['ext_w']>=75 and r['oos_usd']>0 and r['ext_usd']>0]
print("of those, still >=75% AND profitable in last 6m (n>=5) and 2020+ (n>=15):",len(good))
for r in sorted(good,key=lambda r:-min(r['ext_w'],r['oos_w']))[:25]: print(r)
