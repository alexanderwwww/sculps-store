# Wednesday family in harness form, scale-free (thresholds in % of price) so it runs on gold and Nasdaq alike.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness_any import *
def fib_sure(D, k, s, N=22):
    seg = range(k - N, k + 1)
    hk = max(seg, key=lambda j: D.dH[j]); lk = min(seg, key=lambda j: D.dL[j])
    H, L = D.dH[hk], D.dL[lk]; up = lk < hk; pos = (D.dC[k] - L) / (H - L) if H > L else .5
    if up: return (0.382 <= pos <= 0.95) if s > 0 else (pos < 0.214)
    return (0.05 <= pos <= 0.618) if s < 0 else (pos > 0.786)
def make(SIZE=20, FIB=False, CHASE=None, ADD=0, MAXM=40, TRIG=None, FLOOR=None):
    """SIZE micros at Wednesday's close on the side of Wednesday's candle; FIB = month Fibonacci filter; CHASE = skip if last
    week already ran > CHASE % our way; ADD = micros added at each later daily close that closes our way while in profit;
    TRIG/FLOOR (% of price): once price is TRIG% above the average entry, exit all if it falls back to FLOOR% above average."""
    def factory(D):
        class S:
            side = 0; en = 0.0; armed = False
            def on_bar(self, i, ctx):
                k = D.dayidx[i]
                if ctx.pos == 0: self.side = 0
                if D.is_day_last(i) and D.wd[i] == 2 and k >= 23:
                    s = 1 if D.dC[k] > D.dO[k] else -1
                    ok = True
                    if FIB and not fib_sure(D, k, s): ok = False
                    if CHASE is not None and k >= 5 and (D.dO[k] - D.dO[k - 5]) * s / D.dO[k - 5] * 100 > CHASE: ok = False
                    self.armed = False
                    if not ok:
                        self.side = 0; return {'target': 0, 'stop': None}
                    self.side = s; self.en = D.c[i]
                    return {'target': s * SIZE, 'stop': None}
                if self.side and ctx.pos:
                    s = self.side; od = {}
                    if TRIG is not None and not self.armed and s * (D.c[i] - ctx.avg) / ctx.avg * 100 >= TRIG:
                        self.armed = True
                    if self.armed:
                        od['stop'] = ctx.avg * (1 + s * FLOOR / 100)
                    if ADD and D.is_day_last(i) and D.wd[i] != 2 and k >= 1:
                        if s * (D.dC[k] - D.dC[k - 1]) > 0 and s * (D.c[i] - self.en) > 0 and abs(ctx.pos) < MAXM:
                            od['target'] = s * min(MAXM, abs(ctx.pos) + ADD)
                    return od or None
                return None
        return S()
    return factory
