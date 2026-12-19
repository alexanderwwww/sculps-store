# Wednesday-to-Wednesday family for micro gold (MGC), built on the shared harness. Alex, 12 Dec 2026.
# Entry at Wednesday's close (fills at the 18:00 NY reopen), side = Wednesday's own daily candle.
# Filters: month Fibonacci (last FN trading days), chase skip. Size from the wallet room (ctx.room).
# Exits: hard stop, room stop (never lets equity reach the floor), profit floor, trailing stop, next Wednesday re-decides.
# Distances are in "units": UNIT='pts' -> gold points; UNIT='atr' -> multiples of the average daily range of the last ATRN days.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *

DEFAULTS = dict(
    UNIT='pts', ATRN=10,
    FIB=1, FN=22, FLO=0.382, FHI=0.95, FBRK=0.214,   # month Fibonacci filter
    CHASE=100.0,                                     # skip if the last 5 trading days already ran CHASE units our way (0 = off)
    STOP=60.0,                                       # initial stop, units from the Wednesday close
    RISK=0.6,                                        # fraction of (room - BUF) risked at the initial stop
    BUF=250.0,                                       # $ kept between the room stop and the wallet floor
    MINSTOP=40.0,                                    # if the room is too small for 1 micro at STOP: still trade 1 micro when the room stop is >= MINSTOP pts away
    MAXM=40,
    ADD=0, DMIN=30.0,                                # micros added per confirming day close; adds only while the room stop stays >= DMIN units away
    PF_TRIG=0.0, PF_KEEP=0.0,                        # once +PF_TRIG units above the average, stop to average + PF_KEEP (0 = off)
    TRAIL=0.0,                                       # once PF_TRIG reached, trail TRAIL units behind the best close (0 = off)
    TP=0.0,                                          # take profit, units from the average (0 = off)
    KEEP=1,                                          # next Wednesday: same side -> keep the position as it is
    REENTER=0,                                       # after a stop-out, re-enter at a later day close of the same week if price is back past the Wed close
    MAXD=0,                                          # exit after MAXD trading days (0 = only at next Wednesday)
    FIXED=0,                                         # >0: fixed base size in micros instead of room-based (study only)
    WKGAP=0.0,                                       # at Friday's close cut the size so the room stop is >= WKGAP pts away (weekend gaps; 0 = off)
    PAUSE=0,                                         # after PAUSE losing trades in a row: stand aside until a skipped week's signal would have won (0 = off)
    WAIT=0,                                          # Fibonacci unsure on Wednesday -> judge again at Thursday's close (side = Wed open -> Thu close)
    LOSSF=0.0,                                       # $ stop at entry: never lose more than LOSSF x (room - BUF) on the trade (0 = off)
    GIVE=0.0,                                        # $ give-back stop: never lose more than GIVE x (room - BUF) from the entry / last day close (0 = off)
)

class _C: pass
def ctx_after(ctx, cost):
    """ctx with an extra cost taken off equity (used to size an add before it fills)."""
    x = _C(); x.pos = ctx.pos; x.avg = ctx.avg; x.equity = ctx.equity - cost; x.floor = ctx.floor
    x.room = x.equity - x.floor; return x
def ctx_flat(ctx):
    """ctx as it will be after the current position is closed at this close (exit cost paid)."""
    x = _C(); x.pos = 0; x.avg = 0.0; x.equity = ctx.equity - abs(ctx.pos) * SIDE_COST; x.floor = ctx.floor
    x.room = x.equity - x.floor; return x

def make(**kw):
    P = dict(DEFAULTS); P.update(kw)
    def factory(D):
        def atr(k):                       # mean daily range of the ATRN completed days ending at day k
            n = int(round(P['ATRN'])); a = max(0, k - n + 1)
            return sum(D.dH[j] - D.dL[j] for j in range(a, k + 1)) / (k + 1 - a)
        def fib_ok(k, s):
            N = int(round(P['FN']))
            if k - N + 1 < 0: return False
            seg = range(k - N + 1, k + 1)
            hk = max(seg, key=lambda j: D.dH[j]); lk = min(seg, key=lambda j: D.dL[j])
            H = D.dH[hk]; L = D.dL[lk]
            if H <= L: return False
            pos = (D.dC[k] - L) / (H - L)
            up = lk < hk
            lo, hi, brk = P['FLO'], P['FHI'], P['FBRK']
            if up:
                return (lo <= pos <= hi) if s > 0 else (pos < brk)
            return (1 - hi <= pos <= 1 - lo) if s < 0 else (pos > 1 - brk)
        class S:
            def __init__(self):
                self.side = 0; self.wk = None; self.wclose = None; self.best = None; self.trig = False
                self.hard = None; self.cur_stop = None; self.ent_day = None; self.stopped_side = 0; self.u = 1.0; self.estop = None
                self.in_trade = False; self.eq_in = 0.0; self.losses = 0; self.prev_sig = None
            def room_stop(self, ctx, pos, avg, c):
                realized = ctx.equity - (ctx.pos * PT * (c - ctx.avg) if ctx.pos else 0.0)
                return avg + (ctx.floor + P['BUF'] + abs(pos) * SIDE_COST - realized) / (pos * PT)
            def stop_for(self, ctx, pos, avg, c):
                s = 1 if pos > 0 else -1
                cands = [self.room_stop(ctx, pos, avg, c)]
                if self.hard is not None: cands.append(self.hard)
                if self.estop is not None:
                    realized = ctx.equity - (ctx.pos * PT * (c - ctx.avg) if ctx.pos else 0.0)
                    cands.append(avg + (self.estop + abs(pos) * SIDE_COST - realized) / (pos * PT))
                if P['PF_TRIG'] > 0 and self.trig:
                    cands.append(avg + s * P['PF_KEEP'] * self.u)
                    if P['TRAIL'] > 0: cands.append(self.best - s * P['TRAIL'] * self.u)
                return max(cands) if s > 0 else min(cands)
            def enter(self, i, ctx, s, k):
                c = D.c[i]; u = atr(k) if P['UNIT'] == 'atr' else 1.0
                if self.in_trade: self.book(ctx_flat(ctx).equity)
                room = ctx.room - abs(ctx.pos) * SIDE_COST - P['BUF']
                n = int(min(P['MAXM'], room * P['RISK'] // (P['STOP'] * u * PT + 2 * SIDE_COST)))
                if P['FIXED'] > 0: n = int(P['FIXED'])
                n = max(1, n)
                cap = int(room // (P['MINSTOP'] * PT + 2 * SIDE_COST))       # room stop must be >= MINSTOP pts away
                if P['WKGAP'] > 0 and D.wd[i] == 4:
                    cap = min(cap, int(room // (P['WKGAP'] * PT + 2 * SIDE_COST)))
                n = min(n, cap, int(P['MAXM']))
                if n < 1:
                    self.side = 0; self.cur_stop = None
                    return {'target': 0} if ctx.pos else None
                self.in_trade = True; self.eq_in = ctx_flat(ctx).equity
                self.u = u; self.side = s; self.best = c; self.trig = False; self.hard = c - s * P['STOP'] * u; self.ent_day = k
                cf = ctx_flat(ctx)
                lf = P['LOSSF'] if P['LOSSF'] > 0 else P['GIVE']
                self.estop = (cf.equity - lf * (cf.room - P['BUF'])) if lf > 0 else None
                st = self.stop_for(cf, s * n, c, c)
                self.cur_stop = st
                o = {'target': s * n, 'stop': st}
                o['take'] = (c + s * P['TP'] * u) if P['TP'] > 0 else None
                return o
            def book(self, eq):
                self.in_trade = False
                self.losses = self.losses + 1 if eq - self.eq_in < 0 else 0
            def on_bar(self, i, ctx):
                k = D.dayidx[i]; c = D.c[i]; last = D.is_day_last(i)
                if ctx.pos == 0 and self.in_trade: self.book(ctx.equity)
                if ctx.pos == 0 and self.side != 0 and self.cur_stop is not None:
                    self.stopped_side = self.side; self.side = 0; self.cur_stop = None   # stopped / taken since last bar
                # ---- Wednesday decision
                if last and D.wd[i] == 2:
                    s = 1 if D.dC[k] > D.dO[k] else -1
                    ok = True; self.wait = False
                    if P['FIB'] and not fib_ok(k, s):
                        ok = False; self.wait = bool(P['WAIT'])
                    if P['CHASE'] > 0 and k >= 5:
                        cu = atr(k) if P['UNIT'] == 'atr' else 1.0
                        if s * (D.dC[k] - D.dC[k - 5]) > P['CHASE'] * cu: ok = False
                    if ok and P['PAUSE'] > 0 and self.losses >= P['PAUSE']:
                        ps = self.prev_sig
                        if ps is not None and ps[1] * (c - ps[2]) > 0: self.losses = 0     # last week's signal would have won: back in
                        else: ok = False
                        self.prev_sig = (k, s, c)
                    elif ok: self.prev_sig = (k, s, c)
                    else: self.prev_sig = None
                    self.wk = k; self.wclose = c; self.stopped_side = s if ok else 0
                    if not ok:
                        self.side = 0; self.cur_stop = None
                        return {'target': 0} if ctx.pos else None
                    if not (ctx.pos and (ctx.pos > 0) == (s > 0) and P['KEEP']):
                        return self.enter(i, ctx, s, k)
                if last and D.wd[i] == 3 and getattr(self, 'wait', False) and self.wk == k - 1:
                    self.wait = False
                    s = 1 if D.dC[k] > D.dO[k - 1] else -1
                    ok = fib_ok(k, s)
                    if ok and P['CHASE'] > 0 and k >= 5:
                        cu = atr(k) if P['UNIT'] == 'atr' else 1.0
                        if s * (D.dC[k] - D.dC[k - 5]) > P['CHASE'] * cu: ok = False
                    if ok:
                        self.wclose = c; self.stopped_side = s
                        if not (ctx.pos and (ctx.pos > 0) == (s > 0)):
                            return self.enter(i, ctx, s, k)
                if ctx.pos == 0:
                    if P['REENTER'] and last and self.stopped_side and self.wk is not None and k > self.wk and D.wd[i] != 2:
                        s = self.stopped_side
                        if s * (c - self.wclose) > 0 and s * (D.dC[k] - D.dC[k - 1]) > 0:
                            self.stopped_side = 0
                            return self.enter(i, ctx, s, k)
                    return None
                s = 1 if ctx.pos > 0 else -1
                if self.side == 0: self.side = s
                # ---- management
                self.best = max(self.best, c) if s > 0 else min(self.best, c)
                if P['PF_TRIG'] > 0 and s * (self.best - ctx.avg) >= P['PF_TRIG'] * self.u: self.trig = True
                if P['GIVE'] > 0 and last:
                    self.estop = max(self.estop, ctx.equity - P['GIVE'] * (ctx.room - P['BUF']))
                if P['MAXD'] > 0 and last and k - self.ent_day >= P['MAXD']:
                    self.side = 0; self.cur_stop = None; self.stopped_side = 0
                    return {'target': 0}
                tgt = None; pos = ctx.pos; avg = ctx.avg; navg = avg
                if last and P['ADD'] > 0 and k >= 1 and s * (D.dC[k] - D.dC[k - 1]) > 0 and s * (c - ctx.avg) > 0 and abs(pos) < P['MAXM']:
                    q = int(min(P['ADD'], P['MAXM'] - abs(pos)))
                    while q > 0:            # largest add that keeps the room stop at least DMIN units away
                        npos = pos + s * q; navg = (avg * pos + c * s * q) / npos
                        if s * (c - self.room_stop(ctx_after(ctx, q * SIDE_COST), npos, navg, c)) >= P['DMIN'] * self.u: break
                        q -= 1
                    if q > 0:
                        tgt = pos + s * q; pos = tgt; avg = navg; ctx = ctx_after(ctx, q * SIDE_COST)
                if P['WKGAP'] > 0 and last and D.wd[i] == 4 and tgt is None:
                    room = ctx.room - abs(pos) * SIDE_COST - P['BUF']
                    cap = max(0, int(room // (P['WKGAP'] * PT)))
                    if cap < abs(pos):
                        tgt = s * cap; pos = tgt
                        if cap == 0:
                            self.side = 0; self.cur_stop = None; self.stopped_side = 0
                            return {'target': 0}
                        x = _C(); x.pos = pos; x.avg = avg; x.floor = ctx.floor
                        x.equity = ctx.equity - (abs(ctx.pos) - cap) * SIDE_COST; x.room = x.equity - x.floor; ctx = x
                st = self.stop_for(ctx, pos, avg, c)
                if s * (c - st) <= 0:
                    self.side = 0; self.cur_stop = None; self.stopped_side = 0
                    return {'target': 0}
                if tgt is not None or st != self.cur_stop:
                    self.cur_stop = st
                    o = {'stop': st}
                    if tgt is not None:
                        o['target'] = tgt
                        if P['TP'] > 0: o['take'] = avg + s * P['TP'] * self.u
                    return o
                return None
        return S()
    return factory

# Chosen 12 Dec 2026 (search log: wedlog/, tuned on IS only, robust objective = median IS profit over 40 joint +-20% perturbations).
BEST = dict(DEFAULTS, FN=26, FLO=0.3, FHI=1.0, FBRK=0.3, CHASE=100, STOP=130, RISK=1.0, BUF=100, MINSTOP=10,
            ADD=2, DMIN=20, PF_TRIG=50, PF_KEEP=0, TRAIL=30, TP=100, KEEP=0, REENTER=1, MAXD=2, WKGAP=120, LOSSF=0.9, GIVE=0.7)
# Higher raw ALL profit but fragile under joint perturbation (kept for comparison, not chosen):
ALT_H2 = dict(DEFAULTS, FN=22, FLO=0.42, FHI=0.95, FBRK=0.25, CHASE=100, STOP=130, RISK=1.0, BUF=250, MINSTOP=60,
              ADD=6, DMIN=15, PF_TRIG=70, PF_KEEP=50, TRAIL=50, TP=130, KEEP=0, REENTER=0, MAXD=2, WKGAP=120, LOSSF=0.75, GIVE=0.7)

if __name__ == '__main__':
    show(backtest(make(**BEST)), 'wednesday BEST, model A, weekend False')
    show(backtest(make(**BEST), flat_weekend=True), 'wednesday BEST, model A, weekend True')
    print('look-ahead check:', lookahead_check(make(**BEST)))
    print('look-ahead check (weekend True):', lookahead_check(make(**BEST), flat_weekend=True))
