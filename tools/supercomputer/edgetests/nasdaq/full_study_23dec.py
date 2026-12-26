import sys, datetime as dt, numpy as np
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/patterns/lib'); import bars
A=ZoneInfo('Europe/Athens')
m=bars.load('nq','15m'); d=bars.load('nq','1d')
print('data', m, d)
ath=np.array([dt.datetime.fromtimestamp(int(t),A) for t in m.t])
ah=np.array([x.hour+x.minute/60 for x in ath])
yr=np.array([int(str(x)[:4]) for x in m.ny_date])
days=np.unique(m.ny_date)
byday=defaultdict(list)
for i,x in enumerate(m.ny_date): byday[x].append(i)
dyr=np.array([int(str(x)[:4]) for x in d.ny_date])
# ATR14 daily
tr=np.maximum(d.h-d.l,np.maximum(abs(d.h-np.r_[d.c[0],d.c[:-1]]),abs(d.l-np.r_[d.c[0],d.c[:-1]])))
atr=np.convolve(tr,np.ones(14)/14,'full')[:len(tr)]; atr[:14]=np.nan
dix={x:i for i,x in enumerate(d.ny_date)}
def P(*a): print(*a, flush=True)
groups=[('2020-25',lambda y:y<=2025),('2026',lambda y:y==2026)]
# ---------- A: when day high / low form (Athens hour) ----------
P('\n=== A. Hour (Athens) when the session HIGH and LOW are made (session 01:00-24:00 Athens) ===')
rec=[]
for x,idx in byday.items():
    idx=np.array(idx)
    if len(idx)<80: continue
    hi=idx[np.argmax(m.h[idx])]; lo=idx[np.argmin(m.l[idx])]
    rec.append((x,int(str(x)[:4]),int(ah[hi]),int(ah[lo]),hi>lo, m.o[idx[0]],m.c[idx[-1]],m.h[idx].max(),m.l[idx].min(),idx))
for g,f in groups:
    R=[r for r in rec if f(r[1])]; n=len(R)
    ch=Counter(r[2] for r in R); cl=Counter(r[3] for r in R)
    P(f'-- {g}: {n} sessions')
    order=sorted(set(ch)|set(cl),key=lambda h:(h-1)%24)
    P('  hour  high%  low%  either%')
    for h in order:
        e=sum(1 for r in R if r[2]==h or r[3]==h)
        P(f'  {h:02d}  {100*ch[h]/n:5.1f} {100*cl[h]/n:5.1f}  {100*e/n:5.1f}')
# ---------- B: range, turn distance ----------
P('\n=== B. Day range and the turning point distance (points) ===')
for g,f in groups:
    R=[r for r in rec if f(r[1])]
    rng=np.array([r[7]-r[8] for r in R])
    up=[r for r in R if r[6]>r[5]]; dn=[r for r in R if r[6]<=r[5]]
    adv_up=np.array([r[5]-r[8] for r in up])   # open->low before going up
    adv_dn=np.array([r[7]-r[5] for r in dn])
    run_up=np.array([r[7]-r[5] for r in up]); run_dn=np.array([r[5]-r[8] for r in dn])
    giveback=np.array([ (r[7]-r[6]) if r[6]>r[5] else (r[6]-r[8]) for r in R])
    atrs=np.array([atr[dix[r[0]]-1] if dix[r[0]]>14 else np.nan for r in R])
    q=lambda a:f'p25 {np.nanpercentile(a,25):.0f} / median {np.nanmedian(a):.0f} / p75 {np.nanpercentile(a,75):.0f}'
    P(f'-- {g}: range {q(rng)} | range/ATR14 median {np.nanmedian(rng/atrs):.2f}')
    P(f'   UP days {len(up)} ({100*len(up)/len(R):.0f}%): first drop below open {q(adv_up)}; run above open {q(run_up)}')
    P(f'   DOWN days {len(dn)}: first push above open {q(adv_dn)}; run below open {q(run_dn)}')
    P(f'   giveback from the extreme to the close {q(giveback)}')
    P(f'   share of day range that the counter-move uses: up {np.nanmedian(adv_up/(run_up+adv_up)):.2f}, down {np.nanmedian(adv_dn/(run_dn+adv_dn)):.2f}')
# ---------- C: intraday swings (zigzag 15m) ----------
P('\n=== C. Intraday swings (15m zigzag, reversal = 0.3 x ATR14) ===')
def zig(h,l,thr):
    piv=[];dirn=0;ext=0;exti=0
    for i in range(len(h)):
        if dirn>=0 and h[i]>=(ext if dirn==1 else -1e18):
            if dirn==1 or dirn==0: ext=h[i];exti=i; dirn=1 if dirn==0 else dirn
        if dirn==1 and l[i]<=ext-thr[i]: piv.append((exti,ext,'H'));dirn=-1;ext=l[i];exti=i;continue
        if dirn==-1:
            if l[i]<=ext: ext=l[i];exti=i
            elif h[i]>=ext+thr[i]: piv.append((exti,ext,'L'));dirn=1;ext=h[i];exti=i
    return piv
dmap=np.array([dix[x] for x in m.ny_date]); thr=0.3*np.nan_to_num(atr[np.maximum(dmap-1,0)],nan=200)
piv=zig(m.h,m.l,thr)
for g,f in groups:
    L=[(piv[k+1][1]-piv[k][1], piv[k+1][0]-piv[k][0], int(ah[piv[k+1][0]]), piv[k+1][2]) for k in range(len(piv)-1) if f(yr[piv[k+1][0]])]
    sz=np.array([abs(a) for a,_,_,_ in L]); du=np.array([b*15/60 for _,b,_,_ in L])
    P(f'-- {g}: {len(L)} legs, size p25 {np.percentile(sz,25):.0f} / median {np.median(sz):.0f} / p75 {np.percentile(sz,75):.0f} pts; duration median {np.median(du):.1f} h')
    c=Counter(h for _,_,h,_ in L); n=len(L)
    top=sorted(c.items(),key=lambda x:-x[1])[:8]
    P('   turns most often at (Athens):', ', '.join(f'{h:02d}:00 {100*v/n:.0f}%' for h,v in top))
# ---------- D: rules that repeat ----------
P('\n=== D. Repeating intraday rules ===')
for g,f in groups:
    R=[r for r in rec if f(r[1])]
    tp=tl=both=0; vw=0; vwn=0; ib_br=0; ibn=0; hr1=0; rthn=0
    for r in R:
        k=dix[r[0]]
        if k==0: continue
        ph,pl=d.h[k-1],d.l[k-1]
        a=r[7]>ph; b=r[8]<pl; tp+=a; tl+=b; both+=a and b
        idx=r[9]; rth=idx[(ah[idx]>=16.5)&(ah[idx]<23.0)]
        if len(rth)>20:
            rthn+=1
            tp_=(m.h[rth]+m.l[rth]+m.c[rth])/3; v=np.maximum(m.v[rth],1e-9)
            vwap=np.cumsum(tp_*v)/np.cumsum(v)
            after=rth[4:]  # after first hour
            if len(after): vwn+=1; vw+= np.any((m.l[after]<=vwap[4:])&(m.h[after]>=vwap[4:]))
            ib=rth[:4]; ih,il=m.h[ib].max(),m.l[ib].min()
            rest=rth[4:]; ibn+=1; ib_br+= (m.h[rest].max()>ih) or (m.l[rest].min()<il)
            hr1+= (m.h[ib].max()>=m.h[rth].max()) or (m.l[ib].min()<=m.l[rth].min())
    n=len(R)
    P(f'-- {g}: takes previous day high {100*tp/n:.0f}%, previous day low {100*tl/n:.0f}%, at least one {100*(tp+tl-both)/n:.0f}%, both {100*both/n:.0f}%')
    P(f'   US session (16:30-23:00): touches VWAP again after the first hour {100*vw/max(1,vwn):.0f}% | breaks the first-hour range {100*ib_br/max(1,ibn):.0f}% | first hour holds the US high or low {100*hr1/max(1,rthn):.0f}%')
# ---------- E: what drives 1 day - 1 week ----------
P('\n=== E. What makes it move 1 day to 1 week (daily closes, forward % change) ===')
c=d.c
def ema(x,n):
    a=2/(n+1); o=np.empty_like(x); o[0]=x[0]
    for i in range(1,len(x)): o[i]=a*x[i]+(1-a)*o[i-1]
    return o
e20,e50,e200=ema(c,20),ema(c,50),ema(c,200)
dlt=np.diff(c,prepend=c[0]); up=np.where(dlt>0,dlt,0); dn=np.where(dlt<0,-dlt,0)
def rma(x,n):
    o=np.empty_like(x); o[0]=x[0]
    for i in range(1,len(x)): o[i]=(o[i-1]*(n-1)+x[i])/n
    return o
rsi=100-100/(1+rma(up,14)/np.maximum(rma(dn,14),1e-9))
fw={k:np.r_[c[k:]/c[:-k]-1,[np.nan]*k]*100 for k in (1,3,5)}
r5=np.r_[[np.nan]*5,c[5:]/c[:-5]-1]*100
hi20=np.array([c[max(0,i-20):i].max() if i>=20 else np.nan for i in range(len(c))])
lo20=np.array([c[max(0,i-20):i].min() if i>=20 else np.nan for i in range(len(c))])
pos=(c-d.l)/np.maximum(d.h-d.l,1e-9)
streak=np.zeros(len(c),int)
for i in range(1,len(c)):
    s=np.sign(c[i]-c[i-1]); streak[i]=(streak[i-1]+s) if np.sign(streak[i-1])==s else s
rngatr=(d.h-d.l)/np.r_[np.nan,atr[:-1]]
atrp=np.array([ (atr[i]>np.nanpercentile(atr[max(0,i-250):i],80)) if i>260 else False for i in range(len(c))])
conds={
 'ALL days':np.ones(len(c),bool),
 'above EMA20 & EMA50 & EMA200':(c>e20)&(c>e50)&(c>e200),
 'below EMA20 & EMA50':(c<e20)&(c<e50),
 'above EMA200, below EMA20 (dip in uptrend)':(c>e200)&(c<e20),
 'RSI14 < 30':rsi<30,'RSI14 > 70':rsi>70,
 '5-day drop worse than -3%':r5<-3,'5-day gain above +3%':r5>3,
 'new 20-day closing high':c>hi20,'new 20-day closing low':c<lo20,
 'closed in top 20% of day range':pos>0.8,'closed in bottom 20% of day range':pos<0.2,
 '3+ up days in a row':streak>=3,'3+ down days in a row':streak<=-3,
 'big range day (>1.5x ATR), closed up':(rngatr>1.5)&(c>d.o),
 'big range day (>1.5x ATR), closed down':(rngatr>1.5)&(c<d.o),
 'high volatility (ATR in top 20% of year)':atrp,
}
for wd,nm in enumerate(['Mon','Tue','Wed','Thu','Fri']): conds[f'weekday {nm} (next day)']=d.weekday==wd
for name,mk in conds.items():
    row=[]
    for g,f in groups:
        sel=mk&np.array([f(y) for y in dyr])&~np.isnan(fw[5])
        n=sel.sum()
        if n<5: row.append(f'{g}: n{n}'); continue
        row.append(f'{g}: n{n:3d} 1d {np.mean(fw[1][sel]):+.2f}% ({100*np.mean(fw[1][sel]>0):.0f}% up) 3d {np.mean(fw[3][sel]):+.2f}% 5d {np.mean(fw[5][sel]):+.2f}% ({100*np.mean(fw[5][sel]>0):.0f}% up)')
    P(f'{name:48s} | '+' || '.join(row))
# ---------- F: multi-day swings ----------
P('\n=== F. Multi-day swings (daily zigzag, reversal = 2.5 x ATR14) ===')
thrd=2.5*np.nan_to_num(atr,nan=400)
pd_=zig(d.h,d.l,thrd)
for g,f in groups:
    L=[(pd_[k+1][1]-pd_[k][1], pd_[k+1][0]-pd_[k][0], d.weekday[pd_[k+1][0]], pd_[k+1][2]) for k in range(len(pd_)-1) if f(dyr[pd_[k+1][0]])]
    if not L: continue
    sz=np.array([abs(a) for a,_,_,_ in L]); du=np.array([b for _,b,_,_ in L])
    upL=[a for a,_,_,t in L if t=='H']; dnL=[a for a,_,_,t in L if t=='L']
    P(f'-- {g}: {len(L)} swings; size median {np.median(sz):.0f} pts (p25 {np.percentile(sz,25):.0f}, p75 {np.percentile(sz,75):.0f}); length median {np.median(du):.0f} days (p25 {np.percentile(du,25):.0f}, p75 {np.percentile(du,75):.0f}); up-swings {len(upL)} median {np.median(upL) if upL else 0:.0f}, down-swings {len(dnL)} median {np.median(np.abs(dnL)) if dnL else 0:.0f}')
    P('   swing turn weekday:', dict(Counter(['Mon','Tue','Wed','Thu','Fri'][w] for _,_,w,_ in L)))
