# Alex 13 Dec 2026: "MNQ moves in one-two day directions, catch them. 10 micros, EOD drawdown $2,000."
# Swing system, holds overnight, 10 micro ($20/pt). Signals checked on 1h closes (NY session 09:30-16:00, plus overnight if NIGHT):
#   'pdhl': 1h close above yesterday's high -> LONG, below yesterday's low -> SHORT (flip on the opposite break)
#   'swing4h': 1h close above the last 4h swing high (2-bar pivot) -> LONG, below the last 4h swing low -> SHORT
# Exits: stop SL pts (1m path), trail TR pts from the best once in profit by TR, max hold HD days, or the opposite signal (flip).
# Wallet: Lucid 50K, $2,000 trailing END-OF-DAY drawdown (equity marked at 17:00 NY incl. the open trade), floor locks at +$100.
import sys, numpy as np, datetime as dt
sys.path.insert(0,'lib'); import bars
Q=3; PV=10.0; COST=0.71   # gold MGC, rule 41
M=bars.load('gold','1m'); H1=bars.load('gold','1h'); H4=bars.load('gold','4h'); D=bars.load('gold','1d')
t1=M.t; h1=M.h.astype(float); l1=M.l.astype(float); c1=M.c.astype(float)
FROM='2026-06-12'; TO='2026-12-11'
def pivots(B):
    h=B.h.astype(float); l=B.l.astype(float); sh=np.full(len(h),np.nan); sl=np.full(len(h),np.nan); ch=cl=np.nan
    for i in range(4,len(h)):
        if h[i-2]>max(h[i-4],h[i-3],h[i-1],h[i]): ch=h[i-2]
        if l[i-2]<min(l[i-4],l[i-3],l[i-1],l[i]): cl=l[i-2]
        sh[i]=ch; sl[i]=cl                      # known once bar i closed
    return sh,sl
sh4,sl4=pivots(H4); j4=bars.htf_index(H1,H4); jd=bars.htf_index(H1,D)
dh=D.h.astype(float); dl=D.l.astype(float)
hc=H1.c.astype(float); hte=np.asarray(H1.te); hmin=(H1.hour.astype(int)*60+H1.minute.astype(int)+60)   # close minute NY
def run(SIG,SL,TR,HD,NIGHT):
    idx=[i for i in range(len(hc)) if FROM<=str(H1.ny_date[i])<=TO]
    pos=None; trades=[]; eod={}
    def mark(t_end):
        k=np.searchsorted(t1,t_end)-1; return k
    i_prev=None
    for i in idx:
        # 1) walk the 1m path from the last check to this 1h close for stop / trail
        if pos is not None:
            a=np.searchsorted(t1,pos['chk']); b=np.searchsorted(t1,hte[i])
            for k in range(a,b):
                d=pos['d']; x=pos['x']
                if (x-l1[k] if d>0 else h1[k]-x)>=SL: trades.append(((-SL-COST)*PV*Q,pos['t'],t1[k])); pos=None; break
                pos['best']=max(pos['best'],h1[k]) if d>0 else min(pos['best'],l1[k])
                if TR and (pos['best']-x)*d>=TR:
                    trp=pos['best']-TR*d
                    if (l1[k]<=trp) if d>0 else (h1[k]>=trp): trades.append((((trp-x)*d-COST)*PV*Q,pos['t'],t1[k])); pos=None; break
            if pos is not None:
                pos['chk']=hte[i]
                if (hte[i]-pos['t'])/86400>=HD: trades.append((((hc[i]-pos['x'])*pos['d']-COST)*PV*Q,pos['t'],hte[i])); pos=None
        # end-of-day equity mark at the 16:00-17:00 bar close
        ds=str(H1.ny_date[i])
        if hmin[i]==17*60: eod[ds]=sum(u for u,_,_ in trades)+((hc[i]-pos['x'])*pos['d']*PV*Q if pos else 0)
        # 2) signal on this 1h close
        if not NIGHT and not (600<=hmin[i]<=960): continue
        if SIG=='pdhl':
            k=jd[i]
            if k<1: continue
            d=1 if hc[i]>dh[k] else -1 if hc[i]<dl[k] else 0
        else:
            k=j4[i]
            if k<5 or np.isnan(sh4[k]) or np.isnan(sl4[k]): continue
            d=1 if hc[i]>sh4[k] else -1 if hc[i]<sl4[k] else 0
        if d==0 or (pos and pos['d']==d): continue
        if pos: trades.append((((hc[i]-pos['x'])*pos['d']-COST)*PV*Q,pos['t'],hte[i]))
        pos=dict(d=d,x=hc[i],t=hte[i],chk=hte[i],best=hc[i])
    return trades,eod
def wallet(eod,room=2000):
    start=50000; peak=start; fl=start-room; burns=[]; base=0
    for d in sorted(eod):
        bal=start+eod[d]-base
        if bal<=fl: burns.append(d); base=eod[d]; peak=start; fl=start-room; continue
        peak=max(peak,bal)
        if fl<start+100 and peak-room>fl: fl=min(peak-room,start+100)
    return burns
if __name__=='__main__':
    import itertools
    YRS=[(str(y),f"{y}-01-01",f"{y}-12-31") for y in range(2020,2026)]+[("2026","2026-01-01","2026-12-11"),("6mo","2026-06-12","2026-12-11")]
    def nd(a,b): return len({str(x) for x in D.ny_date if a<=str(x)<=b})
    for SIG,NIGHT,SL,TR,HD in itertools.product(('pdhl','swing4h'),(0,1),(10,15,25),(0,30,60),(1,2,3)):
        Q=max(1,min(15,int(500//(SL*PV)))); out=[]; pos_years=0
        for lab,a,b in YRS:
            FROM,TO=a,b
            tr,eod=run(SIG,SL,TR,HD,NIGHT); tot=sum(u for u,_,_ in tr); bu=len(wallet(eod))
            out.append(f"{lab[2:] if lab!='6mo' else '6mo'}:{tot/nd(a,b):+.0f}/{bu}b")
            if lab.isdigit() and tot>0: pos_years+=1
        print(f"{pos_years}/7 yrs up | {SIG:7} {'24h' if NIGHT else 'NY '} {Q} micro stop {SL} trail {TR} max {HD}d | $/day & burns: "+" ".join(out),flush=True)
