# choch.py + Alex's no-chase rule: a break made by a spike candle (body > SP points) is not followed.
# Instead, if the next candle closes back the other way (red after an up-spike, green after a down-spike), trade the reversal (the sweep).
exec(open('choch.py').read().split('if __name__')[0])
def run(n=1,buf=0.0,minsw=0.0,SP=25.0,sweep=True,ANY=False,ENG=0,ADD=False,MINW=15,OUT=0,LATE=0,CAP=0,FVG=False,LOOK=6,WAIT=12,LVL=0.5,TP=0,SLF=0.2,DAYMAX=0):
    dayloss={}; done=set()
    pend=None
    daypnl={}; stopped=set()
    eng=None; adds=[]; A=[]
    sh=sl=None; pos=0; en=et=0; T=[]; hi=[r[2] for r in R]; lo=[r[3] for r in R]; spike=None
    cur=[0]
    def find_gap(side):
        i=cur[0]
        for k in range(i,max(1,i-LOOK),-1):
            if side>0 and lo[k]>hi[k-2]: return (hi[k-2],lo[k],i+WAIT)       # bullish gap: bottom, top
            if side<0 and hi[k]<lo[k-2]: return (hi[k],lo[k-2],i+WAIT)       # bearish gap: bottom, top
        return None
    def late(new,i):
        return LATE and i>=8 and new*(R[i][4]-R[i-8][4])>LATE
    def flip(new,c,t):
        nonlocal pos,en,et,adds,pend
        if pos:
            T.append((tday(et),pos,en,c,et,t))
            for ap,at in adds: A.append((tday(at),pos,ap,c,at,t))
            daypnl[tday(t)]=daypnl.get(tday(t),0)+pos*(c-en)*PT-COST+sum(pos*(c-ap)*PT-COST for ap,at in adds)
        adds=[]
        if FVG and new:
            gi=find_gap(new)
            pos=0
            if gi: pend=(new,)+gi
            return
        pos=new; en=c; et=t
    for i in range(len(R)):
        t,o,h,l,c=R[i]; j=i-n
        if j>=n:
            if all(hi[j]>hi[k] for k in range(j-n,j+n+1) if k!=j) and (sl is None or hi[j]-sl[1]>=minsw): sh=(j,hi[j])
            if all(lo[j]<lo[k] for k in range(j-n,j+n+1) if k!=j) and (sh is None or sh[1]-lo[j]>=minsw): sl=(j,lo[j])
        d=nyd(t)
        if pos and d.weekday()==4 and d.hour==16 and d.minute==30:
            T.append((tday(et),pos,en,c,et,t))
            for ap,at in adds: A.append((tday(at),pos,ap,c,at,t))
            adds=[]; pos=0; spike=None; continue
        if d.weekday()==4 and d.hour>=16: continue
        body=c-o
        cur[0]=i
        if TP and pos:
            tpx=en+pos*TP; slx=en-pos*TP*SLF
            hit=None
            if (pos>0 and l<=slx) or (pos<0 and h>=slx): hit=slx
            elif (pos>0 and h>=tpx) or (pos<0 and l<=tpx): hit=tpx
            if hit is not None:
                T.append((tday(et),pos,en,hit,et,t))
                pl=pos*(hit-en)*PT-COST; dd_=tday(t); dayloss[dd_]=dayloss.get(dd_,0)+pl
                if DAYMAX and dayloss[dd_]<=-DAYMAX*0.8: done.add(dd_)      # one more stop would pass the limit: done for the day
                pos=0; adds=[]
        if DAYMAX and tday(t) in done:
            pend=None
            if pos:
                T.append((tday(et),pos,en,c,et,t)); pos=0
            continue
        if pend:
            sd,gb,gt,exp=pend; lvl=gb+(gt-gb)*(LVL if sd>0 else 1-LVL)
            if i>exp or (sd>0 and c<gb) or (sd<0 and c>gt): pend=None
            elif (sd>0 and l<=lvl) or (sd<0 and h>=lvl):
                pend=None; pos=sd; en=lvl; et=t
        if CAP:
            td=tday(t)
            done=sum(x[6] for x in T[-12:]+A[-6:] if x[0]==td and x[5]<=t) if False else daypnl.get(td,0)
            openp=(pos*(c-en)*PT-COST + sum(pos*(c-ap)*PT-COST for ap,at in adds)) if pos else 0
            if td in stopped or done+openp<=-CAP:
                if pos:
                    T.append((tday(et),pos,en,c,et,t))
                    for ap,at in adds: A.append((tday(at),pos,ap,c,at,t))
                    daypnl[td]=daypnl.get(td,0)+openp
                    adds=[]; pos=0
                stopped.add(td); continue
        if OUT and pos and (c-en)*pos< -OUT:
            T.append((tday(et),pos,en,c,et,t))
            for ap,at in adds: A.append((tday(at),pos,ap,c,at,t))
            adds=[]; pos=0
        # Alex 12 Dec: the biggest size goes on the top of the big move. While short, a candle that runs above the last swing high
        # by a wick (>= MINW points) and closes back down = add the same size again (double). Mirror for longs. One add per position.
        if ADD and pos and not adds and abs(body)<=SP:   # Alex 12 Dec (28 Aug): never add on a spike candle, that is selling the bottom
            if pos<0 and sh and h>sh[1] and c<o and h-max(o,c)>=MINW: adds.append((c,t))
            if pos>0 and sl and l<sl[1] and c>o and min(o,c)-l>=MINW: adds.append((c,t))
        if eng:
            s0,op=eng; eng=None
            if s0<0 and c>op and pos<=0: flip(1,c,t); sl=None; continue
            if s0>0 and c<op and pos>=0: flip(-1,c,t); sh=None; continue
        if spike and sweep:
            s,top=spike; spike=None
            if s>0 and body<0 and pos>=0: flip(-1,c,t); sh=None; continue
            if s<0 and body>0 and pos<=0: flip(1,c,t); sl=None; continue
        # Alex 12 Dec: a spike candle that sweeps the last swing is watched whatever we hold;
        # if the next candle closes back the other way, take that side (long the flush low, short the blow-off top).
        if ENG and abs(body)>ENG: eng=(1 if body>0 else -1,o)
        if ANY and abs(body)>SP:
            if body<0 and sl and l<sl[1]: spike=(-1,l)
            if body>0 and sh and h>sh[1]: spike=(1,h)
        if sh and c>sh[1]+buf and pos<=0:
            if body>SP: spike=(1,h); sh=None; continue
            if late(1,i):
                if pos: flip(0,c,t)
                sh=None; continue
            flip(1,c,t); sh=None
        elif sl and c<sl[1]-buf and pos>=0:
            if -body>SP: spike=(-1,l); sl=None; continue
            if late(-1,i):
                if pos: flip(0,c,t)
                sl=None; continue
            flip(-1,c,t); sl=None
    return [(d,s,e,x,a,b,s*(x-e)*PT-COST) for d,s,e,x,a,b in T+A]




def worst(T,a,b):
    from collections import defaultdict
    dd=defaultdict(float)
    for x in T:
        if a<=x[0]<b: dd[x[0]]+=x[6]
    return min(dd.values())





from collections import defaultdict
def days(T,a,b):
    dd=defaultdict(float)
    for x in T:
        if a<=x[0]<b: dd[x[0]]+=x[6]
    return dd
if __name__=="__main__":
    for SLP in (2.8,):
      for R_ in (5,):
        TPp=SLP*R_
        T=run(2,0,0,25,True,True,40,False,10,0,0,0,True,4,8,0.5,TPp,1/R_,500)
        for k,a,b in P[:2]+P[3:]:
            dd=days(T,a,b); print(k, rep(T,a,b), "| days over -500:",sum(v<-560 for v in dd.values()),"of",len(dd))
