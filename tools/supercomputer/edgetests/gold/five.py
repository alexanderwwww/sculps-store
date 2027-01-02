# Alex 12 Dec: trade every 5 days; before entering read the 1-day chart fully and only trade on clear validations;
# 15 micro, no stop, take profit only; a wallet burns at -$2,000 open loss (counted as -2000 and the trade ends).
exec(open('daily.py').read().split('if __name__')[0])
import json
PT=150; COST=76.5; BURN=-2000
def sma(k,n): return sum(x[3] for x in DO[k-n:k])/n
def valid(k,LEVEL):
    d=days[k]; tr,pos=daily_view(d)
    if tr==0: return 0
    s=tr; c1,c2,c3=DO[k-1][3],DO[k-2][3],DO[k-3][3]
    ok=True
    if LEVEL>=1: ok&= s*(c1-sma(k,10))>0 and s*(sma(k,10)-sma(k,20))>0          # price and averages lined up with the trend
    if LEVEL>=2: ok&= s*(c1-DO[k-1][0])>0                                         # yesterday's daily candle closed our way
    if LEVEL>=3: ok&= (pos<0.85 if s>0 else pos>0.15) and s*(c1-c3)<60             # not chasing the top/bottom of the range
    if LEVEL>=4: ok&= (DO[k-1][2]>DO[k-2][2] if s>0 else DO[k-1][1]<DO[k-2][1])   # yesterday made a higher low / lower high
    return s if ok else 0
def run(TP,LEVEL,BLOCK=5):
    T=[]; k=30
    while k<len(days)-1:
        end=min(k+BLOCK,len(days)-1); entered=False
        for kk in range(k,end):
            s=valid(kk,LEVEL)
            if not s: continue
            a=next((i for i in st if tday(R[i][0])==days[kk]),None)
            if a is None: continue
            last=max(i for i,r in enumerate(R) if tday(r[0])==days[end-1]) if end-1>=kk else a
            en=R[a][1]; ex=R[last][4]; tout=R[last][0]; burned=False
            tp=en+s*TP
            for j in range(a,last+1):
                if s*(( R[j][3] if s>0 else R[j][2])-en)*PT<=BURN-0 : ex=en+BURN/PT/s; tout=R[j][0]+1800; burned=True; break
                if (s>0 and R[j][2]>=tp) or (s<0 and R[j][3]<=tp): ex=tp; tout=R[j][0]+1800; break
            u=s*(ex-en)*PT-COST
            T.append((days[kk],s,en,ex,R[a][0],tout,u,burned)); entered=True; break
        k=end
    return T
if __name__=="__main__":
  for LEVEL in (0,1,2,3,4):
    for TP in (20,40,60):
        T=run(TP,LEVEL); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[6] for x in t):+,.0f} {len(t)}tr win {100*sum(x[6]>0 for x in t)/max(1,len(t)):.0f}% burns {sum(x[7] for x in t)}")
        print(f"checks{LEVEL} TP{TP}: "+" || ".join(row),flush=True)
