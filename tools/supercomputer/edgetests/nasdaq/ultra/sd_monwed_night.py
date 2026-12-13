# Nasdaq (MNQ) session-drift family, final candidate: "Monday and Wednesday night long", daily-flat.
# Found 13 Dec 2026 for Alex. Rules (all times New York):
#   * Trade only the Monday and Wednesday trading days (Monday's session opens Sunday 18:00, Wednesday's opens Tuesday 18:00).
#   * Buy at the 18:00 session open. Sell at the 09:30 cash open. Never held through 16:00, never over a weekend.
#   * Skip the night if the day before was a quiet day: its high-low range < VMIN x ATR (ATR = mean daily range, last ATRN days).
#   * Size: contracts = F x (room left - BUF) / (ATR x $2), at least 1, at most the account max. 1.5x that size (TM) when the
#     previous close sits in the lower half (below FIBLV) of the last FIBN days' high-low range (Alex's monthly Fibonacci).
#   * Money stop: the trade can lose at most CAPF x (room left - BUF). If that stop would be closer than SLMIN x ATR, skip.
#   * No take-profit; out at 09:30.
# Decisions use only completed bars (the order is decided at the close of the previous day's last bar, filled at the 18:00 open).
import sys, os
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *

def next_wd(d):
    """Weekday of the next trading day after date d (Friday -> Monday). Calendar knowledge only."""
    w = d.weekday(); return 0 if w >= 4 else w + 1

def make(DAYS=(0, 2), OUT=900, IN=1800, VMIN=0.8, ATRN=10, F=0.75, CAPF=0.4, BUF=100.0, SLMIN=0.1,
         TM=1.5, FIBN=22, FIBLV=0.5, MAXQ=40, SIZE=None):
    """OUT = start time of the last bar held (900 -> exit at the 09:30 open). IN = 1800 (session open) or a later
    start time in the evening (e.g. 1830, 1900: the entry bar). SIZE = fixed contracts (then the stop is CAPF x room)."""
    def factory(D):
        hm = [D.hr[i] * 100 + D.mn[i] for i in range(D.n)]
        def prev_hm(x):
            t = (x // 100) * 60 + x % 100 - 30; return (t // 60) * 100 + t % 60
        class S:
            def __init__(self): self.plan = None; self.k_dec = None
            def on_bar(self, i, ctx):
                k = D.dayidx[i]; h = hm[i]
                if ctx.pos != 0:
                    if h == OUT or D.is_day_last(i) or (OUT < h < 1800):
                        self.plan = None; return {'target': 0}
                    if self.plan is not None:                       # first bar after the fill: anchor the stop to the fill
                        s, sp = self.plan; self.plan = None
                        return {'stop': ctx.avg - s * sp}
                    return None
                self.plan = None
                if IN == 1800:
                    if not D.is_day_last(i): return None
                    kd = k; wd = next_wd(D.tday[i])                  # day kd is complete now
                else:
                    if h != prev_hm(IN) or h < 1800: return None
                    kd = k - 1; wd = D.wd[i]                         # the evening bars belong to the new trading day k
                if wd not in DAYS or kd < max(ATRN, FIBN): return None
                a = sum(D.dH[j] - D.dL[j] for j in range(kd - ATRN + 1, kd + 1)) / ATRN
                if a <= 0: return None
                if VMIN is not None and (D.dH[kd] - D.dL[kd]) < VMIN * a: return None
                left = max(0.0, ctx.room - BUF)
                if SIZE is not None:
                    q = SIZE
                else:
                    FF = F
                    if TM and TM != 1.0:
                        L = min(D.dL[kd - FIBN + 1:kd + 1]); H = max(D.dH[kd - FIBN + 1:kd + 1])
                        if H > L and (D.dC[kd] - L) / (H - L) < FIBLV: FF = F * TM
                    q = max(1, min(MAXQ, int(FF * left / (a * PT))))
                sp = (CAPF * left - 2 * SIDE_COST * q) / (q * PT)    # money stop in points
                if sp < SLMIN * a: return None
                c = D.c[i]
                self.plan = (1, sp)
                return {'target': q, 'stop': c - sp, 'take': None}
        return S()
    return factory

ACCOUNTS = {   # label: (room, account max micros)
    'Lucid/FundedNext 50K  room $2,000 (max 40)': (2000.0, 40),
    '100K                  room $3,500 (max 60)': (3500.0, 60),
    '150K                  room $5,000 (max 100)': (5000.0, 100),
    'DayTraders 150K       room $6,000 (max 240)': (6000.0, 240),
}
BEST = dict(DAYS=(0, 2), OUT=900, IN=1800, VMIN=0.8, ATRN=10, F=0.75, CAPF=0.4, BUF=100.0, SLMIN=0.1, TM=1.5, FIBN=22, FIBLV=0.5)

def lowest_room(res, room):
    """Lowest 'room left' at any bar's worst price, as % of the room (from the equity curve and trips)."""
    D = res['D']; eq = res['eq']; peak = 0.0; low = 1e18; acct0 = 0.0
    for k, d in enumerate(D.days):
        li = D.day_last[k]
        if li < res['first_i']: continue
        for i in range(D.day_first[k], li + 1):
            low = min(low, eq[i] - (peak - room))
        peak = max(peak, eq[li])
    return 100.0 * low / room

if __name__ == '__main__':
    print('look-ahead check, wallet $2,000:', lookahead_check(make(**BEST), room=2000.0, max_micro=40))
    print('look-ahead check, fixed 1 MNQ  :', lookahead_check(make(**dict(BEST, SIZE=1)), room=1e12))
    for lab, (room, mx) in ACCOUNTS.items():
        r = backtest(make(**dict(BEST, MAXQ=mx)), room=room, max_micro=mx)
        show(r, f'DAILY-FLAT {lab}')
        print(f'  lowest room left (close basis) {lowest_room(r, room):.0f}% of the room')
    r = backtest(make(**dict(BEST, SIZE=1, CAPF=0.4)), room=1e12)
    show(r, 'FIXED 1 MNQ, no wallet limit (money stop = 40% of $1e12 -> effectively no stop)')
