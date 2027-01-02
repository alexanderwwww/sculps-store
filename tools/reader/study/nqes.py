# cabatrades reel (Alex 27 Dec 2026): NQ and ES each have one big level. NQ breaks it: does ES break its level too?
# Both break the same way -> look for continuation. Only NQ breaks -> wait (the move can fail).
# Levels: previous day's high and low on each market (18:00-17:00 NY day). Event: first NQ 1m CLOSE through its level, 09:30-15:00 NY.
# "Both" = ES also closed through its own level the same way within 5 minutes before/after. Forward move of NQ in the break direction
# at 15/30/60 min, and a trade: enter at the break close, stop back 0.5 x (distance to level + 10 pts)... simple: stop 20 pts, targets 1R/2R, 60 min max.
import sys, os, glob, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0,'lib'); import bars
NY=ZoneInfo('America/New_York')
N=bars.load('nq','1m')
F=sorted(glob.glob('m1_es/*.npy')); E=np.concatenate([np.load(f) for f in F]); E=E[np.argsort(E[:,0])]
et=(E[:,0]//1000).astype(np.int64); ec=E[:,4]; eh=E[:,2]; el=E[:,3]
emap={int(t):i for i,t in enumerate(et)}
def nyday(ts):
    d=dt.datetime.fromtimestamp(int(ts),NY); return (d+dt.timedelta(hours=6)).date()   # 18:00 starts next day
nt=N.t; m=nt>=et[0]; idx=np.where(m)[0]
# day keys
nd=np.array([nyday(x) for x in nt[idx]]); ed=np.array([nyday(x) for x in et])
def dayhl(days,h,l):
    out={}
    for d in np.unique(days):
        s=days==d; out[d]=(h[s].max(),l[s].min())
    return out
NHL=dayhl(nd,N.h[idx],N.l[idx]); EHL=dayhl(ed,eh,el)
dlist=sorted(set(NHL)&set(EHL))
res=[]
pos=dict(zip(idx,range(len(idx))))
for k in range(1,len(dlist)):
    d,pd=dlist[k],dlist[k-1]
    nH,nL=NHL[pd]; eH,eL=EHL[pd]
    ii=idx[nd==d]
    done=False
    for i in ii:
        lt=dt.datetime.fromtimestamp(int(nt[i]),NY)
        if not (dt.time(9,30)<=lt.time()<=dt.time(15,0)): continue
        s=0
        if N.c[i]<nL and N.c[i-1]>=nL: s=-1
        elif N.c[i]>nH and N.c[i-1]<=nH: s=1
        if not s: continue
        # ES confirmation within +-5 min
        both=False
        for dtm in range(-5,6):
            j=emap.get(int(nt[i])+60*dtm)
            if j is None: continue
            if (s<0 and ec[j]<eL) or (s>0 and ec[j]>eH): both=True; break
        e=N.c[i]; fw={}
        for mins in (15,30,60):
            j=i+mins
            fw[mins]=(N.c[j]-e)*s if j<len(N.c) else np.nan
        # trade: stop 20 pts, targets 1R/2R, 60 min
        out={}
        for tg in (1,2):
            r=None
            for j in range(i+1,min(len(N.c),i+61)):
                if (s>0 and N.l[j]<=e-20) or (s<0 and N.h[j]>=e+20): r=-1; break
                if (s>0 and N.h[j]>=e+20*tg) or (s<0 and N.l[j]<=e-20*tg): r=tg; break
            if r is None: r=(N.c[min(len(N.c)-1,i+60)]-e)*s/20
            out[tg]=r-0.5/20
        res.append((d.year,s,both,fw,out)); done=True; break
print("events",len(res))
for lab,f in (("BOTH broke (go)",lambda x:x[2]),("ONLY NQ broke (wait)",lambda x:not x[2])):
    for Y in (2025,2026,'all'):
        R=[x for x in res if f(x) and (Y=='all' or x[0]==Y)]
        if not R: continue
        f15=np.array([x[3][15] for x in R]); f60=np.array([x[3][60] for x in R])
        t1=np.array([x[4][1] for x in R]); t2=np.array([x[4][2] for x in R])
        print(f"{lab:22s} {Y}: n{len(R):3d} | kept going after 15m {100*(f15>0).mean():3.0f}% avg {np.nanmean(f15):+5.1f}pts | 60m {100*(f60>0).mean():3.0f}% avg {np.nanmean(f60):+6.1f}pts | trade 20pt stop: 1R {t1.sum():+6.1f}R  2R {t2.sum():+6.1f}R (${t2.sum()*20*30:+,.0f} at 15 micro)")
