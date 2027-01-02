# Alex 12 Dec: 30-min is gone, play the 4-hour chart. Turn pattern: gold takes the previous 5-day high (top) / low (bottom),
# then the 4-hour candles change character -> reverse. Hold to the opposite signal. 20 micro, no stop.
exec(open('daily.py').read().split('if __name__')[0])
MIC=20; PTv=10*MIC; COSTv=5.1*MIC
dk={d:k for k,d in enumerate(days)}
# 4-hour bars aligned to the 18:00 NY day start: 18,22,02,06,10,14
B=[]
for t,o,h,l,c in R:
    x=nyd(t); slot=((x.hour-18)%24)//4; key=(tday(t),slot)
    if B and B[-1][0]==key: b=B[-1]; b[3]=max(b[3],h); b[4]=min(b[4],l); b[5]=c; b[6]=t
    else: B.append([key,t,o,h,l,c,t])
def run(N,WIN):
    T=[]; pos=0; en=0; tin=0; armH=armL=None
    for i in range(N+1,len(B)):
        (d,slot),t0,o,h,l,c,tc=B[i]; k=dk[d]
        if k<6: continue
        H5=max(x[1] for x in DO[k-5:k]); L5=min(x[2] for x in DO[k-5:k])
        if h>H5: armH=i
        if l<L5: armL=i
        sig=0
        if armH is not None and i-armH<=WIN and c<min(B[j][4] for j in range(i-N,i)) and pos!=-1: sig=-1; armH=None
        elif armL is not None and i-armL<=WIN and c>max(B[j][3] for j in range(i-N,i)) and pos!=1: sig=1; armL=None
        if sig:
            if pos: T.append((tday(tin),pos,en,c,tin,tc,pos*(c-en)*PTv-COSTv))
            pos=sig; en=c; tin=tc
    if pos: T.append((tday(tin),pos,en,B[-1][5],tin,B[-1][6],pos*(B[-1][5]-en)*PTv-COSTv))
    return T
if __name__=="__main__":
  for N in (1,2,3):
    for WIN in (3,6,12):
        T=run(N,WIN); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[6] for x in t):+,.0f} {len(t)}tr win {100*sum(x[6]>0 for x in t)/max(1,len(t)):.0f}% worst ${min([x[6] for x in t] or [0]):+,.0f}")
        print(f"4h CHoCH = close past last {N} 4h candles, within {WIN*4}h of the take: "+" || ".join(row),flush=True)
