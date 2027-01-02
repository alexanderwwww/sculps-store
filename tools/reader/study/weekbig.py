# Alex: "find when the big weekly moves happen this year, and the day - is it always Wednesday?"
# Nasdaq daily (futures day 18:00-16:00 NY). Per week: net move, range, which weekday had the biggest move,
# which weekday made the week's high and the week's low. 2026, with 2025 for comparison.
import sys, datetime as dt; sys.path.insert(0,'lib'); import bars, numpy as np
from collections import Counter
B=bars.load('nq','1m'); dd=B.ny_date
days,di=np.unique(dd,return_inverse=True); st=np.r_[0,np.flatnonzero(np.diff(di))+1]; en=np.r_[st[1:],len(dd)]
D=[]
for k,(a,b) in enumerate(zip(st,en)):
    if b-a<600: continue
    d=dt.date.fromisoformat(str(days[k])); D.append(dict(d=d,o=float(B.o[a]),c=float(B.c[b-1]),h=float(B.h[a:b].max()),l=float(B.l[a:b].min())))
WD=['Mon','Tue','Wed','Thu','Fri','Sat','Sun']
for yr in (2026,2025):
    weeks={}
    for x in D:
        if x['d'].year==yr: weeks.setdefault(x['d'].isocalendar()[1],[]).append(x)
    rows=[]
    for w,xs in sorted(weeks.items()):
        if len(xs)<4: continue
        o,c=xs[0]['o'],xs[-1]['c']; H=max(x['h'] for x in xs); L=min(x['l'] for x in xs)
        big=max(xs,key=lambda x:abs(x['c']-x['o'])); hd=max(xs,key=lambda x:x['h']); ld=min(xs,key=lambda x:x['l'])
        rows.append(dict(w=w,start=xs[0]['d'],net=c-o,rng=H-L,big=WD[big['d'].weekday()],bigmv=big['c']-big['o'],hi=WD[hd['d'].weekday()],lo=WD[ld['d'].weekday()]))
    rows.sort(key=lambda r:-abs(r['net']))
    print(f"\n===== {yr}: {len(rows)} weeks. Top 12 biggest weekly moves (net, Monday open to Friday close)")
    for r in rows[:12]:
        print(f"  week of {r['start']:%d %b}: {r['net']:+6.0f} pts (range {r['rng']:.0f}) | biggest day {r['big']} {r['bigmv']:+.0f} | week high on {r['hi']}, low on {r['lo']}")
    top=rows[:max(1,len(rows)//3)]
    for lab,X in (("ALL weeks",rows),("BIG weeks (top third)",top)):
        cb=Counter(r['big'] for r in X); ch=Counter(r['hi'] for r in X); cl=Counter(r['lo'] for r in X)
        print(f"  {lab} ({len(X)}): biggest day: "+"  ".join(f"{d} {100*cb[d]/len(X):.0f}%" for d in WD[:5]))
        print(f"  {' '*len(lab)}       week HIGH made on: "+"  ".join(f"{d} {100*ch[d]/len(X):.0f}%" for d in WD[:5]))
        print(f"  {' '*len(lab)}       week LOW made on:  "+"  ".join(f"{d} {100*cl[d]/len(X):.0f}%" for d in WD[:5]))
    # average absolute daily move by weekday
    m={d:[] for d in WD[:5]}
    for x in D:
        if x['d'].year==yr and x['d'].weekday()<5: m[WD[x['d'].weekday()]].append(abs(x['c']-x['o']))
    print("  average daily move: "+"  ".join(f"{d} {np.mean(v):.0f}pts" for d,v in m.items()))
