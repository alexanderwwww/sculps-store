# FINAL CANDIDATE, trend & swing family on Nasdaq (MNQ), 13 Dec 2026.
# "Buy the dip in the up-leg, sell the rip in the down-leg, out by 16:00 New York."
#
# THE LEG (only finished candles):
#   setup 1: the last 5 finished daily candles. Lowest low L and highest high H. If the high came AFTER the low it is an
#            UP-leg, if the low came after the high it is a DOWN-leg.
#   setup 2: the last 36 finished 4-hour candles (6 trading days), same reading.
# ENTRY (30-minute candles, decisions from the 09:30 candle to the 15:00 candle, so fills from 10:00 to 15:30 NY):
#   setup 1 UP-leg:  a candle dips to the 38.2% pullback line (H - 0.382 x (H - L)) or below and CLOSES back above it -> BUY
#   setup 2 UP-leg:  a candle closes inside the 61.8% - 78.6% pullback zone -> BUY
#   DOWN-legs: the mirror (rally to the line / zone -> SELL). Setup 1 is checked first. One position at a time.
#   The order fills at the next 30-minute open.
# STOP: just beyond the leg's start (the leg low for a buy, the leg high for a sell).
# TAKE: the 127.2% extension beyond the leg end (H + 0.272 x (H - L) for a buy).
# EXIT: everything flat at 16:00 NY (decided at the 15:30 candle close), every day. No trading on holiday short sessions.
#   After a stop or a take that leg is finished for that side; after the 16:00 exit it can be traded again the next day.
# SIZE: 1 micro per $1,600 of room (room = equity - trailing floor), rounded down, at least 1 micro while 1 micro's full
#   stop still fits inside the room. Full room: $2,000 -> 1, $3,500 -> 2, $5,000 -> 3, $6,000 -> 3 micros.
# No look-ahead: legs use finished candles only, orders fill at the next open (harness), lookahead_check below.
import sys
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *
import tsw

BEST = dict(SYS='pull', TF='D', N=5, TREND='leg', F1=0.382, TRIG='reject', SLF=1.0, TPF=-0.272,
            WIN=(9.5, 15.0), XT=(15, 30), FLAT=True,
            SETS=({}, {'TF': 240, 'N': 36, 'F1': 0.618, 'F2': 0.786, 'TRIG': 'touch'}),
            KUSD=1600.0, MIN1=True, BUF=150.0)

def make(**params):
    p = dict(BEST); p.update(params)
    return tsw.make(**p)

ACCOUNTS = [('Lucid/FundedNext 50K  room $2,000 (daily flat)', 2000.0, 40),
            ('100K                  room $3,500 (daily flat)', 3500.0, 60),
            ('150K                  room $5,000 (daily flat)', 5000.0, 100),
            ('DayTraders 150K       room $6,000 (same daily-flat rule)', 6000.0, 240)]

if __name__ == '__main__':
    D = Data()
    for label, room, mq in ACCOUNTS:
        r = backtest(make(MAXQ=mq), data=D, room=room, max_micro=mq)
        show(r, label)
        print('   look-ahead:', lookahead_check(make(MAXQ=mq), room=room, max_micro=mq))
    r = backtest(make(KUSD=None, SIZE=1, MIN1=False), data=D, room=1e12)
    show(r, 'FIXED 1 MNQ, no wallet limit (edge per contract)')
    print('   look-ahead:', lookahead_check(make(KUSD=None, SIZE=1, MIN1=False), room=1e12))
    # reference only (rejected on IS: same entries held overnight up to the next day's close, IS drawdown 3x the daily-flat one)
    r = backtest(make(FLAT=False, TPF=0.0, MAXD=1, KUSD=None, SIZE=1, MIN1=False), data=D, room=1e12)
    show(r, 'REFERENCE overnight-hold version, FIXED 1 MNQ, no wallet limit')
    r = backtest(make(FLAT=False, TPF=0.0, MAXD=1, MAXQ=240), data=D, room=6000.0, max_micro=240)
    show(r, 'REFERENCE overnight-hold version, DayTraders room $6,000, 1 micro per $1,600')
