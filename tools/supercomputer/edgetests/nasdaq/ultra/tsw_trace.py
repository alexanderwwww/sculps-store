import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *
D = Data()
p = json.loads(sys.argv[1]); p = {k: (tuple(v) if isinstance(v, list) and k != 'SETS' else v) for k, v in p.items()}
if 'SETS' in p: p['SETS'] = tuple(p['SETS'])
room = float(sys.argv[2]) if len(sys.argv) > 2 else 1e12
r = backtest(make(**p), data=D, room=room, record_orders=True, max_micro=p.get('MAXQ', 40))
orders = dict(r['orders'])
a, b = ISP['IS (tune here) Jul25-Jun26']
tr = [t for t in r['trips'] if a <= D.tday[t['entry']] < b and t['max'] > 1]
tr.sort(key=lambda t: -t['pnl'])
for t in tr[:2] + tr[-2:]:
    print(f"TRADE side {t['side']} pnl ${t['pnl']:+.0f} max {t['max']} exit {t['why']}")
    for i in range(t['entry'] - 1, t['exit'] + 1):
        od = orders.get(i)
        print(f"   {D.ny(i).strftime('%m-%d %H:%M')} O {D.o[i]:.0f} H {D.h[i]:.0f} L {D.l[i]:.0f} C {D.c[i]:.0f}  order after close: {od}")
