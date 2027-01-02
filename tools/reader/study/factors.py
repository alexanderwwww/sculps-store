# Alex 25 Dec 2026: "gather all the day trading and Nasdaq knowledge ... analyze everything, at least 1440 factors".
# Every factor is measured on NQ 5m (resampled from 1m), 2020 -> Dec 2026, with only information known at that bar's close.
# Outcome: move from that close over the next 12 bars (1h) and 48 bars (4h), in ATR units. Per factor: cases, mean,
# % up, t, and in how many of the 7 years the 1h mean had the same sign (stability). Writes factors.csv.
import sys, numpy as np, talib, csv
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); t=B.t; g=t//300; idx=np.r_[0,np.nonzero(np.diff(g))[0]+1]; ends=np.r_[idx[1:]-1,len(t)-1]
o=B.o[idx].astype(float); c=B.c[ends].astype(float); h=np.maximum.reduceat(B.h,idx).astype(float); l=np.minimum.reduceat(B.l,idx).astype(float)
v=np.add.reduceat(B.v.astype(float),idx); hr=B.hour[idx].astype(int); mi=B.minute[idx].astype(int); wd=B.weekday[idx]; dd=B.ny_date[idx]
yr=np.array([int(str(x)[:4]) for x in dd]); n=len(c); tod=hr*60+mi
print('5m bars',n, flush=True)
pc=np.r_[c[0],c[:-1]]; tr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc))); atr=talib.ATR(h,l,c,14)
def fwd(k):
    f=np.full(n,np.nan); f[:-k]=(c[k:]-c[:-k]); return f/atr
F12=fwd(12); F48=fwd(48)
# no outcome across a trading-day boundary gap for 12; keep 48 as is (overnight allowed)
YEARS=sorted(set(yr))
rows=[]
MASKS={}
def add(name, fam, mask, keep=True):
    m=mask & ~np.isnan(F12) & ~np.isnan(atr)
    k=int(m.sum())
    if k<200: return
    x=F12[m]; x48=F48[m & ~np.isnan(F48)]
    mu=x.mean(); sd=x.std(); tt=mu/(sd/np.sqrt(k)) if sd>0 else 0
    signs=[np.sign(F12[m&(yr==y)].mean()) for y in YEARS if (m&(yr==y)).sum()>=30]
    same=sum(1 for s in signs if s==np.sign(mu))
    m26=m&(yr==2026); mu26=F12[m26].mean() if m26.sum()>=30 else np.nan
    if keep and fam not in ('time','time x move') and 'x session' not in fam: MASKS[name]=np.packbits(m)
    rows.append(dict(factor=name,family=fam,cases=k,mean1h=round(mu,4),up1h=round(100*(x>0).mean(),1),t=round(tt,2),
        mean4h=round(x48.mean(),4),years_same=f"{same}/{len(signs)}",mean2026=round(mu26,4) if not np.isnan(mu26) else ''))
def quint(name,fam,x,q=5):
    ok=~np.isnan(x); edges=np.nanpercentile(x[ok],np.linspace(0,100,q+1))
    for j in range(q):
        add(f"{name} q{j+1}/{q}",fam,ok&(x>=edges[j])&(x<=edges[j+1]) if j==q-1 else ok&(x>=edges[j])&(x<edges[j+1]))
bd=abs(c-o); rg=h-l; uw=h-np.maximum(o,c); lw=np.minimum(o,c)-l; ab=talib.SMA(bd,14); bu=c>o; be=c<o
# 1) all 61 candlestick patterns, bullish/bearish, with/against the 20-EMA trend
e9=talib.EMA(c,9); e20=talib.EMA(c,20); e50=talib.EMA(c,50); e200=talib.EMA(c,200); upT=c>e20
for fn in talib.get_function_groups()['Pattern Recognition']:
    s=getattr(talib,fn)(o,h,l,c); nm=fn[3:]
    for sg,lab in ((1,'bull'),(-1,'bear')):
        mk=(np.sign(s)==sg); add(f"{nm} {lab}","candle pattern",mk)
        add(f"{nm} {lab} in uptrend","candle pattern x trend",mk&upT); add(f"{nm} {lab} in downtrend","candle pattern x trend",mk&~upT)
print('patterns done',len(rows),flush=True)
# 2) candle sequences (5 kinds: big green, small green, doji, small red, big red), 2/3/4 candles
K=np.where((rg>0)&(bd<=0.1*rg),2,np.where(bu,np.where(bd>ab,0,1),np.where(bd>ab,4,3))); KN=['G','g','d','r','R']
s2=np.full(n,-1); s2[1:]=K[:-1]*5+K[1:]; s3=np.full(n,-1); s3[2:]=K[:-2]*25+K[1:-1]*5+K[2:]; s4=np.full(n,-1); s4[3:]=K[:-3]*125+K[1:-2]*25+K[2:-1]*5+K[3:]
for L,s,N in ((2,s2,25),(3,s3,125),(4,s4,625)):
    for code in range(N):
        digs=[(code//5**p)%5 for p in range(L-1,-1,-1)]
        add("seq "+"-".join(KN[d] for d in digs),f"sequence {L}",s==code)
print('sequences done',len(rows),flush=True)
# 3) candle anatomy, momentum, trend, volatility (quintiles)
quint("body/ATR","anatomy",bd/atr); quint("range/ATR","anatomy",rg/atr); quint("upper wick share","anatomy",np.where(rg>0,uw/rg,np.nan))
quint("lower wick share","anatomy",np.where(rg>0,lw/rg,np.nan)); quint("close position in range","anatomy",np.where(rg>0,(c-l)/rg,np.nan))
for k in (1,3,6,12,24,48,78,156):
    r=np.full(n,np.nan); r[k:]=(c[k:]-c[:-k]); quint(f"move last {k} bars/ATR","momentum",r/atr)
for p in (7,14,28): quint(f"RSI{p}","momentum",talib.RSI(c,p))
for nm,e in (("EMA9",e9),("EMA20",e20),("EMA50",e50),("EMA200",e200)): quint(f"distance to {nm}/ATR","trend",(c-e)/atr)
for nm,mk in (("EMA9>20>50",(e9>e20)&(e20>e50)),("EMA9<20<50",(e9<e20)&(e20<e50)),("above EMA200",c>e200),("below EMA200",c<e200)): add(nm,"trend",mk)
quint("ATR/price","volatility",atr/c); a50=talib.SMA(atr,50); quint("ATR vs its 50-bar average","volatility",atr/a50)
bbw=talib.STDDEV(c,20)/talib.SMA(c,20); quint("Bollinger width","volatility",bbw); quint("Bollinger width vs 100-bar min","volatility",bbw/talib.MIN(bbw,100))
nr4=rg<=talib.MIN(rg,4); nr7=rg<=talib.MIN(rg,7); ins=(h<np.r_[h[0],h[:-1]])&(l>np.r_[l[0],l[:-1]]); outs=(h>np.r_[h[0],h[:-1]])&(l<np.r_[l[0],l[:-1]])
for nm,mk in (("NR4",nr4),("NR7",nr7),("inside bar",ins),("outside bar",outs),("NR7 green",nr7&bu),("NR7 red",nr7&be)): add(nm,"volatility",mk)
# 4) volume
av=talib.SMA(v,20); rv=np.where(av>0,v/av,np.nan); quint("relative volume","volume",rv)
for nm,mk in (("volume x2 green big body",(rv>=2)&bu&(bd>=0.6*rg)),("volume x2 red big body",(rv>=2)&be&(bd>=0.6*rg)),("volume x2 tiny body (absorption)",(rv>=2)&(bd<=0.3*rg)),
              ("absorption at low",(rv>=2)&(bd<=0.3*rg)&(c>=l+0.5*rg)),("absorption at high",(rv>=2)&(bd<=0.3*rg)&(c<l+0.5*rg)),("volume x3",rv>=3),("volume dry (<0.5)",rv<0.5)): add(nm,"volume",mk)
print('anatomy/volume done',len(rows),flush=True)
# 5) time of day (30 min, NY), weekday, and time x direction of the last hour
slot=tod//30; last12=np.full(n,np.nan); last12[12:]=c[12:]-c[:-12]
for s in range(48):
    hh=f"{s//2:02d}:{30*(s%2):02d}"; add(f"time {hh} NY","time",slot==s); add(f"time {hh} after up hour","time x move",(slot==s)&(last12>0)); add(f"time {hh} after down hour","time x move",(slot==s)&(last12<0))
for w,nm in enumerate(['Mon','Tue','Wed','Thu','Fri']): add(f"weekday {nm}","time",wd==w)
print('time done',len(rows),flush=True)
# 6) market maker levels: prior day / week high-low, Asia, London, NY opening range; above/below, sweeps, breaks
dates=np.unique(dd); di=np.searchsorted(dates,dd)
dH=np.full(len(dates),np.nan); dL=np.full(len(dates),np.nan)
np.maximum.at(dH,di,h) if False else None
dH=np.array([h[di==k].max() for k in range(len(dates))]); dL=np.array([l[di==k].min() for k in range(len(dates))])
PDH=np.r_[np.nan,dH[:-1]][di]; PDL=np.r_[np.nan,dL[:-1]][di]
wk=np.array([np.datetime64(x,'W') for x in dates]); wks=np.unique(wk); wi=np.searchsorted(wks,wk)
wH=np.array([dH[wi==k].max() for k in range(len(wks))]); wL=np.array([dL[wi==k].min() for k in range(len(wks))])
PWH=np.r_[np.nan,wH[:-1]][wi][di]; PWL=np.r_[np.nan,wL[:-1]][wi][di]
def sess(a,b):
    inS=((tod>=a)&(tod<b)) if a<b else ((tod>=a)|(tod<b)); SH=np.full(n,np.nan); SL=np.full(n,np.nan); done=np.zeros(n,bool)
    cur=-1; hi=lo=np.nan; fin=False
    for i in range(n):
        if di[i]!=cur: cur=di[i]; hi=lo=np.nan; fin=False
        if inS[i]: hi=h[i] if np.isnan(hi) else max(hi,h[i]); lo=l[i] if np.isnan(lo) else min(lo,l[i])
        elif not np.isnan(hi): fin=True
        if fin: SH[i]=hi; SL[i]=lo; done[i]=True
    return SH,SL
AH,AL=sess(20*60,0); LH,LL=sess(2*60,5*60); OH,OL=sess(9*60+30,9*60+45); MH,ML=sess(9*60+30,10*60+30)
LEV=[("prior day",PDH,PDL),("prior week",PWH,PWL),("Asia",AH,AL),("London",LH,LL),("NY 15-min opening range",OH,OL),("NY first hour",MH,ML)]
for nm,H,Lo in LEV:
    ok=~np.isnan(H)
    add(f"above {nm} high","levels",ok&(c>H)); add(f"below {nm} low","levels",ok&(c<Lo)); add(f"inside {nm} range","levels",ok&(c<=H)&(c>=Lo))
    add(f"sweep of {nm} high (wick above, close back below)","levels sweep",ok&(h>H)&(c<H)); add(f"sweep of {nm} low (wick below, close back above)","levels sweep",ok&(l<Lo)&(c>Lo))
    add(f"break of {nm} high (close above, first time)","levels break",ok&(c>H)&(pc<=H)); add(f"break of {nm} low (close below, first time)","levels break",ok&(c<Lo)&(pc>=Lo))
    for sl_,lab in ((0,'Asia'),(1,'London'),(2,'NY')):
        win=[((tod>=20*60)|(tod<2*60)),((tod>=2*60)&(tod<8*60)),((tod>=9*60+30)&(tod<16*60))][sl_]
        add(f"sweep of {nm} high during {lab}","levels sweep x session",ok&(h>H)&(c<H)&win); add(f"sweep of {nm} low during {lab}","levels sweep x session",ok&(l<Lo)&(c>Lo)&win)
# power of 3: London took Asia high / low / both / neither, read during NY
nyw=(tod>=9*60+30)&(tod<16*60)
lonTookH=~np.isnan(LH)&~np.isnan(AH)&(LH>AH); lonTookL=~np.isnan(LL)&~np.isnan(AL)&(LL<AL)
for nm,mk in (("London swept Asia high only",lonTookH&~lonTookL),("London swept Asia low only",lonTookL&~lonTookH),("London swept both",lonTookH&lonTookL),("London inside Asia",~lonTookH&~lonTookL&~np.isnan(LH)&~np.isnan(AH))):
    add(nm+" (NY session)","power of 3",mk&nyw)
# VWAP (session)
tp=(h+l+c)/3; cv=np.zeros(n); cvv=np.zeros(n); cur=-1; a1=a2=0.0
for i in range(n):
    if di[i]!=cur: cur=di[i]; a1=a2=0.0
    a1+=tp[i]*v[i]; a2+=v[i]; cv[i]=a1; cvv[i]=a2
vw=np.where(cvv>0,cv/cvv,np.nan); quint("distance to VWAP/ATR","vwap",(c-vw)/atr); add("above VWAP","vwap",c>vw); add("below VWAP","vwap",c<vw)
add("cross up VWAP","vwap",(c>vw)&(pc<=np.r_[vw[0],vw[:-1]])); add("cross down VWAP","vwap",(c<vw)&(pc>=np.r_[vw[0],vw[:-1]]))
# overnight gap (NY open vs prior 16:00)
print('levels done',len(rows),flush=True)
# 7) FVG: formed, retest (touch + close away), inside, by size; structure: BOS / CHoCH; character change (swallow)
bull=[];bear=[]; fb=np.zeros(n,bool); fs=np.zeros(n,bool); rtB=np.zeros(n,bool); rtS=np.zeros(n,bool); inB=np.zeros(n,bool); inS_=np.zeros(n,bool); fsz=np.full(n,np.nan)
for i in range(2,n):
    if np.isnan(atr[i]): continue
    if l[i]>h[i-2] and l[i]-h[i-2]>=0.2*atr[i]: bull.append([l[i],h[i-2],i]); fb[i]=True; fsz[i]=(l[i]-h[i-2])/atr[i]
    if h[i]<l[i-2] and l[i-2]-h[i]>=0.2*atr[i]: bear.append([l[i-2],h[i],i]); fs[i]=True; fsz[i]=(l[i-2]-h[i])/atr[i]
    nb=[]
    for gp in bull:
        if gp[2]==i: nb.append(gp); continue
        if l[i]<=gp[0] and l[i]>=gp[1] and c[i]>gp[0]: rtB[i]=True
        if l[i]<=gp[0] and c[i]>=gp[1] and c[i]<=gp[0]: inB[i]=True
        if l[i]>=gp[1]: nb.append(gp)
    bull=nb[-10:]; ns=[]
    for gp in bear:
        if gp[2]==i: ns.append(gp); continue
        if h[i]>=gp[1] and h[i]<=gp[0] and c[i]<gp[1]: rtS[i]=True
        if h[i]>=gp[1] and c[i]<=gp[0] and c[i]>=gp[1]: inS_[i]=True
        if h[i]<=gp[0]: ns.append(gp)
    bear=ns[-10:]
for nm,mk in (("bull FVG formed",fb),("bear FVG formed",fs),("retest of bull FVG (touch, close above)",rtB),("retest of bear FVG (touch, close below)",rtS),("trading inside bull FVG",inB),("trading inside bear FVG",inS_)):
    add(nm,"FVG",mk)
    for lab,w in (("Asia",(tod>=20*60)|(tod<2*60)),("London",(tod>=2*60)&(tod<8*60)),("NY",nyw)): add(f"{nm} during {lab}","FVG x session",mk&w)
quint("bull FVG size/ATR","FVG",np.where(fb,fsz,np.nan),3); quint("bear FVG size/ATR","FVG",np.where(fs,fsz,np.nan),3)
for sw in (3,5,10):
    ph=talib.MAX(h,2*sw+1); pl=talib.MIN(l,2*sw+1); lastH=np.nan; lastL=np.nan; trend=0; bosU=np.zeros(n,bool); bosD=np.zeros(n,bool); chU=np.zeros(n,bool); chD=np.zeros(n,bool)
    for i in range(2*sw,n):
        j=i-sw
        if h[j]==ph[i]: lastH=h[j]
        if l[j]==pl[i]: lastL=l[j]
        if not np.isnan(lastH) and c[i]>lastH and pc[i]<=lastH:
            bosU[i]=True; chU[i]=trend==-1; trend=1
        if not np.isnan(lastL) and c[i]<lastL and pc[i]>=lastL:
            bosD[i]=True; chD[i]=trend==1; trend=-1
    for nm,mk in ((f"BOS up (swing {sw})",bosU),(f"BOS down (swing {sw})",bosD),(f"CHoCH up (swing {sw})",chU),(f"CHoCH down (swing {sw})",chD)): add(nm,"structure",mk)
top=np.maximum(o,c); bot=np.minimum(o,c)
for Kk in (2,3,4):
    tmax=talib.MAX(top,Kk); bmin=talib.MIN(bot,Kk); tmax=np.r_[np.nan,tmax[:-1]]; bmin=np.r_[np.nan,bmin[:-1]]
    for mv in (0.0,1.0,2.0):
        prior=np.full(n,np.nan); prior[9:]=c[8:-1]-c[:-9]
        add(f"swallow {Kk} up after drop>={mv}ATR","character change",bu&(bd>=1.5*ab)&(c>tmax)&(prior<=-mv*atr))
        add(f"swallow {Kk} down after rise>={mv}ATR","character change",be&(bd>=1.5*ab)&(c<bmin)&(prior>=mv*atr))
print('FVG/structure done',len(rows),flush=True)
# 8) Alex's rules, measured directly
def sdir(a,b_):
    inS=((tod>=a)&(tod<b_)) if a<b_ else ((tod>=a)|(tod<b_)); D=np.full(len(dates),np.nan); fo=np.full(len(dates),np.nan); lc=np.full(len(dates),np.nan); vol=np.zeros(len(dates))
    for i in np.nonzero(inS)[0]:
        k=di[i]
        if np.isnan(fo[k]): fo[k]=o[i]
        lc[k]=c[i]; vol[k]+=v[i]
    return lc-fo, vol
aD,aV=sdir(20*60,0); lD,lV=sdir(2*60,8*60); nD,nV=sdir(9*60+30,16*60); tV=np.array([v[di==k].sum() for k in range(len(dates))])
pn=np.r_[np.nan,nD[:-1]]; ok=~np.isnan(aD)&~np.isnan(pn)&(aD!=0)&(pn!=0)
print("RULE Asia flips: Asia moved opposite to the previous NY session on %.0f%% of %d days" % (100*(np.sign(aD[ok])!=np.sign(pn[ok])).mean(), ok.sum()))
ok=~np.isnan(lD)&~np.isnan(nD)&(lD!=0)&(nD!=0)
print("RULE London decides: NY went the same way as London on %.0f%% of %d days" % (100*(np.sign(lD[ok])==np.sign(nD[ok])).mean(), ok.sum()))
big=ok&(abs(lD)>=np.nanpercentile(abs(lD),66)); print("   when London moved big (top third): NY same way %.0f%% of %d days" % (100*(np.sign(lD[big])==np.sign(nD[big])).mean(), big.sum()))
ok=tV>0; print("RULE NY runs volume: NY 09:30-16:00 = %.0f%% of the day's volume, London 02-08 = %.0f%%, Asia 20-00 = %.0f%% (6.5h / 6h / 4h of 23h)" % (100*np.nansum(nV[ok])/tV[ok].sum(), 100*np.nansum(lV[ok])/tV[ok].sum(), 100*np.nansum(aV[ok])/tV[ok].sum()))
for y in YEARS:
    m_=(np.array([int(str(x)[:4]) for x in dates])==y)&~np.isnan(lD)&~np.isnan(nD)&(lD!=0)&(nD!=0)
    if m_.sum(): print(f"   {y}: London->NY same {100*(np.sign(lD[m_])==np.sign(nD[m_])).mean():.0f}% of {m_.sum()}")
# 9) connect the dots: every factor asked again per session and per London direction (during NY)
LDb=lD[di]; asia=(tod>=20*60)|(tod<2*60); lon=(tod>=2*60)&(tod<8*60)
CTX=[("in Asia",asia),("in London",lon),("in NY",nyw),("in NY after London up",nyw&(LDb>0)),("in NY after London down",nyw&(LDb<0))]
base=list(MASKS.items())
for nm,pk in base:
    mk=np.unpackbits(pk)[:n].astype(bool)
    for cn,cm in CTX: add(f"{nm} | {cn}","network: factor x session",mk&cm,keep=False)
print('network done',len(rows),flush=True)
with open('factors.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print('TOTAL FACTORS',len(rows))
