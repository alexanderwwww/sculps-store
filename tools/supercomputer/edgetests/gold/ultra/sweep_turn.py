# Liquidity-sweep turns for micro gold (MGC), built on harness.py.  Alex, 12 Dec 2026.
# Idea: gold runs the previous N-day high (or low), takes the stops resting there, then turns.
# We wait for the run (the "sweep"), wait for proof that it failed (confirmation), then trade the turn
# with the stop just beyond the sweep's extreme, sized from the stop distance and the wallet room.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *

WINDOWS = {   # NY clock windows for the confirmation bar (bar open time, minutes after midnight)
    'pm':   [(13 * 60 + 30, 16 * 60)],
    'asia': [(18 * 60, 24 * 60)],
    'pmasia': [(13 * 60 + 30, 16 * 60), (18 * 60, 24 * 60)],
    'ny':   [(8 * 60, 16 * 60)],
    'any':  [(0, 24 * 60)],
}

def make(N=5, WIN='any', CONF='brk', LB=4, CW=8, SB=3.0, MINS=10.0, MAXS=60.0,
         TGT='rr', F=0.5, RR=2.0, TRA=None, TRD=1.0, BE=None, HOLD=46,
         RISK=0.4, MAXM=40, GAP=20.0, GAPW=120.0, GBUF=150.0, FLATFRI=True, MAXTR=2, SIDE='both',
         ADDR=None, ADDF=0.5, NADD=1, ADDBE=True, ARISK=0.8, MIN1=0.8, FIX=None, WS=None, WE=None, W2S=None, W2E=None):
    """N: look-back days for the liquidity level. WIN: when the confirmation bar may print. CONF: 'rej' = a 30-min close back
    inside the level, 'brk' = a 30-min close beyond the low (high) of the LB bars before the sweep extreme (change of character).
    CW: bars after the sweep the confirmation may take. SB: stop buffer beyond the extreme (pts). MINS/MAXS: stop distance
    clamp/skip (pts). TGT: 'rr' (RR x stop), 'fib' (F retracement of extreme -> opposite side), 'opp' (opposite side of the
    N-day range), 'none'. TRA/TRD: trail after TRA x stop, trailing TRD x stop behind the best price. BE: move stop to entry
    after BE x stop. HOLD: max bars held. RISK: fraction of the live wallet room risked to the stop. GAP: pts of overnight gap
    the size must survive. GBUF: $ kept above the floor by the equity guard. FLATFRI: flat at Friday 16:30.
    ADDR/ADDF: one add (ADDF x the first size) once the trade is ADDR x stop in profit (stop then at entry)."""
    win = WINDOWS[WIN] if WS is None else [(WS, WE)]
    if W2S is not None: win = win + [(W2S, W2E)]
    def factory(D):
        nd = len(D.days)
        PH = [None] * nd; PL = [None] * nd
        for k in range(N, nd):
            PH[k] = max(D.dH[k - N:k]); PL[k] = min(D.dL[k - N:k])     # completed days only
        def in_win(i):
            m = D.hr[i] * 60 + D.mn[i]
            return any(a <= m < b for a, b in win)
        class S:
            def __init__(s):
                s.day = -1
                s.sw = {1: None, -1: None}        # active sweep per side: dict(lvl, ext, ei, si)
                s.trades_today = 0
                s.trade = None
            def on_bar(s, i, ctx):
                k = D.dayidx[i]
                if k != s.day:
                    s.day = k; s.trades_today = 0; s.sw = {1: None, -1: None}
                if PH[k] is None: return None
                h, l, c = D.h[i], D.l[i], D.c[i]
                # ---- manage an open trade
                if ctx.pos == 0 and s.trade is not None: s.trade = None       # stopped / taken / burned
                if ctx.pos != 0 and s.trade is None:                          # should not happen; flatten
                    return {'target': 0}
                if s.trade is not None:
                    t = s.trade; sd = t['side']; R = t['R']
                    t['bars'] += 1
                    if sd > 0: t['best'] = max(t['best'], h)
                    else: t['best'] = min(t['best'], l)
                    if t['entry'] is None: t['entry'] = ctx.avg
                    fav = (t['best'] - t['entry']) * sd
                    out = {}
                    if t['bars'] >= HOLD: return {'target': 0}
                    if FLATFRI and D.wd[i] == 4 and D.hr[i] == 16 and D.mn[i] == 0: return {'target': 0}
                    stop = t['stop']
                    if BE is not None and fav >= BE * R:
                        stop = max(stop, t['entry']) if sd > 0 else min(stop, t['entry'])
                    if TRA is not None and fav >= TRA * R:
                        tr = t['best'] - sd * TRD * R
                        stop = max(stop, tr) if sd > 0 else min(stop, tr)
                    tgt = ctx.pos
                    if ADDR is not None and t['adds'] < NADD and fav >= ADDR * R * (t['adds'] + 1) and not D.is_day_last(i):
                        add = max(1, int(round(t['size0'] * ADDF)))
                        st2 = (max(stop, t['entry']) if sd > 0 else min(stop, t['entry'])) if ADDBE else stop
                        newp = min(MAXM, abs(ctx.pos) + add)
                        # the add must keep the loss to the stop inside ARISK x the live room
                        while newp > abs(ctx.pos) and newp * PT * abs(c - st2) + newp * 5.1 > ARISK * ctx.room: newp -= 1
                        if newp > abs(ctx.pos):
                            tgt = sd * newp; stop = st2; t['adds'] += 1
                    # overnight: size must survive GAP pts beyond the stop
                    if D.is_day_last(i):
                        p = abs(tgt)
                        g = GAPW if D.wd[i] == 4 else GAP
                        while p > 0 and p * PT * (abs(c - stop) + g) > 0.9 * ctx.room: p -= 1
                        tgt = sd * p
                        if p == 0: return {'target': 0}
                    # equity guard: never let the stop sit below floor + GBUF
                    p = abs(tgt)
                    gpx = c + (ctx.floor + GBUF - ctx.equity) / (sd * p * PT)
                    stop = max(stop, gpx) if sd > 0 else min(stop, gpx)
                    t['stop'] = stop
                    out['stop'] = round(stop, 2)
                    if tgt != ctx.pos: out['target'] = tgt
                    return out
                # ---- flat: look for sweeps and confirmations
                for sd in (1, -1):        # sd = +1: the LOW was swept -> long; -1: the HIGH was swept -> short
                    lvl = PL[k] if sd > 0 else PH[k]
                    sw = s.sw[sd]
                    took = (l < lvl) if sd > 0 else (h > lvl)
                    if sw is None:
                        if took: s.sw[sd] = {'lvl': lvl, 'ext': (l if sd > 0 else h), 'ei': i, 'si': i}
                        continue
                    # extend the sweep extreme
                    if (sd > 0 and l < sw['ext']) or (sd < 0 and h > sw['ext']):
                        sw['ext'] = l if sd > 0 else h; sw['ei'] = i
                    if i - sw['ei'] > CW:          # stalled too long since the extreme: forget it
                        s.sw[sd] = None; continue
                if s.trades_today >= MAXTR: return None
                best = None
                for sd in (1, -1):
                    if SIDE == 'long' and sd < 0: continue
                    if SIDE == 'short' and sd > 0: continue
                    sw = s.sw[sd]
                    if sw is None or not in_win(i): continue
                    if CONF == 'rej':
                        ok = (c > sw['lvl']) if sd > 0 else (c < sw['lvl'])
                    else:
                        a = max(D.day_first[k] - 48, sw['ei'] - LB)
                        ref = [D.h[j] for j in range(a, sw['ei'])] if sd > 0 else [D.l[j] for j in range(a, sw['ei'])]
                        if not ref: continue
                        ok = (c > max(ref)) if sd > 0 else (c < min(ref))
                    if not ok: continue
                    stop = sw['ext'] - sd * SB
                    dist = (c - stop) * sd
                    if dist > MAXS or dist <= 0: s.sw[sd] = None; continue
                    if dist < MINS: dist = MINS; stop = c - sd * MINS
                    best = (sd, stop, dist, sw); break
                if best is None: return None
                sd, stop, dist, sw = best
                size = int(min(MAXM, (RISK * ctx.room) // (dist * PT + 5.1)))
                if FIX: size = FIX
                if D.is_day_last(i):      # entering right before the daily break: the size must survive the gap
                    while size > 0 and size * PT * (dist + (GAPW if D.wd[i] == 4 else GAP)) > 0.9 * ctx.room: size -= 1
                if size < 1 and MIN1 and (dist * PT + 5.1) <= MIN1 * (ctx.room - 50.0) and not D.is_day_last(i): size = 1
                if size < 1: return None
                if FLATFRI and D.wd[i] == 4 and D.hr[i] * 60 + D.mn[i] >= 15 * 60: return None
                if TGT == 'rr': take = c + sd * RR * dist
                elif TGT == 'fib':
                    opp = PH[k] if sd > 0 else PL[k]
                    take = sw['ext'] + F * (opp - sw['ext'])
                    if (take - c) * sd < 0.5 * dist: take = c + sd * 0.5 * dist
                elif TGT == 'opp':
                    take = PH[k] if sd > 0 else PL[k]
                    if (take - c) * sd < dist: take = c + sd * dist
                else: take = None
                s.trade = {'side': sd, 'stop': stop, 'R': dist, 'best': c, 'entry': None, 'bars': 0, 'adds': 0, 'size0': size}
                s.trades_today += 1; s.sw[sd] = None
                od = {'target': sd * size, 'stop': round(stop, 2)}
                if take is not None: od['take'] = round(take, 2)
                return od
        return S()
    return factory

# Chosen on the IS period only (Jul 2025 - Jun 2026), from a plateau where every +-20% move of every number stayed
# burn-free and profitable; then looked at the held-out last 6 months once.
BEST = dict(N=10, WS=780, WE=990, CONF='rej', CW=5, SB=3.0, MINS=10.0, MAXS=100.0, TGT='fib', F=0.618, HOLD=70, BE=2.0,
            RISK=0.25, MIN1=0.3, ADDR=1.0, ADDF=3.0, NADD=3, ADDBE=False, ARISK=0.5, GAP=20.0, GAPW=120.0, GBUF=150.0,
            FLATFRI=False, MAXTR=2, MAXM=40)

if __name__ == '__main__':
    p = dict(BEST)
    show(backtest(make(**p), model='A', flat_weekend=False), f'sweep_turn {p} model A weekend False')
    show(backtest(make(**p), model='A', flat_weekend=True), f'sweep_turn {p} model A weekend True')
    print('look-ahead check:', lookahead_check(make(**p)))
