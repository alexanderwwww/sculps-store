# Intraday / session systems for micro gold (MGC), built on harness.py.  Alex, 12 Dec 2026.
# Every trade is flat by the 16:30 NY bar open (before the 17:00 end of the trading day), so the end-of-day
# trailing wallet only ever sees realized profit. Entries are session events ("legs": Asia range, London open,
# New York open range, ...). One position at a time. Size comes from the stop and the live room; winners are
# pyramided with their own open profit while the stop keeps the whole position inside the wallet.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *

def tm(s):
    """'HH:MM' NY clock -> minutes since 18:00 NY (the trading-day start)"""
    h, m = s.split(':'); return (int(h) * 60 + int(m) - 18 * 60) % 1440

LEG_DEFAULTS = dict(ENTRY='orb', R1='09:30', R2='10:00', W1=None, W2='12:00', REF='open', MINM=0.0, MAXMV=9.0,
                    SLMODE='adr', SL=0.3, SLB=0.05, MINS=6.0, MAXS=150.0, TP=None, TEND='16:00',
                    BE=None, BEL=0.0, TRA=None, TRD=1.0, ADDSTEP=None, ARISK=0.6, NADD=6, ADDBE=True,
                    RISK=0.3, WD=None, SIDE=0, FADE=False, PDF=None)
LOG = None   # research hook: a list to collect (bar, side, stop distance, leg) of each entry

def make(LEGS=None, MAXM=40, MIN1=0.8, MAXTR=1, ADRN=10, FIX=None, MINROOM=0.0, SMIN=None, **one):
    """LEGS: a list of leg dicts (keys of LEG_DEFAULTS). With no LEGS, the keyword arguments describe one leg.
    Leg keys:
      ENTRY 'orb'  : range of the bars R1..R2 (NY clock); the first 30-min close beyond it inside W1..W2 -> follow (FADE flips).
            'mom'  : at the close of bar R1, side of price against REF ('open' = 18:00 open, 'prevc' = yesterday's close, or a clock).
            'pmrev': inside W1..W2 a bar makes a new day high (low) but closes back under (over) the old one -> fade it.
            'pdhl' : inside W1..W2 a close beyond yesterday's high (low) -> follow (FADE flips).
      MINM/MAXMV: range size ('orb') or move ('mom') must be inside MINM..MAXMV x ADR.
      Stop: SLMODE 'adr' = SL x ADR from entry, 'range' = other side of the range + SLB x ADR, 'mid' = middle of the range,
            'ext' = the day's extreme + SLB x ADR. Distance at least MINS pts; trades with a wider stop than MAXS pts skipped.
      TP: take profit at TP x stop distance. TEND: last bar held (flat at the next bar's open, at the latest 16:30).
      BE/BEL: after BE x stop of profit the stop goes to entry + BEL x stop. TRA/TRD: after TRA x stop, trail TRD x stop behind
            the best price. ADDSTEP/ARISK/NADD: at every ADDSTEP x stop of profit add, up to the size whose loss to the
            (break-even) stop is ARISK x the live room.  RISK: share of the live room lost if the first stop hits.
      WD: weekdays allowed (0 Mon .. 4 Fri), SIDE 1/-1 long/short only, PDF: skip if yesterday ran > PDF x ADR the same way.
    Account: MAXM micro cap, MIN1: allow 1 micro if its stop loss is under MIN1 x room, MAXTR trades per day (all legs).
    SMIN: low-room mode; when even 1 micro does not fit, trade 1 micro with the stop pulled in to fit MIN1 x room
    (if that stop is at least SMIN pts), so the account never freezes."""
    legs = [dict(LEG_DEFAULTS, **L) for L in (LEGS if LEGS else [one])]
    for L in legs:
        L['r1'] = tm(L['R1']); L['r2'] = tm(L['R2']); L['w1'] = tm(L['W1']) if L['W1'] else L['r2']
        L['w2'] = tm(L['W2']); L['tend'] = min(tm(L['TEND']), tm('16:00'))
        L['refm'] = None if L['REF'] in ('open', 'prevc') else tm(L['REF'])
    def factory(D):
        nd = len(D.days)
        ADR = [None] * nd
        for k in range(ADRN, nd):
            ADR[k] = sum(D.dH[j] - D.dL[j] for j in range(k - ADRN, k)) / ADRN
        TM = [(D.hr[i] * 60 + D.mn[i] - 18 * 60) % 1440 for i in range(D.n)]
        class S:
            def __init__(s):
                s.day = -1; s.t = None
            def newday(s, k):
                s.day = k; s.hs = None; s.ls = None; s.ntr = 0
                s.st = [{'rh': None, 'rl': None, 'taken': {1: False, -1: False}, 'refpx': None} for _ in legs]
            def signal(s, L, st, i, k, A, m, ph, pl):
                o, h, l, c = D.o[i], D.h[i], D.l[i], D.c[i]
                E = L['ENTRY']
                if E == 'mom':
                    if m == L['r1']:
                        ref = D.dO[k] if L['REF'] == 'open' else (D.dC[k - 1] if L['REF'] == 'prevc' else st['refpx'])
                        if ref is not None:
                            mv = c - ref
                            if L['MINM'] * A <= abs(mv) <= L['MAXMV'] * A:
                                sd = 1 if mv > 0 else -1
                                return (-sd if L['FADE'] else sd), None
                elif E == 'orb':
                    if L['w1'] <= m < L['w2'] and st['rh'] is not None and m >= L['r2']:
                        rng = st['rh'] - st['rl']
                        for sd in (1, -1):
                            if st['taken'][sd]: continue
                            if (sd > 0 and c > st['rh']) or (sd < 0 and c < st['rl']):
                                st['taken'][sd] = True
                                if not (L['MINM'] * A <= rng <= L['MAXMV'] * A): return None
                                side = -sd if L['FADE'] else sd
                                M = L['SLMODE']
                                if M == 'range': stp = (st['rl'] - L['SLB'] * A) if side > 0 else (st['rh'] + L['SLB'] * A)
                                elif M == 'mid': stp = (st['rl'] + st['rh']) / 2 - side * L['SLB'] * A
                                elif M == 'ext': stp = (s.hs + L['SLB'] * A) if side < 0 else (s.ls - L['SLB'] * A)
                                else: stp = None
                                return side, stp
                elif E == 'pmrev':
                    if L['w1'] <= m < L['w2'] and ph is not None:
                        if h > ph and c < ph and not st['taken'][-1]:
                            st['taken'][-1] = True; return -1, (h + L['SLB'] * A if L['SLMODE'] == 'ext' else None)
                        if l < pl and c > pl and not st['taken'][1]:
                            st['taken'][1] = True; return 1, (l - L['SLB'] * A if L['SLMODE'] == 'ext' else None)
                elif E == 'pdhl':
                    if L['w1'] <= m < L['w2']:
                        if c > D.dH[k - 1] and not st['taken'][1]:
                            st['taken'][1] = True; return (-1 if L['FADE'] else 1), None
                        if c < D.dL[k - 1] and not st['taken'][-1]:
                            st['taken'][-1] = True; return (1 if L['FADE'] else -1), None
                return None
            def on_bar(s, i, ctx):
                k = D.dayidx[i]
                if k != s.day: s.newday(k)
                A = ADR[k]
                if A is None: return None
                o, h, l, c = D.o[i], D.h[i], D.l[i], D.c[i]; m = TM[i]
                ph, pl = s.hs, s.ls                                   # day high/low before this bar
                s.hs = h if s.hs is None else max(s.hs, h); s.ls = l if s.ls is None else min(s.ls, l)
                for L, st in zip(legs, s.st):
                    if L['r1'] <= m < L['r2']:
                        st['rh'] = h if st['rh'] is None else max(st['rh'], h)
                        st['rl'] = l if st['rl'] is None else min(st['rl'], l)
                    if L['refm'] is not None and m == L['refm']: st['refpx'] = o
                # every leg sees every bar, so a breakout that happens while another trade is open is used up, not taken late
                sigs = [s.signal(L, st, i, k, A, m, ph, pl) for L, st in zip(legs, s.st)]
                # ------------- manage the open trade
                if s.t is not None and ctx.pos == 0: s.t = None       # stopped / taken / burned
                if ctx.pos != 0 and s.t is None: return {'target': 0}
                if s.t is not None:
                    t = s.t; L = t['L']; sd = t['side']; dist = t['dist']
                    if t['entry'] is None: t['entry'] = ctx.avg
                    e = t['entry']
                    t['best'] = max(t['best'], h) if sd > 0 else min(t['best'], l)
                    fav = (t['best'] - e) * sd
                    if m >= L['tend'] or D.is_day_last(i): return {'target': 0}
                    stop = t['stop']
                    def tighten(x): return max(stop, x) if sd > 0 else min(stop, x)
                    if L['BE'] is not None and fav >= L['BE'] * dist: stop = tighten(e + sd * L['BEL'] * dist)
                    if L['TRA'] is not None and fav >= L['TRA'] * dist: stop = tighten(t['best'] - sd * L['TRD'] * dist)
                    tgt = ctx.pos
                    if L['ADDSTEP'] is not None and t['adds'] < L['NADD'] and fav >= (t['adds'] + 1) * L['ADDSTEP'] * dist:
                        st2 = tighten(e) if L['ADDBE'] else stop
                        if (c - st2) * sd > 0:
                            n = min(MAXM, int((L['ARISK'] * ctx.room) // (abs(c - st2) * PT + 5.1)))
                            if n > abs(ctx.pos):
                                tgt = sd * n; stop = st2; t['adds'] += 1
                    t['stop'] = stop
                    od = {'stop': stop}
                    if tgt != ctx.pos: od['target'] = tgt
                    return od
                # ------------- look for an entry (legs in order; one position at a time)
                if s.ntr >= MAXTR or D.is_day_last(i) or ctx.room < MINROOM: return None
                for j, (L, st) in enumerate(zip(legs, s.st)):
                    if m >= L['tend']: continue
                    sig = sigs[j]
                    if sig is None: continue
                    sd, stp = sig
                    if L['WD'] is not None and D.wd[i] not in L['WD']: continue
                    if L['SIDE'] and sd != L['SIDE']: continue
                    if L['PDF'] is not None and (D.dC[k - 1] - D.dO[k - 1]) * sd > L['PDF'] * A: continue
                    if stp is None: stp = c - sd * L['SL'] * A
                    dist = (c - stp) * sd
                    if dist < L['MINS']: dist = L['MINS']; stp = c - sd * dist
                    if dist > L['MAXS']: continue
                    if FIX is not None: n = FIX
                    else:
                        n = min(MAXM, int((L['RISK'] * ctx.room) // (dist * PT + 5.1)))
                        if n < 1 and MIN1 and (dist * PT + 5.1) <= MIN1 * ctx.room: n = 1
                        if n < 1 and SMIN is not None and MIN1:
                            # low-room mode: 1 micro with the stop pulled in so its loss fits MIN1 x room (never freezes)
                            d2 = (MIN1 * ctx.room - 5.1) / PT
                            if d2 >= SMIN: dist = d2; stp = c - sd * dist; n = 1
                    if n < 1: continue
                    s.t = {'L': L, 'side': sd, 'dist': dist, 'stop': stp, 'entry': None, 'best': c, 'adds': 0}
                    s.ntr += 1
                    if LOG is not None: LOG.append((i, sd, dist, j))
                    od = {'target': sd * n, 'stop': stp}
                    if L['TP']: od['take'] = c + sd * L['TP'] * dist
                    return od
                return None
        return S()
    return factory

BEST = dict(
    LEGS=[
        # 1. Asia continuation: at the 23:00 NY close, follow gold's move since the 18:00 open (Mon-Thu trading days)
        {'ENTRY': 'mom', 'R1': '23:00', 'REF': 'open', 'MINM': 0.05, 'MAXMV': 9, 'FADE': False, 'SL': 0.2, 'MINS': 8, 'MAXS': 20, 'TP': 6, 'TEND': '01:00', 'BE': 0.5, 'BEL': 0, 'TRA': 1, 'TRD': 1.5, 'WD': (0, 1, 2, 3), 'PDF': None, 'SLMODE': 'adr', 'RISK': 0.3, 'ADDSTEP': 1.5, 'ARISK': 0.6, 'NADD': 5},
        # 2. Asia range breakout into London: range 18:00-02:00, follow the first close beyond it until 05:00
        {'ENTRY': 'orb', 'R1': '18:00', 'R2': '02:00', 'W2': '05:00', 'SLMODE': 'mid', 'FADE': False, 'MINM': 0.2, 'MAXMV': 0.8, 'SL': 0.15, 'SLB': 0.02, 'MINS': 6, 'MAXS': 80, 'TP': None, 'TEND': '13:00', 'BE': 0.5, 'BEL': 0.1, 'TRA': 1.5, 'TRD': 2, 'ADDSTEP': None, 'ARISK': 0.4, 'NADD': 1, 'ADDBE': False, 'RISK': 0.1, 'WD': (0, 1, 2, 3), 'PDF': None},
        # 3. New York open range: range 08:30-10:00, follow the first close beyond it until 15:30
        {'ENTRY': 'orb', 'R1': '08:30', 'R2': '10:00', 'W2': '15:30', 'SLMODE': 'adr', 'FADE': False, 'MINM': 0, 'MAXMV': 0.8, 'SL': 0.4, 'SLB': 0.1, 'MINS': 4, 'MAXS': 50, 'TP': None, 'TEND': '15:00', 'BE': None, 'BEL': 0.3, 'TRA': 1.5, 'TRD': 0.5, 'ADDSTEP': 1.5, 'ARISK': 0.3, 'NADD': 8, 'ADDBE': False, 'RISK': 0.15, 'WD': (0, 1, 2, 3), 'PDF': None},
        # 4. New York reversal: 10:00-16:00 a bar takes the day's high (low) and closes back inside -> fade it (Tue-Thu)
        {'ENTRY': 'pmrev', 'W1': '10:00', 'W2': '16:00', 'SLMODE': 'ext', 'SL': 0.5, 'SLB': 0.05, 'MINS': 8, 'MAXS': 150, 'TP': 2, 'TEND': '16:00', 'BE': None, 'BEL': 0, 'TRA': 3, 'TRD': 1, 'ADDSTEP': 1.5, 'ARISK': 0.7, 'NADD': 8, 'ADDBE': True, 'RISK': 0.2, 'WD': (1, 2, 3), 'PDF': None},
    ],
    MAXTR=4, MIN1=0.5, SMIN=3)

if __name__ == '__main__':
    for fw in (False, True):
        res = backtest(make(**BEST), model='A', flat_weekend=fw)
        show(res, f"sessions {BEST} model A weekend {fw}")
    print('look-ahead check:', lookahead_check(make(**BEST)))
