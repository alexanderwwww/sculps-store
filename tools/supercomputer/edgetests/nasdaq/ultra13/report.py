# Reporting pass after the single OOS look: nothing here changes the picks.
import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from final import *
from pert import perturb
D = Data()
PN = ['IS (tune here) Jul25-Jun26','OOS last 6 months','Aug-Dec 2025','6 months before','ALL Jul25-Dec26']
def row(P, **kw):
    s = stats(backtest(make(**P), data=D, **kw)); return s
def fmt(s): return ' | '.join(f"{k.split(' ')[0]} {s[k]['profit']:>+8} w{s[k]['win%']} b{s[k]['burns']}" for k in PN)
def maxdd(P):
    r = backtest(make(**P), data=D, room=NOLIM)
    peak = 0; dd = 0; cum = 0
    for d in sorted(r['daily']):
        cum += r['daily'][d]; peak = max(peak, cum); dd = min(dd, cum - peak)
    # intraday worst vs EOD peak
    eq = r['eq']; pk = 0; idd = 0
    for i in range(r['first_i'], D.n):
        idd = min(idd, eq[i] - pk)
        if D.is_day_last(i): pk = max(pk, eq[i])
    return round(dd), round(idd)
for name, P, kind in (('FLAT', BEST, 'flat'), ('NIGHT', BEST_NIGHT, 'night')):
    print(f'\n######## {name}')
    print('max drawdown (EOD, intraday vs EOD peak) 1 MNQ:', maxdd(dict(P, SIZE=1)), ' 20 MNQ:', maxdd(dict(P, SIZE=20)))
    for room in ((2000, 3500, 5000) if kind == 'flat' else (2000, 6000)):
        print(f'1 MNQ fixed inside wallet room ${room}:', fmt(row(dict(P, SIZE=1), room=room)))
    print('H (ride days) 1/2/3, 20 MNQ:')
    for H in (1, 2, 3): print(f'   H={H}', fmt(row(dict(P, H=H), room=NOLIM)))
    for w in ((), (2,)): print(f'   WSKIP={w}', fmt(row(dict(P, WSKIP=w), room=NOLIM)))
    print('OOS of every IS-robustness neighbour (information only, 20 MNQ):')
    for tag, Q in perturb(P):
        s = row(Q, room=NOLIM); print(f"   {tag:11} IS {s[PN[0]]['profit']:>+8} OOS {s[PN[1]]['profit']:>+8} AugDec {s[PN[2]]['profit']:>+8} 6mb {s[PN[3]]['profit']:>+8}")
# the $2,000 wallet freeze: last trade and the room then
w = WALLET[('flat', 2000)]
r = backtest(make(**dict(BEST, **w)), data=D, room=2000, max_micro=40)
t = r['trips'][-1]; print('\n$2,000 flat wallet: last trade', D.ny(t['entry']), round(t['pnl']), 'cum P&L then', round(r['eq'][t['exit']]))
w = WALLET[('night', 6000)]
r = backtest(make(**dict(BEST_NIGHT, **w)), data=D, room=6000, max_micro=240)
oo = [t for t in r['trips'] if D.tday[t['entry']] >= PERIODS['OOS last 6 months'][0]]
print('$6,000 night wallet OOS trades', len(oo), 'first', D.ny(oo[0]['entry']) if oo else None, 'last', D.ny(oo[-1]['entry']) if oo else None)
from eng import adr
A = adr(D)
for nm, (a, b) in PERIODS.items():
    ks = [k for k, d in enumerate(D.days) if a <= d < b and A[k]]
    print(f'ADR10 {nm}: median {sorted(A[k] for k in ks)[len(ks)//2]:.0f} pts')
