import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *
D = Data()
p = {k: (tuple(v) if isinstance(v, list) else v) for k, v in json.loads(sys.argv[1]).items()}
r = backtest(make(**p), data=D, room=1e12)
for name, (a, b) in ISP.items():
    g = {}
    for t in r['trips']:
        if not (a <= D.tday[t['entry']] < b): continue
        k = D.dayidx[t['entry']]
        key = ('hhhl2' if hhhl(D, k, 2) == t['side'] else 'no-hhhl2', 'sma20' if sma_dir(D, k, 20) == t['side'] else 'no-sma20')
        g.setdefault(key, []).append(t['pnl'])
    print(name, ' | '.join(f"{k}: {len(v)}tr ${sum(v):+,.0f} avg ${sum(v)/len(v):+.0f} win {100*sum(x>0 for x in v)/len(v):.0f}% worst ${min(v):+.0f}" for k, v in sorted(g.items())))
