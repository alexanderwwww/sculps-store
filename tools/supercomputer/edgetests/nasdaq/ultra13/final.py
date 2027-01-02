# Alex, 13 Dec 2026: "On Nasdaq, it doesn't work Wednesdays. So the Nasdaq trend behaviour lasts between 1 to 3 days.
# So that's what you must play."
# FINAL PICKS (chosen on IS Jul25-Jun26 only, robustness checked on IS, OOS looked at once, here):
#   BEST (daily-flat, Lucid / FundedNext): a NEW 1-hour trend = change of character on 1h candles (30-min close beyond the last
#     confirmed 1h swing high/low, swing = 3 candles each side), taken only when price is on the same side of the 24-bar 4h average.
#     Ride it 1 day (H=1): held 09:30-16:00 NY, entered at once if the validation comes inside the session, otherwise at the 09:30 open.
#     Stop 0.5 x ADR10 from entry, trailed under each new confirmed 1h swing, profit floor +0.1 ADR once +0.5 ADR in profit,
#     out at 16:00. The opposite validation ends the ride and starts the new one (never a trade against the validated direction).
#   BEST_NIGHT (overnight, DayTraders / Vest): a NEW trend = 4h, 1h and 30m structure all agree (swings 3/1/3), with the 4h 20-bar
#     average on the same side; NO new ride on Wednesdays (Alex's rule); ride 1 day (45 bars) or until the opposite validation;
#     stop at the leg origin capped at 0.6 ADR, trailed under each new 1h swing, profit floor as above.
# run: BARS_FILE=/tmp/claude-0/s/243845055370/scratchpad/nq/c_nq.json PT=2 SIDE_COST=1.0 python3 -I final.py
import sys, random
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from eng import make, Data, backtest, stats, show, lookahead_check, PERIODS, NOLIM, IS

BEST = dict(SIG='choch', TF=60, L=3, BRK='c30', FILT='h20', FN=24, H=1, SL=None, SLA=0.5, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True)
BEST_NIGHT = dict(SIG='agree', L4=3, L1=1, L30=3, FILT='h20', H=1, SL='orig', SLA=0.6, PF=0.5, PFL=0.1, TRAIL=60, WSKIP=(2,), FLAT=False)
# risk-sized from ctx.room: micros = RISK x (room - $150) / (1-micro loss at the stop), at least 1 micro while that loss fits MIN1 x (room - $150)
WALLET = {
    ('flat', 2000): dict(RISK=0.10, MIN1=1.0, MAXQ=40),
    ('flat', 3500): dict(RISK=0.25, MIN1=0.8, MAXQ=60),
    ('flat', 5000): dict(RISK=0.30, MIN1=0.8, MAXQ=100),
    ('night', 6000): dict(RISK=0.20, MIN1=0.8, MAXQ=240),
}

def strong_lookahead(P, n_cuts=12, seed=7, **kw):
    """extra check: cut the data at random bars (any time of day) and require identical orders before every cut."""
    full = backtest(make(**P), record_orders=True, **kw); n = full['D'].n
    rnd = random.Random(seed)
    for cut in sorted(rnd.randrange(n // 10, n - 50) for _ in range(n_cuts)):
        part = backtest(make(**P), data=Data(end=cut + 1), record_orders=True, **kw)
        a = [x for x in full['orders'] if x[0] < cut]; b = [x for x in part['orders'] if x[0] < cut]
        if a != b: return False, f'differs at cut {cut}'
    return True, f'identical orders before {n_cuts} random cuts'

def sides(P, D, **kw):
    out = {}
    for s, nm in ((1, 'long'), (-1, 'short')):
        Q = dict(P); Q['SIDE'] = s
        out[nm] = {k: v['profit'] for k, v in stats(backtest(make(**Q), data=D, **kw)).items()}
    return out

if __name__ == '__main__':
    D = Data()
    for name, P, kind in (('BEST daily-flat', BEST, 'flat'), ('BEST_NIGHT overnight', BEST_NIGHT, 'night')):
        print('\n' + '#' * 110 + f'\n# {name}: {P}')
        show(backtest(make(**P, SIZE=20), data=D, room=NOLIM), f'{name} | 20 MNQ, no wallet limit')
        show(backtest(make(**P, SIZE=1), data=D, room=NOLIM), f'{name} | 1 MNQ (per contract), no limit')
        for (k, room), w in WALLET.items():
            if k != kind: continue
            Q = dict(P); Q.update(w)
            show(backtest(make(**Q), data=D, room=room, max_micro=w['MAXQ']), f"{name} | wallet room ${room}, risk-sized {w}")
        sp = sides(dict(P, SIZE=20), D, room=NOLIM)
        print('  20 MNQ split  long:', sp['long']); print('                short:', sp['short'])
        print('  look-ahead (harness):', lookahead_check(make(**P), room=NOLIM), '| wallet:', lookahead_check(make(**dict(P, **{kk: vv for kk, vv in WALLET[(kind, 2000 if kind == 'flat' else 6000)].items()})), room=2000 if kind == 'flat' else 6000, max_micro=40 if kind == 'flat' else 240))
        print('  look-ahead (random cuts):', strong_lookahead(P, room=NOLIM))
