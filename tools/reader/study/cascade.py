# Alex's validation ladder applied to the tiered patterns: a 1h / 2h / 4h pattern is "validated" when the smaller timeframes
# (1m 3m 5m 10m 15m 30m) also show the same direction (their last finished candle broke the previous high / low that way).
# Same trade as the tiering (stop past the pattern, 2R, max 8 bars). Does validation make the pattern better?
exec(open('ladder.py').read().split('score=ST.sum(0)')[0])
exec(open('allpatterns.py').read().split('ROWS=[]')[0].split("B=bars.load")[0])
src=open('allpatterns.py').read()
exec(src[src.index('def patterns'):src.index('def evaluate')])
def trade_res(O,H,L,C,idx,sd,nb):
    lo=np.min(np.stack([L[idx-k] for k in range(nb)]),0); hi=np.max(np.stack([H[idx-k] for k in range(nb)]),0)
    E=C[idx]; st=np.where(sd==1,lo-0.25,hi+0.25); R=np.abs(E-st); tg=E+2*R*sd; res=np.full(len(idx),np.nan)
    for j in range(1,9):
        hj=H[idx+j]; lj=L[idx+j]; op=np.isnan(res)
        s_=op&(((sd==1)&(lj<=st))|((sd==-1)&(hj>=st))); res[s_]=-R[s_]; op=np.isnan(res)
        t_=op&(((sd==1)&(hj>=tg))|((sd==-1)&(lj<=tg))); res[t_]=2*R[t_]
    lf=np.isnan(res); res[lf]=(sd*(C[idx+8]-E))[lf]; return res-0.5
SMALL=[TFS.index(x) for x in (1,3,5,10,15,30)]
PICK={60:[('three soldiers / crows','BULL'),("Alex wick + swallow",'BULL'),('morning / evening star','BULL'),('sweep low + close back (3 bar)','BULL'),('sweep low + close back (3 bar)','BEAR'),('morning / evening star','BEAR')],
      120:[('tweezer bottom / top','BULL'),('three soldiers / crows','BULL'),('three outside up / down','BULL')],
      240:[('outside bar close past range','BULL'),('piercing / dark cloud','BEAR'),("Alex wick + swallow",'BULL')]}
for tf,lst in PICK.items():
    key=dayid*10000+mins//tf; s=np.r_[0,np.flatnonzero(np.diff(key))+1]; e=np.r_[s[1:]-1,N-1]
    O=o[s]; H=np.maximum.reduceat(h,s); L=np.minimum.reduceat(l,s); C=c[e]; Y=yrs[s]; P=patterns(O,H,L,C)
    for pn,side in lst:
        bu,be,nb=P[pn]; mask=bu if side=='BULL' else be; idx=np.flatnonzero(mask); idx=idx[(idx>=3)&(idx<len(O)-9)]
        sd=np.full(len(idx),1 if side=='BULL' else -1); r=trade_res(O,H,L,C,idx,sd,nb)
        agree=(ST[SMALL][:,e[idx]]==sd).sum(0)
        out=[]
        for lab,m in (("all",np.ones(len(idx),bool)),("4-6 small TFs agree",agree>=4),("6/6 agree",agree==6),("0-2 agree",agree<=2)):
            for yl,ym in (("20-24",Y[idx]<=2024),("25",Y[idx]==2025),("26",Y[idx]==2026)):
                mm=m&ym; out.append(f"{yl} n{mm.sum():3d} {r[mm].mean() if mm.sum() else 0:+5.1f}")
            out.append('|')
        print(f"{tf//60}h {pn[:24]:24s} {side} :: "+" ".join(out))
