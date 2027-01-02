# Alex 13 Dec 2026: "maybe you enter at the wrong time". Same system; the entry is only allowed when the decision bar
# starts between EARLY and LATE (minutes since 18:00 NY; fill = next 30-min open, so 900 -> fills 09:30, 930 -> 10:00).
# An earlier entry signal is held (a phantom position is shown to the system so its stop/adds keep working) and filled at
# the first allowed bar if the phantom stop has not been hit; it is dropped at the end of the day.
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pyr13 import *
import eng
class _C: pass
def timed(inner_factory, EARLY=930, LATE=1230):
    def factory(D):
        I = inner_factory(D); off = eng.offs(D)
        class T:
            def __init__(self): self.pt = 0; self.ps = None; self.pa = None; self.pk = None
            def on_bar(self, i, ctx):
                k = D.dayidx[i]
                if self.pt and (self.pk != k):
                    self.pt = 0
                if self.pt and self.ps is not None and ((self.pt > 0 and D.l[i] <= self.ps) or (self.pt < 0 and D.h[i] >= self.ps)):
                    self.pt = 0                                   # the phantom trade would have been stopped
                c2 = ctx
                if self.pt and ctx.pos == 0:
                    c2 = _C(); [setattr(c2, a, getattr(ctx, a)) for a in ('equity', 'floor', 'room', 'blocked', 'take')]
                    c2.pos = self.pt; c2.avg = self.pa; c2.stop = self.ps
                od = I.on_bar(i, c2)
                if ctx.pos != 0 or not (self.pt or (od and od.get('target'))):
                    return od
                tgt = od['target'] if od and 'target' in od else self.pt
                if od and 'stop' in od: self.ps = od['stop']
                if tgt == 0: self.pt = 0; return None
                if EARLY <= off[i] <= LATE and not ctx.blocked:
                    self.pt = 0; return {'target': tgt, 'stop': self.ps}
                if not self.pt: self.pa = D.c[i]; self.pk = k
                self.pt = tgt
                return None
        return T()
    return factory
