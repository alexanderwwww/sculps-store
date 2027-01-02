# Alex 12 Dec: 10 micro. The short-term legs take turns (22 Jun short wins, 25 Jun the reverse long, then short to 29-30 Jun).
# After every trade the next one is the OTHER side, entered only on a validation: a 30-min close that breaks the
# high (long) or low (short) of the last N bars. Exit at take profit, the -$2,000 burn, or after 5 trading days. No stop.
exec(open('daily.py').read().split('if __name__')[0])
MIC=10; PT=10*MIC; COST=5.1*MIC; BURN=-2000
def run(TP,N,START):
    T=[]; i=next(j for j,r in enumerate(R) if tday(r[0])==days[30]); side=None
    while i<len(R)-2:
        if side is None:
            tr,pos=daily_view(tday(R[i][0])); side=tr or 1
        # wait for validation
        while i<len(R)-1:
            hi=max(r[2] for r in R[i-N:i]); lo=min(r[3] for r in R[i-N:i])
            if (side>0 and R[i][4]>hi) or (side<0 and R[i][4]<lo): break
            i+=1
        if i>=len(R)-1: break
        a=i+1; en=R[a][1]; tp=en+side*TP; lim=a; dd=tday(R[a][0]); k0=days.index(dd)
        endday=days[min(k0+5,len(days)-1)]; burned=False; ex=None
        for j in range(a,len(R)):
            if tday(R[j][0])>=endday: ex=R[j][1]; break
            adv=(R[j][3]-en) if side>0 else (en-R[j][2])
            if adv*PT<=BURN: ex=en+side*BURN/PT; burned=True; break
            if (side>0 and R[j][2]>=tp) or (side<0 and R[j][3]<=tp): ex=tp; break
        if ex is None: break
        T.append((dd,side,en,ex,R[a][0],R[j][0]+1800,side*(ex-en)*PT-COST,burned))
        side=-side; i=j+1
    return T
if __name__=="__main__":
  for N in (8,16,24,48):
    for TP in (20,40):
        T=run(TP,N,0); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[6] for x in t):+,.0f} {len(t)}tr win {100*sum(x[6]>0 for x in t)/max(1,len(t)):.0f}% burns {sum(x[7] for x in t)}")
        print(f"break of last {N} bars ({N/2:.0f}h) TP{TP}: "+" || ".join(row),flush=True)
