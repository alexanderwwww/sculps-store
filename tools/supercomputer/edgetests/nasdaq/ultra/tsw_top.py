import sys, json
R = [x for x in json.load(open(sys.argv[1])) if 's' in x]
flt = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
R = [x for x in R if all(x['p'].get(k) == v for k, v in flt.items())]
I = 'IS (tune here) Jul25-Jun26'
key = sys.argv[4] if len(sys.argv) > 4 else 'profit'
rows = [x for x in R if all(x['s'][p]['profit'] > 0 for p in x['s'])]
seen = set(); n = 0
for x in sorted(rows, key=lambda x: -(x['s'][I]['profit'] if key == 'profit' else x['s'][I]['profit'] / max(1, x['s'][I]['maxdd']))):
    s = x['s'][I]; sig = (s['profit'], s['trades'], s['maxdd'])
    if sig in seen: continue
    seen.add(sig); n += 1
    if n > int(sys.argv[3]): break
    p = {k: v for k, v in x['p'].items() if k not in ('SYS', 'FLAT', 'P')}
    print(f"  IS ${s['profit']:+,} ${s['per_week']}/wk {s['trades']}tr win {s['win%']}% dd ${s['maxdd']:,} wday ${s['worst_day']:,} r/dd {s['profit']/max(1,s['maxdd']):.1f} A ${x['s']['Aug-Dec 2025']['profit']:+,} B ${x['s']['6 months before']['profit']:+,} {p}")
