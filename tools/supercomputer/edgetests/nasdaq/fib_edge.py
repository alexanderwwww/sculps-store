# Alex, 13 Dec 2026: "apply a Fibonacci per month and try to long or short the edges of the Fibonacci" (on Nasdaq).
# The month's Fibonacci = the swing low L to the swing high H of a month (R = H - L, levels L + x*R).
#   MODE 'prevmonth': L/H of the previous calendar month (fixed for the whole month, known on its first bar).
#   MODE 'roll22' / 'roll44': L/H of the last 22 / 44 completed trading days (updates every day).
# EDGES: bottom edge = L + Z*R, top edge = H - Z*R (Z = 0 means the 0% / 100% lines themselves).
# ENTRY  'touch' : a 30-min bar CLOSES at/beyond the edge -> enter at the next bar's open (long bottom, short top).
#        'reject': a 30-min bar trades through the edge and CLOSES back inside (sweep + reclaim) -> enter next open.
# EXIT   take at 'mid' (0.5), '382' (0.382 from the entry edge) or 'opp' (the opposite edge); stop SL*R beyond
#        the 0/100% line (SL None = no stop); optional MAXD trading days time exit; FLAT=True closes 16:00 NY daily
#        (Lucid / Tradeify / FundedNext style) and takes no entries 15:30-18:00 NY.
# After a stop, the same side is blocked until the range changes (next month for prevmonth, COOL days for rolling).
# Only completed days build the range; orders fill at the next bar's open (harness rule): no look-ahead.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness_any import *

def ranges(D, MODE):
    """(L, H) for every trading day k, from days strictly before k."""
    out = [None] * len(D.days)
    if MODE == 'prevmonth':
        bym = {}
        for k, d in enumerate(D.days):
            bym.setdefault((d.year, d.month), []).append(k)
        keys = sorted(bym)
        for j, m in enumerate(keys):
            if j == 0: continue
            pk = bym[keys[j - 1]]
            L = min(D.dL[x] for x in pk); H = max(D.dH[x] for x in pk)
            for k in bym[m]: out[k] = (L, H, m)
    else:
        N = int(MODE[4:])
        for k in range(N, len(D.days)):
            L = min(D.dL[k - N:k]); H = max(D.dH[k - N:k])
            out[k] = (L, H, k)
    return out

def make(MODE='prevmonth', Z=0.0, ENTRY='reject', EXIT='mid', SL=0.236, SIZE=20, RISK=None, MAXD=None,
         FLAT=False, COOL=5, BUF=150.0):
    def factory(D):
        RG = ranges(D, MODE)
        class S:
            def __init__(self):
                self.block = {1: None, -1: None}; self.entry_k = None; self.side = 0
            def on_bar(self, i, ctx):
                k = D.dayidx[i]; r = RG[k]
                hr, mn = D.hr[i], D.mn[i]
                late = FLAT and ((hr == 15 and mn >= 30) or hr == 16 or hr == 17)
                if ctx.pos != 0:
                    if FLAT and hr == 15 and mn == 30:
                        return {'target': 0}
                    if MAXD is not None and self.entry_k is not None and k - self.entry_k >= MAXD and D.is_day_last(i):
                        return {'target': 0}
                    return None
                # flat: was the last trade stopped? (stop recorded by the harness as ctx.stop None; we track via block)
                if r is None or late: return None
                L, H, tag = r; R = H - L
                if R <= 0: return None
                lo_edge = L + Z * R; hi_edge = H - Z * R
                c, h, l = D.c[i], D.h[i], D.l[i]
                sig = 0
                if ENTRY == 'touch':
                    if c <= lo_edge: sig = 1
                    elif c >= hi_edge: sig = -1
                else:
                    if l <= lo_edge and c > lo_edge: sig = 1
                    elif h >= hi_edge and c < hi_edge: sig = -1
                if sig == 0: return None
                b = self.block[sig]
                if b is not None:
                    if MODE == 'prevmonth' and b == tag: return None
                    if MODE != 'prevmonth' and k - b < COOL: return None
                if sig == 1:
                    stop = None if SL is None else L - SL * R
                    take = L + (0.5 if EXIT == 'mid' else 0.382 if EXIT == '382' else 1.0 - Z) * R
                    if stop is not None and stop >= c: return None
                    if take <= c: return None
                else:
                    stop = None if SL is None else H + SL * R
                    take = H - (0.5 if EXIT == 'mid' else 0.382 if EXIT == '382' else 1.0 - Z) * R
                    if stop is not None and stop <= c: return None
                    if take >= c: return None
                if RISK is not None and stop is not None:
                    q = int(RISK * max(0.0, ctx.room - BUF) / (abs(c - stop) * PT))
                    q = min(40, q)
                    if q < 1: return None
                else:
                    q = SIZE
                self.entry_k = k; self.side = sig
                self.pending_tag = (sig, tag if MODE == 'prevmonth' else k)
                od = {'target': sig * q, 'take': take}
                if stop is not None: od['stop'] = stop
                return od
        s = S()
        # wrap to learn about stops: if we were in a trade and now flat with the price beyond the stop side, block it
        inner = s.on_bar
        state = {'last_pos': 0, 'last_side': 0}
        def on_bar(i, ctx):
            if state['last_pos'] != 0 and ctx.pos == 0 and SL is not None:
                # left the trade: blocked if it ended on the stop side of the entry edge (loss), judged by price vs range
                k = D.dayidx[i]; r = RG[k]
                if r is not None:
                    L, H, tag = r
                    if (state['last_side'] == 1 and D.c[i] < L) or (state['last_side'] == -1 and D.c[i] > H):
                        s.block[state['last_side']] = tag if MODE == 'prevmonth' else k
            od = inner(i, ctx)
            state['last_pos'] = ctx.pos if od is None or 'target' not in od else od['target']
            if state['last_pos'] != 0: state['last_side'] = 1 if state['last_pos'] > 0 else -1
            return od
        s.on_bar = on_bar
        return s
    return factory

if __name__ == '__main__':
    show(backtest(make(), room=1e12), 'fib edge default, 20 MNQ, no limit')
    print(lookahead_check(make(), room=1e12))
