# Alex 12 Dec 21:44: before every entry look at the 1-day chart and its ranges (lower highs since Sep, liquidity on old highs/lows).
# Daily bars = trading days 18:00 -> 17:00 NY. Filters tested on the 04:00 2-day take-profit system (3 micro, no stop).
import json,datetime as dt
from zoneinfo import ZoneInfo
from collections import OrderedDict
NY=ZoneInfo('America/New_York'); PT=30; COST=15.3
R=[(t//1000 if t>1e11 else t,o,h,l,c) for t,o,h,l,c in json.load(open('c.json'))]
nyd=lambda t: dt.datetime.fromtimestamp(t,NY)
tday=lambda t:(nyd(t)+dt.timedelta(hours=6)).date()
Dd=OrderedDict()
for t,o,h,l,c in R:
    d=tday(t)
    if d not in Dd: Dd[d]=[o,h,l,c]
    else: x=Dd[d]; x[1]=max(x[1],h); x[2]=min(x[2],l); x[3]=c
days=list(Dd); DO=[Dd[d] for d in days]
def daily_view(d):
    """trend from daily swings (2-day fractals) and where price sits in the 20-day range, using days BEFORE d"""
    k=days.index(d); H=[x[1] for x in DO[:k]]; L=[x[2] for x in DO[:k]]
    sh=[i for i in range(2,len(H)-2) if H[i]==max(H[i-2:i+3])]; sl=[i for i in range(2,len(L)-2) if L[i]==min(L[i-2:i+3])]
    tr=0
    if len(sh)>=2 and len(sl)>=2:
        if H[sh[-1]]<H[sh[-2]] and L[sl[-1]]<L[sl[-2]]: tr=-1
        elif H[sh[-1]]>H[sh[-2]] and L[sl[-1]]>L[sl[-2]]: tr=1
    hi=max(H[-20:]); lo=min(L[-20:]); pos=(DO[k-1][3]-lo)/(hi-lo) if hi>lo else .5
    return tr,pos
st=[i for i,r in enumerate(R) if nyd(r[0]).strftime('%H:%M')=="04:00"]
D=dt.date
P=[("last6",D(2026,6,12),D(2026,12,12)),("prev6",D(2025,12,12),D(2026,6,12)),("Jun-Dec25",D(2025,8,1),D(2025,12,12)),("lastmonth",D(2026,11,11),D(2026,12,12))]
def run(TP,MODE):
    idx=st[1::2]; T=[]
    for k in range(1,len(idx)-1):
        a,b,p=idx[k],idx[k+1],idx[k-1]
        d=tday(R[a][0])
        if days.index(d)<30: continue
        s=1 if R[a][1]-R[p][1]>0 else -1
        tr,pos=daily_view(d)
        if MODE=="trend":           # side = daily trend; no trade when the daily chart has no trend
            if tr==0: continue
            s=tr
        elif MODE=="agree":         # 2-day side only when the daily trend agrees
            if tr!=s: continue
        elif MODE=="range":         # top of the 20-day range: shorts only; bottom: longs only; middle: 2-day side
            if pos>0.7: s=-1
            elif pos<0.3: s=1
        elif MODE=="trend+range":   # with the daily trend, entered from the right end of the range
            if tr==0 or (tr<0 and pos<0.3) or (tr>0 and pos>0.7): continue
            s=tr
        en=R[a][1]; ex=R[b][1]; tout=R[b][0]
        if TP:
            tp=en+s*TP
            for j in range(a,b):
                if (s>0 and R[j][2]>=tp) or (s<0 and R[j][3]<=tp): ex=tp; tout=R[j][0]+1800; break
        T.append((d,s,en,ex,R[a][0],tout,s*(ex-en)*PT-COST))
    return T
if __name__=="__main__":
    for MODE in ("none","trend","agree","range","trend+range"):
      for TP in (20,40,80):
        T=run(TP,MODE); row=[]
        for n,a_,b_ in P:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{n} ${sum(x[6] for x in t):+,.0f} {len(t)}tr win {100*sum(x[6]>0 for x in t)/max(1,len(t)):.0f}%")
        t6=[x for x in T if P[0][1]<=x[0]<P[0][2]]
        print(f"{MODE:11} TP{TP:3}: "+" || ".join(row)+f" | worst 6mo ${min(x[6] for x in t6):+,.0f}")
