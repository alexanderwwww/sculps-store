# Wallet runs, IS periods only (never prints OOS). usage: wallet.py '<params json>' room risk1,risk2,...
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from nyo import *
ISP = {k: PERIODS[k] for k in ('IS (tune here) Jul25-Jun26', 'Aug-Dec 2025', '6 months before')}
MAXQ = {2000: 40, 3500: 60, 5000: 100, 6000: 240}
def maxdd(res, a, b):
    peak = 0; dd = 0; eq = 0
    for d in sorted(res['daily']):
        if not (a <= d < b): continue
        eq += res['daily'][d]; peak = max(peak, eq); dd = max(dd, peak - eq)
    return dd
if __name__ == '__main__':
    p = json.loads(sys.argv[1]); room = float(sys.argv[2]); D = Data()
    for rk in map(float, sys.argv[3].split(',')):
        r = backtest(make(**p, RISK=rk, MAXQ=MAXQ[int(room)]), data=D, room=room, max_micro=MAXQ[int(room)])
        s = stats(r, ISP); I = s['IS (tune here) Jul25-Jun26']
        print(f"room {room:.0f} RISK {rk}: IS ${I['profit']:+,} ${I['per_week']:+,}/wk {I['trades']}tr win {I['win%']}% worst day ${I['worst_day']:+,} burns {I['burns']} maxDD ${maxdd(r, *ISP['IS (tune here) Jul25-Jun26']):,.0f} max {I['max_micro']} | A ${s['Aug-Dec 2025']['profit']:+,} B ${s['6 months before']['profit']:+,}")
