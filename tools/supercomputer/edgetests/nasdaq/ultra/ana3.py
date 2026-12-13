import json, sys
IS='IS (tune here) Jul25-Jun26'; A='Aug-Dec 2025'; B='6 months before'
R=json.load(open(sys.argv[1])); flt=json.loads(sys.argv[2]) if len(sys.argv)>2 else {}
rows=[]
for x in R:
    if any(x['p'].get(k)!=v for k,v in flt.items()): continue
    s=x['r300']; o=x['one']
    if IS not in s or s[IS]['trades']<40: continue
    rows.append((min(s[A]['profit'],s[B]['profit']), s[IS]['profit'], s[A]['profit'], s[B]['profit'], s[IS]['trades'], s[IS]['win%'], s[IS]['worst_day'], o[IS]['profit'], x['p']))
for r in sorted(rows, key=lambda r: -r[0])[:int(sys.argv[3]) if len(sys.argv)>3 else 20]:
    p={k:v for k,v in r[8].items() if k!='SETUP'}
    print(f'minhalf ${r[0]:>+6,} IS ${r[1]:>+7,} A ${r[2]:>+6,} B ${r[3]:>+6,} {r[4]:3}tr win{r[5]}% wd ${r[6]:+} 1MNQ ${r[7]:>+6,} {p}')
