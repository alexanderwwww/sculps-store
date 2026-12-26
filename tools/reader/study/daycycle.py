# Alex 25 Dec 2026: "Asia flips and burns, chops, then continues. Then London takes the wheel, burns. Then the big ones
# come (New York)." Tested step by step on every NQ trading day 2020 -> Dec 2026 (5m from 1m, New York time).
# Asia = 18:00-02:00 (early part 18:00-20:00), London = 02:00-08:00, NY = 09:30-16:00. Prior NY = previous day 09:30-16:00.
import sys, numpy as np
sys.path.insert(0,'lib'); import bars
B=bars.load('nq','1m'); t=B.t; g=t//300; idx=np.r_[0,np.nonzero(np.diff(g))[0]+1]; ends=np.r_[idx[1:]-1,len(t)-1]
o=B.o[idx].astype(float); c=B.c[ends].astype(float); h=np.maximum.reduceat(B.h,idx).astype(float); l=np.minimum.reduceat(B.l,idx).astype(float)
tod=B.hour[idx].astype(int)*60+B.minute[idx].astype(int); dd=B.ny_date[idx]
dates,di=np.unique(dd,return_inverse=True)
def seg(a,b):
    m=(tod>=a)&(tod<b) if a<b else ((tod>=a)|(tod<b))
    O=np.full(len(dates),np.nan); C=O.copy(); H=O.copy(); L=O.copy()
    for i in np.nonzero(m)[0]:
        k=di[i]
        if np.isnan(O[k]): O[k]=o[i]; H[k]=h[i]; L[k]=l[i]
        C[k]=c[i]; H[k]=max(H[k],h[i]); L[k]=min(L[k],l[i])
    return O,H,L,C
aO,aH,aL,aC=seg(18*60,2*60); eO,eH,eL,eC=seg(18*60,20*60); lO,lH,lL,lC=seg(2*60,8*60); nO,nH,nL,nC=seg(9*60+30,16*60)
pND=np.r_[np.nan,(nC-nO)[:-1]]; yr=np.array([int(str(x)[:4]) for x in dates])
ok=~np.isnan(aO+eC+lC+nC+pND)&(pND!=0)
print("days",ok.sum())
def P(lab,m,cond):
    m=m&ok; k=m.sum()
    if k: print(f"  {lab}: {100*cond[m].mean():.0f}% of {k} days" + "   [2026: %.0f%% of %d]"%(100*cond[m&(yr==2026)].mean(),(m&(yr==2026)).sum()) if (m&(yr==2026)).sum() else "")
s=np.sign(pND)
print("1) ASIA FLIPS FIRST")
P("Asia's first 2h (18-20) moves AGAINST the prior NY session", ok, np.sign(eC-eO)==-s)
print("2) ASIA BURNS / CHOPS")
P("after 20:00 Asia trades through BOTH its early high and early low", ok, (aH>eH)&(aL<eL))
P("after 20:00 Asia trades through at least one side", ok, (aH>eH)|(aL<eL))
print("3) ASIA THEN CONTINUES (prior NY direction)")
P("Asia closes (02:00) in the prior NY direction vs 18:00", ok, np.sign(aC-aO)==s)
fl=np.sign(eC-eO)==-s
P("  ...on days the early Asia flipped", fl, np.sign(aC-eC)==s)
print("4) LONDON TAKES THE WHEEL AND BURNS")
upB=lH>aH; dnB=lL<aL
P("London takes the Asia high", ok, upB); P("London takes the Asia low", ok, dnB); P("London takes exactly one side", ok, upB^dnB); P("London takes both", ok, upB&dnB)
P("London took Asia high only, then closed 08:00 back below the Asia high (burn = fake)", upB&~dnB, lC<aH)
P("London took Asia low only, then closed 08:00 back above the Asia low (burn = fake)", dnB&~upB, lC>aL)
print("5) THEN THE BIG ONES (NY)")
ar=aH-aL; lr=lH-lL; nr=nH-nL
P("NY range bigger than Asia range", ok, nr>ar); P("NY range bigger than London range", ok, nr>lr); P("NY range bigger than both", ok, (nr>ar)&(nr>lr))
print("   median ranges, points: Asia %.0f  London %.0f  NY %.0f" % (np.nanmedian(ar[ok]),np.nanmedian(lr[ok]),np.nanmedian(nr[ok])))
print("6) WHICH WAY THE BIG ONE GOES")
P("London burned the Asia HIGH only -> NY goes DOWN", upB&~dnB, nC<nO); P("London burned the Asia LOW only -> NY goes UP", dnB&~upB, nC>nO)
P("London burned HIGH only and closed back inside -> NY DOWN", upB&~dnB&(lC<aH), nC<nO); P("London burned LOW only and closed back inside -> NY UP", dnB&~upB&(lC>aL), nC>nO)
P("London burned HIGH only and held above -> NY UP", upB&~dnB&(lC>=aH), nC>nO); P("London burned LOW only and held below -> NY DOWN", dnB&~upB&(lC<=aL), nC<nO)
P("NY goes the way of London's 02:00->08:00 close", ok&(lC!=lO), np.sign(nC-nO)==np.sign(lC-lO))
P("NY goes AGAINST London's 02:00->08:00 move", ok&(lC!=lO), np.sign(nC-nO)==-np.sign(lC-lO))
print("7) FULL CHAIN: Asia flipped early, Asia continued, London burned one side and closed back inside")
ch=fl&(np.sign(aC-eC)==s)
P("  -> NY goes opposite the side London burned", ch&(upB^dnB)&(((upB)&(lC<aH))|((dnB)&(lC>aL))), np.where(upB,nC<nO,nC>nO))
P("  -> NY goes the prior NY direction", ch, np.sign(nC-nO)==s)
