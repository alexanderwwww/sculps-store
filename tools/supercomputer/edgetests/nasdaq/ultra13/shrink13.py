# Alex 13 Dec 2026: "4 red candles, bigger, a little smaller, a little smaller = resistance, it's going to scoop up".
# Exhaustion: the last N 30-min candles all close the same way and each body is smaller than the one before.
# Filter: never enter WITH an exhausted run (no short after shrinking red candles, no long after shrinking green ones).
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from gold13 import *
def exhausted(D, i, N, side):
    # side -1: N red candles with shrinking bodies ending at bar i ; side +1: N green ones
    if i < N: return False
    bods = []
    for j in range(i - N + 1, i + 1):
        b = D.c[j] - D.o[j]
        if (b < 0) != (side < 0) or b == 0: return False
        bods.append(abs(b))
    return all(bods[t + 1] < bods[t] for t in range(N - 1))
def no_exhaust(inner_factory, N=3):
    def factory(D):
        I = inner_factory(D)
        class X:
            def on_bar(self, i, ctx):
                od = I.on_bar(i, ctx)
                if od and od.get('target') and ctx.pos == 0:
                    s = 1 if od['target'] > 0 else -1
                    if exhausted(D, i, N, s): return None
                return od
        return X()
    return factory
