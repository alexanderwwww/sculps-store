# Alex 12 Dec: Wednesday rule + Fibonacci over the last month. Trade the same way (side = Wednesday's candle, at its close).
# When the Fibonacci picture says unsure -> wait and judge again at Thursday's close; still unsure -> no trade.
# Take profit at a logical Fibonacci level, otherwise out at next Wednesday's close. 20 micro, no stop.
exec(open('wed.py').read().rsplit('if __name__',1)[0])
LV=[-0.618,-0.272,0,0.236,0.382,0.5,0.618,0.786,1,1.272,1.618]
def fib(k,N=22):
    seg=range(k-N,k+1); hk=max(seg,key=lambda j:DO[j][1]); lk=min(seg,key=lambda j:DO[j][2])
    H=DO[hk][1]; L=DO[lk][2]; up=lk<hk              # up-swing if the month's low came before its high
    return H,L,up
def sure(k,s):
    H,L,up=fib(k); c=DO[k][3]; pos=(c-L)/(H-L)       # 0 = month low, 1 = month high
    if up:   # up-swing: retracement measured down from the high
        if s>0: return 0.382<=pos<=0.95               # pullback held above the 0.618 retracement, not buying the very top
        else:   return pos<0.214                      # short only once the up-swing broke past the 0.786 retracement
    else:
        if s<0: return 0.05<=pos<=0.618
        else:   return pos>0.786
def tp_price(k,s,en,MODE,MIN=30):
    H,L,up=fib(k); R_=H-L
    lv=[L+x*R_ for x in LV]
    if MODE=='next': c=[p for p in lv if s*(p-en)>=MIN]; return (min(c) if s>0 else max(c)) if c else None
    if MODE=='second':
        c=sorted([p for p in lv if s*(p-en)>=MIN],key=lambda p:s*(p-en)); return c[1] if len(c)>1 else (c[0] if c else None)
    if MODE=='swingend': return H if s>0 and H-en>=MIN else (L if s<0 and en-L>=MIN else None)
    return None
def run(TPMODE,WAIT=True,CHASE=None):
    T=[]
    for a,b in zip(wedk,wedk[1:]):
        if a<30: continue
        k=a; s=1 if DO[a][3]>DO[a][0] else -1
        if CHASE is not None and (DO[a][0]-DO[a-5][0])*s>CHASE: continue
        if not sure(k,s):
            if not WAIT: continue
            k=a+1                                        # wait: judge again at Thursday's close
            if k>=b: continue
            s=1 if DO[k][3]>DO[a][0] else -1             # Wednesday+Thursday direction
            if not sure(k,s): continue
        en=DO[k][3]; tp=tp_price(k,s,en,TPMODE); ex=DO[b][3]; how='wed'
        if tp is not None:
            for j in range(k+1,b+1):
                if (s>0 and DO[j][1]>=tp) or (s<0 and DO[j][2]<=tp): ex=tp; how='tp'; break
        T.append((days[a],days[k],s,en,ex,s*(ex-en)*200-102,how))
    return T
if __name__=="__main__":
  for WAIT in (False,True):
    for TPM in (None,'next','second','swingend'):
      for CH in (None,100):
        T=run(TPM,WAIT,CH); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[5] for x in t):+,.0f} {len(t)}w win {100*sum(x[5]>0 for x in t)/max(1,len(t)):.0f}% worst ${min([x[5] for x in t] or [0]):+,.0f}")
        print(f"{'wait to Thu if unsure' if WAIT else 'skip if unsure'} TP={TPM} chase-skip {CH}: "+" || ".join(row),flush=True)
