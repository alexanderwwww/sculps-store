# Alex 12 Dec: Fib Wednesday, 1 micro, +15 micro every day that confirms. Build "pillows": bank profit without cutting the
# runners. Profit lock: once the open profit has reached START dollars, close everything if it falls back below KEEP x its peak.
# Optional loss cap on the whole position, optional "stop adding once the trade is MAXRUN points in profit".
exec(open('wedmanage.py').read().rsplit('if __name__',1)[0])
def run6(ADD,START,KEEP,CAP,MAXRUN):
    T=[]
    for a,b in zip(wedk,wedk[1:]):
        if a<30: continue
        s=1 if DO[a][3]>DO[a][0] else -1
        if not sure(a,s): continue
        en=DO[a][3]; lots=[(1,en)]; bought=1; peak=0; out=None
        for d in days[a+1:b+1]:
            for i in bars[d]:
                t,o,h,l,c=R[i]
                M=sum(m for m,_ in lots)
                best=h if s>0 else l; worst=l if s>0 else h
                pb=sum(m*10*s*(best-p) for m,p in lots); pw=sum(m*10*s*(worst-p) for m,p in lots)
                # conservative order inside a bar: check the bad side first
                if START and peak>=START and pw<=KEEP*peak:
                    lockp=KEEP*peak; avg=sum(m*p for m,p in lots)/M; out=avg+s*lockp/(10*M); break
                if CAP and pw<=-CAP:
                    avg=sum(m*p for m,p in lots)/M; out=avg-s*CAP/(10*M); break
                peak=max(peak,pb)
            if out is not None: break
            k=days.index(d)
            if k<b:
                c=DO[k][3]
                if s*(c-DO[k-1][3])>0 and s*(c-en)>0 and (MAXRUN is None or s*(c-en)<MAXRUN):
                    lots.append((ADD,c)); bought+=ADD
        ex=out if out is not None else DO[b][3]
        u=sum(m*10*s*(ex-p) for m,p in lots)-5.1*bought
        T.append((days[a],u))
    return T
if __name__=="__main__":
  res=[]
  for START in (None,2000,5000):
    for KEEP in ((0.5,0.7) if START else (None,)):
      for CAP in (None,2000):
        for MR in (None,150):
          T=run6(15,START,KEEP,CAP,MR); row=[]; tot=0; worst=0
          for nm,a_,b_ in P[:3]:
              t=[u for d,u in T if a_<=d<b_]; tot+=sum(t); worst=min(worst,min(t))
              row.append(f"{nm} ${sum(t):+,.0f} win {100*sum(u>0 for u in t)/max(1,len(t)):.0f}% worst ${min(t):+,.0f}")
          print(f"lock {START}/{KEEP} cap {CAP} stop-adding>{MR}: "+" || ".join(row),flush=True)
