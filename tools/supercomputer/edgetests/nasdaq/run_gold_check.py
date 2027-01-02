import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wed_any import *
show(backtest(make(20), room=1e12), 'GOLD plain Wed 20 micro, no wallet limit (expect ~ +$270k OOS like the harness example)')
show(backtest(make(20, FIB=True), room=1e12), 'GOLD Wed + Fib, 20 micro, no limit')
show(backtest(make(1, FIB=True, ADD=15, MAXM=40, TRIG=2.0, FLOOR=1.25), room=1e12), 'GOLD Wed + Fib + 15/day pyramid + floor, no limit')
show(backtest(make(1, FIB=True, ADD=15, MAXM=40, TRIG=2.0, FLOOR=1.25)), 'same, $2,000 wallet')
print(lookahead_check(make(1, FIB=True, ADD=15, MAXM=40, TRIG=2.0, FLOOR=1.25), room=1e12))
