# Alex, 13 Dec 2026 (Nasdaq): "the trend behaviour lasts between 1 to 3 days. So that's what you must play."
# Measured: on daily closes, swings of 1% have a median of 3 days (55% last 1-3 days).
# PLAY IT: a new trend is VALIDATED in real time when the 30-min close has come back X% from the extreme of the
# last swing (from the lowest close since the last top for an up-trend, from the highest close for a down-trend).
# On validation take that side and RIDE IT for H trading days (time exit at that day's close), or until the opposite
# validation flips it (FLIP=True). FLAT=True = daily-flat version (Lucid/FundedNext): the position is only held
# 09:30-16:00 NY on each day of the ride and re-entered next morning in the same direction while the ride lasts.
# Optional stop STOPX = x% beyond the swing extreme. Decisions at bar close, fills at the next bar open.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness_any import *

def make(X=1.0, H=3, FLIP=True, FLAT=False, SIZE=20, STOPX=None, RISK=None, BUF=150.0, LATE=None):
    def factory(D):
        class S:
            def __init__(self):
                self.dirn = 0; self.hi = None; self.lo = None
                self.ride = 0; self.until = -1; self.ext = None
            def on_bar(self, i, ctx):
                c = D.c[i]; k = D.dayidx[i]; hr, mn = D.hr[i], D.mn[i]
                if self.hi is None: self.hi = self.lo = c
                new = 0
                if self.dirn >= 0:
                    if c > self.hi: self.hi = c
                    if c <= self.hi * (1 - X / 100): new = -1; self.ext = self.hi; self.dirn = -1; self.lo = c
                if new == 0 and self.dirn <= 0:
                    if c < self.lo: self.lo = c
                    if c >= self.lo * (1 + X / 100): new = 1; self.ext = self.lo; self.dirn = 1; self.hi = c
                if new != 0 and (LATE is None or not (hr >= LATE[0] and hr < LATE[1])):
                    if self.ride == 0 or FLIP:
                        self.ride = new; self.until = k + H - 1   # ride through the close of day k+H-1
                active = self.ride != 0 and k <= self.until
                if self.ride != 0 and k > self.until: self.ride = 0
                want = self.ride if active else 0
                if FLAT:
                    # decision bars 09:00 ... 15:00 (start time) keep the position for 09:30 -> 16:00; all others flat
                    inwin = (9, 0) <= (hr, mn) <= (15, 0)
                    if not inwin: want = 0
                    if D.is_day_last(i) and k >= self.until: self.ride = 0
                else:
                    if D.is_day_last(i) and k >= self.until: want = 0; self.ride = 0
                q = SIZE
                stop = None
                if STOPX is not None and self.ext is not None and want != 0:
                    stop = self.ext * (1 - STOPX / 100) if want > 0 else self.ext * (1 + STOPX / 100)
                    if RISK is not None:
                        q = int(RISK * max(0.0, ctx.room - BUF) / (max(1.0, abs(c - stop)) * PT)); q = max(0, min(40, q))
                tgt = want * q
                if tgt != ctx.pos:
                    od = {'target': tgt}
                    if stop is not None and tgt != 0: od['stop'] = stop
                    return od
                return None
        return S()
    return factory
