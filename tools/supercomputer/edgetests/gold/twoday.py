# Alex 12 Dec 21:3x: 3 micro. Hold 2 days, get out no matter what. Then take the reverse. If it is still too strong
# (the trend has not turned), wait up to 12 hours for validation (a 30-min close through the last swing the other way).
import json,datetime as dt,sys
from zoneinfo import ZoneInfo
from collections import defaultdict
NY=ZoneInfo('America/New_York'); MIC=3; PT=10*MIC; COST=5.1*MIC
R=[]
for t,o,h,l,c in json.load(open('c.json')):
    R.append((t//1000 if t>1e11 else t,o,h,l,c))
def nyd(t): return dt.datetime.fromtimestamp(t,NY)
def tday(t): return (nyd(t)+dt.timedelta(hours=6)).date()
HOLD=96   # 2 trading days of 30-min bars
def swing_break(i,s,n=2,look=24):
    # did bar i close past the last confirmed n-bar swing on side s (s>0: above last swing high)
    for j in range(i-n-1,max(n,i-look),-1):
        if s>0 and all(R[j][2]>R[k][2] for k in range(j-n,j+n+1) if k!=j): return R[i][4]>R[j][2]
        if s<0 and all(R[j][3]<R[k][3] for k in range(j-n,j+n+1) if k!=j): return R[i][4]<R[j][3]
    return False
def run(start=96,WAIT=24,MODE="wait",STRONG=0):
    T=[]; i=start
    s=1 if R[i][4]-R[i-HOLD][4]>0 else -1        # first trade: with the last 2 days
    while i+HOLD<len(R):
        en=R[i][4]; j=i+HOLD; ex=R[j][4]; T.append((tday(R[i][0]),s,en,ex,R[i][0],R[j][0]))
        new=-s; k=j
        if MODE=="wait":
            strong = (R[j][4]-R[j-8][4])*s > STRONG     # still running our way in the last 4 hours = too strong to reverse
            if strong:
                k=None
                for q in range(j+1,min(len(R),j+WAIT+1)):
                    if swing_break(q,new): k=q; break
                if k is None: k=min(len(R)-1,j+WAIT)
        i=k; s=new
    return [(d,s,e,x,a,b,s*(x-e)*PT-COST) for d,s,e,x,a,b in T]
def rep(T,a,b):
    t=[x for x in T if a<=x[0]<b]
    if not t: return "none"
    return f"${sum(x[6] for x in t):+,.0f} | {len(t)} tr, win {100*sum(x[6]>0 for x in t)/len(t):.0f}% | worst trade ${min(x[6] for x in t):+,.0f}"
D=dt.date
P=[("last6",D(2026,6,12),D(2026,12,12)),("prev6",D(2025,12,12),D(2026,6,12)),("Jun-Dec25",D(2025,6,1),D(2025,12,12))]
if __name__=="__main__":
    for MODE in ("now","wait"):
      for STRONG in ((0,10) if MODE=="wait" else (0,)):
        res=[]
        for start in range(96,96+96,12):       # 8 different starting points, 6 hours apart
            T=run(start,24,MODE,STRONG); res.append(sum(x[6] for x in T if x[0]>=D(2026,6,12)))
        T=run(96,24,MODE,STRONG)
        print(f"{MODE} strong>{STRONG}: last 6 mo over 8 start times: min ${min(res):+,.0f} max ${max(res):+,.0f} | start 0: "+" || ".join(f"{k} {rep(T,a,b)}" for k,a,b in P))
