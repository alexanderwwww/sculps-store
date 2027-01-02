# IS-only diagnostics of one config: by side, R distribution, by month.
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from nyo import *
from collections import defaultdict
IS = PERIODS['IS (tune here) Jul25-Jun26']
def diag(p, D, label=''):
    LOG = []
    r = backtest(make(**p, RISKD=300.0, MAXQ=1000, LOG=LOG), data=D, room=1e12, max_micro=1000)
    info = {x[0] + 1: x for x in LOG}
    rows = []
    for t in r['trips']:
        d = D.tday[t['entry']]
        if not (IS[0] <= d < IS[1]): continue
        lg = info.get(t['entry'])
        if lg is None: continue
        risk = lg[3] * (lg[2] * PT + 2 * SIDE_COST)
        rows.append((d, t['side'], t['pnl'] / risk, t['why']))
    by = defaultdict(list)
    for d, s, R, w in rows: by['long' if s > 0 else 'short'].append(R)
    mon = defaultdict(float)
    for d, s, R, w in rows: mon[d.strftime('%y-%m')] += R
    why = defaultdict(int)
    for *_, w in rows: why[w] += 1
    print(label, p)
    for k, v in by.items(): print(f'   {k}: {len(v)} tr, avg {sum(v)/len(v):+.3f}R, total {sum(v):+.1f}R, win {100*sum(x>0 for x in v)/len(v):.0f}%')
    print('   exits', dict(why))
    print('   months R:', ' '.join(f'{m}:{v:+.1f}' for m, v in sorted(mon.items())))
if __name__ == '__main__':
    D = Data()
    for p in json.loads(sys.argv[1]): diag(p, D)
