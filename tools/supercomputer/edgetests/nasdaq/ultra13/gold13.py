# Alex 13 Dec 2026: "as the account grows, increase the size and increase the stop loss... week by week, golden ratio rule
# on the increase". Every Monday: if last week closed green and the cushion (room) covers the next level, size steps up one
# golden-ratio level (x1, x1.618, x2.618, x4.236, x6.854, x11.09); a red week steps down one level (DOWN='step') or back to x1
# (DOWN='reset'). The multiplier is fixed per trade at its entry. The day stop grows with the level (DS x level) when
# SCALE_DS, else stays at the firm's fixed $3,000. Trade stops are in points, so their dollar size grows with the size.
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from tim13 import *
LV = [1.0, 1.618, 2.618, 4.236, 6.854, 11.09]
class _C: pass
def golden(inner_factory, ROOMPER=5000.0, DOWN='step', DS=3000.0, SCALE_DS=True, CAP=100):
    def factory(D):
        I = inner_factory(D)
        class G:
            def __init__(self):
                self.lv = 0; self.wk = None; self.wk_eq = 0.0; self.m = 1.0; self.side = 0
                self.day = None; self.sod = 0.0; self.dead = None; self.lvl_log = []
            def on_bar(self, i, ctx):
                k = D.dayidx[i]; wk = D.days[k].isocalendar()[:2]
                if wk != self.wk:
                    if self.wk is not None:
                        if ctx.equity > self.wk_eq and self.lv + 1 < len(LV) and ctx.room >= ROOMPER * LV[self.lv + 1]: self.lv += 1
                        elif ctx.equity < self.wk_eq: self.lv = max(0, self.lv - 1) if DOWN == 'step' else 0
                    self.wk = wk; self.wk_eq = ctx.equity; self.lvl_log.append((D.days[k], LV[self.lv]))
                if self.day != k: self.day = k; self.sod = ctx.equity
                if SCALE_DS and ctx.pos and ctx.equity - self.sod <= -DS * self.m and self.dead != k:
                    self.dead = k; self.side = 0
                    I.on_bar(i, ctx); return {'target': 0, 'stop': None}
                if self.dead == k and ctx.pos == 0:
                    I.on_bar(i, ctx); return None
                od = I.on_bar(i, ctx)
                if od and 'target' in od:
                    t = od['target']
                    if t == 0: self.side = 0; return od
                    s = 1 if t > 0 else -1
                    if ctx.pos == 0 or s != self.side: self.side = s; self.m = LV[self.lv]
                    od = dict(od); od['target'] = s * min(CAP, int(round(abs(t) * self.m)))
                return od
        g = G(); factory.last = g; return g
    return factory
