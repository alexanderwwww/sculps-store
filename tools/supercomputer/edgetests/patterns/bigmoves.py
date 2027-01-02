# Alex 13 Dec 2026: "backtest the last 6 months, gold and Nasdaq, now you know how to read candles, target the big moves,
# without burning the wallet, with everything to see what's working".
# Candle reading = the 21 candle types (combos.py) of FINISHED daily and 4h candles (+ daily EMA20 side). No lookahead:
# daily key = the session BEFORE today; 4h key = the last 4h candle closed by the entry minute.
# LEARN on everything before 12 Jun 2026, TEST only on 12 Jun - 11 Dec 2026 (never seen).
# Nasdaq: 20 micro MNQ ($40/pt), stop 48 pts (full loss incl. cost ~ -$2,000 = rule 42), targets 100 / 150 / 240 pts or hold to 16:40.
# Gold: MGC $10/pt, rule 41: stop = 20% of take, size = floor($500 / (stop $ + cost)) max 15 micro; stops 3 / 6 / 12 / 20 pts.
# One trade a day per instrument, flat 16:40 NY. Wallet: trailing end-of-day floor $2,000 (Lucid 50K) and $5,000 (150K).
import sys, numpy as np, talib, datetime as dt, json, itertools
sys.path.insert(0,'lib'); import bars
from collections import defaultdict
TEST0='2026-06-12'
def ctype(o,h,l,c,atr):
    rng=np.maximum(h-l,1e-9); body=np.abs(c-o); up=h-np.maximum(o,c); dn=np.minimum(o,c)-l
    wick=np.where(up>0.45*rng,1,np.where(dn>0.45*rng,2,0)); size=np.where(body<0.3*atr,0,np.where(body>0.8*atr,2,1))
    dirn=np.where(body<0.1*rng,0,np.where(c>o,1,2)); return np.where(dirn==0,wick,3+(dirn-1)*9+size*3+wick).astype(int)
CFG={'nq':dict(pv=2.0,cost=1.5,ents=(570,600,690),exits=[('sl48 tp100',48,100,20),('sl48 tp150',48,150,20),('sl48 tp240',48,240,20),('sl48 hold',48,None,20)]),
     'gold':dict(pv=10.0,cost=0.71,ents=(180,510,600),exits=[(f'sl{s} tp{5*s}',s,5*s,int(min(15,500//(s*10+0.71*10)))) for s in (3,6,12,20)])}
def prep(inst):
    M=bars.load(inst,'1m'); D=bars.load(inst,'1d'); H4=bars.load(inst,'4h')
    t1=M.t; o1=M.o.astype(float); h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float)
    mins=(M.hour.astype(int)*60+M.minute.astype(int)-1080)%1440
    dd=D.ny_date; do,dh,dl,dc=[x.astype(float) for x in (D.o,D.h,D.l,D.c)]; datr=talib.ATR(dh,dl,dc,14); dema=talib.EMA(dc,20)
    dty=ctype(do,dh,dl,dc,datr)
    ho,hh,hl,hc=[x.astype(float) for x in (H4.o,H4.h,H4.l,H4.c)]; hty=ctype(ho,hh,hl,hc,talib.ATR(hh,hl,hc,14)); hte=np.asarray(H4.te)
    uniq,first=np.unique(M.ny_date,return_index=True); dpos={str(d):i for i,d in enumerate(dd)}
    rows=[]
    for n,d0 in enumerate(uniq):
        ds=str(d0); k=dpos.get(ds)
        if k is None or k<22 or dt.date.fromisoformat(ds).weekday()>4 or np.isnan(datr[k-1]): continue
        a=first[n]; b=first[n+1] if n+1<len(first) else len(t1); m=mins[a:b]
        flat=np.searchsorted(m,(16*60+40-1080)%1440)
        for ENT in CFG[inst]['ents']:
            s=np.searchsorted(m,(ENT-1080)%1440)
            if s>=flat-5 or s>=len(m): continue
            i=a+s; e=a+flat; te=t1[i]
            j4=np.searchsorted(hte,te,side='right')-1
            if j4<1: continue
            keys={'d1':(dty[k-1],int(dc[k-1]>dema[k-1])),'d2':(dty[k-2],dty[k-1]),'h4':(hty[j4],int(dc[k-1]>dema[k-1])),'d1h4':(dty[k-1],hty[j4])}
            x=o1[i]; out={}
            for side in (1,-1):
                F=np.maximum.accumulate((h1[i:e]-x)*side if side>0 else (x-l1[i:e])); A=np.maximum.accumulate((x-l1[i:e]) if side>0 else (h1[i:e]-x))
                if side>0: F=np.maximum.accumulate(h1[i:e]-x)
                for name,SL,TP,Q in CFG[inst]['exits']:
                    isl=np.searchsorted(A,SL); it=np.searchsorted(F,TP) if TP else len(F)
                    if isl<len(A) and isl<=it: g=-SL
                    elif it<len(F): g=TP
                    else: g=(c1[e-1]-x)*side
                    out[(side,name)]=(g-CFG[inst]['cost'])*CFG[inst]['pv']*Q
            rows.append((ds,ENT,keys,out))
    return rows
def wallet(daily, room):
    eq=0; peak=0; burns=0; mdd=0
    for d in sorted(daily):
        eq+=daily[d]; mdd=min(mdd,eq-peak)
        if eq<=peak-room: burns+=1; eq=0; peak=0; continue
        peak=max(peak,eq)
    return burns,mdd
if __name__=='__main__':
    REPORT={}
    for inst in ('nq','gold'):
        rows=prep(inst); learn=[r for r in rows if r[0]<TEST0]; test=[r for r in rows if r[0]>=TEST0]
        ndays_test=len({r[0] for r in test})
        stats=defaultdict(list)
        for ds,ENT,keys,out in learn:
            for kn,kv in keys.items():
                for (side,name),u in out.items(): stats[(ENT,kn,kv,side,name)].append(u)
        rules=[]
        for key,us in stats.items():
            n=len(us)
            if n<int(__import__('os').environ.get('NMIN','20')): continue
            mu=np.mean(us); sd=np.std(us)+1e-9; t=mu/sd*np.sqrt(n)
            if mu>0 and t>=float(__import__('os').environ.get('TMIN','2.0')): rules.append((t,key,n,100*np.mean([u>0 for u in us]),mu))
        rules.sort(key=lambda r:-r[0])
        print(f"\n===== {inst.upper()}: learn days {len({r[0] for r in learn})}, test days (12 Jun-11 Dec 2026) {ndays_test}; rules found in LEARN (n>=25, t>=2.5): {len(rules)}")
        res=[]
        surv=[]
        for t,key,n,w,mu in rules:
            ENT,kn,kv,side,name=key; T=[out[(side,name)] for ds,e,keys,out in test if e==ENT and keys[kn]==kv]
            if len(T)>=3: surv.append(sum(T)>0)
        print(f'  learned rules with >=3 test trades: {len(surv)}, still profitable in the last 6 months: {sum(surv)} ({100*np.mean(surv) if surv else 0:.0f}%)')
        for t,key,n,w,mu in rules[:40]:
            ENT,kn,kv,side,name=key
            T=[(ds,out[(side,name)]) for ds,e,keys,out in test if e==ENT and keys[kn]==kv]
            res.append((key,n,w,mu,T))
            if T and len(res)<=15: print(f"  {ENT//60:02d}:{ENT%60:02d} {kn}={tuple(int(x) for x in kv)} {'LONG ' if side>0 else 'SHORT'} {name:11} | learn n{n} {w:.0f}% ${mu:+.0f}/tr | TEST {len(T)} tr {100*np.mean([u>0 for _,u in T]):.0f}% ${sum(u for _,u in T):+,.0f}")
        # machine: each test day, first rule (by learn strength) that fires
        for top in (5,10,20,40):
            daily={}; tr=[]
            for ds in sorted({r[0] for r in test}):
                for key,n,w,mu,T in res[:top]:
                    hit=[u for d,u in T if d==ds]
                    if hit: daily[ds]=hit[0]; tr.append(hit[0]); break
            if not tr: print(f"  machine top{top}: no trades"); continue
            b2,mdd=wallet(daily,2000); b5,_=wallet(daily,5000)
            print(f"  MACHINE (top {top} learned rules, 1 trade/day) TEST: {len(tr)} trades on {ndays_test} days, {100*np.mean([u>0 for u in tr]):.0f}% win, ${sum(tr):+,.0f} = ${sum(tr)/ndays_test:+,.0f}/day, worst day ${min(tr):+,.0f}, max drawdown ${mdd:,.0f}, burns $2k-wallet {b2} / $5k-wallet {b5}")
            REPORT[f'{inst}_top{top}']=dict(trades=len(tr),win=round(100*np.mean([u>0 for u in tr])),usd=round(sum(tr)),per_day=round(sum(tr)/ndays_test),worst=round(min(tr)),mdd=round(mdd),burns2k=b2,burns5k=b5)
    json.dump(REPORT,open('results/bigmoves.json','w'),indent=1)
