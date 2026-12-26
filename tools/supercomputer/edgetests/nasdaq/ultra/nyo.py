# New York open intraday family on Nasdaq (MNQ $2/pt), flat by 16:00 NY. One trade per day at most.
# SETUP 'orb'   : opening range = first ORM minutes after 09:30 NY (5/15 from 1-min data, 30/60 from 30-min bars). The first
#                 30-min close outside the range (from 10:00 on, inside the entry window) -> enter at the next bar's open on
#                 that side. Stop = the range edge on the far side scaled by SLF (1 = other side, 0.5 = middle).
# SETUP 'crt'   : CRT 9:45. Range = a 4-hour window [RS, RS+4h) NY clock. Between its end and the decision bar exactly ONE side
#                 is swept and the decision bar CLOSES back inside -> trade toward the other side (target = other side or mid),
#                 stop beyond the sweep extreme by SB x range.
# SETUP 'sweep' : a level (overnight / Asia / London / previous-day RTH / previous full day high or low) is traded through
#                 during the entry window and a 30-min bar closes back inside -> enter toward the inside; stop beyond the sweep
#                 extreme by SB x ADR (14-day average daily range); target TGT x risk or the opposite level ('opp').
# TF (daily trend, from completed days only): 'none', 'smaN' (prev close vs N-day mean close), 'momN' (prev close vs close N days
#    earlier), 'pd' (prev day green/red), 'fibN' (prev close in the upper/lower half of the last N days' range).
#    TFM 'with' = only trades on the trend side (Alex never wants reverse trades), 'none' = both sides.
# Size: fixed SIZE micros, or RISK x (room - BUF) / (stop distance x $2 + costs), capped at MAXQ, skipped below 1.
# No entries on exchange holidays / early-close days (published calendar). Orders fill at the next 30-min open (harness rule).
import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq')
from harness_any import *
import numpy as np, os, datetime as dt

M1DIR = '/tmp/claude-0/s/243845055370/scratchpad/nq/m1'
HOLI = {dt.date(*x) for x in [(2025, 6, 19), (2025, 7, 3), (2025, 7, 4), (2025, 9, 1), (2025, 11, 27), (2025, 11, 28),
        (2025, 12, 24), (2026, 1, 19), (2026, 2, 16), (2026, 5, 25), (2026, 6, 19), (2026, 7, 3), (2026, 9, 7),
        (2026, 11, 26), (2026, 11, 27)]}
_M1CACHE = {}

def _m1(date_utc):
    if date_utc not in _M1CACHE:
        f = os.path.join(M1DIR, date_utc.isoformat() + '.npy')
        _M1CACHE[date_utc] = np.load(f) if os.path.exists(f) else None
    return _M1CACHE[date_utc]

def m1_range(t0, minutes):
    """(hi, lo) of 1-min bars with t0 <= t < t0 + minutes*60 (t0 epoch seconds). Callers only use it after t0+minutes."""
    a = _m1(dt.datetime.fromtimestamp(t0, dt.timezone.utc).date())
    if a is None: return None
    m = (a[:, 0] >= t0 * 1000) & (a[:, 0] < (t0 + minutes * 60) * 1000)
    if not m.any(): return None
    return float(a[m, 2].max()), float(a[m, 3].min())

def tmin(hr, mn):
    """minutes since the 18:00 NY start of the trading day."""
    return (hr * 60 + mn - 18 * 60) % 1440

T0930 = tmin(9, 30); T1600 = tmin(16, 0)

def trend(D, k, TF):
    if TF == 'none' or k < 2: return 0
    if '+' in TF:
        a, b = TF.split('+'); x, y = trend(D, k, a), trend(D, k, b)
        return x if x == y else 9          # 9 = disagree -> no trade on either side
    if TF == 'pd': return 1 if D.dC[k - 1] > D.dO[k - 1] else -1
    N = int(TF[3:])
    if k - 1 - N < 0: return 0
    if TF.startswith('sma'):
        m = sum(D.dC[k - N:k]) / N
        return 1 if D.dC[k - 1] > m else -1
    if TF.startswith('mom'):
        return 1 if D.dC[k - 1] > D.dC[k - 1 - N] else -1
    if TF.startswith('fib'):
        H = max(D.dH[k - N:k]); L = min(D.dL[k - N:k])
        return 1 if D.dC[k - 1] > (H + L) / 2 else -1
    raise ValueError(TF)

def make(SETUP='orb', ORM=30, SLF=1.0, TGT=None, WEND='11:30', TF='none', TFM='with', RS='02:00', SB=0.1, CTGT='opp',
         LEVEL='on', SIDES='both', MIDSKIP=True, MINR=0.0, SIZE=1, RISK=None, BUF=100.0, MAXQ=40, MIND=5.0, TX='15:30',
         BE=None, ADRN=14, MAXSTOP=None, DOW=None, RISKD=None, LOG=None, TF2='none', MAXTR=1, ORMIN=None, ORMAX=None, FIRST=True, RCAP=0.5, SLA=None, NB=14, VM=1.0, NSTOP='band', NTRAIL=True, DELAY=0):
    wend = tmin(*map(int, WEND.split(':'))) + 30      # last decision bar CLOSE time (bar start + 30)
    tx = tmin(*map(int, TX.split(':')))               # flat at the close of the bar starting at TX (fill next open)
    rs = tmin(*map(int, RS.split(':')))
    def factory(D):
        TM = [tmin(D.hr[i], D.mn[i]) for i in range(D.n)]
        ADR = [None] * len(D.days)
        for k in range(ADRN, len(D.days)):
            ADR[k] = sum(D.dH[j] - D.dL[j] for j in range(k - ADRN, k)) / ADRN
        O930 = [None] * len(D.days); MOVE = [dict() for _ in D.days]
        for k in range(len(D.days)):
            for j in range(D.day_first[k], D.day_last[k] + 1):
                if TM[j] == T0930: O930[k] = D.o[j]
                if O930[k] is not None and T0930 <= TM[j] < T1600: MOVE[k][TM[j] + 30] = abs(D.c[j] / O930[k] - 1)
        def sigma(k, tcl):
            # mean |close/open930 - 1| at this close time over the NB completed days before k (None if too few)
            if k < NB: return None
            v = [MOVE[d][tcl] for d in range(k - NB, k) if tcl in MOVE[d]]
            return sum(v) / len(v) if len(v) >= NB // 2 else None
        def vwap(k, tclose_epoch):
            j930 = next((j for j in range(D.day_first[k], D.day_last[k] + 1) if TM[j] == T0930), None)
            if j930 is None: return None
            a = _m1(dt.datetime.fromtimestamp(D.t[j930], dt.timezone.utc).date())
            if a is None: return None
            m = (a[:, 0] >= D.t[j930] * 1000) & (a[:, 0] < tclose_epoch * 1000)
            if not m.any(): return None
            tp = (a[m, 2] + a[m, 3] + a[m, 4]) / 3; v = a[m, 5]
            return float((tp * v).sum() / v.sum()) if v.sum() > 0 else float(tp.mean())
        def nband(i):
            k = D.dayidx[i]; o = O930[k]
            if o is None or k < 1 or TM[i] < T0930: return None
            sg = sigma(k, TM[i] + 30)
            if sg is None: return None
            pc = D.dC[k - 1]
            return max(o, pc) * (1 + VM * sg), min(o, pc) * (1 - VM * sg)
        def nstop(i, sig):
            b = nband(i)
            if b is None: return None
            lvl = b[0] if sig > 0 else b[1]
            if NSTOP == 'band': return lvl
            vw = vwap(D.dayidx[i], D.t[i] + 1800)
            if vw is None: return lvl
            if NSTOP == 'vwap': return vw
            if NSTOP == 'max': return max(lvl, vw) if sig > 0 else min(lvl, vw)
            return min(lvl, vw) if sig > 0 else max(lvl, vw)
        class S:
            def __init__(self):
                self.k = -1; self.done = False; self.st = {}; self.side = 0; self.entry = None; self.risk = None; self.be = False
            def newday(self, k):
                self.k = k; self.done = False; self.st = {'swl': None, 'swh': None, 'brk': 0}; self.be = False
            def win(self, i, a, b):
                """hi/lo of day-k bars with a <= TM < b, only bars <= i."""
                k = D.dayidx[i]; hs = []; ls = []
                for j in range(D.day_first[k], i + 1):
                    if a <= TM[j] < b: hs.append(D.h[j]); ls.append(D.l[j])
                return (max(hs), min(ls)) if hs else None
            def prevrth(self, k):
                if k < 1: return None
                hs = []; ls = []
                for j in range(D.day_first[k - 1], D.day_last[k - 1] + 1):
                    if T0930 <= TM[j] < T1600: hs.append(D.h[j]); ls.append(D.l[j])
                return (max(hs), min(ls)) if hs else None
            def orng(self, i):
                k = D.dayidx[i]
                if 'or' in self.st: return self.st['or']
                r = None
                if ORM % 30 != 0:
                    j930 = next((j for j in range(D.day_first[k], i + 1) if TM[j] == T0930), None)
                    if j930 is not None: r = m1_range(D.t[j930], ORM)
                else:
                    r = self.win(i, T0930, T0930 + ORM)
                self.st['or'] = r
                return r
            def size(self, ctx, dist):
                if RISKD is not None: return min(MAXQ, int(RISKD / (dist * PT + 2 * SIDE_COST)))
                if RISK is None: return SIZE
                one = dist * PT + 2 * SIDE_COST
                q = int(RISK * max(0.0, ctx.room - BUF) / one)
                if q < 1 and one <= RCAP * max(0.0, ctx.room - BUF): q = 1     # keep trading 1 lot while it fits the room
                return min(MAXQ, q)
            def on_bar(self, i, ctx):
                k = D.dayidx[i]
                if k != self.k: self.newday(k)
                tc = TM[i] + 30                                # this bar's close time (trading minutes)
                if ctx.pos != 0:
                    if TM[i] >= tx: return {'target': 0}
                    if SETUP == 'noise' and NTRAIL:
                        s = 1 if ctx.pos > 0 else -1
                        ns = nstop(i, s)
                        if ns is not None and ctx.stop is not None and (ns - ctx.stop) * s > 0:
                            if (D.c[i] - ns) * s <= 0: return {'target': 0}
                            return {'stop': ns}
                    if BE is not None and not self.be and self.entry is not None:
                        s = 1 if ctx.pos > 0 else -1
                        if s * (D.c[i] - self.entry) >= BE * self.risk:
                            self.be = True; return {'stop': self.entry + s * 0.25}
                    return None
                if getattr(self, 'held', None) is not None:          # DELAY: send the held order one bar later
                    od, hk, hsig = self.held; self.held = None
                    if hk == k and TM[i] < tx and (D.c[i] - od['stop']) * hsig > 0 and ('take' not in od or (od['take'] - D.c[i]) * hsig > 0):
                        return od
                if self.done or D.days[k] in HOLI: return None
                if DOW is not None and D.wd[i] not in DOW: return None
                if tc < T0930 + 30 or tc > wend or TM[i] >= tx: return None
                sig = 0; stop = None; take = None; c = D.c[i]
                if SETUP == 'orb':
                    if tc < T0930 + ORM: return None
                    r = self.orng(i)
                    if r is None: return None
                    hi, lo = r; R = hi - lo
                    if R <= 0: return None
                    if c > hi: sig = 1
                    elif c < lo: sig = -1
                    if sig == 0: return None
                    if FIRST and self.st['brk'] != 0 and self.st['brk'] != sig: return None   # only the first breakout side
                    self.st['brk'] = sig
                    if ORMIN is not None and ADR[k] is not None and R < ORMIN * ADR[k]: return None
                    if ORMAX is not None and ADR[k] is not None and R > ORMAX * ADR[k]: return None
                    stop = hi - SLF * R if sig == 1 else lo + SLF * R
                elif SETUP == 'crt':
                    re = rs + 240
                    if tc < re + 30: return None
                    rg = self.win(i, rs, re)
                    if rg is None: return None
                    rhi, rlo = rg; R = rhi - rlo
                    if R <= 0: return None
                    after = self.win(i, re, tc)
                    if after is None: return None
                    ahi, alo = after
                    sh = ahi > rhi; sl = alo < rlo
                    if sh == sl: self.done = self.done or (sh and sl); return None
                    if not (rlo < c < rhi): return None
                    mid = (rhi + rlo) / 2
                    if sl:
                        sig = 1; stop = alo - SB * R; take = rhi if CTGT == 'opp' else mid
                        if MIDSKIP and c >= mid: return None
                    else:
                        sig = -1; stop = ahi + SB * R; take = rlo if CTGT == 'opp' else mid
                        if MIDSKIP and c <= mid: return None
                    if (take - c) * sig <= 0: return None
                elif SETUP == 'sweep':
                    adr = ADR[k]
                    if adr is None: return None
                    if LEVEL == 'on': lv = self.win(i, 0, T0930)
                    elif LEVEL == 'asia': lv = self.win(i, tmin(20, 0), tmin(0, 0))
                    elif LEVEL == 'lon': lv = self.win(i, tmin(2, 0), tmin(5, 0))
                    elif LEVEL == 'pdr': lv = self.prevrth(k)
                    elif LEVEL == 'pdf': lv = (D.dH[k - 1], D.dL[k - 1]) if k >= 1 else None
                    else: raise ValueError(LEVEL)
                    if lv is None: return None
                    lhi, llo = lv
                    if TM[i] < T0930: return None
                    st = self.st
                    # track the sweep extreme from the 09:30 bar on
                    if D.l[i] < llo: st['swl'] = D.l[i] if st['swl'] is None else min(st['swl'], D.l[i])
                    if D.h[i] > lhi: st['swh'] = D.h[i] if st['swh'] is None else max(st['swh'], D.h[i])
                    if st['swl'] is not None and c > llo and st.get('fl') is None:
                        sig = 1; stop = st['swl'] - SB * adr
                        take = lhi if TGT == 'opp' else None
                    elif st['swh'] is not None and c < lhi and st.get('fh') is None:
                        sig = -1; stop = st['swh'] + SB * adr
                        take = llo if TGT == 'opp' else None
                    if sig == 0: return None
                    if sig == 1: st['fl'] = 1
                    else: st['fh'] = 1
                    if take is not None and (take - c) * sig <= 0: return None
                elif SETUP == 'noise':
                    b = nband(i)
                    if b is None: return None
                    ub, lb = b
                    if c > ub: sig = 1
                    elif c < lb: sig = -1
                    else: return None
                    stop = nstop(i, sig)
                    if stop is None: return None
                else:
                    raise ValueError(SETUP)
                if SLA is not None and ADR[k] is not None:
                    stop = c - sig * SLA * ADR[k]
                if SIDES == 'long' and sig < 0: return None
                if SIDES == 'short' and sig > 0: return None
                if TFM == 'with':
                    t = trend(D, k, TF)
                    if t != 0 and t != sig: return None
                if TF2 != 'none':
                    j930 = next((j for j in range(D.day_first[k], i + 1) if TM[j] == T0930), None)
                    if j930 is None or k < 1: return None
                    o930 = D.o[j930]
                    ref = D.dC[k - 1] if TF2 == 'gap' else D.dO[k]
                    if (o930 - ref) * sig <= 0: return None
                dist = (c - stop) * sig
                if dist < MIND: return None
                if MAXSTOP is not None and ADR[k] is not None and dist > MAXSTOP * ADR[k]: return None
                if take is None and TGT is not None and TGT != 'opp':
                    take = c + sig * TGT * dist
                if take is not None and MINR > 0 and (take - c) * sig < MINR * dist: return None
                q = self.size(ctx, dist)
                if q < 1: return None
                self.ntr = getattr(self, 'ntr', 0) + 1 if getattr(self, 'ntrk', None) == k else 1; self.ntrk = k
                self.done = self.ntr >= MAXTR
                if not self.done: self.st['fl'] = None; self.st['fh'] = None
                self.entry = c; self.risk = dist
                if LOG is not None: LOG.append((i, sig, dist, q))
                od = {'target': sig * q, 'stop': stop}
                if take is not None: od['take'] = take
                if DELAY:
                    self.held = (od, k, sig); return None
                return od
        return S()
    return factory

def isrun(params, data, room=1e12, **kw):
    r = backtest(make(**params), data=data, room=room, **kw)
    return r, stats(r)

if __name__ == '__main__':
    D = Data()
    for p in [dict(SETUP='orb', ORM=30), dict(SETUP='orb', ORM=5), dict(SETUP='crt'), dict(SETUP='sweep', LEVEL='on')]:
        show(backtest(make(**p), data=D, room=1e12), str(p) + ' 1 MNQ')
    print(lookahead_check(make(SETUP='orb', ORM=15, TF='sma20'), room=1e12))
    print(lookahead_check(make(SETUP='crt', TF='sma20'), room=1e12))
    print(lookahead_check(make(SETUP='sweep', LEVEL='pdr', TF='sma20'), room=1e12))
