# Alex: "trade the whole 2026. Watch the first week, then enter and ride the whole move, stay one week, exit Monday or Wednesday.
# 1 micro and 15 micro." Live rules only (direction known at entry). Daily = futures day (closes 16:00 NY = 23:00 Athens).
# Entry at a day's close, exit at a later day's close. MNQ $2/pt/micro, cost 0.5 pt. No stop (as asked); worst trade shown.
exec(open('weekbig.py').read().split("WD=['Mon'")[0])
X=[x for x in D if x['d'].year==2026]
wk=lambda x:x['d'].isocalendar()[1]
first=wk(X[0])
def find(after_i,wd):
    for j in range(after_i+1,len(X)):
        if X[j]['d'].weekday()==wd: return j
    return None
def sim(entry_wd,dirfn,exit_wd,label):
    T=[]
    for i,x in enumerate(X):
        if x['d'].weekday()!=entry_wd or wk(x)==first: continue
        d=dirfn(i)
        if d==0: continue
        j=find(i+(1 if exit_wd>entry_wd else 0),exit_wd) if True else None
        # exit at the next exit weekday that is at least ~one week later when same weekday, else the next one
        j=None
        for k in range(i+1,len(X)):
            if X[k]['d'].weekday()==exit_wd and (X[k]['d']-x['d']).days>=(7 if exit_wd==entry_wd else 3): j=k; break
        if j is None: continue
        T.append((x['d'],d,d*(X[j]['c']-x['c'])-0.5))
    P=np.array([t[2] for t in T]); eq=np.cumsum(P); dd_=(eq-np.maximum.accumulate(eq)).min()
    print(f"{label:72s} {len(P):3d} trades | win {100*(P>0).mean():3.0f}% | 1 micro ${2*P.sum():+8,.0f} | 15 micro ${30*P.sum():+10,.0f} | worst trade ${30*P.min():+9,.0f} (15) | worst drawdown ${30*dd_:+10,.0f} (15)")
    return T
idx=lambda i,wd: next((k for k in range(i,-1,-1) if X[k]['d'].weekday()==wd and wk(X[k])==wk(X[i])),None)
def week_so_far(i):           # Monday open -> entry close
    m=idx(i,0); return 0 if m is None else np.sign(X[i]['c']-X[m]['o'])
def day_dir(i): return np.sign(X[i]['c']-X[i]['o'])
def last_week(i):             # previous week's direction
    w=wk(X[i])-1; xs=[x for x in X if wk(x)==w]
    return 0 if len(xs)<3 else np.sign(xs[-1]['c']-xs[0]['o'])
def wed_turn(i):              # Wednesday reversal: if Wed moved against Mon-Tue, go with Wed; else continue week
    m=idx(i,0); t=idx(i,1)
    if m is None or t is None: return 0
    pre=np.sign(X[t]['c']-X[m]['o']); w=day_dir(i)
    return w if w!=pre else pre
print("ENTER WEDNESDAY CLOSE (the turn day), exit next MONDAY close / next WEDNESDAY close:")
for nm,f in (("with Wednesday's candle",day_dir),("with the week so far (Mon open -> Wed close)",week_so_far),("Wednesday turn rule (Wed reversal wins, else keep the week)",wed_turn)):
    sim(2,f,0,f"  Wed in -> next Mon out | {nm}")
    sim(2,f,2,f"  Wed in -> next Wed out | {nm}")
print("ENTER MONDAY CLOSE, exit WEDNESDAY / next MONDAY:")
for nm,f in (("with Monday's candle",day_dir),("with last week's direction",last_week)):
    sim(0,f,2,f"  Mon in -> Wed out | {nm}")
    sim(0,f,0,f"  Mon in -> next Mon out | {nm}")
print("REFERENCE: always long Wed close -> next Wed close")
sim(2,lambda i:1,2,"  always long")
print("\nTHE TURN TRADE: at Wednesday close go AGAINST the week so far (Mon open -> Wed close):")
fade=lambda i:-week_so_far(i)
T1=sim(2,fade,0,"  Wed in -> next Mon out | against the week so far")
T2=sim(2,fade,2,"  Wed in -> next Wed out | against the week so far")
T3=sim(2,fade,4,"  Wed in -> Fri out (same week) | against the week so far")
print("  by month (Wed in -> next Mon out), 1 micro:")
from collections import defaultdict
m=defaultdict(float)
for d,_,p in T1: m[d.month]+=2*p
print("   "+"  ".join(f"{dt.date(2026,k,1):%b} ${v:+,.0f}" for k,v in sorted(m.items())))
