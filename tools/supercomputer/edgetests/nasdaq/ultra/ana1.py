import json, sys
IS='IS (tune here) Jul25-Jun26'; A='Aug-Dec 2025'; B='6 months before'
for name in ['orb','crt','sweep']:
    R=json.load(open(f'g1_{name}.json'))
    rows=[]
    for x in R:
        s=x['r300']; o=x['one']
        if IS not in s: continue
        n=s[IS]['trades']
        if n<40: continue
        rows.append((s[IS]['profit'], s[A]['profit'], s[B]['profit'], n, s[IS]['win%'], o[IS]['profit'], x['p']))
    pos=[r for r in rows if r[1]>0 and r[2]>0]
    print(f'== {name}: {len(rows)} configs with >=40 IS trades, {sum(r[0]>0 for r in rows)} IS-positive, {len(pos)} positive in both IS halves (risk $300/trade)')
    for r in sorted(pos, key=lambda r: -r[0])[:15]:
        p={k:v for k,v in r[6].items() if k!='SETUP'}
        print(f'  IS ${r[0]:>+7,} | A ${r[1]:>+7,} | B ${r[2]:>+7,} | {r[3]:3} tr | win {r[4]}% | 1MNQ IS ${r[5]:>+6,} | {p}')
