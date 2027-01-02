# The TURN of the week = the extreme against the week's direction (top of a down week, bottom of an up week). Which day?
exec(open('weekbig.py').read().split("WD=['Mon'")[0])
WD=['Mon','Tue','Wed','Thu','Fri']
from collections import Counter
for yr in (2026,2025):
    weeks={}
    for x in D:
        if x['d'].year==yr: weeks.setdefault(x['d'].isocalendar()[1],[]).append(x)
    R=[]
    for xs in weeks.values():
        if len(xs)<4: continue
        net=xs[-1]['c']-xs[0]['o']
        t=max(xs,key=lambda x:x['h']) if net<0 else min(xs,key=lambda x:x['l'])
        R.append((abs(net),WD[t['d'].weekday()]))
    R.sort(reverse=True)
    for lab,X in (("all weeks",R),("big weeks (top third)",R[:len(R)//3])):
        cn=Counter(w for _,w in X); print(f"{yr} {lab:22s} turn of the week on: "+"  ".join(f"{d} {100*cn[d]/len(X):.0f}%" for d in WD)+f"  (n{len(X)})")
