# Alex, 13 Dec 2026: "this is not enough. When you take the big validation, you can increase size. Enter with 1 micro,
# but increase the size."  -> the verified Nasdaq 1h change-of-character session system (final.py BEST) enters with
# 1 micro, then ADDS each time the trade validates further, and protects the whole position so a winner cannot turn
# into a big loss.
# VALIDATION n (n = 1, 2, ...): at a 30-min close the trade is up at least n x STEP x ADR10 (average daily range of the
#   last 10 days) from its first entry  [MODE 'profit'], or a new 1h swing in the trade's direction has just moved the
#   engine's trailing stop AND the trade is in profit  [MODE 'swing'].
# ADD: ADD micros per validation, at most NADD adds, never above MAXQ, never after 15:00 NY (flat 16:00 NY).
# PROTECT: after an add, the stop of the WHOLE position goes to where the whole trade would lose at most
#   LR x (room - $150) (LR 0 = the whole trade at breakeven or better); the add is skipped if that stop would sit
#   closer than MIND x ADR to the price. The stop only ever tightens. Fills: next 30-min open (harness).
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from final import *
import eng
from harness_any import PT, SIDE_COST, Data, backtest, show, stats, lookahead_check

def make_pyr(MODE='profit', STEP=0.25, ADD=2, NADD=5, LR=0.0, MIND=0.1, MAXQ=40, BASEQ=1, BUF=150.0, **P):
    base_factory = eng.make(**dict(BEST, **P, SIZE=1))
    def factory(D):
        B = base_factory(D)
        A = eng.adr(D); off = eng.offs(D)
        class W:
            def __init__(self):
                self.side = 0; self.adds = 0; self.wstop = None; self.e0 = None; self.estop = None; self.q = 0
            def tight(self, a, b, s):
                if a is None: return b
                if b is None: return a
                return max(a, b) if s > 0 else min(a, b)
            def on_bar(self, i, ctx):
                od = B.on_bar(i, ctx)
                if self.q != 0 and ctx.pos == 0:            # stopped out
                    self.side = 0; self.adds = 0; self.wstop = None; self.q = 0
                out = {}
                if od and 'target' in od:
                    t = od['target']
                    if t == 0:
                        self.side = 0; self.adds = 0; self.wstop = None; self.q = 0
                        return {'target': 0, 'stop': None}
                    s = 1 if t > 0 else -1
                    if s != self.side:                       # new entry: 1 micro (BASEQ)
                        self.side = s; self.adds = 0; self.wstop = None; self.e0 = D.c[i]; self.q = BASEQ
                        self.estop = od.get('stop'); return {'target': s * BASEQ, 'stop': od.get('stop')}
                if od and 'stop' in od:
                    self.estop = od['stop']
                s = self.side
                if s == 0 or ctx.pos == 0:
                    return od
                prev_engine_stop = ctx.stop
                stop = self.tight(self.estop, self.wstop, s)
                # validation?
                a = A[D.dayidx[i]] or 300.0; x = D.c[i]
                can = self.adds < NADD and abs(ctx.pos) < MAXQ and off[i] <= 1230
                val = False
                if can:
                    if MODE == 'profit':
                        val = (x - self.e0) * s >= (self.adds + 1) * STEP * a
                    else:
                        val = od is not None and 'stop' in od and (x - ctx.avg) * s > 0 and \
                              (prev_engine_stop is None or (od['stop'] - prev_engine_stop) * s > 0)
                if val:
                    add = min(ADD, MAXQ - abs(ctx.pos)); newq = abs(ctx.pos) + add
                    navg = (ctx.avg * abs(ctx.pos) + x * add) / newq
                    free = max(0.0, ctx.room - BUF)
                    pst = navg - s * (LR * free) / (newq * PT)            # whole trade loses at most LR x free
                    pst = self.tight(pst, stop, s)
                    if (x - pst) * s >= MIND * a:
                        self.adds += 1; self.wstop = pst; self.q = newq
                        return {'target': s * newq, 'stop': pst}
                if stop != ctx.stop and stop is not None:
                    return {'stop': stop}
                return None
        return W()
    return factory

if __name__ == '__main__':
    D = Data()
    show(backtest(make(**BEST, SIZE=1), data=D, room=1e12), 'base: 1 micro, no adds, no limit')
    show(backtest(make_pyr(), data=D, room=1e12), 'scale-in default, no limit')
    print(lookahead_check(make_pyr(), room=1e12))
