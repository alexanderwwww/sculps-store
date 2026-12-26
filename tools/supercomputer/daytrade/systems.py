# The footprint scalp systems, FROZEN before any of today's results were seen.
#
# FROZEN_AT 2026-11-27 10:05 Athens (08:05 UTC), Friday after Thanksgiving, six and a half hours before the 16:30 Athens US open.
# Nothing below was tuned on a result: the live feed had only shown pre-market prints when these were written, and there is no
# historical trade-print archive for xyz:XYZ100 to tune on (see SKILL: the footprint cannot be backtested). Any change after this
# timestamp is a NEW system with a new name and a new FROZEN_AT, never an edit of these, so the paper record stays honest.
#
# Alex, 27 Nov 2026 (via the coordinator): "Paper trade ALL the standard footprint setups ... each as its own named system with
# its own journal rows, as fast scalps (small targets, tight stops, a stop on every trade)".
#
# Every system reads the CLOSED 1-minute footprint candle and its context, and returns at most one signal:
#   (side, stop, why)   side +1 long / -1 short; the stop is a price beyond the extreme the idea is wrong at.
# The paper book (paper.py) enters at the NEXT trade print + 1 MNQ tick (0.25 pt) against us, risk R = |entry - stop| must be
# 2..15 pts (else skipped), target = 1.5 R, out at market after 10 minutes, stops fill 1 tick worse (or at the print if it gapped).
FROZEN_AT = "2026-11-27 10:05 Athens"

TARGET_R = 1.5        # fast scalp: small target
MIN_STOP, MAX_STOP = 2.0, 15.0   # pts; tight stops (2 MNQ x 15 pts = $60 + $3.60 commission, inside the $150/trade plan)
TIME_EXIT_MIN = 10    # minutes in the trade, then out at market
SLIP = 0.25           # 1 MNQ tick
COMMISSION_RT = 1.80  # $ per contract round trip (FundedNext MNQ, about)
POINT_VALUE = 2.0     # $ per point per MNQ
MAX_CONTRACTS = 2
MAX_RISK_USD = 150.0  # funded plan: at most $150 a trade
DAY_STOP_USD = -500.0 # per system, at 2 MNQ: no new entries after this
DAY_TAKE_USD = 900.0  # per system, at 2 MNQ (FundedNext 40% consistency): no new entries after this


def _avg_vol(prev, n=20):
    p = prev[-n:]
    return sum(b.vol for b in p) / len(p) if len(p) >= 5 else None


def absorb(b, c):
    """Absorption reversal at the session or 15-min opening-range high/low: the candle makes a new extreme, the aggressors pushed
    hard INTO it (delta >= 25% of the candle's volume on their side), volume at least average, yet it closes back inside -> fade."""
    if not c["avg20"] or b.vol < c["avg20"]: return None
    for name, L in (("session high", c["SH"]), ("15-min high", c["ORH"])):
        if L is not None and b.h > L and b.c < L and b.delta >= 0.25 * b.vol:
            return (-1, b.h + 1, f"new {name} {L:g} -> {b.h:g}, buyers delta +{b.delta:.2f} ({b.delta / b.vol:.0%}) absorbed, closed back inside at {b.c:g}")
    for name, L in (("session low", c["SL"]), ("15-min low", c["ORL"])):
        if L is not None and b.l < L and b.c > L and -b.delta >= 0.25 * b.vol:
            return (1, b.l - 1, f"new {name} {L:g} -> {b.l:g}, sellers delta {b.delta:.2f} ({-b.delta / b.vol:.0%}) absorbed, closed back inside at {b.c:g}")
    return None


def stacked(b, c):
    """Stacked imbalance continuation: 3+ consecutive price levels where one side traded >= 3x the other, the candle closes with
    that side (colour and delta) beyond the stack -> go with it, stop just past the stack (the stack is the support)."""
    st = b.stacks()
    buys = [x for x in st if x[0] == "B"]; sells = [x for x in st if x[0] == "A"]
    if buys and b.c > b.o and b.delta > 0:
        s = max(buys, key=lambda x: x[2])
        if b.c >= s[2]: return (1, s[1] - 1, f"{s[3]} stacked buy imbalances {s[1]:g}-{s[2]:g}, green candle, delta +{b.delta:.2f}, close {b.c:g} above the stack")
    if sells and b.c < b.o and b.delta < 0:
        s = min(sells, key=lambda x: x[1])
        if b.c <= s[1]: return (-1, s[2] + 1, f"{s[3]} stacked sell imbalances {s[1]:g}-{s[2]:g}, red candle, delta {b.delta:.2f}, close {b.c:g} below the stack")
    return None


def diverge(b, c):
    """Delta divergence at the extreme: a new session high whose session cumulative delta is LOWER than at the previous session
    high (made 5+ minutes earlier), closing in the lower half -> short. Mirror at the low."""
    k = c["k"]; mid = (b.h + b.l) / 2
    if c["SH"] is not None and b.h > c["SH"] and k - c["SH_k"] >= 5 and c["cvd"] < c["cvd_at"][c["SH_k"]] and b.c < mid:
        return (-1, b.h + 1, f"new session high {b.h:g} > {c['SH']:g} but session delta {c['cvd']:.1f} < {c['cvd_at'][c['SH_k']]:.1f} at the last high, close {b.c:g} lower half")
    if c["SL"] is not None and b.l < c["SL"] and k - c["SL_k"] >= 5 and c["cvd"] > c["cvd_at"][c["SL_k"]] and b.c > mid:
        return (1, b.l - 1, f"new session low {b.l:g} < {c['SL']:g} but session delta {c['cvd']:.1f} > {c['cvd_at'][c['SL_k']]:.1f} at the last low, close {b.c:g} upper half")
    return None


def exhaust(b, c):
    """Exhaustion / thin extreme: the candle pokes above the last 15 minutes' high but almost nothing trades at its top price
    (<= 10% of its busiest level: no one followed), closing in its lower 40% -> fade. Mirror at the low."""
    lv = b.levels()
    if len(lv) < 4 or b.h - b.l < 3 or c["R15H"] is None: return None
    mx = max(x[1] + x[2] for x in lv); rng = b.h - b.l
    top = lv[-1][1] + lv[-1][2]; bot = lv[0][1] + lv[0][2]
    if b.h > c["R15H"] and top <= 0.10 * mx and b.c <= b.l + 0.4 * rng:
        return (-1, b.h + 1, f"poked over the 15-min high {c['R15H']:g} to {b.h:g} on {top:.3f} traded at the top ({top / mx:.0%} of the busiest level), closed low {b.c:g}")
    if b.l < c["R15L"] and bot <= 0.10 * mx and b.c >= b.h - 0.4 * rng:
        return (1, b.l - 1, f"poked under the 15-min low {c['R15L']:g} to {b.l:g} on {bot:.3f} traded at the bottom ({bot / mx:.0%} of the busiest level), closed high {b.c:g}")
    return None


def initiative(b, c):
    """Initiative breakout with delta confirmation: the candle CLOSES beyond the last 15 minutes' range, delta >= 30% of volume
    the same way, volume >= 1.5x the 20-minute average -> go with it, stop beyond the candle."""
    if not c["avg20"] or b.vol < 1.5 * c["avg20"] or c["R15H"] is None: return None
    if b.c > c["R15H"] and b.delta >= 0.3 * b.vol:
        return (1, b.l - 1, f"closed {b.c:g} above the 15-min high {c['R15H']:g}, delta +{b.delta:.2f} ({b.delta / b.vol:.0%}), volume {b.vol / c['avg20']:.1f}x average")
    if b.c < c["R15L"] and -b.delta >= 0.3 * b.vol:
        return (-1, b.h + 1, f"closed {b.c:g} below the 15-min low {c['R15L']:g}, delta {b.delta:.2f} ({-b.delta / b.vol:.0%}), volume {b.vol / c['avg20']:.1f}x average")
    return None


def crt_delta(b, c):
    """CRT sweep + delta: the candle sweeps a low (session, 15-min opening range or last 15 minutes) and closes back inside, green,
    with POSITIVE delta (buyers took over on the reclaim) -> long, stop under the sweep. Mirror at the highs."""
    for name, L in (("session low", c["SL"]), ("15-min low", c["ORL"]), ("last-15 low", c["R15L"])):
        if L is not None and b.l < L and b.c > L and b.c > b.o and b.delta > 0:
            return (1, b.l - 1, f"swept the {name} {L:g} to {b.l:g}, closed back in at {b.c:g} green, delta +{b.delta:.2f}")
    for name, L in (("session high", c["SH"]), ("15-min high", c["ORH"]), ("last-15 high", c["R15H"])):
        if L is not None and b.h > L and b.c < L and b.c < b.o and b.delta < 0:
            return (-1, b.h + 1, f"swept the {name} {L:g} to {b.h:g}, closed back in at {b.c:g} red, delta {b.delta:.2f}")
    return None


def sweep_stack(b, c):
    """Stacked imbalance continuation AFTER a sweep (ties to CRT): within the last 10 minutes a low was swept and reclaimed, and
    now a green candle prints 3+ stacked buy imbalances with positive delta -> long, stop under the stack. Mirror."""
    st = b.stacks()
    if c["swept_low_10"] and b.c > b.o and b.delta > 0:
        bs = [x for x in st if x[0] == "B"]
        if bs:
            s = min(bs, key=lambda x: x[1])
            return (1, s[1] - 1, f"low swept {c['swept_low_10']} min ago, now {s[3]} stacked buy imbalances {s[1]:g}-{s[2]:g}, delta +{b.delta:.2f}")
    if c["swept_high_10"] and b.c < b.o and b.delta < 0:
        ss = [x for x in st if x[0] == "A"]
        if ss:
            s = max(ss, key=lambda x: x[2])
            return (-1, s[2] + 1, f"high swept {c['swept_high_10']} min ago, now {s[3]} stacked sell imbalances {s[1]:g}-{s[2]:g}, delta {b.delta:.2f}")
    return None


SYSTEMS = {"absorb": absorb, "stacked": stacked, "diverge": diverge, "exhaust": exhaust,
           "initiative": initiative, "crt_delta": crt_delta, "sweep_stack": sweep_stack}


class Context:
    """The levels each closed 1m candle is judged against, kept incrementally for one session (reset at the open)."""

    def __init__(s, open_ms):
        s.open_ms = open_ms; s.bars = []; s.cvd_at = []; s.cvd = 0.0; s.SH = s.SL = None; s.SH_k = s.SL_k = None
        s.last_sweep_low = s.last_sweep_high = None

    def judge(s, b, prev_all):
        """Context for candle b (not yet added). prev_all = every earlier closed 1m candle (pre-market included)."""
        k = len(s.bars); in_sess = b.t0 >= s.open_ms
        r15 = prev_all[-15:]
        orb = [x for x in s.bars if x.t0 < s.open_ms + 15 * 60_000]
        or_ready = b.t0 >= s.open_ms + 15 * 60_000 and orb
        c = dict(k=k, SH=s.SH, SL=s.SL, SH_k=s.SH_k, SL_k=s.SL_k, cvd_at=s.cvd_at, cvd=s.cvd + b.delta,
                 ORH=max(x.h for x in orb) if or_ready else None, ORL=min(x.l for x in orb) if or_ready else None,
                 R15H=max(x.h for x in r15) if len(r15) >= 15 else None, R15L=min(x.l for x in r15) if len(r15) >= 15 else None,
                 avg20=_avg_vol(prev_all), in_session=in_sess)
        mins = lambda t: int((b.t0 - t) / 60_000) if t is not None else None
        c["swept_low_10"] = mins(s.last_sweep_low) if s.last_sweep_low is not None and b.t0 - s.last_sweep_low <= 10 * 60_000 else None
        c["swept_high_10"] = mins(s.last_sweep_high) if s.last_sweep_high is not None and b.t0 - s.last_sweep_high <= 10 * 60_000 else None
        return c

    def add(s, b, c):
        """Fold candle b into the session state after it was judged (sweeps remembered for sweep_stack)."""
        if b.t0 < s.open_ms: return
        lows = [x for x in (c["SL"], c["ORL"], c["R15L"]) if x is not None]
        highs = [x for x in (c["SH"], c["ORH"], c["R15H"]) if x is not None]
        if any(b.l < L < b.c for L in lows): s.last_sweep_low = b.t0
        if any(b.c < L < b.h for L in highs): s.last_sweep_high = b.t0
        s.cvd += b.delta; s.bars.append(b); s.cvd_at.append(s.cvd); k = len(s.bars) - 1
        if s.SH is None or b.h > s.SH: s.SH, s.SH_k = b.h, k
        if s.SL is None or b.l < s.SL: s.SL, s.SL_k = b.l, k
