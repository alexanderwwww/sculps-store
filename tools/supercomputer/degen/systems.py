# DEGEN · every entry system we have, on the same locally built candles, so the lab (degen/lab.py) can race them on the
# recorded stream with the same exits and the same ~5% cost, and the engine can trade the winner.
#
# THE LAW (Alex, 24 Nov 2026 ~08:45 Athens, meme-scalp skill "only on a VALID price drop"): never buy a green candle, a
# breakout, a spike or a mover at its high. valid_dip() is that rule in code and the engine ANDs it into every entry:
#   1. a real move:   in the last 10 minutes the coin ran >= move_min (25%) from its low to its peak (15 s candles)
#   2. it pulled back: price now and the dip low are drop_min..drop_max (8%..45%) under that peak, >= 30 s after the peak
#                      (deeper than drop_max is a dump, not a dip)
#   3. the drop slowed: sell SOL in the last 30 s is below the 30 s before it (sellers fading) AND buy SOL in the last 30 s is
#                      at least 0.8x the sell SOL (buyers returning)
#   4. a level held:  the dip low stayed above the lowest of the breakout level (top of the base the run left), the 61.8%
#                      retrace of the run, and the X Scalper's 15 s band, less 2% (one of the levels holds)
#   0. the coin is in a live PUMP (core.phase: not distribution, not dead, not a flat range)
#   5. it turned:     the last closed 15 s candle closed green and above the one before, and price now is not under that close
# Every function: (coin, now, ctx) -> bool, with ctx a dict cached per coin per second (closed candles, VWAP...).
import math
from core import _closed, xs_state, phase
from xs import xscalper

def bars15(c, now): return _closed(c.c15, now, 15)
def bars1m(c, now): return _closed(c.c1m, now, 60)

def dip_info(c, now, move_min=0.25, drop_min=0.08, drop_max=0.45):
    B = bars15(c, now)[-40:]
    if len(B) < 8: return None
    P = max(range(len(B)), key=lambda i: B[i][2]); peak = B[P][2]
    if P < 2 or len(B) - 1 - P < 2: return None  # the peak must be before a pullback of at least 2 closed bars
    L = min(range(max(0, P - 24), P), key=lambda i: B[i][3]); low = B[L][3]
    if low <= 0 or peak / low - 1 < move_min: return None
    dip = min(b[3] for b in B[P + 1:]); depth = 1 - dip / peak; now_off = 1 - c.px / peak
    base_top = max(b[2] for b in B[max(0, L - 8):L + 1])
    fib = peak - 0.618 * (peak - low)
    return {"peak": peak, "low": low, "dip": dip, "depth": depth, "now_off": now_off, "base_top": base_top, "fib618": fib, "P": P, "B": B}

def valid_dip(c, now, ctx, move_min=0.25, drop_min=0.08, drop_max=0.45):
    ph = ctx.get("phase")
    if ph is None: ph = ctx["phase"] = phase(c, now)
    if ph[0] != "pump": return False  # only inside a pump that is still alive: never in distribution, never a dead coin
    d = ctx.get("dip")
    if d is None: d = ctx["dip"] = dip_info(c, now, move_min, drop_min, drop_max) or False
    if not d: return False
    if not (drop_min <= d["depth"] <= drop_max and drop_min * 0.5 <= d["now_off"] <= drop_max): return False
    R = c.recent
    s30 = sum(r[2] for r in R if not r[1] and now - r[0] <= 30); s60 = sum(r[2] for r in R if not r[1] and 30 < now - r[0] <= 60)
    b30 = sum(r[2] for r in R if r[1] and now - r[0] <= 30)
    if not (s30 < s60 and b30 >= 0.8 * s30 and b30 > 0): return False
    s10 = sum(r[2] for r in R if not r[1] and now - r[0] <= 10); b10 = sum(r[2] for r in R if r[1] and now - r[0] <= 10)
    if s10 >= 0.5 and s10 >= 3 * max(b10, 0.05): return False  # a sell burst right now is not a drop that slowed (inspector, 24 Nov)
    band = None
    x = xscalper([{"t": b[0], "o": b[1], "h": b[2], "l": b[3], "c": b[4], "v": b[5]} for b in d["B"]]) if len(d["B"]) >= 12 else None
    if x:  # the supertrend line under price (kal - 2 ATR ratchet) is not returned by the port; use the oversold cloud's top edge
        os_ = x["os"][-1]; band = os_[0] if os_ else None
    levels = [v for v in (d["base_top"], d["fib618"], band) if v]
    if not levels or d["dip"] < min(levels) * 0.98: return False
    B = d["B"]; k, k1 = B[-1], B[-2]
    return k[4] > k[1] and k[4] > k1[4] and c.px >= k[4] * 0.995

# ---------- the other systems we have ----------
def xs_flip(c, now, ctx):  # X Scalper 15 s BUY in the last 2 bars, 1 m trend up (memescalp's rule, on 15 s)
    x15, x1 = xs_state(c, now); return bool(x15 and x15["buy_age"] is not None and x15["buy_age"] <= 2 and x1 and x1["dir"] == 1)
def xs_retest(c, now, ctx):  # X Scalper BUY, then a pullback to the flip close - 0.3 ATR and a close back up within 5 bars (xscalper.js opt.retest)
    B = bars15(c, now)[-120:]
    if len(B) < 14: return False
    x = xscalper([{"t": b[0], "o": b[1], "h": b[2], "l": b[3], "c": b[4], "v": b[5]} for b in B])
    s = x["signals"][-1] if x["signals"] else None
    if not s or s["side"] != "BUY" or len(B) - 1 - s["i"] > 5 or len(B) - 1 == s["i"]: return False
    tr = [B[i][2] - B[i][3] for i in range(max(0, s["i"] - 13), s["i"] + 1)]; atr = sum(tr) / len(tr)
    lvl = s["entry"] - 0.3 * atr; touched = any(b[3] <= lvl for b in B[s["i"] + 1:])
    k = B[-1]; return touched and k[4] > lvl and k[4] > k[1] and x["dir"][-1] == 1
def break_retest(c, now, ctx):  # memeauto: a close 3% over the 10-bar range, then a drop back to that level that holds, green
    B = bars15(c, now)[-40:]
    for i in range(10, len(B) - 1):
        hi = max(b[2] for b in B[i - 10:i])
        if B[i][4] > hi * 1.03:
            k = B[-1]; return len(B) - 1 > i and k[3] <= hi * 1.08 and k[4] > hi and k[4] > k[1]
    return False
def vwap_ema9(c, now, ctx):  # above the coin's VWAP (last 30 min of 1 m bars), a pullback that touches EMA9 of 15 s closes, closes back up
    B = bars15(c, now)[-30:]; M = bars1m(c, now)[-30:]
    if len(B) < 12 or not M: return False
    pv = sum((b[2] + b[3] + b[4]) / 3 * b[5] for b in M); v = sum(b[5] for b in M)
    if not v: return False
    vwap = pv / v; e = B[0][4]; a = 2 / 10
    for b in B[1:-1]: e = a * b[4] + (1 - a) * e
    k = B[-1]; return k[4] > vwap and k[3] <= e * 1.005 and k[4] > e and k[4] > k[1]
def sfp(c, now, ctx):  # swing failure: the last bar wicked under the last 5/1 pivot low and closed back above it
    B = bars15(c, now)[-40:]
    if len(B) < 10: return False
    k = B[-1]
    for p in range(len(B) - 3, 5, -1):
        if all(B[p][3] < B[j][3] for j in range(p - 5, p)) and B[p][3] < B[p + 1][3]:
            return k[3] < B[p][3] and k[4] > B[p][3] and k[4] > k[1]
    return False
def symbiote_mover(c, now, ctx):  # Symbiote's wake rule: +30% in 10 min, buyers ahead, 15+ buys and $2K in 5 min
    M = bars1m(c, now)
    if len(M) < 10: return False
    R = c.recent; bu = sum(1 for r in R if r[1]); se = len(R) - bu; vol = sum(r[2] for r in R) * ctx["sol_usd"]
    return c.px >= 1.3 * M[-10][4] and bu > se and bu >= 15 and vol >= 2000
def trend_pullback(c, now, ctx):  # hlauto-style: the bigger trend up (1 m close over its 20 SMA), a 2 ATR pullback on 15 s, a green close
    M = bars1m(c, now); B = bars15(c, now)[-20:]
    if len(M) < 20 or len(B) < 10: return False
    if M[-1][4] <= sum(b[4] for b in M[-20:]) / 20: return False
    atr = sum(b[2] - b[3] for b in B[-14:]) / len(B[-14:]); hi = max(b[2] for b in B)
    k = B[-1]; return hi - min(b[3] for b in B[-4:]) >= 2 * atr and k[4] > k[1] and k[4] > B[-2][4]
def momentum_score(c, now, ctx):  # the engine's first score (X Scalper + momentum + flow), >= 70
    return ctx.get("score", 0) >= 70

_memo = {}
def _per_bar(fn):  # systems that read only closed candles answer once per new 15 s candle, not every second
    def w(c, now, ctx):
        B = c.c15; k = (fn.__name__, c.mint, _closed(B, now, 15)[-1][0] if _closed(B, now, 15) else None)
        if k not in _memo:
            if len(_memo) > 200000: _memo.clear()
            _memo[k] = fn(c, now, ctx)
        return _memo[k]
    w.__name__ = fn.__name__; return w
xs_flip, xs_retest, break_retest, vwap_ema9, sfp, trend_pullback = map(_per_bar, (xs_flip, xs_retest, break_retest, vwap_ema9, sfp, trend_pullback))

SYSTEMS = {"xs_flip": xs_flip, "xs_retest": xs_retest, "break_retest": break_retest, "vwap_ema9": vwap_ema9, "sfp": sfp,
           "symbiote_mover": symbiote_mover, "trend_pullback": trend_pullback, "momentum_score": momentum_score, "valid_dip": valid_dip}
VOTERS = ["xs_retest", "break_retest", "vwap_ema9", "sfp", "trend_pullback", "xs_flip"]
def fires(name, c, now, ctx):
    """name: one system, 'A+B' (all of them), or 'vote2+valid_dip' (2 of the voters, and the dip law)."""
    if name.startswith("vote"):
        k = int(name[4]); n = sum(1 for v in VOTERS if SYSTEMS[v](c, now, ctx))
        rest = name.split("+")[1:]
        return n >= k and all(SYSTEMS[r](c, now, ctx) for r in rest)
    return all(SYSTEMS[p](c, now, ctx) for p in name.split("+"))
