# Alex: "way more money, NQ moves 300 pts minimum every day". Check: daily range, and how far price goes in our favour after the sweep entry
# (MFE) before 23:14 Athens, then test exits that take it: fixed targets and a trailing stop. C1 entry, reverse once, 20 MNQ.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); tod=B.hour.astype(int)*60+B.minute.astype(int); nd=np.array([str(x)[:10] for x in B.ny_date])
o,h,l,c=[x.astype(float) for x in (B.o,B.h,B.l,B.c)]
first=np.r_[0,np.nonzero(nd[1:]!=nd[:-1])[0]+1]; last=np.r_[first[1:],len(c)]
PV=2; cost=0.5; Q=20
rng=[]; trades=[]
for a,b in zip(first,last):
    t=tod[a:b]; ix=np.arange(a,b); endk=np.where(t<=974)[0]
    if not len(endk): continue
    day=ix[:endk[-1]+1]; rng.append((nd[a],h[day].max()-l[day].min()))
    R=ix[(t>=1080)&(t<1170)]; W=ix[(t>=1170)&(t<1290)]
    if len(R)<80 or len(W)<100: continue
    RH,RL=h[R].max(),l[R].min(); end=ix[endk[-1]]; sig=None
    for j in W:
        for s,sw in ((1,l[j]<RL),(-1,h[j]>RH)):
            if not sw or sig: continue
            ext=l[j] if s>0 else h[j]
            for k in range(j+1,min(j+30,ix[-1])):
                ext=min(ext,l[k]) if s>0 else max(ext,h[k])
                if (c[k]>RL) if s>0 else (c[k]<RH): sig=(s,k,c[k],ext); break
        if sig: break
    if sig: trades.append((nd[a],sig,end))
r=np.array([x[1] for x in rng]); print(f"daily range 18:00-16:14 NY: median {np.median(r):.0f} pts, 25% of days under {np.percentile(r,25):.0f}, 75% under {np.percentile(r,75):.0f}")
yr=np.array([x[0][:4] for x in rng]); print("  median by year: "+" ".join(f"{y}:{np.median(r[yr==y]):.0f}" for y in sorted(set(yr))))
def sim(TP=None,TRAIL=None,half=True):
    out=[]
    for d,(s,k,e,ext),end in trades:
        st=ext-s*2; dist=abs(e-st); side=s; ent=e; q=Q; pnl=0; n=Q; revd=False; best=e; cut=False
        lon=None
        for i in range(k+1,end+1):
            tm=tod[i]
            if side>0: best=max(best,h[i])
            else: best=min(best,l[i])
            if TRAIL and abs(best-ent)>=TRAIL: st=best-side*TRAIL if side>0 else best+TRAIL if False else (best-TRAIL if side>0 else best+TRAIL)
            if (l[i]<=st) if side>0 else (h[i]>=st):
                pnl+=q*(st-ent)*side*PV
                if not revd and abs(best-ent)<dist:   # only reverse when it failed right away
                    revd=True; side=-side; ent=st; st=ent-side*dist; best=ent; n+=q; continue
                q=0; break
            if TP and ((h[i]>=ent+side*TP) if side>0 else (l[i]<=ent+side*TP)):
                pnl+=q*TP*PV; q=0; break
            if half and not cut and tm==180: pnl+=(q//2)*(c[i]-ent)*side*PV; q-=q//2; cut=True
        if q: pnl+=q*(c[end]-ent)*side*PV
        out.append((d,pnl-n*cost*PV))
    return out
# MFE
mfe=[]
for d,(s,k,e,ext),end in trades:
    seg=np.arange(k+1,end+1); m=(h[seg].max()-e) if s>0 else (e-l[seg].min()); mfe.append(m)
mfe=np.array(mfe); print(f"after the sweep entry, best move in our favour before 23:14 Athens: median {np.median(mfe):.0f} pts, {100*(mfe>=100).mean():.0f}% reach 100, {100*(mfe>=200).mean():.0f}% reach 200, {100*(mfe>=300).mean():.0f}% reach 300")
for lab,kw in (('as before (half at London, rest to close)',{}),('target 100 pts',dict(TP=100)),('target 150',dict(TP=150)),('target 200',dict(TP=200)),('target 300',dict(TP=300)),
               ('trail 50',dict(TRAIL=50)),('trail 100',dict(TRAIL=100)),('trail 100, no half',dict(TRAIL=100,half=False)),('target 150, no half',dict(TP=150,half=False))):
    R=sim(**kw); P=np.array([x[1] for x in R]); Y=np.array([x[0][:4] for x in R])
    print(f"{lab:42s}: win {100*(P>0).mean():.0f}% total ${P.sum():+,.0f} avg ${P.mean():+.0f}/trade | "+" ".join(f"{y[2:]}:{P[Y==y].sum()/1000:+.0f}k" for y in sorted(set(Y))))
