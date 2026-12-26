# Build the stream library: many single-contract systems on NQ and gold, each a list of trades + daily P&L per 1 micro.
import sys, pickle, itertools, time
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from eng import *
def ema(x, n):
    a = 2/(n+1); y = np.empty_like(x); y[0] = x[0]
    for i in range(1, len(x)): y[i] = a*x[i] + (1-a)*y[i-1]
    return y
def atr(B, n=14):
    h=B.h.astype(float); l=B.l.astype(float); c=B.c.astype(float)
    pc=np.concatenate(([c[0]],c[:-1])); tr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)))
    return ema(tr, n)
def pivots(B):
    h=B.h.astype(float); l=B.l.astype(float); sh=np.full(len(h),np.nan); sl=np.full(len(h),np.nan); ch=cl=np.nan
    for i in range(4,len(h)):
        if h[i-2]>max(h[i-4],h[i-3],h[i-1],h[i]): ch=h[i-2]
        if l[i-2]<min(l[i-4],l[i-3],l[i-1],l[i]): cl=l[i-2]
        sh[i]=ch; sl[i]=cl
    return sh,sl
OUT = []
def add(name, st):
    st['name'] = name; st['pnl'] = daily_pnl(st); OUT.append(st)
P = {'nq': dict(SL=(60,100,150), TR=(0,100,200,300), ORSL=(30,50,80), TPm=(0, 1, 2)),
     'gold': dict(SL=(8,12,20), TR=(0,20,40,60), ORSL=(5,8,12), TPm=(0, 1, 2))}
t0=time.time()
for inst in ('nq','gold'):
    p = P[inst]
    H1=bars.load(inst,'1h'); H4=bars.load(inst,'4h'); D=bars.load(inst,'1d'); M15=bars.load(inst,'15m'); M5=None
    g1=bar_g(H1); hc=H1.c.astype(float); cm=(H1.hour.astype(int)*60+H1.minute.astype(int)+60)%1440
    jd=bars.htf_index(H1,D); j4=bars.htf_index(H1,H4)
    sh,sl=pivots(H4); jj=np.where(j4<0,0,j4)
    dc=D.c.astype(float); e20=ema(dc,20); dh=D.h.astype(float); dl=D.l.astype(float)
    jdd=np.where(jd<0,0,jd)
    trend=np.where(dc[jdd]>e20[jdd],1,-1)*(jd>=20)
    NY=(cm>=600)&(cm<=960)
    # F1 swing4h break, F2 prior-day high/low break
    for fam, raw in (('sw4h', np.where(hc>sh[jj],1,np.where(hc<sl[jj],-1,0))*(j4>=5)),
                     ('pdhl', np.where(hc>dh[jdd],1,np.where(hc<dl[jdd],-1,0))*(jd>=1))):
        for win in ('NY','24'):
            sd = raw*(NY if win=='NY' else 1)
            for SL_,TR_,HD in itertools.product(p['SL'],p['TR'],(1,2,3)):
                add(f'{inst}|{fam}|{win}|sl{SL_}|tr{TR_}|h{HD}', run_sig(inst,g1,sd,SL=SL_,TR=TR_ or None,hold=HD*S))
            # trend-filtered version (only with daily EMA20 side)
            sdf = sd*(sd==trend)
            for SL_,TR_,HD in itertools.product(p['SL'],p['TR'],(1,2)):
                add(f'{inst}|{fam}T|{win}|sl{SL_}|tr{TR_}|h{HD}', run_sig(inst,g1,sdf,SL=SL_,TR=TR_ or None,hold=HD*S,flip=False))
    # F3 EMA 9/21 direction on 4h and 1h closes
    for tf,B in (('4h',H4),('1h',H1)):
        c=B.c.astype(float); e9=ema(c,9); e21=ema(c,21); gb=bar_g(B)
        sd=np.sign(e9-e21).astype(int); sd[:30]=0
        for SL_,TR_ in itertools.product(p['SL'],p['TR']):
            add(f'{inst}|ema{tf}|sl{SL_}|tr{TR_}', run_sig(inst,gb,sd,SL=SL_,TR=TR_ or None))
            add(f'{inst}|ema{tf}F|sl{SL_}|tr{TR_}', run_sig(inst,gb,sd,SL=SL_,TR=TR_ or None,flat=1370))
    # F4 opening range 09:30 NY (slot 930) of N minutes: first 5-min close beyond, one trade a day, flat 16:50
    A=G[inst]; C=A['c'].reshape(ND,S); Hh=A['h'].reshape(ND,S); Ll=A['l'].reshape(ND,S)
    s0=15*60+30
    # daily trend per trading day (yesterday close vs EMA20, known before the day)
    dD=np.array([DAYIDX.get(str(x),-1) for x in D.ny_date]); tday=np.zeros(ND,int)
    for k in range(21,len(dc)):
        if 0<=dD[k] and dD[k]+1<ND: tday[dD[k]+1]= 1 if dc[k]>e20[k] else -1
    for N in (15,30,60):
        hi=Hh[:,s0:s0+N].max(1); lo=Ll[:,s0:s0+N].min(1); rng=hi-lo
        sg=[];sd=[];rr=[]
        for di in range(ND):
            for s in range(s0+N+4, 1365, 5):
                c5=C[di,s]
                if c5>hi[di]: sg.append(di*S+s+1); sd.append(1); rr.append(rng[di]); break
                if c5<lo[di]: sg.append(di*S+s+1); sd.append(-1); rr.append(rng[di]); break
        sg=np.array(sg); sd=np.array(sd); rr=np.array(rr)
        tf_=np.array([tday[g//S] for g in sg])
        for filt in ('none','tr'):
            sdx = sd if filt=='none' else sd*(sd==tf_)
            for SLk in p['ORSL']+('rng',):
                SLv = np.maximum(rr, 1e-6) if SLk=='rng' else SLk
                for tpm in p['TPm']:
                    TPv = None if tpm==0 else (SLv*tpm if True else None)
                    add(f'{inst}|orb{N}|{filt}|sl{SLk}|tp{tpm}', run_sig(inst,sg,sdx,SL=SLv,TP=TPv,flat=1370,flip=False,one_per_day=True))
    # F5 time-of-day momentum: at T, side of the move since 09:30 (or since 18:00), exit 16:50
    for T in ((10,30),(11,30),(13,0),(3,0)):
        sT=((T[0]*60+T[1])-18*60)%1440
        for ref in ('open930','open18'):
            r = s0 if ref=='open930' else 0
            if r>=sT: continue
            mv=C[:,sT-1]-C[:,r]
            sg=np.arange(ND)*S+sT; sd=np.sign(np.nan_to_num(mv)).astype(int)
            for filt in ('none','tr'):
                sdx = sd if filt=='none' else sd*(sd==tday)
                for SL_ in p['ORSL']:
                    for tpm in (0,2):
                        add(f'{inst}|tod{T[0]:02d}{T[1]:02d}|{ref}|{filt}|sl{SL_}|tp{tpm}', run_sig(inst,sg,sdx,SL=SL_,TP=(SL_*tpm or None),flat=1370,flip=False,one_per_day=True))
    # F6 shrinking green 2h buy (3 shrinking green bodies), TP 0.25 ATR, SL 3 ATR, 16 bars
    B=bars.load(inst,'2h'); o=B.o.astype(float); c=B.c.astype(float); body=c-o; a2=atr(B); gb=bar_g(B)
    sg_=(body>0)&(np.roll(body,1)>0)&(np.roll(body,2)>0)&(body<np.roll(body,1))&(np.roll(body,1)<np.roll(body,2)); sg_[:20]=False
    for tpk,slk in ((0.25,3),(0.5,3),(0.5,2)):
        add(f'{inst}|shrinkG|tp{tpk}|sl{slk}', run_sig(inst,gb,sg_.astype(int),SL=a2*slk,TP=a2*tpk,hold=16*120,flip=False))
    print(inst, len(OUT), time.time()-t0, flush=True)
pickle.dump(OUT, open('/tmp/claude-0/s/243845055370/scratchpad/k1000/pf/streams.pkl','wb'))
