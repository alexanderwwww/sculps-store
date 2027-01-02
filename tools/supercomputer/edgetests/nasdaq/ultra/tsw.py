# Trend and swing systems on Nasdaq (MNQ), one engine. Built 13 Dec 2026 for Alex's prop accounts.
#
# SYS 'pull'  PULLBACK IN TREND. The leg = the lowest low and highest high of the last N completed TF bars
#             (TF 'D' daily or 240 = 4-hour). High after the low = UP-leg, low after the high = DOWN-leg.
#             TREND must agree with the leg ('leg' = leg only, 'sma' = also the last daily close on the leg's side of
#             the TN-day average, 'hhhl' = also daily swing structure higher highs + higher lows (pivots of P days)).
#             In an up-leg buy the dip: retracement r = (HH - price) / (HH - LL).
#               TRIG 'touch'  a 30-min bar closes inside the zone F1..F2
#               TRIG 'reject' a 30-min bar trades down to F1 or deeper and closes back above the F1 line
#             stop at retracement SLF (1.0 = the leg low), take at retracement TPF (0 = the leg high, <0 = extension).
#             Mirror for a down-leg (sell the rally). After a stop or a take that leg is done for that side.
#             SETS: several leg setups at once (each a dict overriding TF/N/F1/F2/TRIG/SLF/TPF/TREND); the first that
#             fires opens the (single) position.
# SYS 'brk'   DONCHIAN BREAKOUT. A 30-min close above the highest high (below the lowest low) of the last N completed
#             TF bars, with the TREND filter ('none' / 'sma' / 'hhhl'). Stop SLA x ADR (10-day average daily range),
#             optional take TPA x ADR, exit when a 30-min close crosses the low/high of the last EXN TF bars.
# SYS 'morn'  MORNING TREND ENTRY (daily-flat): at the ENT bar close (NY time) take the TREND side, stop SLA x ADR,
#             optional take TPA x ADR, flat at 16:00.
# SLMAX:     the stop is never further than SLMAX x ADR from the entry (None = no cap).
# PYRAMID (any SYS): up to ADDS adds, each ADDF x the first size, every ADDSTEP x the first stop distance in profit
#             (30-min close); with each add the stop of the WHOLE position goes to its average price + LOCK x the open
#             gain (LOCK 0 = break-even), so a pyramided winner cannot turn into a loser (gaps aside).
#             BE: once open profit >= BE x the first stop distance, stop to entry (profit floor without adds).
# FLAT True:  daily-flat (Lucid / Tradeify / FundedNext): flat at 16:00 NY (decided at the XT bar close, default 15:30),
#             no entries after that; no trading on holiday short sessions (exchange calendar); re-entry next morning when the setup is still there. FLAT False: held overnight.
# WIN (h1, h2): entries only on 30-min closes from h1:00 to h2:00 NY (None = any time).
# SIZE fixed micros, or RISK: q = RISK x (room - BUF) / (stop distance x $2), capped at MAXQ; MIN1: at least 1 micro
#             whenever 1 micro's full stop still fits inside the room (so the account never freezes after a loss);
#             MIN1 'fit': when even 1 micro does not fit, trade 1 micro with the stop pulled in to RISK x (room - BUF)
#             (skipped if that stop would be tighter than MINST x ADR).
# KUSD / KADR: room sizing instead: micros = (room - BUF) / KUSD dollars (or / (KADR x ADR x $2)), capped at MAXQ;
#             below one unit, 1 micro while its full stop fits inside the room.
# Decisions after a 30-min close, fills at the next 30-min open (harness rule). Only completed bars build legs and
# channels: no look-ahead (lookahead_check).
import sys
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *

# Exchange calendar (known in advance, not price data): the scheduled last 30-min bar of every trading day.
_FULL = Data()
_CAL = {d: (_FULL.hr[_FULL.day_last[k]], _FULL.mn[_FULL.day_last[k]]) for k, d in enumerate(_FULL.days)}

def _cache(D):
    if not hasattr(D, '_tsw'): D._tsw = {}
    return D._tsw

def tfbars(D, tf):
    """TF bars as (O, H, L, C, avail) lists; avail = 30-min bar index at whose close the TF bar is complete.
    nc[i] = number of TF bars complete after bar i closes."""
    c = _cache(D); key = ('tf', tf)
    if key in c: return c[key]
    O = []; H = []; L = []; C = []; A = []
    if tf == 'D':
        for k in range(len(D.days)):
            O.append(D.dO[k]); H.append(D.dH[k]); L.append(D.dL[k]); C.append(D.dC[k]); A.append(D.day_last[k])
    else:
        cur = None
        for i in range(D.n):
            off = ((D.hr[i] - 18) % 24) * 60 + D.mn[i]
            b = (D.dayidx[i], off // tf)
            if cur is not None and cur[0] != b and cur[5] is None:
                cur[5] = i - 1; O.append(cur[1]); H.append(cur[2]); L.append(cur[3]); C.append(cur[4]); A.append(i - 1)
            if cur is None or cur[0] != b:
                cur = [b, D.o[i], D.h[i], D.l[i], D.c[i], None]
            else:
                cur[2] = max(cur[2], D.h[i]); cur[3] = min(cur[3], D.l[i]); cur[4] = D.c[i]
            if off % tf == tf - 30:
                cur[5] = i; O.append(cur[1]); H.append(cur[2]); L.append(cur[3]); C.append(cur[4]); A.append(i)
        # NOTE: a block cut short by the session end is completed when the next bar (next session) prints: causal.
    nc = [0] * D.n; j = 0
    for i in range(D.n):
        while j < len(A) and A[j] <= i: j += 1
        nc[i] = j
    c[key] = (O, H, L, C, A, nc)
    return c[key]

def adr(D, k):
    c = _cache(D)
    if 'adr' not in c:
        a = [None] * len(D.days)
        for kk in range(len(D.days)):
            lo = max(0, kk - 10)
            if kk - lo >= 5: a[kk] = sum(D.dH[j] - D.dL[j] for j in range(lo, kk)) / (kk - lo)
        c['adr'] = a
    return c['adr'][k]

def leg(D, tf, N, m):
    """leg over TF bars [m-N, m): (dir, LL, HH)."""
    c = _cache(D); key = ('leg', tf, N)
    if key not in c: c[key] = {}
    d = c[key]
    if m in d: return d[m]
    O, H, L, C, A, nc = tfbars(D, tf)
    if m - N < 0: d[m] = None; return None
    jl = min(range(m - N, m), key=lambda j: (L[j], -j))      # latest lowest low
    jh = max(range(m - N, m), key=lambda j: (H[j], j))       # latest highest high
    r = (1 if jh > jl else -1 if jh < jl else 0, L[jl], H[jh])
    d[m] = r
    return r

def sma_dir(D, k, TN):
    if k - TN < 0: return 0
    s = sum(D.dC[k - TN:k]) / TN
    return 1 if D.dC[k - 1] > s else -1

def hhhl(D, k, P):
    """daily swing structure from pivots of strength P confirmed by day k-1."""
    c = _cache(D); key = ('hhhl', P)
    if key not in c:
        nd = len(D.days); ph = []; pl = []
        for j in range(P, nd - P):
            if all(D.dH[j] > D.dH[j - m] for m in range(1, P + 1)) and all(D.dH[j] >= D.dH[j + m] for m in range(1, P + 1)):
                ph.append((j + P, D.dH[j]))
            if all(D.dL[j] < D.dL[j - m] for m in range(1, P + 1)) and all(D.dL[j] <= D.dL[j + m] for m in range(1, P + 1)):
                pl.append((j + P, D.dL[j]))
        out = [0] * nd
        for kk in range(nd):
            hs = [v for (cf, v) in ph if cf <= kk - 1][-2:]
            ls = [v for (cf, v) in pl if cf <= kk - 1][-2:]
            if len(hs) == 2 and len(ls) == 2:
                if hs[1] > hs[0] and ls[1] > ls[0]: out[kk] = 1
                elif hs[1] < hs[0] and ls[1] < ls[0]: out[kk] = -1
        c[key] = out
    return c[key][k]

def make(TAG=None, SYS='pull', TF='D', N=22, TREND='leg', TN=20, P=2, SIDES='both',
         F1=0.382, F2=0.618, TRIG='touch', SLF=1.0, TPF=0.0, RMIN=0.0,
         SLA=1.0, TPA=None, EXN=None, ENT=(9, 0), MAXD=None,
         ADDS=0, ADDSTEP=1.0, ADDF=1.0, LOCK=0.0, BE=None,
         FLAT=False, WIN=None, SIZE=1, RISK=None, BUF=150.0, MAXQ=40, DELAY=0, SLMAX=None, XT=(15, 30), MIN1=True, SETS=({},), MINST=0.15, KUSD=None, KADR=None):
    def factory(D):
        O_, H_, L_, C_, A_, NC = tfbars(D, TF)
        class S:
            def __init__(self):
                self.side = 0; self.stop = None; self.take = None; self.e0 = None; self.r0 = None
                self.q0 = 0; self.nadd = 0; self.legid = None; self.block = {1: set(), -1: set()}
                self.last_pos = 0; self.ek = None; self.my_exit = False; self.pend = None
            def trend_ok(self, k, s):
                if TREND in ('none', 'leg'): return True
                if TREND == 'sma': return sma_dir(D, k, TN) == s
                if TREND == 'hhhl': return hhhl(D, k, P) == s
                if TREND == 'sma+hhhl': return sma_dir(D, k, TN) == s and hhhl(D, k, P) == s
                return True
            def pull_sig(self, si, j, k, c, A, TFx, Nx, F1x, F2x, TRIGx, SLFx, TPFx, TRENDx):
                lg = leg(D, TFx, Nx, tfbars(D, TFx)[5][j])
                if lg is None: return None
                dr, LL, HH = lg; R = HH - LL
                if dr == 0 or R <= 0 or R < RMIN * A: return None
                if SIDES != 'both' and (SIDES == 'long') != (dr > 0): return None
                if TRENDx == 'sma' and sma_dir(D, k, TN) != dr: return None
                if TRENDx == 'hhhl' and hhhl(D, k, P) != dr: return None
                if TRENDx == 'sma+hhhl' and (sma_dir(D, k, TN) != dr or hhhl(D, k, P) != dr): return None
                lid = (si, LL, HH)
                if lid in self.block[dr]: return None
                cj, hj, lj = D.c[j], D.h[j], D.l[j]
                if dr > 0:
                    rc = (HH - cj) / R; rx = (HH - lj) / R
                    st = HH - SLFx * R; tk = HH - TPFx * R
                else:
                    rc = (cj - LL) / R; rx = (hj - LL) / R
                    st = LL + SLFx * R; tk = LL + TPFx * R
                if TRIGx == 'touch': ok = F1x <= rc <= F2x
                else: ok = rx >= F1x and rc < F1x and rx < SLFx
                if not ok: return None
                if dr * (c - st) <= 0 or dr * (tk - c) <= 0: return None
                return dr, st, tk, lid
            def qty(self, ctx, dist, A=None):
                if KUSD is not None or KADR is not None:
                    # room sizing: one micro per KUSD dollars of room (or per KADR x ADR x $2), never more than MAXQ;
                    # when the room is below one unit, 1 micro while its full stop still fits inside the room
                    unit = KUSD if KUSD is not None else KADR * A * PT
                    q = int(max(0.0, ctx.room - BUF) / unit)
                    if q < 1 and dist * PT + 2 * SIDE_COST < ctx.room - BUF: q = 1
                    return max(0, min(MAXQ, q))
                if RISK is None: return SIZE
                q = int(RISK * max(0.0, ctx.room - BUF) / (dist * PT + 2 * SIDE_COST))
                if q < 1 and MIN1 is True and dist * PT + 2 * SIDE_COST < ctx.room - BUF: q = 1   # never freeze: 1 micro while its full stop fits
                return max(0, min(MAXQ, q))
            def on_bar(self, i, ctx):
                k = D.dayidx[i]; hr, mn = D.hr[i], D.mn[i]; c = D.c[i]
                # learn exits the harness did (stop / take / burn)
                if self.last_pos != 0 and ctx.pos == 0 and not self.my_exit:
                    if self.legid is not None: self.block[self.side].add(self.legid)
                    self.side = 0
                if ctx.pos == 0 and self.my_exit: self.side = 0
                self.my_exit = False
                od = self._on(i, ctx, k, hr, mn, c)
                if od is not None and 'target' in od:
                    self.last_pos = od['target']
                    if od['target'] == 0: self.my_exit = True
                else:
                    self.last_pos = ctx.pos
                return od
            def _on(self, i, ctx, k, hr, mn, c):
                late = FLAT and ((hr, mn) >= XT and hr < 18)
                short_day = FLAT and _CAL.get(D.days[k], (16, 0)) != (16, 0)   # holiday session: no trading
                A = adr(D, k)
                if ctx.pos != 0:
                    s = 1 if ctx.pos > 0 else -1
                    if late or short_day:
                        return {'target': 0}
                    if MAXD is not None and self.ek is not None and k - self.ek >= MAXD and D.is_day_last(i):
                        return {'target': 0}
                    if EXN is not None and SYS == 'brk':
                        m = NC[i]
                        if m - EXN >= 0:
                            if s > 0 and c < min(L_[m - EXN:m]): return {'target': 0}
                            if s < 0 and c > max(H_[m - EXN:m]): return {'target': 0}
                    od = {}
                    gain = s * (c - self.e0)
                    if BE is not None and self.nadd == 0 and gain >= BE * self.r0:
                        be = self.e0 + s * 2.0
                        if self.stop is None or s * (be - self.stop) > 0: self.stop = be; od['stop'] = be
                    if self.nadd > 0 and self.pend is not None:      # refine the lock with the real average price
                        nst = ctx.avg + s * (2.0 + LOCK * max(0.0, s * (self.pend - ctx.avg)))
                        if self.stop is None or s * (nst - self.stop) > 0: self.stop = nst; od['stop'] = nst
                        self.pend = None
                    if ADDS and self.nadd < ADDS and gain >= (self.nadd + 1) * ADDSTEP * self.r0 and not late:
                        q = max(1, int(round(ADDF * self.q0)))
                        newpos = min(MAXQ, abs(ctx.pos) + q)
                        if newpos > abs(ctx.pos):
                            estavg = (ctx.avg * abs(ctx.pos) + c * (newpos - abs(ctx.pos))) / newpos
                            nst = estavg + s * (2.0 + LOCK * max(0.0, s * (c - estavg)))
                            if self.stop is None or s * (nst - self.stop) > 0: self.stop = nst
                            self.nadd += 1; self.pend = c
                            od['target'] = s * newpos; od['stop'] = self.stop
                    return od or None
                if late or short_day or A is None: return None
                if WIN is not None and not (WIN[0] <= hr + mn / 60.0 <= WIN[1]): return None
                if DELAY and i >= 1:
                    j = i - DELAY
                else:
                    j = i
                sig = 0; stop = take = None; lid = None
                if SYS == 'pull':
                    got = None
                    for si, ov in enumerate(SETS):
                        got = self.pull_sig(si, j, k, c, A, ov.get('TF', TF), ov.get('N', N), ov.get('F1', F1), ov.get('F2', F2),
                                            ov.get('TRIG', TRIG), ov.get('SLF', SLF), ov.get('TPF', TPF), ov.get('TREND', TREND))
                        if got: break
                    if not got: return None
                    sig, stop, take, lid = got
                elif SYS == 'brk':
                    m = NC[j]
                    if m - N < 0: return None
                    HH = max(H_[m - N:m]); LL = min(L_[m - N:m]); cj = D.c[j]
                    if cj > HH: sig = 1; lid = ('b', HH)
                    elif cj < LL: sig = -1; lid = ('b', LL)
                    if sig == 0: return None
                    if SIDES != 'both' and (SIDES == 'long') != (sig > 0): return None
                    if not self.trend_ok(k, sig): return None
                    if lid in self.block[sig]: return None
                    stop = c - sig * SLA * A; take = None if TPA is None else c + sig * TPA * A
                elif SYS == 'morn':
                    if (hr, mn) != ENT: return None
                    if TREND == 'sma': sig = sma_dir(D, k, TN)
                    elif TREND == 'hhhl': sig = hhhl(D, k, P)
                    elif TREND == 'leg':
                        lg = leg(D, TF, N, NC[i]); sig = lg[0] if lg else 0
                    elif TREND == 'prev': sig = 1 if k >= 1 and D.dC[k - 1] > D.dO[k - 1] else -1
                    elif TREND == 'mom': sig = (1 if D.dC[k - 1] > D.dC[k - 1 - TN] else -1) if k - 1 - TN >= 0 else 0
                    if sig == 0: return None
                    if SIDES != 'both' and (SIDES == 'long') != (sig > 0): return None
                    lid = ('m', k)
                    if lid in self.block[sig]: return None
                    stop = c - sig * SLA * A; take = None if TPA is None else c + sig * TPA * A
                if SLMAX is not None and abs(c - stop) > SLMAX * A:
                    stop = c - sig * SLMAX * A
                dist = abs(c - stop)
                if dist <= 0: return None
                q = self.qty(ctx, dist, A)
                if q < 1 and MIN1 == 'fit' and RISK is not None:
                    # room too small for 1 micro at this stop: trade 1 micro with the stop pulled in to fit the risk budget
                    fd = (RISK * max(0.0, ctx.room - BUF) - 2 * SIDE_COST) / PT
                    if fd >= MINST * A:
                        stop = c - sig * fd; dist = fd; q = 1
                if q < 1: return None
                self.side = sig; self.stop = stop; self.take = take; self.e0 = c; self.r0 = dist
                self.q0 = q; self.nadd = 0; self.legid = lid; self.ek = k; self.pend = None
                od = {'target': sig * q, 'stop': stop}
                od['take'] = take
                return od
        return S()
    return factory

ISP = {k: PERIODS[k] for k in ('IS (tune here) Jul25-Jun26', 'Aug-Dec 2025', '6 months before')}

def maxdd(res, a, b):
    peak = 0.0; dd = 0.0; eq = 0.0
    for d in sorted(res['daily']):
        if not (a <= d < b): continue
        eq += res['daily'][d]; peak = max(peak, eq); dd = max(dd, peak - eq)
    return dd

if __name__ == '__main__':
    D = Data()
    r = backtest(make(SYS='pull', TF='D', N=5, TREND='leg', F1=0.382, TRIG='reject', SLF=1.0, TPF=-0.272, WIN=(9.5, 15.0), FLAT=True), data=D, room=1e12)
    for k_, v_ in stats(r, ISP).items(): print(k_, v_)
    print(lookahead_check(make()))
