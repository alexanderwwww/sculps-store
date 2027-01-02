# Alex 26 Dec 2026: validation ladder. A direction is "validated" on a timeframe when that timeframe's last finished candle
# CLOSED past the previous candle's high (bull) or low (bear); the state holds until the opposite break.
# 12 timeframes: 1 3 5 10 15 30 45 60 120 240 480 720 min. Score = sum of states (-12 .. +12).
# Question: when more timeframes agree, does price really go that way? And: the moment the ladder completes
# (small timeframes first, then all 12 agree), how good is that entry? Nasdaq 1m 2020 -> 18 Dec 2026, checked by year.
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int)
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]; N=len(c)
dayid=np.unique(B.ny_date,return_inverse=True)[1].astype(np.int64); mins=(tod-18*60)%1440
yrs=np.array([int(str(d)[:4]) for d in np.unique(B.ny_date)])[dayid]
TFS=[1,3,5,10,15,30,45,60,120,240,480,720]
ST=np.zeros((len(TFS),N),np.int8)
for ti,tf in enumerate(TFS):
    key=dayid*10000+mins//tf
    s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,N-1]
    H=np.maximum.reduceat(h,s); L=np.minimum.reduceat(l,s); C=c[e]
    st=np.zeros(len(s),np.int8); cur=0
    up=np.r_[False,C[1:]>H[:-1]]; dn=np.r_[False,C[1:]<L[:-1]]
    for k in range(len(s)):
        if up[k]: cur=1
        elif dn[k]: cur=-1
        st[k]=cur
    kid=np.repeat(np.arange(len(s)),e-s+1)
    last=np.zeros(N,bool); last[e]=True
    vis=np.where(last,st[kid],np.r_[0,st][kid])     # at the close of each minute: last FINISHED candle's state
    ST[ti]=vis
score=ST.sum(0).astype(int)
# sample at every 15-minute close inside the futures day, forward moves
samp=np.flatnonzero(((mins+1)%15==0))
samp=samp[samp<N-1500]
def fwd(i,m): return c[np.minimum(i+m,N-1)]-c[i]
print("SCORE (how many of 12 timeframes agree) -> does price go that way?  (sampled every 15 min)")
print(" score | n       | 1h: right%  avg pts | 4h: right% avg pts | next day: right% avg pts")
for lo_,hi_ in ((12,12),(10,11),(8,9),(6,7),(4,5),(2,3),(0,1)):
    m=(np.abs(score[samp])>=lo_)&(np.abs(score[samp])<=hi_)&(score[samp]!=0)
    i=samp[m]; sd=np.sign(score[i])
    if len(i)==0: continue
    r=[sd*fwd(i,k) for k in (60,240,1380)]
    print(f" {lo_:2d}-{hi_:2d} | {len(i):7d} | "+" | ".join(f"{100*(x>0).mean():4.0f}% {x.mean():+6.1f}" for x in r))
# LADDER EVENT: score reaches +/-12 (all agree) having been below; enter at that minute's close.
# exit options: when the 15m state flips against, or after 4h; stop = none (report worst), cost 0.5
ev=np.flatnonzero((np.abs(score[1:])==12)&(np.abs(score[:-1])<12))+1
ev=ev[ev<N-1500]
keep=[]; lastt=-10**9
for i in ev:
    if i-lastt>=60: keep.append(i); lastt=i
ev=np.array(keep); sd=np.sign(score[ev])
print(f"\nLADDER COMPLETE (all 12 agree) entries: {len(ev)}  (at most one per hour)")
t15=TFS.index(15); t60=TFS.index(60)
for name,exitfn in (("hold 1h",lambda i,s:i+60),("hold 4h",lambda i,s:i+240),
                    ("until the 15m validation flips",lambda i,s: i+1+int(np.argmax(ST[t15,i+1:i+1441]!=s)) if (ST[t15,i+1:i+1441]!=s).any() else i+1440),
                    ("until the 1h validation flips",lambda i,s: i+1+int(np.argmax(ST[t60,i+1:i+2881]!=s)) if (ST[t60,i+1:i+2881]!=s).any() else i+2880)):
    x=np.array([exitfn(i,s_) for i,s_ in zip(ev,sd)]); P=sd*(c[x]-c[ev])-0.5; Y=yrs[ev]
    print(f"  {name:32s} | all: win {100*(P>0).mean():3.0f}% avg {P.mean():+5.1f} pts | "+" | ".join(f"{y}: {100*(P[Y==y]>0).mean():3.0f}% ${2*P[Y==y].sum():+7,.0f}" for y in range(2020,2027))+f" | worst {P.min():+.0f}")
# baseline: random entries same count, hold 4h, direction = 1h candle colour
