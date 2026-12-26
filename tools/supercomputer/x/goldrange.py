# gold_asia_range: the Asia range breakout on gold, the most robust system of the 13 Dec 2026 $1,000/day search
#   (trading-lab/candle-rulebook.md; backtest k1000/r1_goldorb/strats.py range_break rz=02:00 stop_mode=mid tgt_x=0.5).
#   Real gold 1m, frozen after Jan-Jun 2026 tuning: 61% win; Lucid 150K at 5 micro TEST Jun-Dec 2026 $138/day, 2026 $266/day,
#   2025 $37/day, 0 burns in every window. Alex, 14 Dec 2026 02:13 Athens: "Trade gold go".
# Rule, New York clock:
#   range = high and low of 18:00-02:00 (the Asia session of this trading day, CME-open minutes only)
#   from 02:00 to 11:00: the FIRST minute that trades at/above range high + 0.2 -> BUY, at/below range low - 0.2 -> SELL
#   (stop-entry; the backtest fills at the level or the minute's open if it gapped through)
#   stop = range midpoint -/+ 0.2; target = the broken edge + 0.5 x range (long) / edge - 0.5 x range (short); one trade a day
#   the bot's own flat time closes anything still open (backtest: 16:55; bot: 16:40, Lucid closes at 16:45)
import datetime as dt
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
BUF = 0.2; TGT_X = 0.5
R_FROM, R_TO, LAST = 18 * 60, 2 * 60, 11 * 60     # range 18:00-02:00, entries 02:00-11:00 (inclusive of the 11:00 minute)

def _ny(t_ms): return dt.datetime.fromtimestamp(t_ms / 1000, NY)
def tday(t_ms):
    """the CME trading day a minute belongs to: the 18:00 reopen starts the next day's session"""
    return (_ny(t_ms) + dt.timedelta(hours=6)).date()

def market_open(t_ms):
    """CME gold hours: closed Friday 17:00 to Sunday 18:00 New York, and 17:00-18:00 every day"""
    x = _ny(t_ms); m = x.hour * 60 + x.minute; wd = x.weekday()
    return not (wd == 5 or (wd == 4 and m >= 17 * 60) or (wd == 6 and m < 18 * 60) or (17 * 60 <= m < 18 * 60))

def _mins_since_open(t_ms):
    x = _ny(t_ms); return (x.hour * 60 + x.minute - 18 * 60) % (24 * 60)        # 0 = 18:00, 480 = 02:00, 1020 = 11:00

def plan(bars, now_ms):
    """-> dict(range high/low, trigger levels, first trigger minute so far) for the trading day of now_ms, or None"""
    day = tday(now_ms); rz = (R_TO - R_FROM) % (24 * 60); last = (LAST - R_FROM) % (24 * 60)
    hi = lo = None; n = 0; trig = None
    for t, o, h, l, c in bars:
        if t + 60000 > now_ms or not market_open(t) or tday(t) != day: continue
        m = _mins_since_open(t)
        if m < rz:
            hi = h if hi is None else max(hi, h); lo = l if lo is None else min(lo, l); n += 1
        elif m <= last and hi is not None and trig is None and n >= 60:
            up, dn = hi + BUF, lo - BUF
            if h >= up and l <= dn:                                  # both in one minute: the level nearer the minute's open
                side = "buy" if abs(up - o) <= abs(o - dn) else "sell"
            elif h >= up: side = "buy"
            elif l <= dn: side = "sell"
            else: continue
            px = max(o, up) if side == "buy" else min(o, dn)
            trig = dict(t_ms=t + 60000, side=side, fill=px)
    if hi is None or n < 60: return None
    return dict(day=str(day), hi=hi, lo=lo, rng=hi - lo, minutes=n, trig=trig)

def signal(bars, now_ms):
    if not market_open(now_ms): return None
    p = plan(bars, now_ms)
    if not p or not p["trig"]: return None
    tr = p["trig"]; hi, lo, rng = p["hi"], p["lo"], p["rng"]; mid = (hi + lo) / 2
    if tr["side"] == "buy": stop = mid - BUF; target = hi + TGT_X * rng
    else: stop = mid + BUF; target = lo - TGT_X * rng
    px = tr["fill"]; sd = abs(px - stop); td = (target - px) if tr["side"] == "buy" else (px - target)
    if sd <= 0 or td <= 0: return None
    why = (f"Asia range 18:00-02:00 NY {lo:.1f}-{hi:.1f} ({rng:.1f} pts) broken {'up' if tr['side'] == 'buy' else 'down'}: "
           f"{tr['side']}, stop at the range middle ({sd:.1f} pts), target edge {'+' if tr['side'] == 'buy' else '-'}half the range ({td:.1f} pts)")
    return {"side": tr["side"], "entry": px, "stop": stop, "target": target, "stop_dist": sd, "target_dist": td,
            "t_ms": tr["t_ms"], "why": why, "levels": {"hi": round(hi, 2), "lo": round(lo, 2), "rng": round(rng, 2)}}
