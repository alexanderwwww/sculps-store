# Example 2: Wednesday rule with a protective stop and a room-aware size (uses ctx.room = equity - floor, known live).
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
def make(STOP=40, RISK=0.6, MAXM=40):
    def factory(D):
        class S:
            def on_bar(self, i, ctx):
                if D.is_day_last(i) and D.wd[i] == 2:
                    k = D.dayidx[i]; side = 1 if D.dC[k] > D.dO[k] else -1
                    size = int(min(MAXM, (ctx.room * RISK) // (STOP * PT)))
                    if size < 1: return {'target': 0}
                    px = D.c[i]
                    return {'target': side * size, 'stop': px - side * STOP}
                return None
        return S()
    return factory
if __name__ == '__main__':
    show(backtest(make()), 'Wednesday, 40-pt stop, size = 60% of the room / stop')
    print(lookahead_check(make()))
