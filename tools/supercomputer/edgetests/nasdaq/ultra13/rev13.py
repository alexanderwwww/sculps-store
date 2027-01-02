# Alex 13 Dec 2026: "when you are losing too much, on the 70% win rate, now try to reverse, and try all the sizes".
# On top of the 3+12 (or 10+20, 30+20) Nasdaq system: when the open trade loses TRIG dollars (or its stop is hit),
# close it and open the OPPOSITE side with RQ micros at the next 30-min open; that reversal has a stop at -RSTOP dollars,
# optional take at +RTAKE dollars, and is closed before 16:00 NY like everything else. One reversal per day.
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pyr13 import *
import eng
class _C: pass
def make_rev(base, TRIG='stop', RQ='same', RSTOP=2000.0, RTAKE=None):
    def factory(D):
        B = base(D); off = eng.offs(D)
        VS = {(tf, L): eng.structure(D, tf, L, 'c30')[2] for tf, L in ((30, 1), (30, 2), (60, 2))}
        def co(i):
            lo = eng._LASTOFF.get(D.days[D.dayidx[i]], 1320); return 1290 if lo >= 1320 else lo - 30
        class R:
            def __init__(self): self.mode = 0; self.lastpos = 0; self.revday = None; self.flat_sent = False
            def on_bar(self, i, ctx):
                k = D.dayidx[i]
                if self.mode:                                   # in a reversal trade
                    if ctx.pos == 0: self.mode = 0; self.lastpos = 0
                    elif off[i] >= co(i) and off[i] < 1350:
                        self.mode = 0; self.lastpos = 0; return {'target': 0, 'stop': None}
                    else:
                        fake = _C(); [setattr(fake, a, getattr(ctx, a)) for a in ('equity', 'floor', 'room', 'blocked', 'stop', 'take', 'avg')]
                        fake.pos = 0; B.on_bar(i, fake)            # keep the base's clock running, ignore its orders
                        return None
                stopped = self.lastpos != 0 and ctx.pos == 0
                od = B.on_bar(i, ctx)
                rev = None
                inwin = 900 <= off[i] <= co(i) - 30
                if self.revday != k and inwin and not ctx.blocked:
                    if TRIG == 'stop' and stopped and not (od and od.get('target')):
                        rev = -self.lastpos
                    elif isinstance(TRIG, tuple) and ctx.pos and (D.c[i] - ctx.avg) * ctx.pos < 0 and VS[TRIG][i] == (-1 if ctx.pos > 0 else 1) and VS[TRIG][i-1] != VS[TRIG][i]:
                        rev = -ctx.pos                              # the market validates the other way while we lose
                    elif not isinstance(TRIG, tuple) and TRIG != 'stop' and ctx.pos and (D.c[i] - ctx.avg) * ctx.pos * PT <= -TRIG:
                        rev = -ctx.pos
                if rev:
                    s = 1 if rev > 0 else -1
                    q = abs(rev) if RQ == 'same' else RQ
                    x = D.c[i]
                    st = x - s * RSTOP / (q * PT)
                    out = {'target': s * q, 'stop': st}
                    if RTAKE: out['take'] = x + s * RTAKE / (q * PT)
                    self.mode = s; self.revday = k; self.lastpos = s * q
                    return out
                self.lastpos = ctx.pos if not (od and 'target' in od) else od['target']
                return od
        return R()
    return factory
