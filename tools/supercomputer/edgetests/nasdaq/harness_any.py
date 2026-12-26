"""
Shared, look-ahead-safe backtest harness for the gold (XAUUSD / micro gold MGC) strategy search. Alex, 12 Dec 2026.

DATA: 30-minute gold candles, Jun 2025 -> 11 Dec 2026 16:30 NY (../c.json). A trading day runs 18:00 NY -> 17:00 NY.
CONTRACT: micro gold, $10 per point per micro. Costs: $2.55 per micro per side ($5.10 round trip).
ACCOUNT ("the wallet", Alex's Lucid 50K funded-style account):
  * max loss $2,000 trailing from the highest END-OF-DAY equity (open profit included at the 17:00 NY close).
  * a BURN = at ANY moment (intraday, worst price of each 30-min bar) equity <= floor. The account is liquidated at the floor,
    the burn is counted, and a fresh account starts (strategy keeps running, its position is now 0).
  * model 'A' (strict, default): the floor NEVER locks (Alex withdraws profits, so the room is always $2,000).
    model 'B' (Lucid): once the EOD peak reaches start + $2,100 the floor locks at start + $100.
  * max position 40 micros (Lucid 50K: 4 minis / 40 micros). Optional soft daily loss limit (flat + no trading rest of day).
EXECUTION: strategy.on_bar(i, ctx) is called AFTER bar i closes. Its order is filled at the OPEN of bar i+1.
  Stops / takes are checked from bar i+1 on, inside each bar; if both could hit in one bar the STOP is assumed first.
LOOK-AHEAD: a strategy may only use bars <= i. Daily bar k is complete only at its last bar (D.day_last[k]).
  lookahead_check() rebuilds the strategy on data cut at several mid-day points and requires identical orders before the cut.
"""
import json, os, datetime as dt
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York')
HERE = os.path.dirname(os.path.abspath(__file__))
_RAW = [(t // 1000 if t > 1e11 else t, o, h, l, c) for t, o, h, l, c in json.load(open(os.environ.get('BARS_FILE', os.path.join(HERE, '..', 'c.json'))))]
PT = float(os.environ.get('PT', '10.0'))   # $ per point per micro (gold 10, MNQ 2)
SIDE_COST = float(os.environ.get('SIDE_COST', '2.55'))
D_ = dt.date
PERIODS = {          # by trading day (inclusive start, exclusive end)
    'IS (tune here) Jul25-Jun26': (D_(2025, 7, 1), D_(2026, 6, 12)),
    'OOS last 6 months':          (D_(2026, 6, 12), D_(2026, 12, 12)),
    'Aug-Dec 2025':               (D_(2025, 8, 1), D_(2025, 12, 12)),
    '6 months before':            (D_(2025, 12, 12), D_(2026, 6, 12)),
    'ALL Jul25-Dec26':            (D_(2025, 7, 1), D_(2026, 12, 12)),
}

class Data:
    """All arrays are indexed by 30-min bar i. Build with end=<bar count> to cut the data (look-ahead test)."""
    def __init__(self, end=None):
        raw = _RAW[:end] if end else _RAW
        self.t = [r[0] for r in raw]; self.o = [r[1] for r in raw]; self.h = [r[2] for r in raw]
        self.l = [r[3] for r in raw]; self.c = [r[4] for r in raw]; self.n = len(raw)
        ny = [dt.datetime.fromtimestamp(x, NY) for x in self.t]
        self.hr = [x.hour for x in ny]; self.mn = [x.minute for x in ny]
        self.tday = [(x + dt.timedelta(hours=6)).date() for x in ny]          # trading day (18:00 NY start)
        self.days = []; self.dayidx = []; self.day_first = []; self.day_last = []
        for i, d in enumerate(self.tday):
            if not self.days or self.days[-1] != d:
                self.days.append(d); self.day_first.append(i); self.day_last.append(i)
            self.day_last[-1] = i; self.dayidx.append(len(self.days) - 1)
        self.wd = [self.days[k].weekday() for k in self.dayidx]               # 0=Mon ... 4=Fri, of the trading day
        # daily OHLC. dC[k], dH[k], dL[k] are FINAL only once i >= day_last[k]. Use dO[k] any time in day k.
        self.dO = [self.o[f] for f in self.day_first]
        self.dH = [max(self.h[f:l + 1]) for f, l in zip(self.day_first, self.day_last)]
        self.dL = [min(self.l[f:l + 1]) for f, l in zip(self.day_first, self.day_last)]
        self.dC = [self.c[l] for l in self.day_last]
    def ny(self, i): return dt.datetime.fromtimestamp(self.t[i], NY)
    def is_day_last(self, i): return self.day_last[self.dayidx[i]] == i

class Ctx:
    """Read-only account state handed to the strategy each bar (known in real time, so it is not look-ahead)."""
    __slots__ = ('pos', 'avg', 'equity', 'floor', 'room', 'blocked', 'stop', 'take')

def backtest(make_strategy, data=None, model='A', room=2000.0, max_micro=40, dll=None, flat_weekend=False,
             start_day=D_(2025, 7, 1), start_balance=50000.0, record_orders=False):
    D = data or Data()
    S = make_strategy(D)
    cum = 0.0                       # cumulative P&L across accounts (burn losses included)
    acct0 = 0.0                     # cum at the start of the current account
    pos = 0; avg = 0.0; stop = None; take = None
    eod_peak = 0.0                  # account equity (relative to its start) at best EOD
    locked = False
    burns = []; trips = []; trip = None; dayp = {}; orders = []
    blocked_day = None; sod_eq = 0.0; pending = None
    eq_curve = [0.0] * D.n          # cumulative MTM P&L at each bar close
    def floor_rel():
        return 100.0 if locked else eod_peak - room
    def fill(price, newpos, i, why):
        nonlocal pos, avg, cum, trip
        newpos = max(-max_micro, min(max_micro, int(newpos)))
        if newpos == pos: return
        # close / reduce
        if pos != 0 and (newpos == 0 or (newpos > 0) != (pos > 0) or abs(newpos) < abs(pos)):
            q = pos if (newpos == 0 or (newpos > 0) != (pos > 0)) else (pos - newpos)
            cum += q * PT * (price - avg) - abs(q) * SIDE_COST
            if trip is not None: trip['pnl'] += q * PT * (price - avg) - abs(q) * SIDE_COST
            pos -= q
            if pos == 0:
                if trip is not None:
                    trip['exit'] = i; trip['why'] = why; trips.append(trip); trip = None
        # open / add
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
        # 1) execute the order decided at the previous close, at this bar's open
        if pending is not None:
            tgt = pending.get('target', None)
            if 'stop' in pending: stop = pending['stop']
            if 'take' in pending: take = pending['take']
            if tgt is not None and blocked_day is None:
                fill(o, tgt, i, 'signal')
            elif tgt is not None and blocked_day is not None and abs(tgt) < abs(pos):
                fill(o, tgt, i, 'signal')
            pending = None
            if pos == 0: stop = take = None
        # 2) stop / take inside the bar (stop first if both)
        worst_px = (l if pos > 0 else h) if pos else None
        if pos and stop is not None and ((pos > 0 and l <= stop) or (pos < 0 and h >= stop)):
            px = min(stop, o) if pos > 0 else max(stop, o)
            worst_px = px
            # burn check before the stop fills (price passes through to px)
            if (cum - acct0) + pos * PT * (px - avg) <= floor_rel():
                pass  # handled below with worst_px
            elif dll is not None and (cum - acct0) + pos * PT * (px - avg) <= sod_eq - dll:
                pass  # the daily loss level comes before the stop: handled below
            else:
                fill(px, 0, i, 'stop'); stop = take = None; worst_px = None
        elif pos and take is not None and ((pos > 0 and h >= take) or (pos < 0 and l <= take)):
            px = max(take, o) if pos > 0 else min(take, o)
            # the adverse side of this bar may have come first: check it
            adv = (cum - acct0) + pos * PT * ((l if pos > 0 else h) - avg)
            if adv > floor_rel() and (dll is None or adv > sod_eq - dll):
                fill(px, 0, i, 'take'); stop = take = None; worst_px = None
        # 2b) soft daily loss limit reached before the floor on the adverse move
        if dll is not None and pos and sod_eq - dll > floor_rel():
            wpx = worst_px if worst_px is not None else (l if pos > 0 else h)
            if (cum - acct0) + pos * PT * (wpx - avg) <= sod_eq - dll:
                px = avg + (sod_eq - dll - (cum - acct0)) / (pos * PT)
                fill(px, 0, i, 'DLL'); stop = take = None; blocked_day = D.days[k]; worst_px = None
        # 3) burn check at the worst price of the bar
        if pos and worst_px is not None:
            worst_eq = (cum - acct0) + pos * PT * (worst_px - avg)
            if worst_eq <= floor_rel():
                fl = floor_rel()
                px = avg + (fl - (cum - acct0)) / (pos * PT)          # liquidated exactly at the floor
                fill(px, 0, i, 'BURN'); stop = take = None
                burns.append(D.days[k])
                acct0 = cum; eod_peak = 0.0; locked = False; sod_eq = 0.0
        # 4) soft daily loss limit
        if dll is not None and pos:
            if (cum - acct0) + pos * PT * ((l if pos > 0 else h) - avg) <= sod_eq - dll:
                px = avg + (sod_eq - dll - (cum - acct0)) / (pos * PT)
                fill(px, 0, i, 'DLL'); stop = take = None; blocked_day = D.days[k]
        # 5) weekend flat (Friday close)
        if flat_weekend and pos and D.day_last[k] == i and D.wd[i] == 4:
            fill(c, 0, i, 'weekend'); stop = take = None
        mtm = (cum - acct0) + (pos * PT * (c - avg) if pos else 0.0)
        eq_curve[i] = acct0 + mtm
        # 6) end of day: trailing floor update
        if D.day_last[k] == i:
            eod_peak = max(eod_peak, mtm)
            if model == 'B' and eod_peak >= room + 100.0: locked = True
            dayp[D.days[k]] = None
        # 7) ask the strategy (after the close of bar i)
        if i + 1 < D.n:
            ctx = Ctx(); ctx.pos = pos; ctx.avg = avg; ctx.equity = mtm; ctx.floor = floor_rel()
            ctx.room = mtm - floor_rel(); ctx.blocked = blocked_day is not None; ctx.stop = stop; ctx.take = take
            od = S.on_bar(i, ctx)
            if od:
                pending = od
                if record_orders: orders.append((i, tuple(sorted((kk, round(v, 4) if isinstance(v, float) else v) for kk, v in od.items()))))
    if trip is not None: trip['exit'] = D.n - 1; trip['why'] = 'open'; trips.append(trip)
    # daily P&L from the equity curve
    last = 0.0; daily = {}
    for k, d in enumerate(D.days):
        li = D.day_last[k]
        if li < first_i: continue
        daily[d] = eq_curve[li] - last; last = eq_curve[li]
    return {'D': D, 'eq': eq_curve, 'trips': trips, 'burns': burns, 'daily': daily, 'orders': orders, 'first_i': first_i}

def stats(res, periods=PERIODS):
    D = res['D']; out = {}
    for name, (a, b) in periods.items():
        ds = [d for d in res['daily'] if a <= d < b]
        if not ds: continue
        pnl = sum(res['daily'][d] for d in ds)
        tr = [t for t in res['trips'] if a <= D.tday[t['entry']] < b]
        weeks = max(1, (b - max(a, ds[0])).days / 7)
        out[name] = {
            'profit': round(pnl), 'per_week': round(pnl / weeks), 'trades': len(tr),
            'win%': round(100 * sum(t['pnl'] > 0 for t in tr) / max(1, len(tr))),
            'worst_trade': round(min([t['pnl'] for t in tr] or [0])), 'best_trade': round(max([t['pnl'] for t in tr] or [0])),
            'worst_day': round(min(res['daily'][d] for d in ds)), 'burns': sum(1 for x in res['burns'] if a <= x < b),
            'max_micro': max([t['max'] for t in tr] or [0]),
        }
    return out

def show(res, label=''):
    s = stats(res)
    print(f"== {label}")
    for k, v in s.items():
        print(f"  {k:28} profit ${v['profit']:>+10,} | ${v['per_week']:>+7,}/wk | {v['trades']:3} tr | win {v['win%']:3}% | worst trade ${v['worst_trade']:>+8,} | worst day ${v['worst_day']:>+8,} | BURNS {v['burns']} | max {v['max_micro']} micro")
    return s

def lookahead_check(make_strategy, cuts=(0.35, 0.55, 0.75, 0.9), **kw):
    """Rebuild on data cut mid-day at several points; orders before each cut must be identical. Returns (ok, detail)."""
    full = backtest(make_strategy, record_orders=True, **kw)
    n = full['D'].n
    for f in cuts:
        cut = int(n * f)
        # move the cut into the middle of a trading day (around 10:00 NY) so a partial day is visible
        Dfull = full['D']
        while not (Dfull.hr[cut] == 10 and Dfull.mn[cut] == 0): cut += 1
        part = backtest(make_strategy, data=Data(end=cut + 1), record_orders=True, **kw)
        a = [x for x in full['orders'] if x[0] < cut]; b = [x for x in part['orders'] if x[0] < cut]
        if a != b:
            for x, y in zip(a, b):
                if x != y: return False, f"cut at bar {cut} ({Dfull.ny(cut)}): first difference full={x} cut={y}"
            return False, f"cut at bar {cut}: order counts differ {len(a)} vs {len(b)}"
    return True, 'identical orders before every cut'
