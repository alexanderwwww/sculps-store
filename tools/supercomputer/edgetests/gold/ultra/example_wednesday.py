# Example strategy for the harness: plain Wednesday rule. At Wednesday's close take the side of Wednesday's daily candle,
# hold until next Wednesday's close (then the new Wednesday decides). SIZE micros. No stop.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
def make(SIZE=20):
    def factory(D):
        class S:
            def on_bar(self, i, ctx):
                if D.is_day_last(i) and D.wd[i] == 2:
                    k = D.dayidx[i]
                    side = 1 if D.dC[k] > D.dO[k] else -1
                    return {'target': side * SIZE}
                return None
        return S()
    return factory
if __name__ == '__main__':
    show(backtest(make(20), room=1e12), 'plain Wednesday rule, 20 micro, NO wallet limit (sanity: ~ +$298k last 6 months)')
    show(backtest(make(20)), 'same, wallet model A ($2,000 trailing EOD, no lock)')
    show(backtest(make(1)), '1 micro, wallet model A')
    print('look-ahead check:', lookahead_check(make(20)))
