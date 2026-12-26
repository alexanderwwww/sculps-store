exec(open('daily.py').read().split('if __name__')[0])
import datetime as dt, json
PT=150; COST=76.5
wk={}
for i,r in enumerate(R):
    d=tday(r[0]); k=d-dt.timedelta(days=d.weekday()); t=nyd(r[0])
    w=wk.setdefault(k,{'a':None,'b':None})
    if w['a'] is None and t.strftime('%H:%M')=="04:00": w['a']=i
    w['b']=i
ks=[k for k in sorted(wk) if wk[k]['a'] is not None]
def run(MODE,TP):
    T=[]
    for n in range(2,len(ks)):
        k=ks[n]; a,b=wk[k]['a'],wk[k]['b']; pw=wk[ks[n-1]]
        d=tday(R[a][0])
        if days.index(d)<30: continue
        tr,pos=daily_view(d)
        lw=1 if R[pw['b']][4]>R[pw['a']][1] else -1
        s={'daily':tr,'follow_week':lw,'reverse_week':-lw}[MODE]
        if s==0: continue
        en=R[a][1]; ex=R[b][4]; tout=R[b][0]
        if TP:
            tp=en+s*TP
            for j in range(a,b+1):
                if (s>0 and R[j][2]>=tp) or (s<0 and R[j][3]<=tp): ex=tp; tout=R[j][0]+1800; break
        T.append((d,s,en,ex,R[a][0],tout,s*(ex-en)*PT-COST))
    return T
if __name__=="__main__":
  for MODE in ('daily','follow_week','reverse_week'):
    for TP in (20,40,80,None):
        T=run(MODE,TP); row=[]
        for nm,a_,b_ in P[:3]:
            t=[x for x in T if a_<=x[0]<b_]
            row.append(f"{nm} ${sum(x[6] for x in t):+,.0f} {len(t)}w win {100*sum(x[6]>0 for x in t)/max(1,len(t)):.0f}% worst ${min([x[6] for x in t] or [0]):+,.0f}")
        print(f"{MODE:12} TP{TP}: "+" || ".join(row))
