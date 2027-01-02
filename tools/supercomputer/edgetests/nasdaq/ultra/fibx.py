# Alex, 13 Dec 2026: "apply a Fibonacci per month and try to long or short the edges of the Fibonacci" (Nasdaq, MNQ).
# Same idea as ../fib_edge.py, rebuilt to fit the real prop wallets:
#   month's Fibonacci = low L / high H of the last N completed trading days (N=22 ~ one month) or the previous calendar month.
#   bottom edge = L + Z*R, top edge = H - Z*R (R = H - L). Long a rejection of the bottom edge, short a rejection of the top edge.
#   ENTRY 'reject': a bar trades through the edge and CLOSES back inside -> market order, filled at the next bar's open.
#   STOP  'wick'  : just beyond the extreme of the bar that swept the edge, buffer SB*R  (tight, sized to the wallet)
#         'fib'   : SL*R beyond the 0% / 100% line (the old wide stop)
#         'entry' : SE*R from the decision close;  'edge': SE*R beyond the edge line
#   TAKE  TP = Fibonacci level of the range measured from the entry side (0.5 = mid, 0.618, 'opp' = the opposite edge)
#   PART  optional partial exit of PART of the size once a bar closes past level PL; BE = stop to entry after a move of BE x risk
#   FLAT  daily flat: order at the close of the bar ending 16:00 NY (filled 16:00), no entries after LATE or 16:00-18:00
#   SIZE  RISK x (ctx.room - BUF) / loss-per-contract at the stop, capped at QMAX micros (or FIX micros)
# Works on any bar file the harness reads (30, 15 or 5-minute): times are computed from the bar length.
# No look-ahead: the range uses completed days only, every decision uses bars <= i, fills at the next open (harness).
import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *

def ranges(D, MODE, N):
    out = [None] * len(D.days)
    if MODE == 'prevmonth':
        bym = {}
        for k, d in enumerate(D.days): bym.setdefault((d.year, d.month), []).append(k)
        keys = sorted(bym)
        for j in range(1, len(keys)):
            pk = bym[keys[j - 1]]
            L = min(D.dL[x] for x in pk); H = max(D.dH[x] for x in pk)
            up = min(pk, key=lambda x: D.dL[x]) < max(pk, key=lambda x: D.dH[x])
            for k in bym[keys[j]]: out[k] = (L, H, up)
    else:
        for k in range(N, len(D.days)):
            seg = range(k - N, k)
            kl = min(seg, key=lambda x: D.dL[x]); kh = max(seg, key=lambda x: D.dH[x])
            out[k] = (D.dL[kl], D.dH[kh], kl < kh)          # up = the month's low came before its high
    return out

def _nth(y, m, wd, n):
    """n-th weekday wd (0=Mon) of month m in year y; n=-1 = the last one."""
    import datetime as dt
    if n > 0:
        d = dt.date(y, m, 1); d += dt.timedelta(days=(wd - d.weekday()) % 7); return d + dt.timedelta(days=7 * (n - 1))
    d = dt.date(y, m + 1, 1) - dt.timedelta(days=1) if m < 12 else dt.date(y, 12, 31)
    return d - dt.timedelta(days=(d.weekday() - wd) % 7)

def _obs(d):
    import datetime as dt
    return d - dt.timedelta(days=1) if d.weekday() == 5 else d + dt.timedelta(days=1) if d.weekday() == 6 else d

def short_session(d):
    """CME equity-index futures trade a shortened session (ends ~13:00-13:15 New York) on US market holidays and the
    early-close days. Published exchange calendar, computed by rule (not from the price data)."""
    import datetime as dt
    y = d.year
    days = {_obs(dt.date(y, 1, 1)), _nth(y, 1, 0, 3), _nth(y, 2, 0, 3), _nth(y, 5, 0, -1), _obs(dt.date(y, 6, 19)),
            _obs(dt.date(y, 7, 4)), _nth(y, 9, 0, 1), _nth(y, 11, 3, 4), _nth(y, 11, 3, 4) + dt.timedelta(days=1),
            _obs(dt.date(y, 12, 25))}
    if dt.date(y, 7, 3).weekday() < 5: days.add(dt.date(y, 7, 3))
    if dt.date(y, 12, 24).weekday() < 5: days.add(dt.date(y, 12, 24))
    return d in days

def make(MODE='roll', N=22, Z=0.236, STOP='wick', SB=0.01, SL=0.118, MINR=0.0, MAXR=1.0, TP=0.5, PART=0.0, PL=0.5,
         BE=None, BEO=0.0, MAXT=2, MAXSIDE=1, WIN=(0, 1290), DELAY=0, FLAT=True, RISK=0.3, BUF=100.0, QMAX=40, FIX=None,
         GAP=None, CONF=1, LATE=15 * 60 + 30, SIDES=(1, -1), PBE=False, MAXD=None, SE=0.08, MIN1=0.0, SZ='cur', ROOM=2000.0, CAP=0.5, DIRF=None, CLV=None, DEPTH=None, RPMAX=None, RPMIN=None, COOL=0):
    def factory(D):
        RG = ranges(D, MODE, N)
        LOG.clear()
        SHORT = [short_session(d) for d in D.days]          # shortened sessions: flat 12:30, no fills after 12:00
        from collections import Counter                       # bar length in minutes: the most common spacing
        BL = Counter((D.t[j + 1] - D.t[j]) // 60 for j in range(min(D.n - 1, 400))).most_common(1)[0][0]
        class S:
            def __init__(self):
                self.day = None; self.ntr = 0; self.nside = {1: 0, -1: 0}
                self.sig = None          # pending signal waiting DELAY bars: (side, stop, take, bars_left)
                self.tr = None           # open trade: dict(side, entry_px, stop, risk, part_done, be_done)
                self.last_target = 0
                self.block = {1: -10 ** 6, -1: -10 ** 6}
            def on_bar(self, i, ctx):
                k = D.dayidx[i]
                if self.day != k:
                    self.day = k; self.ntr = 0; self.nside = {1: 0, -1: 0}; self.sig = None
                tm = D.hr[i] * 60 + D.mn[i]; end = tm + BL          # bar i spans [tm, end) NY minutes
                tds = (tm - 18 * 60) % 1440                          # minutes since 18:00 of the trading day
                tde = tds + BL                                       # bar end since 18:00 (the fill time of an order now)
                if ctx.pos == 0 and self.tr is not None:            # the trade just ended: was it a full stop-out?
                    tr = self.tr; s_ = tr['side']
                    hit_take = tr['take'] is not None and ((s_ == 1 and D.h[i] >= tr['take']) or (s_ == -1 and D.l[i] <= tr['take']))
                    if not tr['flat'] and not tr['be'] and not tr['part'] and not hit_take:
                        self.block[s_] = k                              # stopped at a loss: rest this side for COOL days
                    self.tr = None
                # ---- manage an open trade
                if ctx.pos != 0:
                    fl = 12 * 60 + 30 if SHORT[k] else 16 * 60         # flat time: 16:00 NY, 12:30 on a shortened session
                    if FLAT and (tm < fl <= end or fl <= tm < 18 * 60):   # bar ends at the flat time -> flat then
                        if self.tr is not None: self.tr['flat'] = True
                        return {'target': 0}
                    tr = self.tr
                    if tr is None: return None
                    if MAXD is not None and k - tr['k'] >= MAXD and D.is_day_last(i):
                        tr['flat'] = True; return {'target': 0}
                    s = tr['side']; od = {}
                    r = RG[k]; L, H = r[0], r[1]; R = H - L
                    if PART > 0 and not tr['part']:
                        lvl = L + PL * R if s == 1 else H - PL * R
                        if (s == 1 and D.c[i] >= lvl) or (s == -1 and D.c[i] <= lvl):
                            q = abs(ctx.pos) - int(round(abs(ctx.pos) * PART))
                            tr['part'] = True
                            if q < abs(ctx.pos) and q >= 1: od['target'] = s * q
                            if PBE: od['stop'] = ctx.avg + s * BEO * tr['risk']
                    if BE is not None and not tr['be']:
                        if s * (D.c[i] - ctx.avg) >= BE * tr['risk']:
                            tr['be'] = True; od['stop'] = ctx.avg + s * BEO * tr['risk']
                    return od or None
                # ---- flat: look for a signal
                late = FLAT and tde > ((12 * 60 if SHORT[k] else LATE) - 18 * 60) % 1440   # no entry filling after LATE
                if self.sig is not None:
                    s_, stop, take, left = self.sig
                    if left > 0:
                        self.sig = (s_, stop, take, left - 1); return None
                    self.sig = None
                    if late: return None
                    return self.order(i, ctx, s_, stop, take)
                r = RG[k]
                if r is None or late: return None
                if not (WIN[0] <= tde <= WIN[1]): return None
                if self.ntr >= MAXT: return None
                L, H, up = r; R = H - L
                if R <= 0: return None
                if RPMAX is not None and R / D.c[i] > RPMAX: return None
                if RPMIN is not None and R / D.c[i] < RPMIN: return None
                if GAP is not None and k >= 1 and abs(D.dO[k] - D.dC[k - 1]) > GAP * R: return None
                c, h, l = D.c[i], D.h[i], D.l[i]
                zs = Z if isinstance(Z, tuple) else (Z,)
                for z in zs:
                    lo = L + z * R; hi = H - z * R
                    sig = 0
                    if 1 in SIDES and self.nside[1] < MAXSIDE and l <= lo < c: sig = 1; edge = lo
                    elif -1 in SIDES and self.nside[-1] < MAXSIDE and h >= hi > c: sig = -1; edge = hi
                    if sig == 0: continue
                    if k - self.block[sig] < COOL: continue                  # this side was stopped out recently
                    if DIRF == 'with' and ((sig == 1) != up): continue       # long only in an up month, short only in a down month
                    if DIRF == 'against' and ((sig == 1) == up): continue
                    if CLV is not None and h > l and (((c - l) if sig == 1 else (h - c)) / (h - l)) < CLV: continue
                    if DEPTH is not None and sig * (edge - (l if sig == 1 else h)) > DEPTH * R: continue
                    if STOP == 'wick':
                        ext = min(D.l[j] for j in range(i - CONF + 1, i + 1)) if sig == 1 else max(D.h[j] for j in range(i - CONF + 1, i + 1))
                        stop = ext - sig * SB * R
                    elif STOP == 'entry':
                        stop = c - sig * SE * R
                    elif STOP == 'edge':
                        stop = edge - sig * SE * R
                    else:
                        stop = L - SL * R if sig == 1 else H + SL * R
                    if TP == 'opp': take = H - z * R if sig == 1 else L + z * R
                    elif TP is None: take = None
                    else: take = L + TP * R if sig == 1 else H - TP * R
                    if take is not None and sig * (take - c) <= 0: continue
                    if DELAY:
                        self.sig = (sig, stop, take, DELAY - 1); return None
                    return self.order(i, ctx, sig, stop, take)
                return None
            def order(self, i, ctx, s, stop, take):
                c = D.c[i]; k = D.dayidx[i]; L, H = RG[k][0], RG[k][1]; R = H - L
                risk = s * (c - stop)                            # points from the decision price to the stop
                if risk <= 0: return None
                if risk < MINR * R: stop = c - s * MINR * R; risk = MINR * R
                if risk > MAXR * R: return None
                if FIX is not None: q = FIX
                else:
                    lpc = risk * PT + 2 * SIDE_COST                    # $ lost per contract at the stop
                    if SZ == 'nom':                                     # fixed $ risk from the account's full room,
                        budget = min(RISK * (ROOM - BUF), CAP * max(0.0, ctx.room - BUF))   # never > CAP of what is left
                    else:                                               # fraction of the room left right now
                        budget = RISK * max(0.0, ctx.room - BUF)
                    q = int(budget / lpc)
                    if q < 1 and lpc <= MIN1 * max(0.0, ctx.room - BUF): q = 1   # keep trading 1 micro if it fits
                    q = min(QMAX, q)
                if q < 1: return None
                self.ntr += 1; self.nside[s] += 1
                self.tr = {'side': s, 'risk': risk, 'part': False, 'be': False, 'k': k, 'take': take, 'flat': False}
                LOG[i + 1] = risk
                od = {'target': s * q, 'stop': stop}
                od['take'] = take
                return od
        return S()
    return factory

BEST = {}
LOG = {}     # entry bar -> risk in points (diagnostics only, filled while a backtest runs)

if __name__ == '__main__':
    r = backtest(make(FIX=1), room=1e12)
    show(r, 'fibx default, 1 MNQ')
