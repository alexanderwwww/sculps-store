# Alex 12 Dec: don't trade instantly at Wednesday's close. Wait for Wednesday's direction to be validated on 3 charts:
# 4-hour, 1-hour and 30-minute. Enter only when all three agree, hold to next Wednesday's close. 20 micro, no stop.
exec(open('wed.py').read().rsplit('if __name__',1)[0])
C=[r[4] for r in R]
def tf_series(n):
    # for each 30-min bar i: close of the last COMPLETED n-bar candle, and its EMA20 (on that timeframe)
    last=[None]*len(R); ema=[None]*len(R); e=None; k=2/21; cur=None
    for i in range(len(R)):
        if (i+1)%n==0:
            c=C[i]; e=c if e is None else c*k+e*(1-k); cur=(c,e)
        last[i]=cur
    return last
T30,T1,T4=tf_series(1),tf_series(2),tf_series(8)
def side_tf(s_,i):
    if s_[i] is None: return 0
    c,e=s_[i]; return 1 if c>e else -1
def agree(i):
    a,b,c=side_tf(T30,i),side_tf(T1,i),side_tf(T4,i)
    return a if a==b==c and a!=0 else 0
bars={}
for i,r in enumerate(R): bars.setdefault(tday(r[0]),[]).append(i)
def run(MATCH,WAITDAYS=1,CHASE=None):
    T=[]
    for a,b in zip(wedk,wedk[1:]):
        if a<6: continue
        wc=1 if DO[a][3]>DO[a][0] else -1
        # validation window: from Wednesday 08:00 NY (the NY session) through WAITDAYS more trading days
        cand=[i for d in days[a:a+1+WAITDAYS] for i in bars[d] if not (d==days[a] and nyd(R[i][0]).hour<8 and nyd(R[i][0]).hour>=18-24)]
        cand=[i for i in cand if R[i][0]>=R[bars[days[a]][0]][0]]
        entry=None
        for i in cand:
            if tday(R[i][0])==days[a] and nyd(R[i][0]).hour<8 and nyd(R[i][0]).hour<17: 
                if nyd(R[i][0]).hour<8: continue
            s=agree(i)
            if not s: continue
            if MATCH and s!=wc: continue
            if CHASE is not None and (DO[a][0]-DO[a-5][0])*s>CHASE: continue
            entry=(i,s); break
        if not entry: continue
        i,s=entry; en=C[i]; ex=DO[b][3]
        T.append((days[a],s,en,ex,R[i][0],s*(ex-en)*200-102))
    return T
if __name__=="__main__":
  for MATCH in (False,True):
    for WD in (0,1):
      for CH in (None,100):
        T=run(MATCH,WD,CH); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[5] for x in t):+,.0f} {len(t)}w win {100*sum(x[5]>0 for x in t)/max(1,len(t)):.0f}% worst ${min([x[5] for x in t] or [0]):+,.0f}")
        print(f"{'same side as Wed candle' if MATCH else 'any side'}, wait {'Wed only' if WD==0 else 'Wed+Thu'}, chase-skip {CH}: "+" || ".join(row),flush=True)
