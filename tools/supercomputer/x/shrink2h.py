# shrink_green_2h: three GREEN 2-hour candles in a row, each body SMALLER than the one before -> BUY the next candle's open.
#   Alex, 13 Dec 2026 ("trade both MNQ and MGC"). Tested in the pattern lab (trading-lab/candle-rulebook.md) on Dukascopy Nasdaq
#   1-minute data 2020-2026: 573 trades, 93.5% win, +$13,941 (only the BUY side pays; every sell/bounce version loses).
#   With the bot's limits (no entry after 16:30 NY, flat 16:40, $1,200 max loss a trade): 321 trades, 93.5% win, +$8,160.
# Rule, New York clock:
#   2-hour candles anchored at the 18:00 reopen (18-20, 20-22, ... 16-18), built from the 1-minute feed, only FINISHED candles
#   signal = the last three finished candles are green and |body| strictly shrinking
#   entry = BUY at the next candle's open (the bot fills after its WHY wait); target = entry + 0.25 x ATR14(2h);
#   stop = entry - 3 x ATR14(2h) (Wilder ATR on the finished 2h candles). One trade per trading day.
# MGC: no gold rule fits Alex's $500 gold day (rule 41) -> this rule is MNQ only.
import datetime as dt
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
TF_MIN = 120; TP_ATR = 0.25; SL_ATR = 3.0; ATR_N = 14; MIN_MINUTES = 10   # the 16:00-18:00 candle is short (CME closes 17:00; the
# backtest data has 16:00-16:15 only), so a candle counts from 10 minutes; prints while CME is closed (17-18, weekend) are ignored

def _ny(t_ms): return dt.datetime.fromtimestamp(t_ms / 1000, NY)
def tday(t_ms):
    """the CME trading day a minute belongs to: the 18:00 reopen starts the next day's session"""
    return (_ny(t_ms) + dt.timedelta(hours=6)).date()

def market_open(t_ms):
    """CME equity hours: closed Friday 17:00 to Sunday 18:00 New York, and 17:00-18:00 every day"""
    x = _ny(t_ms); m = x.hour * 60 + x.minute; wd = x.weekday()
    return not (wd == 5 or (wd == 4 and m >= 17 * 60) or (wd == 6 and m < 18 * 60) or (17 * 60 <= m < 18 * 60))

def _bucket(t_ms):
    """-> (start_ms, end_ms) of the 2h candle (anchored at 18:00 NY) that holds the minute starting at t_ms"""
    x = _ny(t_ms); since = (x.hour * 60 + x.minute - 18 * 60) % (24 * 60)
    start = x - dt.timedelta(minutes=since % TF_MIN, seconds=x.second, microseconds=x.microsecond)
    s = int(start.timestamp() * 1000); return s, s + TF_MIN * 60000

def candles(bars, now_ms):
    """1-minute (t_ms, o, h, l, c) -> finished 2h candles [(start_ms, end_ms, o, h, l, c)], oldest first"""
    out = {}
    for t, o, h, l, c in bars:
        if t + 60000 > now_ms: continue                       # that minute is not finished yet
        if not market_open(t): continue                       # 24/7 index feeds print while CME is closed: not CME candles
        s, e = _bucket(t)
        b = out.get(s)
        if b is None: out[s] = [s, e, o, h, l, c, 1]
        else: b[3] = max(b[3], h); b[4] = min(b[4], l); b[5] = c; b[6] += 1
    return [tuple(b[:6]) for s, b in sorted(out.items()) if b[1] <= now_ms and b[6] >= MIN_MINUTES]

def atr(cs, n=ATR_N):
    """Wilder ATR of the last candle (same as TA-Lib ATR: first value = mean of the first n true ranges after bar 0)"""
    if len(cs) < n + 1: return None
    tr = [max(cs[i][3] - cs[i][4], abs(cs[i][3] - cs[i - 1][5]), abs(cs[i][4] - cs[i - 1][5])) for i in range(1, len(cs))]
    a = sum(tr[:n]) / n
    for x in tr[n:]: a = (a * (n - 1) + x) / n
    return a

def shrinking_green(cs):
    """the last three candles are green and each body is strictly smaller than the one before"""
    if len(cs) < 3: return False
    b = [c[5] - c[2] for c in cs[-3:]]
    return all(x > 0 for x in b) and b[0] > b[1] > b[2]

def signal(bars, now_ms):
    if not market_open(now_ms): return None
    cs = candles(bars, now_ms)
    if len(cs) < ATR_N + 4 or not shrinking_green(cs): return None
    last = cs[-1]
    if now_ms - last[1] > 30 * 60000: return None              # only right after the signal candle closed
    a = atr(cs)
    if not a: return None
    c = last[5]; sd = SL_ATR * a; td = TP_ATR * a
    why = (f"three green 2h candles shrinking: bodies {[round(x[5] - x[2], 1) for x in cs[-3:]]} pts, "
           f"ATR14 {a:.1f}: buy, target +{td:.1f}, stop -{sd:.1f}")
    return {"side": "buy", "entry": c, "stop": c - sd, "target": c + td, "stop_dist": sd, "target_dist": td,
            "t_ms": last[1], "why": why, "levels": {"atr": round(a, 2), "bodies": [round(x[5] - x[2], 2) for x in cs[-3:]]}}
