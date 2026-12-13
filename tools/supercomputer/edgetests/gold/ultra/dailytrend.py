# dailytrend: 1-day swing-structure trend, short holds (family for Alex's gold search, 12 Dec 2026).
# Harness: harness.py (model A wallet: $2,000 trailing from best END-OF-DAY equity, never locks; max 40 micro).
# Every rule below only uses bars <= i and daily candles of days that are already closed (k-1, k-2, ...).
#
# BEST in plain words (times New York; Athens = NY + 7 h):
#  * Every trading day at 04:00 NY read the daily chart (days run 18:00 -> 17:00). A day whose high is above both
#    neighbours' highs is a swing high, a day whose low is below both neighbours' lows is a swing low.
#    Last two swing highs AND last two swing lows rising = LONG day; both falling = SHORT day; mixed = no trade.
#  * Confirm: the 22:00-02:00 NY 4-hour candle closed the same way. No chase: skip if the last two closed days
#    already ran more than 1 ADR (average daily range of the last 10 days) that way.
#  * Enter at the 04:00 open. Stop 0.3 ADR away, take profit 1.5 ADR away. Once +0.5 ADR, the stop locks 30% of the
#    best open profit. Out after 18.5 hours (~23:30 NY) if neither hit. One re-entry 3 hours after an exit if the
#    signal still holds.
#  * Size: 50% of (room - $200) risked on the stop (room = equity - floor); at least 1 micro while room >= $300.
#    The stop is never further than the price that would bring equity within $200 of the floor.
#  * 16:00 NY: Friday = flat for the weekend. Other days the position is cut so that stop + a 40-pt overnight gap
#    still cannot reach the floor.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *

def _trend_arrays(D, FRN):
    """For each trading day k: trend from the daily chart using ONLY days < k.
    'frac': last two confirmed FRN-day swing highs and lows (higher highs + higher lows = up, lower + lower = down).
    'hl1' : yesterday vs the day before (higher high and higher low = up, lower high and lower low = down)."""
    nd = len(D.days)
    frac = [0] * nd; hl1 = [0] * nd
    sh = []; sl = []
    for k in range(nd):
        # swing points confirmed by day k-1: candidate j = k-1-FRN needs days j-FRN..j+FRN, all < k
        j = k - 1 - FRN
        if j - FRN >= 0:
            if D.dH[j] == max(D.dH[j - FRN:j + FRN + 1]): sh.append(j)
            if D.dL[j] == min(D.dL[j - FRN:j + FRN + 1]): sl.append(j)
        if len(sh) >= 2 and len(sl) >= 2:
            a, b = D.dH[sh[-1]], D.dH[sh[-2]]; c, d = D.dL[sl[-1]], D.dL[sl[-2]]
            if a < b and c < d: frac[k] = -1
            elif a > b and c > d: frac[k] = 1
        if k >= 2:
            if D.dH[k - 1] > D.dH[k - 2] and D.dL[k - 1] > D.dL[k - 2]: hl1[k] = 1
            elif D.dH[k - 1] < D.dH[k - 2] and D.dL[k - 1] < D.dL[k - 2]: hl1[k] = -1
    return frac, hl1

def make(STRUCT='frac', FRN=2, EVERY=2, PAR=1, EH=4, EM=0, CHASE=60, TP=20, HOLD=92, SL=None,
         SIZE=3, RISK=None, MAXM=40, GBUF=250, BE=None, BEOFF=2, TRA=None, TRD=None,
         PB=None, PBW=12, H4=False, REENTER=0, REWAIT=0, SKIPFRI=False, EXIT_ON_FLIP=False,
         MINROOM=0, DAYSL=None, NEEDBOTH=False, UNIT='pts', ADRN=10, MIN1=False, MINR=100, PSTOP=None, LOCKA=None, LOCKF=0.5, CAP=None,
         ENTRY='time', Z1=0.382, ZX=0.786, ZS=0.786, TPX=0.0, SBUF=0.0, PBSTART=19, PBEND=15, EODX=None, ADDA=None, ADDMAX=2, ADDF=1.0, DGAP=40, WGAP=None, SMIN=0.1, EH2=None):
    """STRUCT/FRN: how the daily side is read. EVERY/PAR: trade every N trading days (day index % N == PAR).
    EH:EM NY: entry time (order decided at the close of the 30-min bar before, filled at EH:EM open).
    CHASE: skip when the last 2 closed days already ran CHASE+ pts in the trade's direction.
    TP: take profit pts. HOLD: time stop in 30-min bars (46 bars = 1 trading day). SL: stop pts (None = only the guard).
    SIZE: fixed micros, or RISK: fraction of the wallet room risked to SL. GBUF: guard = never let equity get closer than
    GBUF $ to the floor (stop moved there). BE: move stop to entry+BEOFF after +BE pts. TRA/TRD: after +TRA pts trail TRD
    behind the best price. PB: wait up to PBW bars for a pullback of PB pts (or PB*yesterday's range if PB<1) before entering.
    H4: also require the last closed 4-hour block to close in the trade's direction. REENTER: re-entries allowed in the
    same window after a take profit (REWAIT bars later). MINROOM: no new trade when room < MINROOM $.
    NEEDBOTH: side only when 'frac' and 'hl1' agree."""
    def factory(D):
        frac, hl1 = _trend_arrays(D, FRN)
        nd = len(D.days)
        adr = [None] * nd
        for k in range(ADRN, nd):
            adr[k] = sum(D.dH[j] - D.dL[j] for j in range(k - ADRN, k)) / ADRN     # closed days only
        def u(k):
            return 1.0 if UNIT == 'pts' else adr[k]
        tmin = EH * 60 + EM - 30
        if tmin < 0: tmin += 1440
        tmin2 = (EH2 * 60 - 30) % 1440 if EH2 is not None else -1
        def side_of(k):
            if NEEDBOTH:
                return frac[k] if frac[k] == hl1[k] else 0
            return frac[k] if STRUCT == 'frac' else hl1[k]
        def h4_dir(i):
            # last fully closed 4h block (blocks start 18:00, 22:00, 02:00, 06:00, 10:00, 14:00 NY) ending at or before bar i
            m = (D.hr[i] * 60 + D.mn[i] - 18 * 60) % 1440      # minutes since 18:00 at bar start
            end_blk = (m + 30) // 240 * 240                     # minutes since 18:00 where the last complete block ends
            span = (m + 30 - end_blk) // 30                     # bars after the block end up to i
            e = i - span                                        # last bar of that block
            s0 = e - 7
            if s0 < 0 or D.dayidx[s0] != D.dayidx[e] and False: return 0
            return 1 if D.c[e] > D.o[s0] else -1
        class S:
            def __init__(s):
                s.side = 0; s.ent_i = None; s.best = None; s.wait = None; s.re = 0; s.win_end = None
                s.last_exit = -10**9; s.lastpos = 0; s.sig = None; s.U = 1.0; s.st0 = None; s.tk0 = None
            def size_for(s, ctx, slp):
                if RISK is None: n = SIZE
                elif CAP is not None:               # fixed CAP micros, cut down only when the room cannot carry the stop
                    risk_pts = slp if slp else 40.0
                    n = min(CAP, int((ctx.room - GBUF) * RISK // (risk_pts * PT + 2 * SIDE_COST)))
                else:
                    risk_pts = slp if slp else 40.0
                    n = int((ctx.room - GBUF) * RISK // (risk_pts * PT + 2 * SIDE_COST))
                n = min(n, MAXM)
                # never size above what the guard can protect: room-GBUF must cover at least 8 pts of noise
                n = min(n, int(max(0, ctx.room - GBUF) // (8 * PT + 2 * SIDE_COST)))
                if n < 1 and MIN1 is True and ctx.room - GBUF >= MINR: n = 1
                return n
            def guard(s, ctx, i, pos):
                return D.c[i] + (ctx.floor + GBUF - ctx.equity) / (pos * PT)
            def on_bar(s, i, ctx):
                pos = ctx.pos; k = D.dayidx[i]
                if s.lastpos != 0 and pos == 0:          # stopped / taken / burned since last bar
                    s.last_exit = i; s.ent_i = None
                s.lastpos = pos
                tm = D.hr[i] * 60 + D.mn[i]
                if pos != 0:
                    sd = 1 if pos > 0 else -1
                    if s.ent_i is None: s.ent_i = i; s.best = ctx.avg
                    s.best = max(s.best, D.h[i]) if sd > 0 else min(s.best, D.l[i])
                    if EODX is not None and tm == EODX * 60 - 30 and i != s.ent_i - 1:   # flat before the 17:00 mark
                        return {'target': 0}
                    if i - s.ent_i + 1 >= HOLD:
                        if ENTRY == 'time' and tm == tmin and k % EVERY == PAR and adr[k] is not None:   # a new scheduled trade starts now
                            s.win_end = i + HOLD; s.re = 0
                            nsd = s.signal(i, k); s.sig = nsd
                            if nsd and not PB:
                                od = s.enter(i, ctx, nsd)
                                if od: return od
                        return {'target': 0}
                    if EXIT_ON_FLIP and tm == tmin and side_of(k) == -sd:
                        return {'target': 0}
                    st = s.st0
                    U = s.U
                    fav = (s.best - ctx.avg) * sd
                    if BE is not None and fav >= BE * U:
                        b = ctx.avg + sd * BEOFF
                        st = b if st is None else (max(st, b) if sd > 0 else min(st, b))
                    if LOCKA is not None and fav >= LOCKA * U:     # lock a share of the best open profit
                        b = ctx.avg + sd * LOCKF * fav
                        st = b if st is None else (max(st, b) if sd > 0 else min(st, b))
                    if TRA is not None and fav >= TRA * U:
                        b = s.best - sd * TRD * U
                        st = b if st is None else (max(st, b) if sd > 0 else min(st, b))
                    if ADDA is not None and s.adds < ADDMAX and (D.c[i] - s.lastadd) * sd >= ADDA * U and abs(pos) < MAXM:
                        # pyramid: add when price is ADDA units past the last entry; whole position's stop moves to SL below the add
                        nst = D.c[i] - sd * SL * U
                        st2 = nst if st is None else (max(st, nst) if sd > 0 else min(st, nst))
                        na = max(1, int(s.n0 * ADDF))
                        while na >= 1:
                            loss = abs(pos + sd * na) * PT * abs(D.c[i] - st2) - (ctx.equity - ctx.floor)
                            if loss <= -GBUF: break
                            na -= 1
                        if na >= 1:
                            s.adds += 1; s.lastadd = D.c[i]; s.st0 = st2
                            return {'target': pos + sd * na, 'stop': st2}
                    g = s.guard(ctx, i, pos)
                    st = g if st is None else (max(st, g) if sd > 0 else min(st, g))
                    tk = (ctx.avg + sd * TP * U if TP else None) if ENTRY != 'pb' else s.tk0
                    od = {}
                    if st != ctx.stop: od['stop'] = st
                    if tk != ctx.take: od['take'] = tk
                    if tm == 16 * 60:
                        # overnight / weekend gap cover, decided at 16:00 (fills 16:30, before the 17:00 mark):
                        # the position must survive the stop distance plus a gap of DGAP pts (weekday) or WGAP (weekend).
                        wk = D.wd[i] == 4
                        if wk and WGAP is None:
                            return {'target': 0}
                        gp = WGAP if wk else DGAP
                        if gp is not None:
                            dist = abs(D.c[i] - st) if st is not None else 0.0
                            mx = int(max(0.0, ctx.room - 50) // (PT * (dist + gp)))
                            if abs(pos) > mx:
                                od['target'] = sd * mx
                    return od or None
                # flat
                if s.wait is not None:                    # waiting for a pullback
                    sd, lvl, until = s.wait
                    if i > until: s.wait = None
                    elif (sd > 0 and D.l[i] <= lvl) or (sd < 0 and D.h[i] >= lvl):
                        s.wait = None
                        return s.enter(i, ctx, sd)
                    return None
                if ENTRY == 'pb':
                    return s.pb(i, ctx, k)
                if (tm == tmin or tm == tmin2) and k % EVERY == PAR and k >= 25 and adr[k] is not None:
                    s.win_end = i + HOLD; s.re = 0
                    sd = s.signal(i, k)
                    s.sig = sd
                    if not sd: return None
                    if PB:
                        dist = PB * u(k) if PB >= 1 or UNIT != 'pts' else PB * (D.dH[k - 1] - D.dL[k - 1])
                        s.wait = (sd, D.c[i] - sd * dist, i + PBW)
                        return None
                    return s.enter(i, ctx, sd)
                # re-entry inside the same window after a take profit
                if REENTER and s.sig and s.win_end and i < s.win_end - 4 and s.re < REENTER and i - s.last_exit >= REWAIT \
                        and s.last_exit > s.win_end - HOLD:
                    sd = s.signal(i, k)
                    if sd == s.sig:
                        s.re += 1
                        return s.enter(i, ctx, sd)
                return None
            def pb(s, i, ctx, k):
                # pullback into yesterday's swing: side from the daily structure; long: yesterday low->high,
                # buy when price trades back to high - Z1*range, invalid once a 30-min close is below high - ZX*range.
                if k < 25 or adr[k] is None: return None
                if getattr(s, 'pbday', None) != k:
                    s.pbday = k; s.pbdone = False
                if s.pbdone: return None
                hm = D.hr[i] * 60 + D.mn[i]
                rel = (hm - 18 * 60) % 1440                  # minutes since 18:00
                if not ((PBSTART - 18) % 24 * 60 <= rel <= (PBEND - 18) % 24 * 60): return None
                sd = s.signal(i, k)
                if not sd: return None
                H, L = D.dH[k - 1], D.dL[k - 1]; rng = H - L
                if rng <= 0: return None
                if sd > 0:
                    lvl = H - Z1 * rng; inval = H - ZX * rng
                    if D.c[i] < inval: s.pbdone = True; return None
                    if D.l[i] <= lvl and D.c[i] >= inval:
                        stp = H - ZS * rng - SBUF * adr[k]; tk = H + TPX * rng
                        return s.enter_px(i, ctx, sd, stp, tk)
                else:
                    lvl = L + Z1 * rng; inval = L + ZX * rng
                    if D.c[i] > inval: s.pbdone = True; return None
                    if D.h[i] >= lvl and D.c[i] <= inval:
                        stp = L + ZS * rng + SBUF * adr[k]; tk = L - TPX * rng
                        return s.enter_px(i, ctx, sd, stp, tk)
                return None
            def enter_px(s, i, ctx, sd, stp, tk):
                px = D.c[i]
                if (px - stp) * sd <= 2 or (tk - px) * sd <= 2: return None
                n = s.size_for(ctx, abs(px - stp))
                if n < 1: return None
                s.pbdone = True
                s.U = 1.0; s.st0 = stp; s.tk0 = tk
                g = px - sd * (ctx.room - GBUF) / (n * PT)
                st = max(stp, g) if sd > 0 else min(stp, g)
                s.ent_i = None
                return {'target': sd * n, 'stop': st, 'take': tk}
            def signal(s, i, k):
                sd = side_of(k)
                if not sd: return 0
                if SKIPFRI and D.wd[i] == 4: return 0
                if CHASE is not None and sd * (D.dC[k - 1] - D.dC[k - 3]) > CHASE * u(k): return 0
                if H4 and h4_dir(i) != sd: return 0
                return sd
            def enter(s, i, ctx, sd):
                if ctx.room < MINROOM: return None
                k = D.dayidx[i]; U = u(k)
                px = D.c[i]
                st = px - sd * SL * U if SL else None
                if PSTOP is not None:                   # structure stop: beyond yesterday's low (long) / high (short)
                    ps = (D.dL[k - 1] - PSTOP * U) if sd > 0 else (D.dH[k - 1] + PSTOP * U)
                    if (ps - px) * sd < 0: st = ps if st is None else (max(st, ps) if sd > 0 else min(st, ps))
                slp = abs(px - st) if st is not None else None
                n = s.size_for(ctx, slp)
                if n < 1 and MIN1 == 'shrink' and st is not None:
                    # room too small for 1 micro at the normal stop: keep the same $ risk share with a tighter stop
                    d = (ctx.room - GBUF) * RISK / PT - 2 * SIDE_COST / PT
                    if d >= SMIN * U and ctx.room - GBUF >= MINR:
                        n = 1; st = px - sd * d
                if n < 1: return None
                s.U = U; s.st0 = st; s.adds = 0; s.lastadd = px; s.n0 = n
                g = px - sd * (ctx.room - GBUF) / (n * PT)
                st = g if st is None else (max(st, g) if sd > 0 else min(st, g))
                s.ent_i = None
                return {'target': sd * n, 'stop': st, 'take': px + sd * TP * U if TP else None}
        return S()
    return factory

BEST = dict(STRUCT='frac', FRN=1, EVERY=1, PAR=0, EH=4, EM=0, H4=True, CHASE=1.0, UNIT='adr', ADRN=10,
            SL=0.3, TP=1.5, HOLD=37, LOCKA=0.5, LOCKF=0.3, REENTER=1, REWAIT=6,
            RISK=0.5, MIN1=True, MINR=100, GBUF=200, DGAP=40, WGAP=None)

if __name__ == '__main__':
    for fw in (False, True):
        show(backtest(make(**BEST), model='A', flat_weekend=fw), f'dailytrend BEST, model A, flat_weekend={fw}')
    print('look-ahead check:', lookahead_check(make(**BEST)))
