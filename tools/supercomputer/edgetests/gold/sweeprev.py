# Pattern found in the 100+ pt turns (Alex 12 Dec): 13 of 15 turns in the last 6 months first TOOK the previous 5-day
# high (tops) or low (bottoms), mostly in the NY afternoon or Asia, then reversed. Rule: when price takes the 5-day high,
# wait for a 30-min change of character (close below the low of the last N bars) -> SHORT; mirror at the 5-day low -> LONG.
# Hold until the opposite signal, then flip. No stop. 20 micro.
exec(open('daily.py').read().split('if __name__')[0])
from collections import defaultdict
MIC=20; PTv=10*MIC; COSTv=5.1*MIC
dk={d:k for k,d in enumerate(days)}
def run(N,WIN,SESS):
    T=[]; pos=0; en=0; tin=0; armH=None; armL=None
    for i in range(48,len(R)):
        t,o,h,l,c=R[i]; d=tday(t); k=dk[d]
        if k<6: continue
        H5=max(x[1] for x in DO[k-5:k]); L5=min(x[2] for x in DO[k-5:k])
        hr=nyd(t).hour; insess= SESS=='all' or (hr>=12 and hr<17) or hr>=18 or hr<2
        if h>H5 and insess: armH=(i,h)
        if l<L5 and insess: armL=(i,l)
        sig=0
        if armH and i-armH[0]<=WIN and c<min(R[j][3] for j in range(i-N,i)) and pos!=-1: sig=-1; armH=None
        elif armL and i-armL[0]<=WIN and c>max(R[j][2] for j in range(i-N,i)) and pos!=1: sig=1; armL=None
        if sig:
            if pos: T.append((tday(tin),pos,en,c,tin,t,pos*(c-en)*PTv-COSTv))
            pos=sig; en=c; tin=t
    return T
if __name__=="__main__":
  for SESS in ('all','ny_pm+asia'):
    for N in (4,8,12):
      for WIN in (24,48):
        T=run(N,WIN,SESS); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[6] for x in t):+,.0f} {len(t)}tr win {100*sum(x[6]>0 for x in t)/max(1,len(t)):.0f}% worst ${min([x[6] for x in t] or [0]):+,.0f}")
        print(f"{SESS:10} CHoCH {N/2:.0f}h within {WIN/2:.0f}h: "+" || ".join(row),flush=True)
