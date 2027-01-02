# Footprint candles from trade prints (PAPER research, no orders).
# A print is (t_ms, px, sz, side) with side "B" = the taker BOUGHT (lifted the ask) and "A" = the taker SOLD (hit the bid).
# Checked live on xyz:XYZ100, 27 Nov 2026 09:50 Athens: 23 of 23 "B" prints were at/above the best ask, the "A" print at the bid.
# Each candle keeps, per price bucket, the volume bought and sold, so delta = buys - sells, the imbalances and the absorption
# reads below are computed from the real prints, not from the candle's colour.
TICK = 1.0  # xyz:XYZ100 prints in whole points at ~26,600 (Hyperliquid keeps 5 significant figures). MNQ's own tick is 0.25.


def bucket(px, tick=TICK): return round(round(px / tick) * tick, 6)


class Bar:
    __slots__ = ("t0", "tf", "o", "h", "l", "c", "buy", "sell", "n")

    def __init__(s, t0, tf):
        s.t0, s.tf = t0, tf; s.o = s.h = s.l = s.c = None; s.buy = {}; s.sell = {}; s.n = 0

    def add(s, px, sz, side):
        if s.o is None: s.o = s.h = s.l = px
        s.h = max(s.h, px); s.l = min(s.l, px); s.c = px; s.n += 1
        b = bucket(px); d = s.buy if side == "B" else s.sell
        d[b] = d.get(b, 0.0) + sz

    @property
    def t1(s): return s.t0 + s.tf * 60_000
    @property
    def bvol(s): return sum(s.buy.values())
    @property
    def svol(s): return sum(s.sell.values())
    @property
    def vol(s): return s.bvol + s.svol
    @property
    def delta(s): return s.bvol - s.svol

    def levels(s):
        """[(price, sell, buy)] from the low to the high, every bucket that traded."""
        return [(p, s.sell.get(p, 0.0), s.buy.get(p, 0.0)) for p in sorted(set(s.buy) | set(s.sell))]

    def poc(s):
        lv = s.levels()
        return max(lv, key=lambda x: x[1] + x[2])[0] if lv else None

    def imbalances(s, ratio=3.0, min_frac=0.5):
        """{price: "B"|"A"} where one side traded >= ratio x the other at that price (the opposite side may be 0), and the
        bigger side is at least min_frac x the bar's average volume per level (so 0.002 vs 0 is not an imbalance)."""
        lv = s.levels()
        if not lv: return {}
        avg = s.vol / len(lv); out = {}
        for p, se, bu in lv:
            if bu >= ratio * se and bu >= min_frac * avg and bu > 0: out[p] = "B"
            elif se >= ratio * bu and se >= min_frac * avg and se > 0: out[p] = "A"
        return out

    def stacks(s, n=3, ratio=3.0, tick=TICK):
        """Runs of >= n imbalances on the same side at consecutive price buckets: [(side, low, high, count)]."""
        im = s.imbalances(ratio); out = []; run = []
        for p in sorted(im):
            if run and abs(p - run[-1][0] - tick) < 1e-9 and im[p] == run[-1][1]: run.append((p, im[p]))
            else:
                if len(run) >= n: out.append((run[0][1], run[0][0], run[-1][0], len(run)))
                run = [(p, im[p])]
        if len(run) >= n: out.append((run[0][1], run[0][0], run[-1][0], len(run)))
        return out

    def at(s, px):
        b = bucket(px); return s.sell.get(b, 0.0), s.buy.get(b, 0.0)

    def edge(s, top, k=2):
        """(sells, buys) over the k buckets at the bar's top (top=True) or bottom."""
        lv = s.levels(); part = lv[-k:] if top else lv[:k]
        return sum(x[1] for x in part), sum(x[2] for x in part)

    def summary(s, full=False):
        d = dict(t0=s.t0, tf=s.tf, o=s.o, h=s.h, l=s.l, c=s.c, vol=round(s.vol, 4), buy=round(s.bvol, 4), sell=round(s.svol, 4),
                 delta=round(s.delta, 4), n=s.n, poc=s.poc(), stacks=s.stacks(), imb=len(s.imbalances()))
        if full: d["levels"] = [(p, round(se, 4), round(bu, 4)) for p, se, bu in s.levels()]
        return d


class Builder:
    """Prints in, closed 1m (and 5m) footprint candles out. A candle closes on the first print of a later minute, or by tick(now)
    when a minute passes with no print (an empty minute makes no candle)."""

    def __init__(s, tfs=(1, 5)):
        s.tfs = tfs; s.cur = {tf: None for tf in tfs}; s.closed = {tf: [] for tf in tfs}; s.cvd = 0.0; s.last = None

    def _roll(s, tf, t):
        out = []; b = s.cur[tf]
        if b is not None and t >= b.t1:
            s.closed[tf].append(b); out.append(b); s.cur[tf] = None
            if len(s.closed[tf]) > 3000: del s.closed[tf][:1000]
        return out

    def tick(s, now_ms):
        out = []
        for tf in s.tfs: out += s._roll(tf, now_ms)
        return out

    def add(s, t, px, sz, side):
        """Returns the candles this print closed (before the print joins the new candle). A print older than the forming 1m candle
        (the websocket's first message is a batch of recent prints) is dropped: a closed candle is never reopened."""
        c1 = s.cur.get(s.tfs[0]) or (s.closed[s.tfs[0]][-1] if s.closed[s.tfs[0]] else None)
        if c1 is not None and t < c1.t0 or (s.closed[s.tfs[0]] and t < s.closed[s.tfs[0]][-1].t1 and s.cur.get(s.tfs[0]) is None): return []
        out = s.tick(t)
        for tf in s.tfs:
            if s.cur[tf] is None: s.cur[tf] = Bar(t - t % (tf * 60_000), tf)
            s.cur[tf].add(px, sz, side)
        s.cvd += sz if side == "B" else -sz; s.last = (t, px)
        return out


class CandleBar(Bar):
    """A 1m (or 5m) candle backfilled from Hyperliquid candleSnapshot after a feed gap: real o/h/l/c and total volume, NO footprint
    (no per-price split, delta 0, no imbalances). Added 27 Nov 2026 after the 16:42-16:50 Athens gap. It keeps the context (session
    high/low, 15-min range, volume average, radar touches) honest across the gap; no system ever fires on it."""
    __slots__ = ("v",)
    candle_only = True

    def __init__(s, t0, tf, o, h, l, c, v):
        super().__init__(t0, tf); s.o, s.h, s.l, s.c, s.v = o, h, l, c, float(v)

    @property
    def vol(s): return s.v
    @property
    def bvol(s): return 0.0
    @property
    def svol(s): return 0.0
    @property
    def delta(s): return 0.0

    def summary(s, full=False):
        d = dict(t0=s.t0, tf=s.tf, o=s.o, h=s.h, l=s.l, c=s.c, vol=round(s.v, 4), candle_only=True, note="backfilled from candleSnapshot, no footprint")
        if full: d["levels"] = []
        return d
