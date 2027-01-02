# choch.py + Alex's no-chase rule: a break made by a spike candle (body > SP points) is not followed.
# Instead, if the next candle closes back the other way (red after an up-spike, green after a down-spike), trade the reversal (the sweep).
exec(open('choch.py').read().split('if __name__')[0])
def run(n=1,buf=0.0,minsw=0.0,SP=25.0,sweep=True):
    sh=sl=None; pos=0; en=et=0; T=[]; hi=[r[2] for r in R]; lo=[r[3] for r in R]; spike=None
    def flip(new,c,t):
        nonlocal pos,en,et
        if pos: T.append((tday(et),pos,en,c,et,t))
        pos=new; en=c; et=t
    for i in range(len(R)):
        t,o,h,l,c=R[i]; j=i-n
        if j>=n:
            if all(hi[j]>hi[k] for k in range(j-n,j+n+1) if k!=j) and (sl is None or hi[j]-sl[1]>=minsw): sh=(j,hi[j])
            if all(lo[j]<lo[k] for k in range(j-n,j+n+1) if k!=j) and (sh is None or sh[1]-lo[j]>=minsw): sl=(j,lo[j])
        d=nyd(t)
        if pos and d.weekday()==4 and d.hour==16 and d.minute==30:
            T.append((tday(et),pos,en,c,et,t)); pos=0; spike=None; continue
        if d.weekday()==4 and d.hour>=16: continue
        body=c-o
        if spike and sweep:
            s,top=spike; spike=None
            if s>0 and body<0 and pos>=0: flip(-1,c,t); sh=None; continue
            if s<0 and body>0 and pos<=0: flip(1,c,t); sl=None; continue
        if sh and c>sh[1]+buf and pos<=0:
            if body>SP: spike=(1,h); sh=None; continue
            flip(1,c,t); sh=None
        elif sl and c<sl[1]-buf and pos>=0:
            if -body>SP: spike=(-1,l); sl=None; continue
            flip(-1,c,t); sl=None
    return [(d,s,e,x,a,b,s*(x-e)*PT-COST) for d,s,e,x,a,b in T]
if __name__=="__main__":
    for n in (1,2):
      for ms in (0,15):
        for SP in (15,25,40):
          for sw in (True,False):
            T=run(n,0,ms,SP,sw); t=[x for x in T if D(2026,12,9)<=x[0]<=D(2026,12,11)]
            print(f"n{n} min{ms} SP{SP} sweep{int(sw)} | 9-11Dec {sum(x[6] for x in t):+,.0f} || "+" || ".join(f"{k} {rep(T,a,b)}" for k,a,b in P),flush=True)
