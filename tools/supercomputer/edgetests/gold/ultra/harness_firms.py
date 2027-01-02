"""
Prop-firm wallet models on top of harness.py (harness.py itself is NOT changed). Alex, 12 Dec 2026.

backtest_firm(...) is the harness loop with what the direct-funded firms need:
  dd='eod'       floor = best END-OF-DAY equity - room            (harness model A; with lock = model B)
  dd='intraday'  floor = best INTRADAY equity - room, open P&L included, moves inside the bar
  dd='static'    floor = start - room, never moves
  lock_trigger / lock_at   once the tracked peak (EOD peak, intraday peak for 'intraday') reaches lock_trigger,
                           the floor is fixed at start + lock_at forever (until a burn starts a fresh account)
  dll + dll_hard           hard daily loss: equity <= start-of-day equity - dll at any moment = BURN (account lost)
  dll (dll_hard=False)     soft daily loss: flat at the limit, no new trades until the next trading day (harness rule)
  max_open_loss            hard open-trade loss limit (AquaFutures 1% floating loss, Hola Prime 2% per trade idea)
  scale                    scaling plan [(profit_from, max_micros), ...], updated at each session end on account profit
  flat_at                  NY minute of a bar OPEN (960 = 16:00, 990 = 16:30): flat at that bar's open, no new entries
                           until the next trading day (firms that ban overnight). Short holiday days: flat at their close.
  intrabar                 intraday model only: 'path' = a down bar goes O-H-L-C, an up bar O-L-H-C (for a long, a
                           down bar raises the floor with the high BEFORE the low); 'harsh' = the favourable extreme
                           always comes first (worst case for intraday trailing)
  room_view='strict'       ctx.room / ctx.floor show the NEAREST hard limit (max loss, hard daily loss, open-loss limit),
                           so a room-sized strategy sizes against what can really kill the account
  burn_pause=True          after a burn the new account starts the next trading day
With dd='eod', no lock, no hard limits, flat_at=None, burn_pause=False the result is identical to harness.backtest
(model 'A'); with lock_trigger=room+100, lock_at=100 identical to model 'B' (proved in selftest()).

FIRMS: every direct (straight-to-funded) plan from the 12 Dec 2026 research whose gold status is 'yes' or
'unconfirmed' (no ban found). cases(firm) gives the 'main' case (profits withdrawn: the room never grows, no lock)
and the 'lock' case (the firm's own lock rule, profits left in).
Run:  python3 -I harness_firms.py      -> self tests
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H
from harness import Data, Ctx, PT, SIDE_COST, D_, PERIODS, stats, show


class FCtx(Ctx):
    __slots__ = ('max_micro', 'maxloss_floor', 'maxloss_room')


def _limit(scale, max_micro, profit):
    if not scale: return max_micro
    lim = scale[0][1]
    for thr, m in scale:
        if profit >= thr: lim = m
    return min(lim, max_micro)


def backtest_firm(make_strategy, data=None, dd='eod', room=2000.0, lock_trigger=None, lock_at=100.0,
                  max_micro=40, scale=None, dll=None, dll_hard=False, max_open_loss=None,
                  flat_at=None, flat_weekend=False, intrabar='path', room_view='strict', burn_pause=True,
                  dll_first=True, start_day=D_(2025, 7, 1), record_orders=False):
    assert dd in ('eod', 'intraday', 'static') and intrabar in ('path', 'harsh')
    D = data or Data()
    S = make_strategy(D)
    cum = 0.0; acct0 = 0.0
    pos = 0; avg = 0.0; stop = None; take = None
    peak = 0.0                      # eod: best EOD equity; intraday: best intraday equity; static: best EOD (for the lock)
    locked = False
    lim = _limit(scale, max_micro, 0.0)
    burns = []; burn_why = []; trips = []; trip = None; orders = []
    blocked_day = None; sod_eq = 0.0; pending = None; flat_block = False
    eq_curve = [0.0] * D.n

    def floor_rel():
        if locked: return lock_at
        if dd == 'static': return -room
        return peak - room

    def eq_at(px):
        return (cum - acct0) + (pos * PT * (px - avg) if pos else 0.0)

    def dead(px):
        e = eq_at(px)
        if e <= floor_rel(): return True
        if dll is not None and dll_hard and e <= sod_eq - dll: return True
        if max_open_loss is not None and pos and pos * PT * (px - avg) <= -max_open_loss: return True
        return False

    def kill_px():
        rel = cum - acct0; q = pos * PT
        c_ = [(avg + (floor_rel() - rel) / q, 'MAXLOSS')]
        if dll is not None and dll_hard: c_.append((avg + (sod_eq - dll - rel) / q, 'DAILY'))
        if max_open_loss is not None: c_.append((avg - max_open_loss / q, 'OPENLOSS'))
        return max(c_) if pos > 0 else min(c_)          # the first level price reaches going against the position

    def lock_check():
        nonlocal locked
        if lock_trigger is not None and not locked and peak >= lock_trigger: locked = True

    def fill(price, newpos, i, why):
        nonlocal pos, avg, cum, trip
        newpos = max(-lim, min(lim, int(newpos)))
        if newpos == pos: return
        if pos != 0 and (newpos == 0 or (newpos > 0) != (pos > 0) or abs(newpos) < abs(pos)):
            q = pos if (newpos == 0 or (newpos > 0) != (pos > 0)) else (pos - newpos)
            cum += q * PT * (price - avg) - abs(q) * SIDE_COST
            if trip is not None: trip['pnl'] += q * PT * (price - avg) - abs(q) * SIDE_COST
            pos -= q
            if pos == 0:
                if trip is not None:
                    trip['exit'] = i; trip['why'] = why; trips.append(trip); trip = None
        if newpos != pos:
            q = newpos - pos
            if pos == 0:
                avg = price; trip = {'entry': i, 'side': 1 if q > 0 else -1, 'pnl': 0.0, 'max': 0}
            else:
                avg = (avg * pos + price * q) / (pos + q)
            cum -= abs(q) * SIDE_COST
            if trip is not None: trip['pnl'] -= abs(q) * SIDE_COST
            pos = newpos
            if trip is not None: trip['max'] = max(trip['max'], abs(pos))

    first_i = next(i for i in range(D.n) if D.tday[i] >= start_day)
    for i in range(D.n):
        if i < first_i:
            continue
        o, h, l, c = D.o[i], D.h[i], D.l[i], D.c[i]
        k = D.dayidx[i]
        if D.day_first[k] == i:
            sod_eq = (cum - acct0) + (pos * PT * (o - avg) if pos else 0.0)
            if blocked_day is not None and blocked_day != D.days[k]: blocked_day = None
            flat_block = False
        if flat_at is not None:
            m = D.hr[i] * 60 + D.mn[i]
            if flat_at <= m < 18 * 60: flat_block = True
        no_new = blocked_day is not None or flat_block
        # 1) the order decided at the previous close fills at this bar's open
        if pending is not None:
            tgt = pending.get('target', None)
            if 'stop' in pending: stop = pending['stop']
            if 'take' in pending: take = pending['take']
            if tgt is not None and not no_new:
                fill(o, tgt, i, 'signal')
            elif tgt is not None and no_new and abs(tgt) < abs(pos):
                fill(o, tgt, i, 'signal')
            pending = None
            if pos == 0: stop = take = None
        if flat_block and pos:
            fill(o, 0, i, 'flat'); stop = take = None
        # 1b) intraday trailing: favourable extreme first? (raises the floor before the adverse move)
        fav = None
        if dd == 'intraday' and pos:
            fav = h if pos > 0 else l
            fav_first = intrabar == 'harsh' or (pos > 0 and c < o) or (pos < 0 and c >= o)
            open_bad = (stop is not None and ((pos > 0 and o <= stop) or (pos < 0 and o >= stop))) or dead(o)
            if fav_first and not open_bad:
                if take is not None and ((pos > 0 and h >= take) or (pos < 0 and l <= take)):
                    px = max(take, o) if pos > 0 else min(take, o)
                    peak = max(peak, eq_at(px)); lock_check()
                    fill(px, 0, i, 'take'); stop = take = None
                else:
                    peak = max(peak, eq_at(fav)); lock_check()
        # 2) stop / take inside the bar (stop first if both) -- same rule as harness
        #    dll_first: a SOFT daily limit that price reaches before the stop (or before the take, adverse side first)
        #    flattens the account at the limit (harness.py fills the stop and can lose more than the limit)
        sdl = None
        if dll_first and dll is not None and not dll_hard and pos:
            sdl = avg + (sod_eq - dll - (cum - acct0)) / (pos * PT)
        worst_px = (l if pos > 0 else h) if pos else None
        if pos and stop is not None and ((pos > 0 and l <= stop) or (pos < 0 and h >= stop)):
            px = min(stop, o) if pos > 0 else max(stop, o)
            worst_px = px
            if not dead(px):
                if sdl is not None and ((pos > 0 and px < sdl) or (pos < 0 and px > sdl)):
                    fill(min(sdl, o) if pos > 0 else max(sdl, o), 0, i, 'DLL'); blocked_day = D.days[k]
                else:
                    fill(px, 0, i, 'stop')
                stop = take = None; worst_px = None
        elif pos and take is not None and ((pos > 0 and h >= take) or (pos < 0 and l <= take)):
            px = max(take, o) if pos > 0 else min(take, o)
            if not dead(l if pos > 0 else h):
                if sdl is not None and ((pos > 0 and l <= sdl) or (pos < 0 and h >= sdl)):
                    fill(min(sdl, o) if pos > 0 else max(sdl, o), 0, i, 'DLL'); blocked_day = D.days[k]
                else:
                    fill(px, 0, i, 'take')
                stop = take = None; worst_px = None
        # 3) burn at the worst price of the bar: max loss, hard daily loss, open-loss limit
        if pos and worst_px is not None and dead(worst_px):
            kpx, why = kill_px()
            fill(kpx, 0, i, 'BURN'); stop = take = None
            burns.append(D.days[k]); burn_why.append(why)
            acct0 = cum; peak = 0.0; locked = False; sod_eq = 0.0; lim = _limit(scale, max_micro, 0.0)
            if burn_pause: blocked_day = D.days[k]
        # 1c) intraday, adverse-first path: the favourable extreme comes after
        if dd == 'intraday' and pos and fav is not None:
            peak = max(peak, eq_at(fav)); lock_check()
        # 4) soft daily loss limit (harness rule)
        if dll is not None and not dll_hard and pos:
            if (cum - acct0) + pos * PT * ((l if pos > 0 else h) - avg) <= sod_eq - dll:
                px = avg + (sod_eq - dll - (cum - acct0)) / (pos * PT)
                fill(px, 0, i, 'DLL'); stop = take = None; blocked_day = D.days[k]
        # 5) weekend flat (Friday close); no-overnight firms: flat at the close of a short day
        if flat_weekend and pos and D.day_last[k] == i and D.wd[i] == 4:
            fill(c, 0, i, 'weekend'); stop = take = None
        if flat_at is not None and pos and D.day_last[k] == i:
            fill(c, 0, i, 'eodflat'); stop = take = None
        mtm = (cum - acct0) + (pos * PT * (c - avg) if pos else 0.0)
        eq_curve[i] = acct0 + mtm
        if dd == 'intraday':
            peak = max(peak, mtm); lock_check()
        # 6) end of day: EOD trailing floor, lock, scaling plan
        if D.day_last[k] == i:
            if dd != 'intraday':
                peak = max(peak, mtm); lock_check()
            lim = _limit(scale, max_micro, mtm)
        # 7) ask the strategy
        if i + 1 < D.n:
            fl = floor_rel()
            r_ml = mtm - fl; r = r_ml
            if room_view == 'strict':
                if dll is not None and dll_hard:
                    r = min(r, dll if D.day_last[k] == i else mtm - (sod_eq - dll))
                if max_open_loss is not None:
                    r = min(r, max_open_loss + (pos * PT * (c - avg) if pos else 0.0))
            ctx = FCtx(); ctx.pos = pos; ctx.avg = avg; ctx.equity = mtm; ctx.floor = mtm - r
            ctx.room = r; ctx.blocked = no_new or blocked_day is not None; ctx.stop = stop; ctx.take = take
            ctx.max_micro = lim; ctx.maxloss_floor = fl; ctx.maxloss_room = r_ml
            od = S.on_bar(i, ctx)
            if od:
                pending = od
                if record_orders: orders.append((i, tuple(sorted((kk, round(v, 4) if isinstance(v, float) else v) for kk, v in od.items()))))
    if trip is not None: trip['exit'] = D.n - 1; trip['why'] = 'open'; trips.append(trip)
    last = 0.0; daily = {}
    for k, d in enumerate(D.days):
        li = D.day_last[k]
        if li < first_i: continue
        daily[d] = eq_curve[li] - last; last = eq_curve[li]
    return {'D': D, 'eq': eq_curve, 'trips': trips, 'burns': burns, 'burn_why': burn_why, 'daily': daily,
            'orders': orders, 'first_i': first_i}


# ------------------------------------------------------------------------------------------------------------------
# FIRMS. price = what you pay today (code/discount applied where confirmed), monthly = extra monthly fee.
# p = harness parameters of the firm rule; lock = (trigger profit, floor relative to start) or None.
# flat_at: cutoffs 16:45-16:59 NY -> flat at the 16:30 bar open (990); 16:10-16:20 NY -> flat at the 16:00 open (960).
# ------------------------------------------------------------------------------------------------------------------
def _f(firm, plan, size, price, monthly, gold, tv, bots, p, lock, note=''):
    return dict(firm=firm, plan=plan, size=size, price=price, monthly=monthly, gold=gold, tv=tv, bots=bots,
                p=p, lock=lock, note=note)

FIRMS = [
    _f('Savius', 'Thunderbolt 300K', 300000, 699.30, 90, 'unconfirmed', 'no', '?',
       dict(dd='intraday', room=12000, max_micro=240, dll=4000, dll_hard=True, flat_at=990), (15000, 1),
       'intraday trail incl. open P&L; hard $4,000 DLL; lock = static start+$1 after 1st payout (cycle target $15,000)'),
    _f('Savius', 'Tomcat 150K', 150000, 531.30, 90, 'unconfirmed', 'no', '?',
       dict(dd='intraday', room=6000, max_micro=120, dll=2000, dll_hard=True, flat_at=990), (7500, 1)),
    _f('Savius', 'Typhoon 100K', 100000, 419.30, 90, 'unconfirmed', 'no', '?',
       dict(dd='intraday', room=4000, max_micro=80, dll=1300, dll_hard=True, flat_at=990), (5000, 1)),
    _f('DayTraders.com', 'S2F 150K', 150000, 490, 0, 'yes', 'no', 'ok',
       dict(dd='eod', room=6000, max_micro=240, dll=3750, dll_hard=False, flat_at=None, flat_weekend=False), (6000, 0),
       'ONLY big direct that allows overnight and weekend holds'),
    _f('Emerge Profit', 'Instant 250K', 250000, 730, 0, 'yes', 'yes', 'BANNED',
       dict(dd='eod', room=6300, max_micro=150, dll=3000, dll_hard=True, flat_at=990), (6300, 0),
       'EAs/bots banned; consistency excess deducted'),
    _f('Emerge Profit', 'Instant 150K', 150000, 539, 0, 'yes', 'yes', 'BANNED',
       dict(dd='eod', room=5000, max_micro=100, dll=2500, dll_hard=True, flat_at=990), (5000, 0)),
    _f('Emerge Profit', 'Instant 100K Classic', 100000, 445, 0, 'yes', 'yes', 'BANNED',
       dict(dd='eod', room=3600, max_micro=60, dll=1850, dll_hard=True, flat_at=990), (3600, 0)),
    _f('Bulenox', 'Fast Track 150K Opt1 trailing', 150000, 788, 0, 'yes', '?', '?',
       dict(dd='intraday', room=5500, max_micro=150, dll=None, flat_at=990), (5600, 100), 'real-time trail, no DLL'),
    _f('Bulenox', 'Fast Track 150K Opt2 EOD', 150000, 788, 0, 'yes', '?', '?',
       dict(dd='eod', room=5500, max_micro=120, dll=3300, dll_hard=False, flat_at=990), (5600, 100)),
    _f('Bulenox', 'Fast Track 100K Opt1 trailing', 100000, 648, 0, 'yes', '?', '?',
       dict(dd='intraday', room=4000, max_micro=120, dll=None, flat_at=990), (4100, 100)),
    _f('Bulenox', 'Fast Track 100K Opt2 EOD', 100000, 648, 0, 'yes', '?', '?',
       dict(dd='eod', room=4000, max_micro=80, dll=2500, dll_hard=False, flat_at=990), (4100, 100)),
    _f('Tradeify', 'Lightning 150K', 150000, 796, 0, 'yes', 'yes', '?',
       dict(dd='eod', room=5250, max_micro=120, dll=3000, dll_hard=False, flat_at=990), (5350, 100),
       'soft DLL rises to $5,250 at +6% (modelled at $3,000)'),
    _f('Tradeify', 'Lightning 100K', 100000, 660, 0, 'yes', 'yes', '?',
       dict(dd='eod', room=3500, max_micro=80, dll=2250, dll_hard=False, flat_at=990), (3600, 100), 'lock trigger assumed'),
    _f('AquaFutures', 'Instant 150K', 150000, None, 0, 'yes', '?', '?',
       dict(dd='intraday', room=6000, max_micro=120, dll=3000, dll_hard=True, max_open_loss=1500, flat_at=960), None,
       'hard $1,500 open-loss kill; never locks; price unconfirmed'),
    _f('AquaFutures', 'Instant 100K', 100000, None, 0, 'yes', '?', '?',
       dict(dd='intraday', room=4000, max_micro=80, dll=2000, dll_hard=True, max_open_loss=1000, flat_at=960), None),
    _f('Blue Guardian', 'Direct 150K', 150000, 549, 0, 'yes', '?', '?',
       dict(dd='eod', room=4500, max_micro=120, dll=3000, dll_hard=False, flat_at=960), (4600, 100)),
    _f('Blue Guardian', 'Direct 100K', 100000, 449, 0, 'yes', '?', '?',
       dict(dd='eod', room=3500, max_micro=80, dll=2500, dll_hard=False, flat_at=960), (3600, 100)),
    _f('Lucid', 'LucidDirect 150K', 150000, 585, 0, 'yes', 'yes', 'ok',
       dict(dd='eod', room=5000, max_micro=100, dll=3000, dll_hard=False, flat_at=990), (5100, 100),
       'DLL scales to 60% of peak EOD profit (modelled fixed $3,000)'),
    _f('Lucid', 'LucidDirect 100K', 100000, 490, 0, 'yes', 'yes', 'ok',
       dict(dd='eod', room=3500, max_micro=60, dll=2100, dll_hard=False, flat_at=990), (3600, 100)),
    _f('Alpha Futures', 'Direct 150K', 150000, 859, 0, 'yes', 'yes', 'BANNED',
       dict(dd='eod', room=4500, max_micro=100, dll=3000, dll_hard=False, flat_at=960), (4500, 0),
       'news blackout +-2 min not modelled; automation banned'),
    _f('Alpha Futures', 'Direct 100K', 100000, 689, 0, 'yes', 'yes', 'BANNED',
       dict(dd='eod', room=3000, max_micro=80, dll=2000, dll_hard=False, flat_at=960), (3000, 0)),
    _f('FundedNext', 'Direct 150K', 150000, 399.99, 0, 'yes', 'yes', 'ok',
       dict(dd='eod', room=5000, max_micro=80, dll=3000, dll_hard=False, flat_at=960), (5100, 100),
       'account ends after the 5th reward'),
    _f('FundedNext', 'Direct 100K', 100000, 309.99, 0, 'yes', 'yes', 'ok',
       dict(dd='eod', room=3500, max_micro=60, dll=2000, dll_hard=False, flat_at=960), (3600, 100)),
    _f('Hola Prime', 'Direct 150K', 150000, 998, 0, 'unconfirmed', '?', 'restricted',
       dict(dd='eod', room=4500, max_micro=90, dll=3750, dll_hard=False, max_open_loss=3000, flat_at=960), (4500, 0),
       '2% per trade idea ($3,000) modelled as a hard open-loss limit; stop mandatory'),
    _f('Purdia', '100K Instant Core', 100000, 324.50, 0, 'yes', 'yes', '?',
       dict(dd='eod', room=3000, max_micro=100, dll=2000, dll_hard=False, flat_at=990), None, 'lock unconfirmed'),
    _f('FFONE', 'S2F 150K (scaling)', 150000, 749, 0, 'unconfirmed', 'yes', '?',
       dict(dd='eod', room=5500, max_micro=150, dll=3000, dll_hard=False, flat_at=990,
            scale=[(0, 50), (1500, 70), (2000, 100), (3000, 120), (4500, 150)]), None, 'starts at 50 micros'),
    _f('FFONE', 'S2F 100K (scaling)', 100000, 629, 0, 'unconfirmed', 'yes', '?',
       dict(dd='eod', room=4000, max_micro=100, dll=2500, dll_hard=False, flat_at=990,
            scale=[(0, 40), (1500, 60), (2000, 70), (3000, 100)]), None),
    _f('MilTraders', 'Instant 150K', 150000, None, 0, 'unconfirmed', '?', '?',
       dict(dd='eod', room=4500, max_micro=100, dll=3300, dll_hard=False, flat_at=960), (4600, 100), 'price unconfirmed'),
    _f('The Trading Pit', 'Futures Instant 100K', 100000, 699, 0, 'unconfirmed', 'yes', '?',
       dict(dd='eod', room=3500, max_micro=80, dll=2200, dll_hard=False, flat_at=960), (3500, 0)),
]


def cases(f):
    """[('main', params), ('lock', params)]: main = profits withdrawn, the room never grows; lock = the firm's lock."""
    out = [('main', dict(f['p']))]
    if f['lock'] is not None:
        q = dict(f['p']); q['lock_trigger'], q['lock_at'] = f['lock']; out.append(('lock', q))
    return out


MONTHS = (D_(2026, 12, 12) - D_(2025, 7, 1)).days / 30.44

def cost(f, burns, months=MONTHS):
    if f['price'] is None: return None
    return f['price'] * (1 + burns) + f['monthly'] * months


# ------------------------------------------------------------------------------------------------------------------
# self tests on tiny hand-made bars
# ------------------------------------------------------------------------------------------------------------------
def data_from(raw):
    old = H._RAW
    H._RAW = raw
    try:
        return Data()
    finally:
        H._RAW = old

def _days(n_days, price=100.0, start='2025-07-06'):
    """n_days full trading days of flat bars (18:00 NY -> 16:30 NY bar opens, 46 bars a day)."""
    import datetime as dt
    t0 = dt.datetime.fromisoformat(start + 'T18:00').replace(tzinfo=H.NY)
    raw = []; d = t0
    while len(raw) < 46 * n_days:
        if d.weekday() == 4 and d.hour == 18: d += dt.timedelta(days=2)       # Fri 18:00 -> Sun 18:00
        for j in range(46):
            raw.append([int((d + dt.timedelta(minutes=30 * j)).timestamp()), price, price, price, price])
        d += dt.timedelta(days=1)
    return raw

def _bar(D, k, hhmm):
    hh, mm = map(int, hhmm.split(':'))
    for i in range(D.day_first[k], D.day_last[k] + 1):
        if D.hr[i] == hh and D.mn[i] == mm: return i
    raise KeyError(hhmm)

def _script(orders):
    """strategy that sends orders[i] after the close of bar i (fills at bar i+1 open)."""
    def factory(D):
        class S:
            def on_bar(self, i, ctx):
                return orders.get(i)
        return S()
    return factory

def _set(raw, i, o, h, l, c):
    raw[i][1:] = [o, h, l, c]

def selftest():
    ok = True
    def check(name, cond, detail=''):
        nonlocal ok
        ok &= bool(cond)
        print(('PASS ' if cond else 'FAIL ') + name + (('  ' + detail) if detail else ''))
    C = 10 * SIDE_COST            # 10 micros, one side = $25.50

    # T1 intraday trailing: long 10 @100, the bar runs to 110 (equity +974.50 -> floor 374.50), next bar dips to 103
    raw = _days(2); D = data_from(raw); i0 = _bar(D, 0, '10:00')
    for j in range(i0 + 1, len(raw)): _set(raw, j, 110, 110, 110, 110)
    _set(raw, i0 + 1, 100, 110, 100, 110); _set(raw, i0 + 2, 110, 110, 103, 105)
    D = data_from(raw); st = _script({i0: {'target': 10}})
    r = backtest_firm(st, D, dd='intraday', room=600, max_micro=40)
    check('intraday: floor follows the intraday high -> burn on the dip', len(r['burns']) == 1 and r['burn_why'] == ['MAXLOSS'])
    bt = [t for t in r['trips'] if t['why'] == 'BURN']
    check('intraday: liquidated exactly at the floor price 104.00 (+$349 net)', bt and abs(bt[0]['pnl'] - (400 - 2 * C)) < 1e-6,
          f"pnl={bt[0]['pnl'] if bt else None}")
    r = backtest_firm(st, D, dd='eod', room=600, max_micro=40)
    check('eod: same bars, no burn (floor only moves at the close)', len(r['burns']) == 0)

    # T2 path vs harsh inside one bar: entry at the open of a bar 100 -> high 110 -> low 95
    raw = _days(2); D = data_from(raw); i0 = _bar(D, 0, '10:00')
    _set(raw, i0 + 1, 100, 110, 95, 96)        # down bar: O-H-L-C (high first)
    D = data_from(raw); st = _script({i0: {'target': 10}, i0 + 1: {'target': 0}})
    r = backtest_firm(st, D, dd='intraday', room=600, max_micro=40)
    check('intraday path: down bar = high first -> burn at 104', len(r['burns']) == 1 and abs(r['trips'][0]['pnl'] - (400 - 2 * C)) < 1e-6)
    raw2 = [list(x) for x in raw]; _set(raw2, i0 + 1, 100, 110, 95, 109)   # up bar: O-L-H-C (low first)
    D2 = data_from(raw2)
    r = backtest_firm(st, D2, dd='intraday', room=600, max_micro=40)
    check('intraday path: up bar = low first -> no burn', len(r['burns']) == 0)
    r = backtest_firm(st, D2, dd='intraday', room=600, max_micro=40, intrabar='harsh')
    check('intraday harsh: high always first -> burn', len(r['burns']) == 1)

    # T3 static vs EOD trailing: up +$1,500 by day 1 close, back to -$300 on day 2
    raw = _days(3); D = data_from(raw); i0 = _bar(D, 0, '10:00')
    for j in range(i0 + 2, len(raw)): _set(raw, j, 115, 115, 115, 115)
    _set(raw, i0 + 1, 100, 115, 100, 115)           # entry at 100, runs to 115
    d1 = D.day_first[1]
    for j in range(d1, len(raw)): _set(raw, j, 97, 97, 97, 97)
    D = data_from(raw); st = _script({i0: {'target': 10}})
    r = backtest_firm(st, D, dd='static', room=1000, max_micro=40)
    check('static: floor stays at -1000 -> a fall to -$325 does not burn', len(r['burns']) == 0)
    r = backtest_firm(st, D, dd='eod', room=1000, max_micro=40)
    check('eod trailing: floor at +474.50 after day 1 -> burn on day 2', len(r['burns']) == 1)

    # T4 lock: room 1000, lock at start+100 once the peak reaches 1100 (day 1 close +1474.50)
    r = backtest_firm(st, D, dd='eod', room=1000, max_micro=40, lock_trigger=1100, lock_at=100)
    check('eod + lock: floor fixed at +100 -> burn at equity +100 (trade +74.50 after the exit fee)', len(r['burns']) == 1 and
          abs(r['trips'][0]['pnl'] - (100 - C)) < 1e-6, f"pnl={r['trips'][0]['pnl']:.2f}")
    raw3 = [list(x) for x in raw]
    for j in range(d1, len(raw3)): _set(raw3, j, 102, 102, 102, 102)    # day 2 at +$174.50: above the lock, below the trail
    D3 = data_from(raw3)
    r = backtest_firm(st, D3, dd='eod', room=1000, max_micro=40, lock_trigger=1100, lock_at=100)
    check('eod + lock: +$174.50 stays alive with the lock', len(r['burns']) == 0)
    r = backtest_firm(st, D3, dd='eod', room=1000, max_micro=40)
    check('eod no lock: +$174.50 burns (floor +474.50)', len(r['burns']) == 1)
    r = backtest_firm(st, D3, dd='intraday', room=1000, max_micro=40, lock_trigger=1100, lock_at=100)
    check('intraday + lock (Bulenox style): floor stops at +100', len(r['burns']) == 0)

    # T5 hard vs soft daily loss: long 10 @100, falls to 93 (-$725.50) on the same day; DLL $500
    raw = _days(2); D = data_from(raw); i0 = _bar(D, 0, '04:00')
    _set(raw, i0 + 1, 100, 100, 93, 94)
    for j in range(i0 + 2, len(raw)): _set(raw, j, 94, 94, 94, 94)
    D = data_from(raw); st = _script({i0: {'target': 10}, i0 + 3: {'target': 10}})
    r = backtest_firm(st, D, dd='eod', room=5000, max_micro=40, dll=500, dll_hard=True)
    check('hard DLL: burn at equity -$500 of the day (trade -525.50 after the exit fee)', len(r['burns']) == 1 and
          r['burn_why'] == ['DAILY'] and abs(r['trips'][0]['pnl'] + 500 + C) < 1e-6, f"pnl={r['trips'][0]['pnl']:.2f}")
    r = backtest_firm(st, D, dd='eod', room=5000, max_micro=40, dll=500, dll_hard=False)
    check('soft DLL: flat at -$500, no burn, re-entry blocked the same day', len(r['burns']) == 0 and
          len(r['trips']) == 1 and r['trips'][0]['why'] == 'DLL' and abs(r['trips'][0]['pnl'] + 500 + C) < 1e-6)

    # T5b soft DLL before a far stop: stop at 90 (-$1,000), DLL $500 -> flat at the DLL, not at the stop
    st = _script({i0: {'target': 10, 'stop': 90.0}})
    raw5 = [list(x) for x in raw]; _set(raw5, i0 + 1, 100, 100, 89, 94); D5 = data_from(raw5)
    r = backtest_firm(st, D5, dd='eod', room=5000, max_micro=40, dll=500, dll_hard=False)
    check('soft DLL before a far stop: flat at -$500, not at the -$1,000 stop', r['trips'][0]['why'] == 'DLL' and
          abs(r['trips'][0]['pnl'] + 500 + C) < 1e-6, f"why={r['trips'][0]['why']} pnl={r['trips'][0]['pnl']:.2f}")
    a = H.backtest(st, data=D5, dll=500)
    check('  (harness.py on the same bars fills the stop: -$1,051)', abs(a['trips'][0]['pnl'] + 1000 + 2 * C) < 1e-6,
          f"pnl={a['trips'][0]['pnl']:.2f}")

    # T6 hard open-loss limit $300
    r = backtest_firm(_script({i0: {'target': 10}}), D, dd='eod', room=5000, max_micro=40, max_open_loss=300)
    check('open-loss limit: burn when the open trade is -$300', len(r['burns']) == 1 and r['burn_why'] == ['OPENLOSS'])

    # T7 scaling plan: [(0,5),(1500,7)]; strategy asks 100
    raw = _days(3); D = data_from(raw); i0 = _bar(D, 0, '10:00')
    for j in range(i0 + 1, len(raw)): _set(raw, j, 140, 140, 140, 140)
    _set(raw, i0 + 1, 100, 100, 100, 100)
    D = data_from(raw); i1 = _bar(D, 1, '10:00')
    st = _script({i0: {'target': 100}, i0 + 1: {'target': 100}, i1: {'target': 100}})
    r = backtest_firm(st, D, dd='eod', room=5000, max_micro=40, scale=[(0, 5), (1500, 7)])
    check('scaling: starts at 5 micros, 7 after the session closes +$1,500', r['trips'][0]['max'] == 7 and
          D.dayidx[[t for t in r['trips']][0]['entry']] == 0, str([(t['max'], t['entry']) for t in r['trips']]))
    r0 = backtest_firm(_script({i0: {'target': 100}}), D, dd='eod', room=5000, max_micro=40, scale=[(0, 5), (1500, 7)])
    check('scaling: same-day add stays at 5', r0['trips'][0]['max'] == 5)

    # T8 flat_at 16:00 NY: position from 15:00 is flattened at the 16:00 open; 16:00 order ignored; next day allowed
    raw = _days(3); D = data_from(raw); i0 = _bar(D, 0, '14:30'); i16 = _bar(D, 0, '16:00'); n1 = _bar(D, 1, '10:00')
    st = _script({i0: {'target': 5}, i16: {'target': 5}, n1: {'target': 5}})
    r = backtest_firm(st, D, dd='eod', room=5000, max_micro=40, flat_at=960)
    tr = r['trips']
    check('flat_at: flat at 16:00 open, no entry in the window, next day OK',
          len(tr) == 2 and tr[0]['exit'] == i16 and tr[0]['why'] == 'flat' and D.dayidx[tr[1]['entry']] == 1,
          str([(D.ny(t['entry']).strftime('%a %H:%M'), D.ny(t['exit']).strftime('%a %H:%M'), t['why']) for t in tr]))

    # T9 regression: identical to harness.backtest model A, model B and soft DLL on the real data
    import importlib
    DR = Data()
    for name in ('dailytrend', 'sweep_turn', 'wednesday', 'example_wednesday', 'example_stop'):
        try: m = importlib.import_module(name)
        except Exception as e:
            print('skip', name, e); continue
        mk = m.make(**getattr(m, 'BEST', {}))
        for kw_h, kw_f in ((dict(model='A'), dict()),
                           (dict(model='B'), dict(lock_trigger=2100.0, lock_at=100.0)),
                           (dict(model='A', dll=600, flat_weekend=True), dict(dll=600, flat_weekend=True))):
            a = H.backtest(mk, data=DR, **kw_h)
            b = backtest_firm(mk, data=DR, dd='eod', room=2000.0, max_micro=40, burn_pause=False, dll_first=False, **kw_f)
            same = a['eq'] == b['eq'] and a['burns'] == b['burns'] and len(a['trips']) == len(b['trips'])
            check(f'regression {name} {kw_h}: identical to harness.backtest', same,
                  f"burns {len(a['burns'])}/{len(b['burns'])}, final {a['eq'][-1]:.2f}/{b['eq'][-1]:.2f}")
    print('ALL TESTS PASS' if ok else 'SOME TESTS FAILED')
    return ok


if __name__ == '__main__':
    sys.exit(0 if selftest() else 1)
