# Alex 12 Dec: Wednesday + Fibonacci rule, but manage the trade like a trader watching the market:
#  - hard cap: never lose more than $1,000 on a trade
#  - market check: on every 4-hour close, if gold closes past the previous 4-hour candle against us -> get out
#  - take profit: once in profit by START points, trail the stop TRAIL points behind the best 4-hour close
#  - otherwise out at next Wednesday's close
exec(open('wedfib.py').read().rsplit('if __name__',1)[0])
bars={}
for i,r in enumerate(R): bars.setdefault(tday(r[0]),[]).append(i)
def manage(i0,i1,s,en,MIC,CAP,CHECK4H,START,TRAIL):
    PTv=10*MIC; capp=CAP/PTv; best=en; trail=None
    for n,i in enumerate(range(i0+1,i1+1)):
        t,o,h,l,c=R[i]
        adverse=(en-l) if s>0 else (h-en)
        if adverse>=capp: return en-s*capp,'cap'
        if trail is not None and ((s>0 and l<=trail) or (s<0 and h>=trail)): return trail,'trail'
        if (n+1)%8==0:                                    # a 4-hour candle just closed
            c4=c; prev=R[i-8:i]; pl=min(x[3] for x in R[i-15:i-7]); ph=max(x[2] for x in R[i-15:i-7])
            if s>0: best=max(best,c4)
            else:   best=min(best,c4)
            if START is not None and s*(best-en)>=START:
                nt=best-s*TRAIL; trail=nt if trail is None else (max(trail,nt) if s>0 else min(trail,nt))
            if CHECK4H and ((s>0 and c4<pl) or (s<0 and c4>ph)): return c4,'4h'
    return R[i1][4],'wed'
def run2(MIC,CAP,CHECK4H,START,TRAIL):
    T=[]
    for a,b in zip(wedk,wedk[1:]):
        if a<30: continue
        s=1 if DO[a][3]>DO[a][0] else -1
        if not sure(a,s): continue
        i0=bars[days[a]][-1]; i1=bars[days[b]][-1]; en=R[i0][4]
        ex,how=manage(i0,i1,s,en,MIC,CAP,CHECK4H,START,TRAIL)
        T.append((days[a],s,en,ex,s*(ex-en)*10*MIC-5.1*MIC,how))
    return T
if __name__=="__main__":
  for MIC in (3,5,10,20):
    for CHECK in (False,True):
      for START,TRAIL in ((None,None),(40,30),(60,40)):
        T=run2(MIC,1000,CHECK,START,TRAIL); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[4] for x in t):+,.0f} win {100*sum(x[4]>0 for x in t)/max(1,len(t)):.0f}% worst ${min([x[4] for x in t] or [0]):+,.0f}")
        print(f"{MIC:2} micro, cap $1,000 ({1000/(10*MIC):.0f} pts), 4h check {CHECK}, trail {START}/{TRAIL}: "+" || ".join(row),flush=True)
