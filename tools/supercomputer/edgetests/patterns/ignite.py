# Alex 13 Dec 2026: "only 2026, double the size, stop loss 200, catch the momentum right when it pops, find the exact entry candle,
# validate and ride it". 20 micro MNQ ($40/pt), max loss $200 a trade -> stop 5 pts incl. 1.5 pts cost (3.5 pts of price).
# Ignition candle on TF (1m / 5m), with the 2h gate (EMA9/21/50 + MACD + RSI as runner.py) and the session VWAP side:
#   body >= K x ATR14(TF), closes in the outer 25% of its range, closes beyond the highest high / lowest low of the last N candles,
#   volume >= V x its 20-candle average. Entry next open. Stop = entry -/+ 3.5 pts. Ride: at +BE pts the stop goes to entry + 1.5
#   (cost covered); after that trail T pts behind the best price; or out on a 2h close back across EMA21. NY 09:30-16:00 entries only.
import sys, numpy as np, talib
sys.argv=['x']; exec(open('runner.py').read().rsplit("\nif __name__",1)[0])
Q2=20; SL=200/(Q2*PV)-COST                       # 3.5 pts
def run2(TF,K,N,V,BE,T,FROM='2026-01-01',TO='2026-12-11'):
    X=bars.load('nq',TF); xo,xh,xl,xc,xv=[a.astype(float) for a in (X.o,X.h,X.l,X.c,X.v)]; xa=talib.ATR(xh,xl,xc,14); va=talib.SMA(xv,20)
    jj=bars.htf_index(X,H); xte=np.asarray(X.te); mins=X.hour.astype(int)*60+X.minute.astype(int)
    n=len(xc); ok=np.zeros(n,bool); dd=np.zeros(n,int)
    yr=np.array([FROM<=str(x)<=TO for x in X.ny_date]) if TF!='1m' else ((X.t>=np.datetime64(FROM).astype('datetime64[s]').astype(int)) & (X.t<=np.datetime64(TO).astype('datetime64[s]').astype(int)+86400))
    kk_=jj; gd=np.where(kk_>=60,g2[np.clip(kk_,0,len(g2)-1)],0)
    rng=xh-xl; hiN=np.full(n,np.inf); loN=np.full(n,-np.inf)
    from numpy.lib.stride_tricks import sliding_window_view as sw
    hiN[N:]=sw(xh,N).max(1)[:-1]; loN[N:]=sw(xl,N).min(1)[:-1]
    body=(xc-xo)*gd
    m=yr & (gd!=0) & (mins>=570) & (mins<=955) & (rng>0) & ~np.isnan(xa) & ~np.isnan(va) & (body>=K*xa) & (xv>=V*va)
    m&=np.where(gd>0,(xc>=xh-0.25*rng)&(xc>hiN),(xc<=xl+0.25*rng)&(xc<loN))
    I=[i for i in np.nonzero(m)[0] if i+1<n]
    busy=0; tr=[]; daily={}
    for i in I:
        if xte[i]<busy: continue
        d=gd[i]
        mi=np.searchsorted(t1,xte[i])-1
        if (xc[i]-vw[mi])*d<=0: continue
        ds=str(X.ny_date[i])
        if daily.get(ds,0)<=-1200: continue
        a=np.searchsorted(t1,X.t[i+1]); e=min(len(t1),a+3*1440)
        if a>=len(t1): continue
        x=o1[a]; stop=x-SL*d; best=x; be=False; px=None; kk=e-1
        for m in range(a,e):
            if (l1[m]<=stop) if d>0 else (h1[m]>=stop): px=stop; kk=m; break
            best=max(best,h1[m]) if d>0 else min(best,l1[m])
            if not be and (best-x)*d>=BE: be=True; stop=x+COST*d
            if be:
                ns=best-T*d; stop=max(stop,ns) if d>0 else min(stop,ns)
        if px is None: px=c1[kk]
        u=((px-x)*d-COST)*PV*Q2; tr.append((ds,u)); daily[ds]=daily.get(ds,0)+u; busy=t1[kk]
    return tr
if __name__=='__main__':
    nd=len({str(x) for x in D.ny_date if '2026-01-01'<=str(x)<='2026-12-11'})
    rows=[]
    for TF in ('1m','15m'):
        for K in (0.8,1.2):
            for N in (10,20):
                for V in (1.5,2.5):
                    for BE in (5,10):
                        for T in (15,40,100):
                            tr=run2(TF,K,N,V,BE,T)
                            if len(tr)<10: continue
                            us=[u for _,u in tr]
                            rows.append((sum(us),TF,K,N,V,BE,T,len(us),100*np.mean([u>0 for u in us]),max(us),min(us)))
    rows.sort(key=lambda r:-r[0])
    print(f"2026 ({nd} trading days), 20 micro, max loss $200 a trade (stop 3.5 pts + cost). {len(rows)} versions; profitable: {sum(1 for r in rows if r[0]>0)}")
    for r in rows[:12]: print(f"{r[1]} body>={r[2]}ATR break {r[3]} vol>={r[4]}x BE {r[5]} trail {r[6]} | {r[7]} tr {r[8]:.0f}% win ${r[0]:+,.0f} = ${r[0]/nd:+,.0f}/day | best ${r[9]:+,.0f} worst ${r[10]:+,.0f}")
