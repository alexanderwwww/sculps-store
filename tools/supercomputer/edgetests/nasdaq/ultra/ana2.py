import json, sys, statistics as st
from collections import defaultdict
IS='IS (tune here) Jul25-Jun26'; A='Aug-Dec 2025'; B='6 months before'
name=sys.argv[1]
R=json.load(open(name if name.endswith('.json') else f'g1_{name}.json'))
keys=[k for k in R[0]['p'] if k!='SETUP']
for k in keys:
    agg=defaultdict(list)
    for x in R:
        s=x['r300']
        if IS not in s or s[IS]['trades']<30: continue
        agg[str(x['p'][k])].append((s[IS]['profit'], s[IS]['profit']/max(1,s[IS]['trades']), min(s[A]['profit'], s[B]['profit']), s[IS]['trades']))
    print(k, ' | '.join(f"{v}: mean ${st.mean(a[0] for a in L):+,.0f} ${st.mean(a[1] for a in L):+.0f}/tr minhalf ${st.mean(a[2] for a in L):+,.0f} n{st.mean(a[3] for a in L):.0f}" for v,L in sorted(agg.items())))
