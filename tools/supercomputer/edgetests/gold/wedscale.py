# Alex 12 Dec: enter 1 micro at Wednesday's close; after 2 days (Friday's close), if the trade is validated (in profit by
# MINP points), add 9 micro -> 10 micro total. Hold to next Wednesday's close. Optional: cut everything if the open loss
# reaches -$CAP.
exec(open('wedmanage.py').read().rsplit('if __name__',1)[0])
def run3(FILTER,MINP,CAP,ADDDAYS=2,BIG=10):
    T=[]
    for a,b in zip(wedk,wedk[1:]):
        if a<30: continue
        s=1 if DO[a][3]>DO[a][0] else -1
        if FILTER and not sure(a,s): continue
        i0=bars[days[a]][-1]; i1=bars[days[b]][-1]; en=R[i0][4]
        add_day=days[a+ADDDAYS] if a+ADDDAYS<b else None
        i_add=bars[add_day][-1] if add_day else None
        lots=[(1,en)]; added=False; cost=5.1; out=None
        for i in range(i0+1,i1+1):
            t,o,h,l,c=R[i]
            worst=l if s>0 else h
            pnl_w=sum(m*10*s*(worst-p) for m,p in lots)
            if CAP and pnl_w<=-CAP:
                # exit everything at the price where the total loss hits -CAP
                M=sum(m for m,_ in lots); avg=sum(m*p for m,p in lots)/M
                out=avg-s*CAP/(10*M); break
            if i==i_add and not added and s*(c-en)>=MINP:
                lots.append((BIG-1,c)); cost+=5.1*(BIG-1); added=True
        M=sum(m for m,_ in lots); ex=out if out is not None else R[i1][4]
        u=sum(m*10*s*(ex-p) for m,p in lots)-cost
        T.append((days[a],u,added))
    return T
if __name__=="__main__":
  for FILTER in (False,True):
    for MINP in (0,20,40):
      for CAP in (None,1000):
        T=run3(FILTER,MINP,CAP); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[1] for x in t):+,.0f} {len(t)}w added {sum(x[2] for x in t)} win {100*sum(x[1]>0 for x in t)/max(1,len(t)):.0f}% worst ${min([x[1] for x in t] or [0]):+,.0f}")
        print(f"{'Fib filter' if FILTER else 'every Wed'}, add 9 at Fri close if +{MINP} pts, cap {CAP}: "+" || ".join(row),flush=True)
