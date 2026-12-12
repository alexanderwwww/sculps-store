# gold_asia: the Asia session takes the New York session high or low, a 5-minute candle closes back inside, fade it.
#   From reel DaN2apuMzTA (algo.jan testing bard.fx), tested 12 Dec 2026 (trading-lab/reels/DaN2apuMzTA.md). The reel's own rule
#   (sell the instant the level is taken, last NY hours) LOST; this is the version that held up on real gold Aug-Dec 2026
#   (5m: 64 trades, 30% win, +1.19R after costs) but lost in 2025 on the PAXG proxy -> PAPER until proven on both halves.
# Rule, New York clock:
#   levels = high and low of 08:00-17:00 of the last trading day (the full New York session)
#   window = 18:00-03:00 (Athens 01:00-10:00), 5-minute candles aligned to the New York clock
#   first candle that trades above the high (or below the low) marks the sweep; the first candle that then CLOSES back inside
#   (below the high / above the low) is the entry, at its close: SELL after the high, BUY after the low
#   stop = the most extreme price since the sweep + 0.01% of price; target = the opposite level; one trade per Asia session
# Orders go out as distances (stop and target in points from the fill), so the feed's basis to MGC/GC futures does not matter.
import datetime as dt
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
TF_MIN = 5; BUF = 0.0001
NY_FROM, NY_TO = 8 * 60, 17 * 60            # New York minutes of day for the levels
ASIA_FROM, ASIA_TO = 18 * 60, 3 * 60        # 18:00 to 03:00 the next morning

def _ny(t_ms): return dt.datetime.fromtimestamp(t_ms / 1000, NY)
def tday(t_ms):
    """the CME trading day a minute belongs to: the 18:00 reopen starts the next day's session"""
    return (_ny(t_ms) + dt.timedelta(hours=6)).date()

def market_open(t_ms):
    """CME gold hours: closed Friday 17:00 to Sunday 18:00 New York, and 17:00-18:00 every day (24/7 index feeds keep printing)"""
    x = _ny(t_ms); m = x.hour * 60 + x.minute; wd = x.weekday()
    return not (wd == 5 or (wd == 4 and m >= 17 * 60) or (wd == 6 and m < 18 * 60) or (17 * 60 <= m < 18 * 60))

def levels(bars, session_day):
    """high/low of 08:00-17:00 New York on the trading day just before session_day (None if that day's session was short)"""
    prev = sorted({tday(b[0]) for b in bars if market_open(b[0]) and tday(b[0]) < session_day})
    if not prev: return None
    d = prev[-1]
    if (session_day - d).days > 4: return None
    hs, ls = [], []
    for b in bars:
        if not market_open(b[0]) or tday(b[0]) != d: continue
        x = _ny(b[0]); m = x.hour * 60 + x.minute
        if NY_FROM <= m < NY_TO: hs.append(b[2]); ls.append(b[3])
    if len(hs) < 0.6 * (NY_TO - NY_FROM): return None
    return {"day": str(d), "high": max(hs), "low": min(ls), "bars": len(hs)}

def in_window(t_ms):
    x = _ny(t_ms); m = x.hour * 60 + x.minute
    return m >= ASIA_FROM or m < ASIA_TO

def candles(bars, session_day, until_ms=None):
    """closed 5-minute candles of the Asia window of session_day: (t_open_ms, o, h, l, c), New York clock aligned"""
    out = {}
    for b in bars:
        if tday(b[0]) != session_day or not in_window(b[0]) or not market_open(b[0]): continue
        if until_ms is not None and b[0] >= until_ms: continue
        k = b[0] // (TF_MIN * 60000) * (TF_MIN * 60000)
        if k not in out: out[k] = [k, b[1], b[2], b[3], b[4], b[0]]
        else:
            c = out[k]; c[2] = max(c[2], b[2]); c[3] = min(c[3], b[3]); c[4] = b[4]; c[5] = max(c[5], b[0])
    rows = [tuple(v[:5]) + (v[5],) for _, v in sorted(out.items())]
    if until_ms is not None:      # a candle is closed only once its last minute has finished
        rows = [r for r in rows if r[0] + TF_MIN * 60000 <= until_ms]
    return rows

def signal(bars, now_ms):
    """-> None, or the trade: {side, entry, stop, target, stop_dist, target_dist, levels, sweep, t_ms, why}.
    bars = 1-minute (t_ms, o, h, l, c) of at least the last two trading days. Pure: the same bars give the same answer."""
    if not in_window(now_ms) or not market_open(now_ms): return None
    d = tday(now_ms); lv = levels(bars, d)
    if lv is None: return None
    H, L = lv["high"], lv["low"]; side = ext = None
    for (t0, o, h, l, c, _) in candles(bars, d, until_ms=now_ms):
        if side is None:
            up, dn = h > H, l < L
            if up and dn: return None
            if up: side, ext = "sell", h
            elif dn: side, ext = "buy", l
            else: continue
        else:
            ext = max(ext, h) if side == "sell" else min(ext, l)
        if (side == "sell" and c < H) or (side == "buy" and c > L):
            stop = ext + BUF * c if side == "sell" else ext - BUF * c
            tgt = L if side == "sell" else H
            sd, td = abs(stop - c), abs(c - tgt)
            if sd <= 0 or (side == "sell" and tgt >= c) or (side == "buy" and tgt <= c): return None
            return {"side": side, "entry": c, "stop": stop, "target": tgt, "stop_dist": sd, "target_dist": td,
                    "levels": lv, "sweep": ext, "t_ms": t0 + TF_MIN * 60000,
                    "why": f"Asia took the New York {'high' if side == 'sell' else 'low'} {H if side == 'sell' else L:.2f} "
                           f"(extreme {ext:.2f}) and the 5-min candle closed back inside at {c:.2f}; target the other side "
                           f"{tgt:.2f} ({td:.2f} away), stop {sd:.2f} away ({td / sd:.1f}R)"}
    return None
