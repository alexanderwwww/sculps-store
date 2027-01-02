# Alex, 13 Dec 2026: "can you try the same technique on Nasdaq though? Just to see. The one that was winning."
# Same Wednesday rule as gold, same code, run on Nasdaq 100 30-min bars (Dukascopy USATECHIDXUSD), MNQ $2/pt.
# run: BARS_FILE=.../c_nq.json PT=2 SIDE_COST=1.0 python3 -I run_nq.py
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wed_any import *
NOLIM = 1e12
show(backtest(make(20), room=NOLIM), 'NASDAQ plain Wednesday, 20 MNQ, no wallet limit')
show(backtest(make(20, FIB=True), room=NOLIM), 'NASDAQ Wednesday + month Fibonacci, 20 MNQ, no limit')
show(backtest(make(20, CHASE=2.5), room=NOLIM), 'NASDAQ Wednesday, skip when last week ran > 2.5%, 20 MNQ, no limit')
show(backtest(make(1, FIB=True, ADD=15, MAXM=40, TRIG=2.0, FLOOR=1.25), room=NOLIM), 'NASDAQ Wed + Fib + 15/day adds + profit floor, no limit')
show(backtest(make(20)), 'NASDAQ plain Wednesday, 20 MNQ, $2,000 wallet')
show(backtest(make(20, FIB=True)), 'NASDAQ Wednesday + Fib, 20 MNQ, $2,000 wallet')
show(backtest(make(1, FIB=True, ADD=15, MAXM=40, TRIG=2.0, FLOOR=1.25)), 'NASDAQ Wed + Fib + adds + floor, $2,000 wallet')
print('look-ahead:', lookahead_check(make(20, FIB=True), room=NOLIM))
