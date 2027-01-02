# Alex, 13 Dec 2026: "On Nasdaq, it doesn't work Wednesdays. So the Nasdaq trend behaviour lasts between 1 to 3 days.
# So that's what you must play."  ->  catch each NEW Nasdaq trend the moment it is validated, ride it 1-3 days, get out,
# catch the next one. Never a trade against the validated direction.
#
# One engine, every validation Alex uses (SIG):
#   'choch'  change of character on TF (30 / 60 / 240 min) bars: price closes beyond the last confirmed swing high/low
#            (pivot of strength L, confirmed L bars later). A break against the current structure = NEW trend.
#            BOS=True also counts a break in the same direction (continuation leg) as a fresh validation.
#            BRK 'c30' = a 30-min close beyond the level, 'ctf' = the TF candle's own close.
#   'daily'  daily candle (full session 'full' or New York 'rth') closes strong: close in the top/bottom Q of its range,
#            body >= BODY of range, range >= RMIN x ADR10.
#   'sweep'  previous day's high/low is swept and a 30-min close comes back inside (reclaim) within SWN bars.
#   'turn'   30-min close comes back X% from the extreme of the last swing (the first try, kept for comparison).
#   'agree'  4h + 1h + 30m structure all point the same way, first bar they agree.
# FILT (trend filter at the moment of entry): 'none' | 'd20' (price on the trade's side of the 20-day average of daily
#   closes) | 'h20' (same on 4h closes) | 'both' | 'agree' (4h and 1h structure on the trade's side).
# ENTRY: 'now' (next 30-min open) | 'sess' (next SESS open: asia 18:00, london 03:00, ny 09:30 NY time) |
#   'fib' (wait for a 30-min close inside the F1-F2 pullback of the new leg, within FW bars; cancelled if the leg origin breaks).
# EXITS: time H trading days (45 bars a day, or HMODE 'close' = that day's close), the opposite validation (OPP 'flip'
#   ends the ride and the new validated direction starts its own ride; 'ignore' keeps riding), stop at the leg origin
#   (SL 'orig', minus SLBUF x ADR) capped at SLA x ADR, trailing stop TRAIL (TF minutes) under the latest confirmed swing
#   of strength TL, profit floor (once open profit >= PF x ADR, stop to entry + PFL x ADR).
# FLAT=True: daily-flat (Lucid / FundedNext): held 09:30-16:00 NY only, re-entered every morning while the 1-3 day ride lasts
#   (the ride covers H New York sessions from the validation). FLAT=False: held overnight (DayTraders / Vest).
# SIZE fixed micros, or RISK x (room - BUF) / stop distance, capped at MAXQ (risk-sized from ctx.room).
# Decisions at a 30-min close, fills at the next 30-min open (harness rule). No look-ahead (lookahead_check).
import sys, os
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *

BPD = 45
_FULL = Data()                                    # exchange calendar only (which days close early), known in advance
_LASTOFF = {}
for _k, _d in enumerate(_FULL.days):
    _i = _FULL.day_last[_k]
    _LASTOFF[_d] = ((_FULL.hr[_i] - 18) % 24) * 60 + _FULL.mn[_i]

def _c(D):
    if not hasattr(D, '_cc'): D._cc = {}
    return D._cc

def offs(D):
    c = _c(D)
    if 'off' not in c: c['off'] = [((D.hr[i] - 18) % 24) * 60 + D.mn[i] for i in range(D.n)]
    return c['off']

def adr(D):
    c = _c(D)
    if 'adr' not in c:
        a = [None] * len(D.days)
        for k in range(len(D.days)):
            lo = max(0, k - 10)
            if k - lo >= 3: a[k] = sum(D.dH[j] - D.dL[j] for j in range(lo, k)) / (k - lo)
        c['adr'] = a
    return c['adr']

def htf(D, tf):
    key = ('htf', tf); c = _c(D)
    if key in c: return c[key]
    off = offs(D); bars = []; cur = None
    for i in range(D.n):
        b = i if tf == 30 else (D.dayidx[i], off[i] // tf)
        if cur is not None and cur['b'] != b and cur['avail'] is None:
            cur['avail'] = i; bars.append(cur)          # block ended without its last slot: known now
        if cur is None or cur['b'] != b:
            cur = {'b': b, 'o': D.o[i], 'h': D.h[i], 'l': D.l[i], 'c': D.c[i], 'first': i, 'avail': None}
        else:
            if D.h[i] > cur['h']: cur['h'] = D.h[i]
            if D.l[i] < cur['l']: cur['l'] = D.l[i]
            cur['c'] = D.c[i]
        if tf == 30 or off[i] % tf == tf - 30 or D.is_day_last(i):
            cur['avail'] = i; bars.append(cur)
    c[key] = bars
    return bars

def pivots(D, tf, L):
    key = ('piv', tf, L); c = _c(D)
    if key in c: return c[key]
    B = htf(D, tf); ph = []; pl = []
    for j in range(L, len(B) - L):
        h = B[j]['h']; l = B[j]['l']
        if all(h > B[j - m]['h'] for m in range(1, L + 1)) and all(h >= B[j + m]['h'] for m in range(1, L + 1)):
            ph.append((B[j + L]['avail'], h, B[j]['first']))
        if all(l < B[j - m]['l'] for m in range(1, L + 1)) and all(l <= B[j + m]['l'] for m in range(1, L + 1)):
            pl.append((B[j + L]['avail'], l, B[j]['first']))
    ph.sort(); pl.sort()
    # latest confirmed pivot level at every 30-min bar
    lh = [None] * D.n; ll = [None] * D.n; a = b = 0; cur_h = cur_l = None
    for i in range(D.n):
        while a < len(ph) and ph[a][0] <= i: cur_h = (ph[a][1], ph[a][0]); a += 1
        while b < len(pl) and pl[b][0] <= i: cur_l = (pl[b][1], pl[b][0]); b += 1
        lh[i] = cur_h; ll[i] = cur_l
    c[key] = (ph, pl, lh, ll)
    return c[key]

def structure(D, tf, L, brk='c30'):
    """ev[i]: +1/-1 change of character (new trend), +2/-2 break of structure (continuation); orig[i]: leg origin."""
    key = ('st', tf, L, brk); c = _c(D)
    if key in c: return c[key]
    B = htf(D, tf); ph, pl, _, _ = pivots(D, tf, L)
    comp = {b['avail']: b for b in B}
    n = D.n; ev = [0] * n; orig = [None] * n; st = [0] * n
    a = b = 0; sh = sl = None; state = 0
    for i in range(n):
        while a < len(ph) and ph[a][0] <= i: sh = ph[a]; a += 1
        while b < len(pl) and pl[b][0] <= i: sl = pl[b]; b += 1
        if brk == 'c30': px = D.c[i]
        else:
            bb = comp.get(i); px = bb['c'] if bb is not None else None
        if px is not None:
            if sh is not None and px > sh[1]:
                ev[i] = 1 if state != 1 else 2; orig[i] = min(D.l[sh[2]:i + 1]); state = 1; sh = None
            elif sl is not None and px < sl[1]:
                ev[i] = -1 if state != -1 else -2; orig[i] = max(D.h[sl[2]:i + 1]); state = -1; sl = None
        st[i] = state
    c[key] = (ev, orig, st)
    return c[key]

def daily_ev(D, Q=0.7, BODY=0.0, RMIN=0.0, DAYC='full'):
    key = ('dly', Q, BODY, RMIN, DAYC); c = _c(D)
    if key in c: return c[key]
    A = adr(D); off = offs(D); n = D.n; ev = [0] * n; orig = [None] * n
    for k in range(len(D.days)):
        f, l = D.day_first[k], D.day_last[k]
        if DAYC == 'full':
            i = l; O, H, Lo, C = D.dO[k], D.dH[k], D.dL[k], D.dC[k]
        else:   # New York session 09:30-16:00: bars 09:30 ... 15:30, known at the 15:30 bar close
            idx = [j for j in range(f, l + 1) if 930 <= off[j] <= 1290]
            if len(idx) < 10: continue
            i = idx[-1]; O = D.o[idx[0]]; C = D.c[i]; H = max(D.h[j] for j in idx); Lo = min(D.l[j] for j in idx)
        rng = H - Lo
        if rng <= 0: continue
        if A[k] is not None and rng < RMIN * A[k]: continue
        loc = (C - Lo) / rng; body = abs(C - O) / rng
        if C > O and loc >= Q and body >= BODY: ev[i] = 1; orig[i] = Lo
        elif C < O and loc <= 1 - Q and body >= BODY: ev[i] = -1; orig[i] = H
    c[key] = (ev, orig)
    return c[key]

def sweep_ev(D, SWN=None, WIN='any', REF='full'):
    """previous day's low taken then a 30-min close back above it -> +1 (new up leg); mirror for the high."""
    key = ('swp', SWN, WIN, REF); c = _c(D)
    if key in c: return c[key]
    off = offs(D); n = D.n; ev = [0] * n; orig = [None] * n
    for k in range(1, len(D.days)):
        if REF == 'full': PH, PL = D.dH[k - 1], D.dL[k - 1]
        else:
            f, l = D.day_first[k - 1], D.day_last[k - 1]
            idx = [j for j in range(f, l + 1) if 930 <= off[j] <= 1290]
            if not idx: continue
            PH = max(D.h[j] for j in idx); PL = min(D.l[j] for j in idx)
        lo = 1e18; hi = -1e18; tl = th = None; fl = fs = False
        for i in range(D.day_first[k], D.day_last[k] + 1):
            if WIN == 'rth' and not (930 <= off[i] <= 1290): continue
            if D.l[i] < lo: lo = D.l[i]
            if D.h[i] > hi: hi = D.h[i]
            if tl is None and lo < PL: tl = i
            if th is None and hi > PH: th = i
            if tl is not None and not fl and D.c[i] > PL and (SWN is None or i - tl <= SWN):
                ev[i] = 1; orig[i] = lo; fl = True
            elif th is not None and not fs and D.c[i] < PH and (SWN is None or i - th <= SWN):
                ev[i] = -1; orig[i] = hi; fs = True
    c[key] = (ev, orig)
    return c[key]

def turn_ev(D, X=0.75):
    key = ('turn', X); c = _c(D)
    if key in c: return c[key]
    n = D.n; ev = [0] * n; orig = [None] * n; d = 0; hi = lo = D.c[0]
    for i in range(n):
        x = D.c[i]
        if d >= 0:
            if x > hi: hi = x
            if x <= hi * (1 - X / 100): ev[i] = -1; orig[i] = hi; d = -1; lo = x; continue
        if d <= 0:
            if x < lo: lo = x
            if x >= lo * (1 + X / 100): ev[i] = 1; orig[i] = lo; d = 1; hi = x
    c[key] = (ev, orig)
    return c[key]

def agree_ev(D, L4=2, L1=2, L30=2, brk='c30'):
    key = ('agr', L4, L1, L30, brk); c = _c(D)
    if key in c: return c[key]
    e4, o4, s4 = structure(D, 240, L4, brk); e1, o1, s1 = structure(D, 60, L1, brk); e3, o3, s3 = structure(D, 30, L30, brk)
    n = D.n; ev = [0] * n; orig = [None] * n; prev = 0; lo1 = {1: None, -1: None}
    for i in range(n):
        if e1[i]: lo1[1 if e1[i] > 0 else -1] = o1[i]
        a = s4[i] if (s4[i] == s1[i] == s3[i]) else 0
        if a != 0 and a != prev:
            ev[i] = a; orig[i] = lo1[a] if lo1[a] is not None else (min(D.l[max(0, i - 90):i + 1]) if a > 0 else max(D.h[max(0, i - 90):i + 1]))
        prev = a
    c[key] = (ev, orig)
    return c[key]

def sma_filters(D, N=20):
    c = _c(D)
    if ('sma', N) in c: return c[('sma', N)]
    n = D.n; d20 = [None] * n; h20 = [None] * n
    B4 = htf(D, 240); bi = 0; closes4 = []
    for i in range(n):
        k = D.dayidx[i]
        if k >= N: d20[i] = sum(D.dC[k - N:k]) / N
        while bi < len(B4) and B4[bi]['avail'] <= i: closes4.append(B4[bi]['c']); bi += 1
        if len(closes4) >= N: h20[i] = sum(closes4[-N:]) / N
    c[('sma', N)] = (d20, h20)
    return c[('sma', N)]

DEF = dict(SIG='choch', TF=240, L=2, BRK='c30', BOS=False, Q=0.7, BODY=0.0, RMIN=0.0, DAYC='full', SWN=None, WIN='any',
           REF='full', X=0.75, FN=20, L4=2, L1=2, L30=2, FILT='none', ENTRY='now', SESS='ny', F1=0.382, F2=0.618, FW=45,
           H=2, HMODE='bars', OPP='flip', SL='orig', SLBUF=0.0, SLA=None, TRAIL=None, TL=2, TBUF=0.0, PF=None, PFL=0.0,
           FLAT=False, RTHNOW=True, REENTRY=True, WSKIP=(), SIDE=0, SIZE=20, RISK=None, MIN1=None, MAXQ=40, BUF=150.0, EXT=False)

def events(D, p):
    s = p['SIG']
    if s == 'choch':
        e, o, _ = structure(D, p['TF'], p['L'], p['BRK'])
        if not p['BOS']: e = [x if abs(x) == 1 else 0 for x in e]
        else: e = [(1 if x > 0 else -1) if x else 0 for x in e]
        return e, o
    if s == 'daily': return daily_ev(D, p['Q'], p['BODY'], p['RMIN'], p['DAYC'])
    if s == 'sweep': return sweep_ev(D, p['SWN'], p['WIN'], p['REF'])
    if s == 'turn': return turn_ev(D, p['X'])
    if s == 'agree': return agree_ev(D, p['L4'], p['L1'], p['L30'], p['BRK'])
    raise ValueError(s)

def make(**P):
    p = dict(DEF); bad = set(P) - set(DEF)
    if bad: raise KeyError(bad)
    p.update(P)
    def factory(D):
        ev, orig = events(D, p)
        A = adr(D); off = offs(D)
        d20, h20 = sma_filters(D, p['FN'])
        _, _, s4 = structure(D, 240, 2, 'c30'); _, _, s1 = structure(D, 60, 2, 'c30')
        if p['TRAIL']: _, _, tLH, tLL = pivots(D, p['TRAIL'], p['TL'])
        FILT = p['FILT']; FLAT = p['FLAT']; H = p['H']
        def filt_ok(i, d):
            x = D.c[i]
            if FILT == 'none': return True
            if FILT in ('d20', 'both') and (d20[i] is None or (x - d20[i]) * d <= 0): return False
            if FILT in ('h20', 'both') and (h20[i] is None or (x - h20[i]) * d <= 0): return False
            if FILT == 'agree' and not (s4[i] == d and s1[i] == d): return False
            return True
        def close_off(k):     # decision bar (minutes since 18:00) whose next open is the New York exit
            lo = _LASTOFF.get(D.days[k], 1320)
            return 1290 if lo >= 1320 else lo - 30
        class S:
            def __init__(self):
                self.ride = 0; self.orig = None; self.ext = None; self.t0 = 0; self.pend = False
                self.pos = 0; self.ebar = 0; self.eday = 0; self.stop = None; self.armed = False; self.epx = None
                self.s0 = 0; self.stopk = -1; self.stopped = False
            def size(self, ctx, i, stop):
                if p['RISK'] is None: return p['SIZE']
                dist = abs(D.c[i] - stop) if stop is not None else (A[D.dayidx[i]] or 300) * 0.5
                one = max(2.0, dist) * PT + 2 * SIDE_COST          # loss of 1 micro at the stop
                free = max(0.0, ctx.room - p['BUF'])
                q = int(p['RISK'] * free / one)
                if q == 0 and p['MIN1'] is not None and one <= p['MIN1'] * free: q = 1   # 1 micro while its stop fits the room
                return max(0, min(p['MAXQ'], q))
            def mkstop(self, i, d):
                a = A[D.dayidx[i]] or 300.0; x = D.c[i]; st = None
                if p['SL'] == 'orig' and self.orig is not None: st = self.orig - d * p['SLBUF'] * a
                if p['SLA'] is not None:
                    cap = x - d * p['SLA'] * a
                    st = cap if st is None else (max(st, cap) if d > 0 else min(st, cap))
                return st
            def enter(self, i, ctx, k):
                d = self.ride
                if p['WSKIP'] and D.wd[i] in p['WSKIP']: return 'bad'      # no new ride on these trading days
                st = self.mkstop(i, d)
                if st is not None and (D.c[i] - st) * d <= 0: return 'bad'
                q = self.size(ctx, i, st)
                if q <= 0: return None
                self.pos = d * q; self.ebar = i; self.eday = D.dayidx[i]; self.stop = st; self.armed = False
                self.epx = D.c[i]
                return {'target': d * q, 'stop': st}
            def manage(self, i, ctx):
                """trailing stop and profit floor for an open position; returns a stop update or None."""
                d = 1 if self.pos > 0 else -1; a = A[D.dayidx[i]] or 300.0; x = D.c[i]; new = self.stop
                if p['TRAIL']:
                    lv = (tLL if d > 0 else tLH)[i]
                    if lv is not None and lv[1] > self.ebar:
                        cand = lv[0] - d * p['TBUF'] * a
                        if (x - cand) * d > 0 and (new is None or (cand - new) * d > 0): new = cand
                if p['PF'] is not None and ctx.avg:
                    if not self.armed and (x - ctx.avg) * d >= p['PF'] * a: self.armed = True
                    if self.armed:
                        cand = ctx.avg + d * p['PFL'] * a
                        if new is None or (cand - new) * d > 0: new = cand
                if new != self.stop:
                    self.stop = new; return {'stop': new}
                return None
            def on_bar(self, i, ctx):
                k = D.dayidx[i]; o_ = off[i]
                if self.pos != 0 and ctx.pos == 0:          # stopped (or burned)
                    self.pos = 0; self.stop = None; self.stopk = k; self.stopped = True
                    if not FLAT: self.ride = 0
                    elif not p['REENTRY']: self.ride = 0
                e = ev[i]; d = (1 if e > 0 else -1) if e else 0
                out = None
                if d:
                    if self.ride == -d and p['OPP'] == 'ignore': d = 0
                    elif self.ride == d and not p['EXT']: d = 0
                if d:
                    if self.ride == -d or (self.pos and (self.pos > 0) != (d > 0)):
                        self.ride = 0; self.pend = False
                        if self.pos: self.pos = 0; self.stop = None; out = {'target': 0, 'stop': None}
                    if (p['SIDE'] == 0 or p['SIDE'] == d) and filt_ok(i, d):
                        if self.ride == d and self.pos:          # same-direction re-validation extends the ride
                            self.ebar = i; self.eday = k; self.s0 = k if o_ < 900 else k + 1
                        else:
                            self.ride = d; self.orig = orig[i]; self.t0 = i; self.pend = True; self.stopped = False
                            self.ext = D.h[i] if d > 0 else D.l[i]
                            if FLAT:
                                inwin = 900 <= o_ <= min(1260, close_off(k) - 30)
                                self.s0 = k if (o_ < 900 or (inwin and p['RTHNOW'])) else k + 1
                return self.flat(i, ctx, k, o_, out) if FLAT else self.night(i, ctx, k, o_, out)
            def ready(self, i, o_):
                if p['ENTRY'] == 'now': return True
                if p['ENTRY'] == 'sess':
                    s = p['SESS']
                    return (s == 'asia' and D.is_day_last(i)) or (s == 'london' and o_ == 510) or (s == 'ny' and o_ == 900)
                # fib pullback
                d = self.ride
                if d > 0: self.ext = max(self.ext, D.h[i])
                else: self.ext = min(self.ext, D.l[i])
                leg = (self.ext - self.orig) * d
                if leg <= 0: return False
                r = (self.ext - D.c[i]) * d / leg
                return p['F1'] <= r <= p['F2']
            def night(self, i, ctx, k, o_, out):
                if self.pos:
                    held = i - self.ebar
                    if (p['HMODE'] == 'bars' and held >= H * BPD) or \
                       (p['HMODE'] == 'close' and D.is_day_last(i) and k >= self.eday + H - 1):
                        self.pos = 0; self.ride = 0; self.stop = None
                        return {'target': 0, 'stop': None}
                    return out or self.manage(i, ctx)
                if self.ride and self.pend:
                    if p['ENTRY'] == 'fib':
                        if (D.c[i] - self.orig) * self.ride <= 0 or i - self.t0 > p['FW']:
                            self.ride = 0; self.pend = False; return out
                    if self.ready(i, o_):
                        r = self.enter(i, ctx, k)
                        if r == 'bad': self.ride = 0; self.pend = False; return out
                        if r: self.pend = False; return r
                return out
            def flat(self, i, ctx, k, o_, out):
                co = close_off(k)
                if self.pos:
                    if o_ >= co and o_ < 1320 + 30:
                        self.pos = 0; self.stop = None
                        if k >= self.s0 + H - 1: self.ride = 0
                        return {'target': 0, 'stop': None}
                    return out or self.manage(i, ctx)
                if self.ride and k > self.s0 + H - 1: self.ride = 0
                if self.ride and o_ >= co and k >= self.s0 + H - 1: self.ride = 0
                if not self.ride or k < self.s0 or self.stopk == k: return out
                if not (900 <= o_ <= min(1260, co - 30)): return out
                if p['ENTRY'] == 'fib':
                    if (D.c[i] - self.orig) * self.ride <= 0: self.ride = 0; return out
                    ok = self.ready(i, o_)
                elif p['ENTRY'] == 'now': ok = (o_ == 900) or (self.t0 == i)
                else: ok = (o_ == 900)
                if ok:
                    r = self.enter(i, ctx, k)
                    if r == 'bad': self.ride = 0; return out
                    if r: return r
                return out
        return S()
    return factory

NOLIM = 1e12
IS = 'IS (tune here) Jul25-Jun26'
SUB_IS = {k: PERIODS[k] for k in (IS, 'Aug-Dec 2025', '6 months before')}
