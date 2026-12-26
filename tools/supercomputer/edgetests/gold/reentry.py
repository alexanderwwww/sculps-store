# Alex 12 Dec: the 90% system (every 2 days at 04:00 NY, side = 1-day trend, no chasing a 60+ pt 2-day run, take profit only)
# at 3 micro, with a $200 loss limit per trade: out at -$200, wait 6 hours, read the trend again and re-enter if still valid.
exec(open('daily.py').read().split('if __name__')[0])
from collections import defaultdict
PT=30; COST=15.3
def run(TP,LIM=200,WAIT=12,CH=60):
    idx=st[1::2]; T=[]
    for k in range(1,len(idx)-1):
        a,b=idx[k],idx[k+1]; d=tday(R[a][0]); kk=days.index(d)
        if kk<30: continue
        i=a
        while i<b:
            dd=tday(R[i][0]); k2=days.index(dd)
            s,pos=daily_view(dd)
            if not s or s*(DO[k2-1][3]-DO[k2-3][3])>CH: break
            en=R[i][1]; tp=en+s*TP; sl=en-s*LIM/PT; ex=R[b][1]; j=b; hit=None
            for j in range(i,b):
                if (s>0 and R[j][3]<=sl) or (s<0 and R[j][2]>=sl): ex=sl; hit='cut'; break
                if (s>0 and R[j][2]>=tp) or (s<0 and R[j][3]<=tp): ex=tp; hit='tp'; break
            T.append((d,tday(R[j][0]),s,en,ex,s*(ex-en)*PT-COST,hit))
            if hit!='cut': break
            i=j+1+WAIT
    return T
if __name__=="__main__":
  for TP in (20,30,40):
    for LIM in (200,):
        T=run(TP,LIM); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]; dd=defaultdict(float)
            for x in t: dd[x[1]]+=x[5]
            run_=0; low=0
            for x in t: run_+=x[5]; low=min(low,run_)
            row.append(f"{nm} ${sum(x[5] for x in t):+,.0f} {len(t)}tr win {100*sum(x[5]>0 for x in t)/max(1,len(t)):.0f}% worst day ${min(dd.values() or [0]):+,.0f} lowest point ${low:+,.0f}")
        print(f"TP{TP} cut -$200, wait 6h: "+" || ".join(row),flush=True)
