# Alex 13 Dec: "The whole thing is about your validation." Entry allowed only when the 30-min (and optionally 1h / 4h)
# structure already points the trade's way at the entry close. Otherwise the trade is skipped for that day.
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pyr13 import *
import eng
def need(base, TFS=((30, 1),)):
    def factory(D):
        B = base(D); V = [eng.structure(D, tf, L, 'c30')[2] for tf, L in TFS]
        class F:
            def __init__(self): self.skip = False
            def on_bar(self, i, ctx):
                od = B.on_bar(i, ctx)
                if od and od.get('target') and ctx.pos == 0:
                    s = 1 if od['target'] > 0 else -1
                    if not all(v[i] == s for v in V): return None
                return od
        return F()
    return factory
