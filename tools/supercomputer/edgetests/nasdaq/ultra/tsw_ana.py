import sys, json, statistics as st
from collections import defaultdict
R = [x for x in json.load(open(sys.argv[1])) if 's' in x]
flt = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
R = [x for x in R if all(x['p'].get(k) == v for k, v in flt.items())]
I = 'IS (tune here) Jul25-Jun26'
keys = sorted({k for x in R for k in x['p']})
for k in keys:
    agg = defaultdict(list)
    for x in R: agg[str(x['p'].get(k))].append(x['s'][I])
    if len(agg) > 1:
        print(f"{k:6}", ' | '.join(f"{v}: avg ${st.mean(s['profit'] for s in L):+,.0f} pos {100*sum(s['profit']>0 for s in L)/len(L):.0f}% n{len(L)}" for v, L in sorted(agg.items())))
rows = [x for x in R if x['s'][I]['trades'] >= 15 and all(x['s'][p]['profit'] > 0 for p in x['s'])]
print(len(R), 'configs', len(rows), 'positive in IS and both halves')
for x in sorted(rows, key=lambda x: -x['s'][I]['profit'] / max(1, x['s'][I]['maxdd']))[:int(sys.argv[3]) if len(sys.argv) > 3 else 15]:
    s = x['s'][I]
    print(f"  r/dd {s['profit']/max(1,s['maxdd']):5.2f} IS ${s['profit']:+,} ${s['per_week']}/wk {s['trades']}tr win {s['win%']}% dd ${s['maxdd']:,} wday ${s['worst_day']:,} A ${x['s']['Aug-Dec 2025']['profit']:+,} B ${x['s']['6 months before']['profit']:+,} {x['p']}")
