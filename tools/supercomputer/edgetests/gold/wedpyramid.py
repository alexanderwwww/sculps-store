# Alex 12 Dec: start 1 micro at Wednesday's close, watch; then every day that confirms the direction, add more in that
# direction, until the trade is closed with the profit. Daily check at each day's close (17:00 NY).
exec(open('wedmanage.py').read().rsplit('if __name__',1)[0])
def run4(FILTER,ADD,MAXM,EXIT,CONF):
    T=[]
    for a,b in zip(wedk,wedk[1:]):
        if a<30: continue
        s=1 if DO[a][3]>DO[a][0] else -1
        if FILTER and not sure(a,s): continue
        en=DO[a][3]; lots=[(1,en)]; cost=5.1; ex=None
        for k in range(a+1,b+1):
            c=DO[k][3]; o=DO[k][0]
            M=sum(m for m,_ in lots)
            day_ok=s*(c-DO[k-1][3])>0                       # today closed our way
            in_profit=s*(c-en)>0
            if EXIT=='dayturn' and M>1 and not day_ok:      # we were scaled in and today turned against us: take the profit, out
                ex=c; break
            if k<b and (day_ok if CONF=='day' else in_profit) and in_profit and M<MAXM:
                add=min(ADD,MAXM-M); lots.append((add,c)); cost+=5.1*add
        if ex is None: ex=DO[b][3]
        u=sum(m*10*s*(ex-p) for m,p in lots)-cost
        T.append((days[a],u,max(sum(m for m,_ in lots),1)))
    return T
if __name__=="__main__":
  for FILTER in (True,False):
    for ADD,MAXM in ((15,16),(15,61),(5,15),(14,15)):
      for EXIT in ('wed','dayturn'):
        T=run4(FILTER,ADD,MAXM,EXIT,'day'); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[1] for x in t):+,.0f} {len(t)}w win {100*sum(x[1]>0 for x in t)/max(1,len(t)):.0f}% worst ${min([x[1] for x in t] or [0]):+,.0f} max size {max([x[2] for x in t] or [0])}")
        print(f"{'Fib' if FILTER else 'all'} add {ADD}/day up to {MAXM} micro, exit {EXIT}: "+" || ".join(row),flush=True)
