import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *
from collections import defaultdict
D = Data()
def detail(p, room=1e12, maxq=40, periods=ISP, fw=False):
    pp = {k: (tuple(v) if isinstance(v, list) else v) for k, v in p.items()}
    r = backtest(make(**pp), data=D, room=room, max_micro=maxq, flat_weekend=fw)
    for name, (a, b) in periods.items():
        tr = [t for t in r['trips'] if a <= D.tday[t['entry']] < b]
        bys = defaultdict(list); byw = defaultdict(list); byh = defaultdict(list)
        for t in tr:
            bys[t['side']].append(t['pnl']); byw[t['why']].append(t['pnl']); byh[D.hr[t['entry']]].append(t['pnl'])
        print(f"  {name}: {len(tr)} trades ${sum(t['pnl'] for t in tr):+,.0f} | long {len(bys[1])} ${sum(bys[1]):+,.0f} | short {len(bys[-1])} ${sum(bys[-1]):+,.0f} | " +
              ' '.join(f"{w}:{len(v)} ${sum(v):+,.0f}" for w, v in byw.items()) + ' | hours ' + ' '.join(f"{h}:{len(v)}/${sum(v):+,.0f}" for h, v in sorted(byh.items())))
    return r
if __name__ == '__main__':
    for p in json.loads(sys.argv[1]): print(p); detail(p)
