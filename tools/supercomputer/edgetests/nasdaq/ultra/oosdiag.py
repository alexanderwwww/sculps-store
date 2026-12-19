# Breakdown of the finalists' own OOS trades (same single look, no re-tuning): R by month and side, exit types.
import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
import ny_orb
from harness_any import *
from collections import defaultdict
D = Data()
for name, P in [('A', dict(ny_orb.BEST)), ('B', dict(ny_orb.BEST, SLA=0.25, TGT=1.5))]:
    LOG = []
    r = backtest(ny_orb.make(**P, SIZE=1, LOG=LOG), data=D, room=1e12, max_micro=1000)
    info = {x[0] + 1: x for x in LOG}
    for per in ('IS (tune here) Jul25-Jun26', 'OOS last 6 months'):
        a, b = PERIODS[per]; mon = defaultdict(float); side = defaultdict(list); why = defaultdict(int)
        for t in r['trips']:
            d = D.tday[t['entry']]
            if not (a <= d < b): continue
            R = t['pnl'] / (info[t['entry']][2] * PT + 2 * SIDE_COST)
            mon[d.strftime('%y-%m')] += R; side['long' if t['side'] > 0 else 'short'].append(R); why[t['why']] += 1
        tot = sum(sum(v) for v in side.values()); n = sum(len(v) for v in side.values())
        print(f"{name} {per}: {n} tr, total {tot:+.1f}R ({tot/n:+.3f}R/tr) | " + ' | '.join(f"{k} {len(v)} tr {sum(v):+.1f}R win {100*sum(x>0 for x in v)/len(v):.0f}%" for k, v in side.items()) + f" | exits {dict(why)}")
        print('   months R: ' + ' '.join(f'{m}:{v:+.1f}' for m, v in sorted(mon.items())))
