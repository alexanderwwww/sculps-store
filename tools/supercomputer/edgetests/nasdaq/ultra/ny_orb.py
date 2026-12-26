# Nasdaq (MNQ, $2/pt) New York opening-range breakout WITH the daily trend. One trade a day, flat by 16:00 NY.
# Built 13 Dec 2026 for Alex's prop accounts (Lucid / Tradeify / FundedNext daily-flat rules).
#
# THE RULE, in plain words:
#   1. Opening range = the high and low of the first 15 minutes after the 09:30 NY open (09:30-09:45, from 1-minute bars).
#   2. Daily trend = UP if yesterday's close is above the close 5 trading days before it, otherwise DOWN.
#   3. From 10:00 to 13:30 NY, at every 30-minute close: closes above the range high and trend UP -> buy at the next open;
#      closes below the range low and trend DOWN -> sell at the next open. Never against the trend. One trade per day.
#   4. Stop = 20% of the average daily range of the last 14 days, from the signal close. Target = 2x the stop distance.
#   5. Flat at 16:00 NY whatever happens. No trading on exchange holidays and early-close days.
#   6. Size = RISK x (room left - $100) / (stop distance x $2 + $2 costs per micro), at least 1 micro while one micro risks no more
#      than half the room, never above the account's micro limit.
# Orders fill at the next 30-minute open (harness rule); only completed bars and completed days are used (no look-ahead).
# VERDICT (13 Dec 2026, one OOS look): IS Jul25-Jun26 +36.5R on 127 trades (1 MNQ +$6,132, 55% win), every x0.8/x1.2 and
#   entry/exit-time variant positive on IS; OOS Jun-Dec 2026 -3.9R on 67 trades (1 MNQ -$352, 36% win), Jun-Oct 2026 five
#   losing months in a row. NOT proven: paper only, no live money on it.
# run: BARS_FILE=/tmp/claude-0/s/243845055370/scratchpad/nq/c_nq.json PT=2 SIDE_COST=1.0 python3 -I ny_orb.py
import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *
import numpy as np, os, datetime as dt

M1DIR = '/tmp/claude-0/s/243845055370/scratchpad/nq/m1'
# US exchange holidays / early closes in the data (published calendar, known in advance)
HOLIDAYS = {dt.date(*x) for x in [(2025, 6, 19), (2025, 7, 3), (2025, 7, 4), (2025, 9, 1), (2025, 11, 27), (2025, 11, 28),
            (2025, 12, 24), (2026, 1, 19), (2026, 2, 16), (2026, 5, 25), (2026, 6, 19), (2026, 7, 3), (2026, 9, 7),
            (2026, 11, 26), (2026, 11, 27)]}
BEST = dict(ORM=15, SLA=0.2, TGT=2.0, MOM=5, LAST='13:00', ADRN=14)
SIZING = {2000: dict(RISK=0.25, MAXQ=40), 3500: dict(RISK=0.20, MAXQ=60), 5000: dict(RISK=0.20, MAXQ=100),
          6000: dict(RISK=0.15, MAXQ=240)}

def _hm(s):
    h, m = map(int, s.split(':')); return h * 60 + m

def opening_range(t930, minutes):
    """high/low of the 1-minute bars in [09:30, 09:30 + minutes). Used only at/after the 10:00 close (minutes <= 30)."""
    f = os.path.join(M1DIR, dt.datetime.fromtimestamp(t930, dt.timezone.utc).date().isoformat() + '.npy')
    if not os.path.exists(f): return None
    a = np.load(f)
    m = (a[:, 0] >= t930 * 1000) & (a[:, 0] < (t930 + minutes * 60) * 1000)
    return (float(a[m, 2].max()), float(a[m, 3].min())) if m.any() else None

def make(ORM=15, SLA=0.2, TGT=2.0, MOM=5, LAST='13:00', ADRN=14, FLAT='15:30', SIZE=1, RISK=None, BUF=100.0, MAXQ=40,
         RCAP=0.5, LOG=None):
    assert ORM <= 30, 'the first decision is the 10:00 close'
    last = _hm(LAST); flat = _hm(FLAT)
    def factory(D):
        clock = [D.hr[i] * 60 + D.mn[i] for i in range(D.n)]          # bar START time, NY minutes since midnight
        adr = [None] * len(D.days)
        for k in range(ADRN, len(D.days)):
            adr[k] = sum(D.dH[j] - D.dL[j] for j in range(k - ADRN, k)) / ADRN
        class S:
            day = None; traded = False; orng = None
            def on_bar(self, i, ctx):
                k = D.dayidx[i]
                if k != self.day:
                    self.day = k; self.traded = False; self.orng = None
                if ctx.pos != 0:
                    return {'target': 0} if clock[i] >= flat else None       # flat at the 16:00 open
                if self.traded or D.days[k] in HOLIDAYS: return None
                if not (_hm('09:30') <= clock[i] <= last): return None       # decision closes 10:00 ... 13:30
                if k < MOM + 1 or adr[k] is None: return None
                if self.orng is None:
                    j930 = next((j for j in range(D.day_first[k], i + 1) if clock[j] == _hm('09:30')), None)
                    if j930 is None: return None
                    self.orng = opening_range(D.t[j930], ORM) or False
                if not self.orng: return None
                hi, lo = self.orng; c = D.c[i]
                side = 1 if c > hi else -1 if c < lo else 0
                if side == 0: return None
                trend = 1 if D.dC[k - 1] > D.dC[k - 1 - MOM] else -1
                if side != trend: return None                                  # never against the daily trend
                dist = SLA * adr[k]
                stop = c - side * dist; take = c + side * TGT * dist
                one = dist * PT + 2 * SIDE_COST
                if RISK is None: q = SIZE
                else:
                    free = max(0.0, ctx.room - BUF)
                    q = int(RISK * free / one)
                    if q < 1 and one <= RCAP * free: q = 1
                    q = min(MAXQ, q)
                if q < 1: return None
                self.traded = True
                if LOG is not None: LOG.append((i, side, dist, q))
                return {'target': side * q, 'stop': stop, 'take': take}
        return S()
    return factory

if __name__ == '__main__':
    D = Data()
    print('RULE: 15-min opening range breakout with the 5-day trend, stop 0.2 x ADR14, target 2R, entries 10:00-13:30, flat 16:00 NY')
    show(backtest(make(**BEST, SIZE=1), data=D, room=1e12, max_micro=1000), 'FIXED 1 MNQ (per-contract edge), no wallet limit')
    for room, sz in SIZING.items():
        tag = 'daily-flat' + (' (extra: DayTraders room, same intraday rule)' if room == 6000 else '')
        show(backtest(make(**BEST, **sz), data=D, room=float(room), max_micro=sz['MAXQ']),
             f"{tag}: room ${room:,}, RISK {sz['RISK']} of room, max {sz['MAXQ']} micro")
    print('look-ahead (1 MNQ):', lookahead_check(make(**BEST, SIZE=1), room=1e12, max_micro=1000))
    print('look-ahead (room $2,000 sizing):', lookahead_check(make(**BEST, **SIZING[2000]), room=2000.0, max_micro=40))
