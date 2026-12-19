# Alex 12 Dec: Fib Wednesday, 1 micro at Wed close, +10 micro at every daily close that confirms (day our way + in profit).
# Take profits: at +60 pts close half the contracts, at +120 half of what is left, at +160 half again; rest out next Wed close.
exec(open('wedmanage.py').read().rsplit('if __name__',1)[0])
def run5(LEVELS,BASE,ADD=10):
    T=[]
    for a,b in zip(wedk,wedk[1:]):
        if a<30: continue
        s=1 if DO[a][3]>DO[a][0] else -1
        if not sure(a,s): continue
        en=DO[a][3]; lots=[[1.0,en]]; realized=0.0; contracts_bought=1; hit=set()
        for d in days[a+1:b+1]:
            for i in bars[d]:
                t,o,h,l,c=R[i]; best=h if s>0 else l
                M=sum(m for m,_ in lots)
                ref=en if BASE=='entry' else (sum(m*p for m,p in lots)/M if M>0 else en)
                for n,L in enumerate(LEVELS):
                    if n in hit or M<=1e-9: continue
                    lvl=ref+s*L
                    if s*(best-lvl)>=0:
                        hit.add(n); frac=0.5
                        for lt in lots:
                            q=lt[0]*frac; realized+=q*10*s*(lvl-lt[1]); lt[0]-=q
                        M=sum(m for m,_ in lots)
            k=days.index(d)
            if k<b:
                c=DO[k][3]
                if s*(c-DO[k-1][3])>0 and s*(c-en)>0:
                    lots.append([float(ADD),c]); contracts_bought+=ADD
        ex=DO[b][3]
        u=realized+sum(m*10*s*(ex-p) for m,p in lots)-5.1*contracts_bought
        T.append((days[a],u))
    return T
if __name__=="__main__":
  for BASE in ('entry','avg'):
    for LV in ((),(60,120,160)):
        T=run5(LV,BASE); row=[]
        for nm,a_,b_ in P[:3]:
            t=[u for d,u in T if a_<=d<b_]
            row.append(f"{nm} ${sum(t):+,.0f} win {100*sum(u>0 for u in t)/max(1,len(t)):.0f}% worst ${min(t):+,.0f} per week ${sum(t)/(26 if nm!='Jun-Dec25' else 19):+,.0f}")
        print(f"levels {LV or 'none'} from {BASE}: "+" || ".join(row),flush=True)
