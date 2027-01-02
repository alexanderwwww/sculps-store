# Alex, 13 Dec 2026: "On Nasdaq the trend behaviour lasts between 1 to 3 days. So that's what you must play."
# Part 1 measures it on real Nasdaq daily candles (trading day 18:00 -> 17:00 NY): streak lengths and the chance the
# next day continues after a streak of s days. Part 2 plays it.
# STREAK s at the close of day k = how many days in a row closed in the same direction (close vs previous close).
# SYSTEM (decided at each day's last 30-min bar close, filled at the next bar open = 17:00 NY, no look-ahead):
#   follow the direction of today's close while the streak is 1..M days old; when the streak passes M days either go
#   flat (FADE=False) or take the reverse side (FADE=True) because the trend is expected to end; MINMOVE skips days
#   whose close-to-close move is smaller than MINMOVE x the 10-day average range (noise days do not start a trend).
#   FLAT=True is the daily-flat version for Lucid/FundedNext: the same daily decision is held only from 09:30 to
#   16:00 NY of the next day (enter at the 09:30 bar open, out at 16:00).
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness_any import *

def streaks(D, upto):
    """signed streak for every completed day k < upto (uses only closes known at day k's end)."""
    s = [0] * upto
    for k in range(1, upto):
        d = 1 if D.dC[k] > D.dC[k - 1] else -1 if D.dC[k] < D.dC[k - 1] else 0
        s[k] = (s[k - 1] + d) if (d != 0 and (s[k - 1] > 0) == (d > 0) and s[k - 1] != 0) else d
    return s

def make(M=3, FADE=False, MINMOVE=0.0, SIZE=20, FLAT=False, HOLDMAX=None, STOPR=None, RISK=None, BUF=150.0):
    def factory(D):
        class S:
            def __init__(self):
                self.want = 0; self.since = 0
            def decide(self, k):
                s = streaks(D, k + 1)[k] if k >= 1 else 0
                if s == 0: return 0
                if MINMOVE > 0 and k >= 10:
                    adr = sum(D.dH[j] - D.dL[j] for j in range(k - 10, k)) / 10
                    if abs(D.dC[k] - D.dC[k - 1]) < MINMOVE * adr and abs(s) == 1: return 0
                side = 1 if s > 0 else -1
                if abs(s) <= M: return side
                return -side if FADE else 0
            def size(self, ctx, k, side):
                if RISK is None or STOPR is None: return SIZE
                adr = sum(D.dH[j] - D.dL[j] for j in range(max(0, k - 10), k + 1)) / max(1, min(10, k + 1))
                q = int(RISK * max(0.0, ctx.room - BUF) / (STOPR * adr * PT))
                return max(0, min(40, q))
            def on_bar(self, i, ctx):
                k = D.dayidx[i]
                if not FLAT:
                    if D.is_day_last(i):
                        side = self.decide(k)
                        if side == 0: return {'target': 0}
                        q = self.size(ctx, k, side)
                        od = {'target': side * q}
                        if STOPR is not None:
                            adr = sum(D.dH[j] - D.dL[j] for j in range(max(0, k - 10), k + 1)) / max(1, min(10, k + 1))
                            od['stop'] = D.c[i] - side * STOPR * adr
                        return od
                    return None
                # daily-flat: decision from the last completed day, traded 09:30-16:00 NY
                hr, mn = D.hr[i], D.mn[i]
                if hr == 9 and mn == 0:               # bar 09:00-09:30 closes -> order fills at 09:30 open
                    side = self.decide(k - 1) if k >= 1 else 0
                    if side == 0: return None
                    q = self.size(ctx, k - 1, side)
                    od = {'target': side * q}
                    if STOPR is not None:
                        adr = sum(D.dH[j] - D.dL[j] for j in range(max(0, k - 11), k)) / 10
                        od['stop'] = D.c[i] - side * STOPR * adr
                    return od
                if hr == 15 and mn == 30 and ctx.pos != 0:
                    return {'target': 0}
                return None
        return S()
    return factory

def measure():
    D = Data()
    n = len(D.days)
    s = streaks(D, n)
    lens = []; cur = 0
    for k in range(1, n):
        if k > 1 and (s[k] > 0) != (s[k - 1] > 0) and s[k - 1] != 0:
            lens.append(abs(s[k - 1]))
    from collections import Counter
    cnt = Counter(lens)
    tot = sum(cnt.values())
    print('== Nasdaq daily streaks Jun 2025 - Dec 2026 (days in a row closing the same way):', tot, 'streaks')
    for L in sorted(cnt): print(f'   {L} day(s): {cnt[L]:3}  ({100*cnt[L]/tot:.0f}%)')
    print(f'   1-3 days: {100*sum(cnt[x] for x in (1,2,3))/tot:.0f}% of all streaks')
    print('== chance the NEXT day closes the same way after a streak of s days, and its average move (points)')
    for L in range(1, 6):
        nx = [(1 if (D.dC[k+1]-D.dC[k]) * (1 if s[k] > 0 else -1) > 0 else 0, (D.dC[k+1]-D.dC[k]) * (1 if s[k] > 0 else -1)) for k in range(1, n-1) if abs(s[k]) == L]
        if nx: print(f'   after {L} day(s): continues {100*sum(a for a,_ in nx)/len(nx):.0f}% of {len(nx)}, avg next-day move with the streak {sum(b for _,b in nx)/len(nx):+.0f} pts')
    # swing legs on daily closes (zigzag, 1% / 2% reversal)
    for th in (0.01, 0.02, 0.03):
        piv = [0]; dirn = 0; ext = 0
        for k in range(1, n):
            if dirn >= 0 and D.dC[k] >= D.dC[ext]: ext = k
            if dirn <= 0 and D.dC[k] <= D.dC[ext]: ext = k
            if dirn >= 0 and D.dC[k] <= D.dC[ext] * (1 - th) and ext != piv[-1]: piv.append(ext); dirn = -1; ext = k
            elif dirn <= 0 and D.dC[k] >= D.dC[ext] * (1 + th) and ext != piv[-1]: piv.append(ext); dirn = 1; ext = k
        legs = [b - a for a, b in zip(piv[1:], piv[2:])]
        if legs:
            legs.sort()
            print(f'== swing legs on daily closes, {th*100:.0f}% reversal: {len(legs)} legs, median {legs[len(legs)//2]} days, 1-3 days {100*sum(1 for x in legs if 1<=x<=3)/len(legs):.0f}%, 4+ days {100*sum(1 for x in legs if x>=4)/len(legs):.0f}%')

if __name__ == '__main__':
    measure()
