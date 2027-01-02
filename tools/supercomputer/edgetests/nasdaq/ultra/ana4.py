import json, sys, statistics as st
from collections import defaultdict
R=[x for x in json.load(open(sys.argv[1])) if x['s']]
flt=json.loads(sys.argv[2]) if len(sys.argv)>2 else {}
R=[x for x in R if all(x['p'].get(k)==v for k,v in flt.items())]
# marginals
keys=sorted({k for x in R for k in x['p'] if k!='SETUP'})
for k in keys:
    agg=defaultdict(list)
    for x in R:
        if k in x['p'] and x['s']['n']>=40: agg[str(x['p'][k])].append(x['s'])
    if len(agg)>1: print(k, ' | '.join(f"{v}: sumR {st.mean(s['sumR'] for s in L):+.1f} avg {st.mean(s['avgR'] for s in L):+.3f} rec {st.mean(s['sumR']/max(1,s['ddR']) for s in L):+.2f} n{st.mean(s['n'] for s in L):.0f}" for v,L in sorted(agg.items())))
rows=[x for x in R if x['s']['n']>=60 and x['s']['A']>0 and x['s']['B']>0]
print(len(R), 'configs;', len(rows), 'with n>=60 and both halves positive;', sum(x['s']['sumR']>0 for x in R), 'IS-positive')
for x in sorted(rows, key=lambda x: -x['s']['sumR']/max(1,x['s']['ddR']))[:int(sys.argv[3]) if len(sys.argv)>3 else 25]:
    s=x['s']; p={k:v for k,v in x['p'].items() if k!='SETUP'}
    print(f"rec {s['sumR']/max(1,s['ddR']):5.2f} sumR {s['sumR']:+6.1f} avg {s['avgR']:+.3f} n{s['n']:3} win{s['win']}% dd {s['ddR']:.1f}R A {s['A']:+.1f} B {s['B']:+.1f} 1lot ${s['usd1']:+,} {p}")
