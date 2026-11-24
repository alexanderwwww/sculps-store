# The three council-approved rules as pure functions of closed candles and the time. No I/O here: run.py fetches the bars
# (public, read-only) and passes them in, so the simulation and the backtests run exactly this code.
#   bars are (t_open_ms, o, h, l, c, v), oldest first, CLOSED bars only.
import datetime as dt
from zoneinfo import ZoneInfo
import marketdata as M
TZ = ZoneInfo("Europe/Athens"); NY = ZoneInfo("America/New_York")
MIN = 60_000; DAY = 86_400_000

def closed(bars, mins, now_ms): return [b for b in bars if b[0] + mins * MIN <= now_ms]

def daily_side(D, ma_days=20):
    """+1 / -1: the last closed daily close vs its ma_days average. None without enough history."""
    if len(D) < ma_days: return None, None
    ma = sum(b[4] for b in D[-ma_days:]) / ma_days
    return (1 if D[-1][4] > ma else -1), ma

def daily_trend(D, B15, P):
    """THE CORE. Returns dict(side, ma, close, atr, pullback) where pullback is the 15m entry or None:
    a 15m bar that dipped to the 15m EMA and closed back on the trend side (long: low <= EMA < close)."""
    side, ma = daily_side(D, P.get("ma_days", 20))
    if side is None: return None
    at = M.atr(D, P.get("atr_days", 14))[-1]
    out = dict(side=side, ma=ma, close=D[-1][4], atr=at, pullback=None, day_t=D[-1][0])
    if len(B15) < P.get("ema15", 20) + 2 or at is None: return out
    e = M.ema([b[4] for b in B15], P.get("ema15", 20)); b = B15[-1]
    if (b[3] <= e[-1] < b[4]) if side > 0 else (b[2] >= e[-1] > b[4]):
        d = P.get("stop_atr", 2.0) * at; px = b[4]
        out["pullback"] = dict(t=b[0] + 15 * MIN, e=px, stop=px - side * d, tgt=px + side * P.get("target_r", 3.0) * d, ema=e[-1])
    return out

def trend_ok(B1h, B4h, side, n=20):
    """reborn check 1 for intraday rules: the last closed 1h AND 4h closes are on the trade's side of their 20-bar average."""
    det = []
    for name, B in (("1h", B1h), ("4h", B4h)):
        if len(B) < n: return False, f"{name}: not enough bars"
        ma = sum(b[4] for b in B[-n:]) / n; ok = (B[-1][4] > ma) if side > 0 else (B[-1][4] < ma)
        det.append(f"{name} close {B[-1][4]:.6g} {'>' if B[-1][4] > ma else '<'} avg {ma:.6g}")
        if not ok: return False, "; ".join(det)
    return True, "; ".join(det)

def orb(B5, B1h, B4h, now_ms, P):
    """16:30 Athens opening range: the 5m bar that opens at 16:30 sets the side; stop at its other end (min_stop), 10R.
    Only in the 5 minutes after that bar closes, and only with the 1h + 4h trend. Returns a signal dict or None (+ why)."""
    d = dt.datetime.fromtimestamp(now_ms / 1000, TZ)
    open_ms = int(d.replace(hour=16, minute=30, second=0, microsecond=0).timestamp() * 1000)
    if not (open_ms + 5 * MIN <= now_ms < open_ms + 10 * MIN): return None, "not the 16:35-16:40 entry minute"
    b = next((x for x in B5 if x[0] == open_ms), None)
    if not b: return None, "no closed 16:30 5m bar"
    if b[4] == b[1]: return None, "16:30 bar closed flat: no side"
    side = 1 if b[4] > b[1] else -1; e = b[4]; stop = b[3] if side > 0 else b[2]
    if abs(e - stop) / e < P.get("min_stop", 0.0025): stop = e - side * P["min_stop"] * e
    ok, why = trend_ok(B1h, B4h, side)
    sig = dict(t=open_ms + 5 * MIN, side=side, e=e, stop=stop, tgt=e + side * P.get("tgt_r", 10) * abs(e - stop), bar=b, trend=why)
    if not ok: return None, f"against the 1h/4h trend ({why})"
    return sig, "ok"

def mnq_first5(B5, now_ms, P):
    """Nasdaq: the first 5m bar of the New York session (09:30 NY = 16:30 Athens most of the year; the date's own offset is used).
    Side = its colour, stop at its other end widened to min_stop_pts, skipped above max_stop_pts, target tgt_r R."""
    d = dt.datetime.fromtimestamp(now_ms / 1000, NY)
    open_ms = int(d.replace(hour=9, minute=30, second=0, microsecond=0).timestamp() * 1000)
    if not (open_ms + 5 * MIN <= now_ms < open_ms + 10 * MIN): return None, "not the first 5 minutes after the 9:35 NY close"
    b = next((x for x in B5 if x[0] == open_ms), None)
    if not b: return None, "no closed 09:30 NY 5m bar"
    if b[4] == b[1]: return None, "first bar flat"
    side = 1 if b[4] > b[1] else -1; e = b[4]; stop = b[3] if side > 0 else b[2]; pts = abs(e - stop)
    if pts > P.get("max_stop_pts", 40): return None, f"first bar stop {pts:.1f} pts > {P.get('max_stop_pts', 40)}: does not fit $150"
    if pts < P.get("min_stop_pts", 20): stop = e - side * P.get("min_stop_pts", 20); pts = P.get("min_stop_pts", 20)
    return dict(t=open_ms + 5 * MIN, side=side, e=e, stop=stop, tgt=e + side * P.get("tgt_r", 10) * pts, pts=pts, bar=b), "ok"

def at_or_after(hhmm, now_ms, tz=TZ):
    d = dt.datetime.fromtimestamp(now_ms / 1000, tz); h, m = map(int, hhmm.split(":"))
    return (d.hour, d.minute) >= (h, m)

def hl_scalp(B, B1h, B4h, now_ms, P):
    """The 24/7 leveraged dip scalp on Hyperliquid (Alex, 24 Nov 2026). The signal is hlscalp/strats.dip, the SAME function the
    24-month test ran (hlscalp/dipscalp.py). Only a dip on the LAST closed bar, seen within fresh_s of its close, and only with
    the 1h AND 4h trend (reborn check 1). Returns (signal or None, why)."""
    import strats
    if len(B) < 70: return None, "not enough bars"
    t_last = B[-1][0] + P["tf"] * MIN
    sigs = [g for g in strats.dip(B, P, {}) if g["t"] == t_last]
    if not sigs: return None, "no valid dip on the last bar"
    if now_ms - t_last > P.get("fresh_s", 45) * 1000: return None, f"the dip bar closed {(now_ms - t_last) / 1000:.0f} s ago: stale"
    why = ""
    for g in sigs:
        ok, why = trend_ok(B1h, B4h, 1 if g["side"] == "long" else -1)
        if ok: return dict(g, trend=why), "ok"
    return None, f"against the 1h/4h trend ({why})"
