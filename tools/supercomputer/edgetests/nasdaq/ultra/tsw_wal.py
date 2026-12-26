# Wallet runs on IS periods only. usage: tsw_wal.py '<base json>' 'room1,room2' 'risk1,..' 'slmax1,..'
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *
MAXQ = {2000: 40, 3500: 60, 5000: 100, 6000: 240}
D = Data()
def worst_intraday(res, a, b):
    """deepest drop of bar-close equity below the running EOD peak (trailing room used), IS only."""
    D_ = res['D']; eq = res['eq']; peak = 0.0; worst = 0.0; first = True
    for i in range(res['first_i'], D_.n):
        d = D_.tday[i]
        if not (a <= d < b): continue
        worst = max(worst, peak - eq[i])
        if D_.is_day_last(i): peak = max(peak, eq[i])
    return worst
def run(base, room, risk, slmax, fw=False, periods=ISP):
    p = {k: (tuple(v) if isinstance(v, list) else v) for k, v in base.items()}
    p.update(RISK=risk, SLMAX=slmax, MAXQ=MAXQ[int(room)])
    r = backtest(make(**p), data=D, room=room, max_micro=MAXQ[int(room)], flat_weekend=fw)
    return r, stats(r, periods)
if __name__ == '__main__':
    base = json.loads(sys.argv[1])
    for room in map(float, sys.argv[2].split(',')):
        for sl in [None if x == 'None' else float(x) for x in sys.argv[4].split(',')]:
            for rk in map(float, sys.argv[3].split(',')):
                r, s = run(base, room, rk, sl)
                I = s['IS (tune here) Jul25-Jun26']; a, b = ISP['IS (tune here) Jul25-Jun26']
                print(f"room {room:.0f} SLMAX {sl} RISK {rk}: IS ${I['profit']:+,} ${I['per_week']:+,}/wk {I['trades']}tr win {I['win%']}% wtrade ${I['worst_trade']:+,} wday ${I['worst_day']:+,} BURNS {I['burns']} maxDD ${maxdd(r, a, b):,.0f} deepest ${worst_intraday(r, a, b):,.0f} max {I['max_micro']} | A ${s['Aug-Dec 2025']['profit']:+,} B ${s['6 months before']['profit']:+,}")
