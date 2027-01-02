# risk_engine: money management for micro gold (MGC) on the shared harness. Alex, 12 Dec 2026.
# Two known signals share one wallet:
#   'wed' : Wednesday's daily candle + month Fibonacci filter + chase skip, entered at Wednesday's close, held up to a week.
#   'dt'  : 1-day swing structure trend (higher highs + higher lows = long), entered at 04:00 NY with a 4-hour confirm,
#           a day trade (stop, take profit, profit lock, time exit, one re-entry).
# The engine around them: ATR-sized stops, size from the wallet room with a reserve that keeps 1 micro tradable,
# a cover check at 16:30 NY so stop + an overnight / weekend gap can never reach the floor, pyramiding only while the
# room can carry it, a stop that only ever moves our way, partial profit, smaller size after losing streaks.
# Every decision uses bars <= i and daily candles that are already closed.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *

WALLET = 2000.0     # the wallet rule itself (trailing max loss, room is never above this at the 17:00 mark); not tuned

DEFAULTS = dict(
    USE_WED=1, USE_DT=1, ATRN=10,
    # ---- wallet engine (shared)
    BUF=150.0,            # $ never touched between any stop and the wallet floor
    RESERVE=400.0,        # sizing risks a share of (room - RESERVE); below it only 1 micro trades (if it fits)
    DGAP=35.0,            # pts of overnight gap a held position must survive beyond its stop (decided 16:30 NY)
    WGAP=130.0,           # pts of weekend gap (Friday 16:30 NY)
    LASTM=10.0,           # pts margin for the last 30-min bar between the 16:30 check and the 17:00 mark
    MAXM=40,
    MINST=0.0,            # room too small for 1 micro at the normal stop: trade 1 micro with a stop of SHF x what the room allows,
    SHF=0.5,              # if that is >= MINST pts (0 = off)
    MINF=1.0,             # the 1-micro minimum trade is taken only if its stop loss is <= MINF x (room - BUF): low room waits
                          # for calmer days (smaller ATR stops) instead of betting what is left
    LCUT=0, LCUTF=0.5,    # after LCUT losing trades in a row, risk x LCUTF until a winner (0 = off)
    # ---- Wednesday trade
    FN=26, FLO=0.30, FHI=1.0, FBRK=0.30, CHASE=100.0,
    WSTOP=1.2,            # initial stop, ATR (mean daily range of the last ATRN closed days)
    WRISK=0.6,            # share of (room - RESERVE) lost at the initial stop
    WBE=0.0, WBEOFF=0.05, # once the best close is +WBE ATR, stop to entry + WBEOFF ATR (0 = off)
    WACT=0.6, WTRAIL=0.6, # once +WACT ATR, stop trails WTRAIL ATR behind the best close (0 = off)
    WADD=0, WARISK=1.0, WADDMIN=0.3,   # pyramid at 16:30: up to WADD micros a day, total size kept within WARISK x cover
    WTP1=0.0, WPFRAC=0.5, # at +WTP1 ATR take WPFRAC of the position (0 = off)
    WTP=0.0,              # take all at +WTP ATR (0 = off)
    WMAXD=0,              # out after WMAXD trading days (0 = only the next Wednesday)
    WREENTER=0,           # after a stop-out, re-enter at a later close of the same week if price is back past the Wednesday close
    # ---- day-trend trade
    EH=4,                 # entry hour NY (fills at EH:00)
    H4=1,                 # require the 22:00-02:00 NY 4-hour candle to close the trade's way
    TCHASE=1.0,           # skip if the last 2 closed days already ran TCHASE ATR the trade's way (0 = off)
    DSL=0.3, DTP=1.5,     # stop / take profit, ATR
    DRISK=0.5,            # share of (room - RESERVE) lost at the stop
    DLOCKA=0.5, DLOCKF=0.3,   # once +DLOCKA ATR (best price), stop locks DLOCKF of the best open profit
    HOLD=37,              # 30-min bars max in the trade
    DADD=0, DSTEP=0.25, DARISK=0.6, DADDF=1.0,   # pyramid inside the day: after each +DSTEP ATR (30-min close past the
                          # last entry) add up to DADDF x the first size, total loss at the stop <= DARISK x (room - BUF)
    DRE=1, DREWAIT=6,     # re-entries per day after an exit, bars to wait
    WAGREE=1.0, WAGAINST=1.0,   # day trade risk x WAGREE when it agrees with this week's Wednesday side, x WAGAINST when
                          # it is against it (0 = skip), x 1 when the week has no side
    DTP1=0.0, DPFRAC=0.5, # day trade: at +DTP1 ATR take DPFRAC of the position, the rest runs to DTP / lock / time (0 = off)
    DSTRUCT=0, DSB=0.05, DSMIN=0.15, DSMAX=0.6,   # 1 = stop under the session low since 18:00 (long) - DSB ATR, distance
                          # clipped to [DSMIN, DSMAX] ATR, instead of the fixed DSL
)

import datetime as _dt
def _nth_wd(y, m, wd, n):                  # n-th weekday wd (0=Mon) of month m; n=-1 = last
    if n > 0:
        d = _dt.date(y, m, 1); d += _dt.timedelta((wd - d.weekday()) % 7); return d + _dt.timedelta(7 * (n - 1))
    d = _dt.date(y, m + 1, 1) - _dt.timedelta(1) if m < 12 else _dt.date(y, 12, 31)
    return d - _dt.timedelta((d.weekday() - wd) % 7)
def _observed(d):
    return d - _dt.timedelta(1) if d.weekday() == 5 else (d + _dt.timedelta(1) if d.weekday() == 6 else d)
def early_close(d):
    """CME metals early-close (US holiday) sessions, from the published calendar rules (known in advance)."""
    y = d.year
    th = _nth_wd(y, 11, 3, 4)
    days = {_observed(_dt.date(y, 6, 19)), _observed(_dt.date(y, 7, 4)), _nth_wd(y, 9, 0, 1), th, th + _dt.timedelta(1),
            _dt.date(y, 12, 24), _nth_wd(y, 1, 0, 3), _nth_wd(y, 2, 0, 3), _nth_wd(y, 5, 0, -1)}
    return d in days

def make(**kw):
    P = dict(DEFAULTS); P.update(kw)
    def factory(D):
        nd = len(D.days); N = max(1, int(round(P['ATRN'])))
        atr = [None] * nd                     # atr[k]: mean range of days k-N+1..k  (FINAL at the close of day k)
        for k in range(N - 1, nd):
            atr[k] = sum(D.dH[j] - D.dL[j] for j in range(k - N + 1, k + 1)) / N
        trend = [0] * nd; sh = []; sl = []    # trend[k]: 1-day swing structure from days <= k (FINAL at the close of day k)
        for k in range(nd):
            j = k - 1
            if j >= 1:
                if D.dH[j] >= D.dH[j - 1] and D.dH[j] >= D.dH[k]: sh.append(j)
                if D.dL[j] <= D.dL[j - 1] and D.dL[j] <= D.dL[k]: sl.append(j)
            if len(sh) >= 2 and len(sl) >= 2:
                a, b = D.dH[sh[-1]], D.dH[sh[-2]]; c, d = D.dL[sl[-1]], D.dL[sl[-2]]
                if a > b and c > d: trend[k] = 1
                elif a < b and c < d: trend[k] = -1
        def fib_ok(k, s):
            n = max(2, int(round(P['FN'])))
            if k - n + 1 < 0: return False
            seg = range(k - n + 1, k + 1)
            hk = max(seg, key=lambda j: D.dH[j]); lk = min(seg, key=lambda j: D.dL[j])
            H = D.dH[hk]; L = D.dL[lk]
            if H <= L: return False
            x = (D.dC[k] - L) / (H - L); up = lk < hk
            lo, hi, brk = P['FLO'], P['FHI'], P['FBRK']
            if up: return (lo <= x <= hi) if s > 0 else (x < brk)
            return (1 - hi <= x <= 1 - lo) if s < 0 else (x > 1 - brk)
        def wed_signal(k):                    # at Wednesday's close (day k complete)
            s = 1 if D.dC[k] > D.dO[k] else -1
            if not fib_ok(k, s): return 0
            if P['CHASE'] > 0 and k >= 5 and s * (D.dC[k] - D.dC[k - 5]) > P['CHASE']: return 0
            return s
        def h4_dir(i):                        # the 22:00-02:00 NY block of the current trading day, if it is closed by bar i
            k = D.dayidx[i]; f = D.day_first[k]
            a = None; b = None
            for j in range(f, i + 1):
                m = D.hr[j] * 60 + D.mn[j]
                if a is None and m == 22 * 60: a = j
                if m == 1 * 60 + 30: b = j
            if a is None or b is None: return 0
            return 1 if D.c[b] > D.o[a] else -1
        tmin = (int(round(P['EH'] * 2)) * 30 - 30) % 1440     # EH rounded to the half hour
        early = [early_close(d) for d in D.days]      # exchange calendar, known in advance
        def dt_signal(i, k):                  # at the bar that closes at EH:00 of trading day k: closed days are <= k-1
            if k < 3 or atr[k - 1] is None: return 0
            s = trend[k - 1]
            if not s: return 0
            if P['TCHASE'] > 0 and s * (D.dC[k - 1] - D.dC[k - 3]) > P['TCHASE'] * atr[k - 1]: return 0
            if P['H4'] and h4_dir(i) != s: return 0
            return s
        class S:
            def __init__(s):
                s.kind = None; s.stop = None; s.best = None; s.ent_k = None; s.ent_i = None; s.u = None
                s.part = False; s.lastpos = 0; s.losses = 0; s.eq_in = None
                s.wk_k = None; s.wk_side = 0; s.wk_px = None; s.stopped_wed = False
                s.dt_day = None; s.dt_sig = 0; s.dt_re = 0; s.dt_end = None; s.last_exit = -10 ** 9
            # ---------- helpers
            def realized(s, ctx, c):
                return ctx.equity - (ctx.pos * PT * (c - ctx.avg) if ctx.pos else 0.0)
            def guard(s, ctx, c, extra):
                """price where equity (exit cost paid) = floor + BUF + extra for the open position."""
                pos = ctx.pos
                return ctx.avg + (ctx.floor + P['BUF'] + extra + abs(pos) * SIDE_COST - s.realized(ctx, c)) / (pos * PT)
            def cover(s, room, dist, gap):
                """largest size whose loss at the stop (plus a gap) keeps equity above floor + BUF."""
                return int(max(0.0, room - P['BUF']) // (PT * (dist + gap) + 2 * SIDE_COST))
            def mult(s):
                return P['LCUTF'] if (P['LCUT'] > 0 and s.losses >= P['LCUT']) else 1.0
            def gap_for(s, i):
                return P['WGAP'] if D.wd[i] == 4 else P['DGAP']
            def book(s, eq):
                if s.eq_in is not None: s.losses = s.losses + 1 if eq < s.eq_in else 0
                s.eq_in = None; s.kind = None; s.stop = None; s.part = False
            def tighter(s, sd, a, b):
                if a is None: return b
                if b is None: return a
                return max(a, b) if sd > 0 else min(a, b)
            # ---------- entry (also re-sizes / takes over an open position)
            def enter(s, i, ctx, side, k, kind):
                c = D.c[i]; u = atr[k] if kind == 'wed' else atr[k - 1]
                if u is None: return None
                same = ctx.pos != 0 and (ctx.pos > 0) == (side > 0)
                room = min(ctx.room, WALLET) - (0 if same else abs(ctx.pos) * SIDE_COST)
                if kind == 'wed': dist = P['WSTOP'] * u; risk = P['WRISK']; gap = P['DGAP'] + P['LASTM']
                else:
                    dist = P['DSL'] * u; risk = P['DRISK']; gap = 0.0
                    if s.wk_side: risk *= P['WAGREE'] if s.wk_side == side else P['WAGAINST']
                    if risk <= 0: return None
                    if P['DSTRUCT']:
                        f0 = D.day_first[k]
                        ext = min(D.l[f0:i + 1]) if side > 0 else max(D.h[f0:i + 1])
                        dd = side * (c - ext) + P['DSB'] * u
                        dist = min(max(dd, P['DSMIN'] * u), P['DSMAX'] * u)
                n = int(risk * s.mult() * max(0.0, room - P['RESERVE']) // (PT * dist + 2 * SIDE_COST))
                cap = s.cover(room, dist, gap)
                if n < 1 and cap >= 1 and PT * dist + 2 * SIDE_COST <= P['MINF'] * (room - P['BUF']): n = 1
                if cap < 1 and P['MINST'] > 0:              # shrink the stop so 1 micro still fits the room
                    d2 = P['SHF'] * (room - P['BUF'] - 2 * SIDE_COST) / PT - gap
                    if d2 >= P['MINST']: dist = min(dist, d2); n = 1; cap = 1
                n = min(n, cap, int(P['MAXM']))
                if n < 1:
                    if ctx.pos and kind == 'wed':
                        s.book(ctx.equity - abs(ctx.pos) * SIDE_COST); return {'target': 0}
                    return None
                if ctx.pos and not same: s.book(ctx.equity - abs(ctx.pos) * SIDE_COST)
                if not same or s.eq_in is None: s.eq_in = ctx.equity - (0 if same else abs(ctx.pos) * SIDE_COST)
                s.kind = kind; s.best = c; s.ent_k = k; s.ent_i = i; s.u = u; s.part = False
                s.n0 = n; s.nadd = 0; s.addpx = c
                s.stop = c - side * dist
                if kind == 'wed':
                    tk = (c + side * P['WTP'] * u) if P['WTP'] > 0 else None
                else:
                    tk = c + side * P['DTP'] * u if P['DTP'] > 0 else None
                return {'target': side * n, 'stop': s.stop, 'take': tk}
            # ---------- the bar
            def on_bar(s, i, ctx):
                k = D.dayidx[i]; c = D.c[i]; last = D.is_day_last(i); pos = ctx.pos
                if s.lastpos != 0 and pos == 0:              # stopped / taken since the last bar
                    if s.kind == 'wed': s.stopped_wed = True
                    s.book(ctx.equity); s.last_exit = i
                s.lastpos = pos
                tm = D.hr[i] * 60 + D.mn[i]
                # cover check before the 17:00 mark: the 16:00 bar (fills 16:30); on CME early-close holidays every bar from 11:30
                pre = (tm == 16 * 60 or (early[k] and 11 * 60 + 30 <= tm <= 16 * 60)) and not last
                s.add_bar = tm == 16 * 60                       # pyramid adds only on the 16:00 bar
                sd = 1 if pos > 0 else (-1 if pos < 0 else 0)
                # ===== Wednesday close: the weekly decision (takes over anything open)
                if last and D.wd[i] == 2:
                    w = wed_signal(k)
                    s.wk_k = k; s.wk_side = w; s.wk_px = c; s.stopped_wed = False
                    if not P['USE_WED']: pass
                    elif w:
                        if not (pos and s.kind == 'wed' and sd == w):
                            return s.enter(i, ctx, w, k, 'wed')
                    elif pos and s.kind == 'wed':
                        s.book(ctx.equity - abs(pos) * SIDE_COST); return {'target': 0}
                if pos and s.kind == 'dt':
                    return s.manage_dt(i, ctx, k, c, last, pre, sd)
                if pos and s.kind == 'wed':
                    return s.manage_wed(i, ctx, k, c, last, pre, sd)
                if pos:                                       # unknown state (should not happen): flat
                    return {'target': 0}
                # ===== flat
                if P['USE_DT'] and tm == tmin:
                    s.dt_day = k; s.dt_sig = dt_signal(i, k); s.dt_re = 0; s.dt_end = i + int(round(P['HOLD']))
                    if s.dt_sig: return s.enter(i, ctx, s.dt_sig, k, 'dt')
                    return None
                if P['USE_DT'] and s.dt_day == k and s.dt_sig and s.dt_re < int(round(P['DRE'])) and i < s.dt_end - 4 \
                        and i - s.last_exit >= int(round(P['DREWAIT'])) and not pre and not last:
                    s.dt_re += 1
                    return s.enter(i, ctx, s.dt_sig, k, 'dt')
                if P['WREENTER'] and last and s.stopped_wed and s.wk_side and s.wk_k is not None and k > s.wk_k:
                    w = s.wk_side
                    if w * (c - s.wk_px) > 0 and w * (D.dC[k] - D.dC[k - 1]) > 0:
                        s.stopped_wed = False
                        return s.enter(i, ctx, w, k, 'wed')
                return None
            # ---------- day-trend management (every bar)
            def manage_dt(s, i, ctx, k, c, last, pre, sd):
                s.best = max(s.best, D.h[i]) if sd > 0 else min(s.best, D.l[i])
                if i - s.ent_i + 1 >= int(round(P['HOLD'])):
                    s.book(ctx.equity - abs(ctx.pos) * SIDE_COST); return {'target': 0}
                fav = sd * (s.best - ctx.avg)
                if P['DLOCKA'] > 0 and fav >= P['DLOCKA'] * s.u:
                    s.stop = s.tighter(sd, s.stop, ctx.avg + sd * P['DLOCKF'] * fav)
                od = {}
                if P['DTP1'] > 0 and not s.part and not last and sd * (c - ctx.avg) >= P['DTP1'] * s.u:
                    s.part = True
                    keep = int(abs(ctx.pos) * (1 - P['DPFRAC']))
                    if keep < 1: s.book(ctx.equity - abs(ctx.pos) * SIDE_COST); return {'target': 0}
                    return {'target': sd * keep}
                if P['DADD'] > 0 and not s.part and s.nadd < int(round(P['DADD'])) and not pre and not last and abs(ctx.pos) < P['MAXM'] \
                        and sd * (c - s.addpx) >= P['DSTEP'] * s.u:
                    dist = sd * (c - s.stop)
                    if dist > 0:
                        tot = int(P['DARISK'] * max(0.0, ctx.room - P['BUF']) // (PT * dist + 2 * SIDE_COST))
                        q = min(tot - abs(ctx.pos), max(1, int(s.n0 * P['DADDF'])), int(P['MAXM']) - abs(ctx.pos))
                        if q >= 1:
                            s.nadd += 1; s.addpx = c
                            return {'target': ctx.pos + sd * q, 'stop': s.stop}
                if pre:                                       # 16:30: what the room can carry through the close
                    dist = max(0.0, sd * (c - s.stop)) + P['LASTM']
                    cap = s.cover(min(ctx.room, WALLET), dist, s.gap_for(i))
                    if cap < abs(ctx.pos):
                        if cap == 0: s.book(ctx.equity - abs(ctx.pos) * SIDE_COST); return {'target': 0}
                        od['target'] = sd * cap
                st = s.stop
                if last: st = s.tighter(sd, st, s.guard(ctx, c, PT * abs(ctx.pos) * s.gap_for(i)))
                if sd * (c - st) <= 0:
                    s.book(ctx.equity - abs(ctx.pos) * SIDE_COST); return {'target': 0}
                if st != ctx.stop: od['stop'] = st
                return od or None
            # ---------- Wednesday management
            def manage_wed(s, i, ctx, k, c, last, pre, sd):
                pos = ctx.pos
                if P['WTP1'] > 0 and not s.part and not last and sd * (c - ctx.avg) >= P['WTP1'] * s.u:
                    s.part = True
                    keep = int(abs(pos) * (1 - P['WPFRAC']))
                    if keep < 1: s.book(ctx.equity - abs(pos) * SIDE_COST); return {'target': 0}
                    return {'target': sd * keep}
                if pre:
                    gap = s.gap_for(i); room = min(ctx.room, WALLET); tgt = abs(pos)
                    dist = max(0.0, sd * (c - s.stop)) + P['LASTM']
                    if P['WADD'] > 0 and s.add_bar and sd * (c - ctx.avg) >= P['WADDMIN'] * s.u and sd * (c - D.dC[k - 1]) > 0 and not s.part:
                        want = int(P['WARISK'] * s.mult() * max(0.0, room - P['BUF']) // (PT * (dist + gap) + 2 * SIDE_COST))
                        want = min(want, int(P['MAXM']), tgt + int(round(P['WADD'])))
                        if want > tgt: tgt = want
                    cap = s.cover(room - (max(0, tgt - abs(pos))) * SIDE_COST, dist, gap)
                    tgt = min(tgt, cap)
                    if tgt != abs(pos):
                        if tgt == 0: s.book(ctx.equity - abs(pos) * SIDE_COST); return {'target': 0}
                        return {'target': sd * tgt}
                    return None
                if not last: return None
                s.best = max(s.best, c) if sd > 0 else min(s.best, c)
                if P['WMAXD'] > 0 and k - s.ent_k >= int(round(P['WMAXD'])):
                    s.book(ctx.equity - abs(pos) * SIDE_COST); return {'target': 0}
                u = s.u; fav = sd * (s.best - ctx.avg); st = s.stop
                if P['WBE'] > 0 and fav >= P['WBE'] * u: st = s.tighter(sd, st, ctx.avg + sd * P['WBEOFF'] * u)
                if P['WTRAIL'] > 0 and fav >= P['WACT'] * u: st = s.tighter(sd, st, s.best - sd * P['WTRAIL'] * u)
                s.stop = st                                   # structural stop: only ever moves our way
                st = s.tighter(sd, st, s.guard(ctx, c, PT * abs(pos) * s.gap_for(i)))
                if sd * (c - st) <= 0:
                    s.book(ctx.equity - abs(pos) * SIDE_COST); return {'target': 0}
                if st != ctx.stop: return {'stop': st}
                return None
        return S()
    return factory

# Chosen 13 Dec 2026 on IS only (relog/c4_400.jsonl): objective = IS profit averaged over 5 start dates inside IS
# (Jul, Sep, Nov 2025, Jan, Mar 2026), each must stay profitable, unburned, still trading in the last IS quarter and end
# with room >= $700; plus +-20% single-parameter variants. Search log: relog/LOG.txt.
BEST = dict(DEFAULTS, USE_WED=1, BUF=150, RESERVE=1200, LASTM=10, LCUT=0, LCUTF=0.5, WSTOP=1.2, WRISK=1.0, WBE=0, WBEOFF=0.05, WACT=0.6, WTRAIL=0, WADD=2, WARISK=0.5, WADDMIN=0.6, WTP1=0, WPFRAC=0.3, WTP=1.2, WMAXD=5, WREENTER=1, EH=3.5, H4=1, TCHASE=0.9, DSL=0.2, DTP=1.5, DRISK=1.0, DLOCKA=0.3, DLOCKF=0.5, HOLD=37, DRE=1, DREWAIT=6, DADD=3, DSTEP=0.1, DARISK=0.4, DADDF=2.0, DGAP=30, WGAP=130, ATRN=10, FN=30, FLO=0.2, FBRK=0.214, CHASE=130, WAGREE=1.6, WAGAINST=0, DTP1=0, DPFRAC=0.5, MINF=1.0)
# Lower-profit alternative (the hand-set defaults, not searched): ALL +$30,975, OOS +$4,666, 0 burns, 84/84 +-20% variants
# burn-free and profitable (min +$13,263).
ALT_SAFE = dict(DEFAULTS)

if __name__ == '__main__':
    show(backtest(make(**BEST)), 'risk_engine BEST, model A, weekend False')
    show(backtest(make(**BEST), flat_weekend=True), 'risk_engine BEST, model A, weekend True')
    print('look-ahead check:', lookahead_check(make(**BEST)))
    print('look-ahead check (weekend True):', lookahead_check(make(**BEST), flat_weekend=True))
