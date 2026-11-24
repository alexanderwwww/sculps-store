# hlscalp rules: ONE copy of the signal, the checks and the fill model, used by the backtest AND the live engine, so what was tested
# is exactly what trades. Bars are tuples (t_open_ms, o, h, l, c, v). Pure functions, no network.
import bisect, datetime as dt, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import schedule  # tools/supercomputer/schedule.py: Alex's windows (16:30-18:30 full, 22:00-01:00 half, Mon-Fri, Athens)
MIN = 60_000
DEFAULT = dict(
    tf=5,                 # signal candle in minutes (5m scalp; 15m tested beside it)
    trend="1h4h",         # check 1: "1h4h" (reborn, scalps) or "4h1d" (edge-lab's proven 15m version)
    range_bars=48,        # the range = the last N closed 5m bars before the break
    min_range=0.004,      # range height at least 0.4% of price (smaller moves cannot pay the fees)
    max_range=0.03,       # and at most 3% (a 3%+ "range" is a trend, not a range)
    retest_bars=6,        # the retest must come within 6 bars (30 min) of the break
    retest_tol=0.0015,    # the retest candle comes back to within 0.15% of the edge ...
    stop_mode="wide",     # wide: edge -/+ half the range height; tight: beyond the retest candle (min_stop at least)
    min_stop=0.0025,      # never a stop nearer than 0.25% (fees would be a third of the risk)
    tgt_r=1.5,            # target = entry + tgt_r x the stop distance
    alo_secs=120,         # the ALO entry rests at most 2 minutes ...
    alo_away=0.001,       # ... and is cancelled if price runs 0.10% away before it trades
    max_hold_min=120,     # flat at market after 2 hours
)

def agg(m1, n, base=1, strict=True):
    """base-minute bars -> n-minute bars aligned to the clock (open time multiple of n minutes). Incomplete groups are dropped."""
    out = []; cur = None; cnt = 0; span = n * MIN; need = n // base
    for b in m1:
        g = b[0] - b[0] % span
        if cur is None or g != cur[0]:
            if cur is not None and (cnt == need or not strict): out.append(tuple(cur))
            cur = [g, b[1], b[2], b[3], b[4], b[5]]; cnt = 1
        else:
            cur[2] = max(cur[2], b[2]); cur[3] = min(cur[3], b[3]); cur[4] = b[4]; cur[5] += b[5]; cnt += 1
    if cur is not None and (cnt == need or not strict): out.append(tuple(cur))
    return out

class Trend:
    """reborn check 1: two higher timeframes' last close on the trade's side of their 20-bar average (closed bars only).
    Scalps: 1h AND 4h (reborn's wording). "4h1d" = the 4h AND daily version that edge-lab proved on 15m (mtf_trend.py)."""
    def __init__(s, h1, h4, spans=(60, 240), names=("1h", "4h")):
        s.tf = []; s.names = names
        for K, span in ((h1, spans[0] * MIN), (h4, spans[1] * MIN)):
            closes = [b[4] for b in K]; ends = [b[0] + span for b in K]
            s.tf.append((ends, closes))
    def ok(s, t, side):
        for ends, closes in s.tf:
            j = bisect.bisect_right(ends, t)  # bars closed at or before t
            if j < 20: return False
            w = closes[j - 20:j]; avg = sum(w) / 20
            if (side == "long") != (w[-1] > avg): return False
        return True
    def detail(s, t, side):
        r = []
        for (ends, closes), name in zip(s.tf, s.names):
            j = bisect.bisect_right(ends, t)
            if j < 20: r.append(f"{name} n/a"); continue
            w = closes[j - 20:j]; r.append(f"{name} {w[-1]:.6g} vs avg {sum(w) / 20:.6g}")
        return ", ".join(r)

def _signal(k5, i, k, P):
    """Break at bar i, retest at bar k. Returns the signal dict or None (with 'skip' reason for not-late)."""
    hi, lo = _hilo(k5, i, P["range_bars"])
    s = 1 if k5[i][4] > hi else -1; edge = hi if s > 0 else lo; x = k5[k]; e = x[4]
    if P["stop_mode"] == "wide": stop = edge - s * 0.5 * (hi - lo)
    else: stop = (min(x[3], edge) * (1 - 0.0005)) if s > 0 else (max(x[2], edge) * (1 + 0.0005))
    if abs(e - stop) / e < P["min_stop"]: stop = e - s * P["min_stop"] * e
    tgt = e + s * P["tgt_r"] * abs(e - stop)
    late = abs(e - edge) > 0.5 * abs(tgt - edge)  # reborn check 3: already ran more than half the way from the edge to the target
    return dict(t=x[0] + P.get("tf", 5) * MIN, side="long" if s > 0 else "short", e=e, stop=stop, tgt=tgt, edge=edge, hi=hi, lo=lo,
                brk=k5[i][0], late=late)

def _hilo(k5, i, n):
    c = getattr(k5, "_hl", None)
    if c is not None:
        if n not in c: c[n] = _rolling(k5, n)
        return c[n][0][i], c[n][1][i]
    w = k5[i - n:i]; return max(b[2] for b in w), min(b[3] for b in w)

def _rolling(K, n):  # hi[i], lo[i] over bars i-n .. i-1 (monotonic deques, O(N))
    from collections import deque
    H = [None] * len(K); L = [None] * len(K); dh = deque(); dl = deque()
    for i in range(len(K)):
        while dh and dh[0] < i - n: dh.popleft()
        while dl and dl[0] < i - n: dl.popleft()
        if i >= n: H[i] = K[dh[0]][2]; L[i] = K[dl[0]][3]
        while dh and K[dh[-1]][2] <= K[i][2]: dh.pop()
        dh.append(i)
        while dl and K[dl[-1]][3] >= K[i][3]: dl.pop()
        dl.append(i)
    return H, L

def _breaks(k5, i, P):
    if i < P["range_bars"]: return False
    hi, lo = _hilo(k5, i, P["range_bars"])
    h = (hi - lo) / lo
    return P["min_range"] <= h <= P["max_range"] and (k5[i][4] > hi or k5[i][4] < lo)

def _retest_at(k5, i, k, P):
    """Is bar k the first retest that holds for the break at bar i? Returns True/False/None (None = break failed, stop looking)."""
    hi, lo = _hilo(k5, i, P["range_bars"])
    s = 1 if k5[i][4] > hi else -1; edge = hi if s > 0 else lo; x = k5[k]
    if (s > 0 and x[4] < lo) or (s < 0 and x[4] > hi): return None
    touch = (x[3] <= edge * (1 + P["retest_tol"])) if s > 0 else (x[2] >= edge * (1 - P["retest_tol"]))
    hold = (x[4] > edge and x[4] > x[1]) if s > 0 else (x[4] < edge and x[4] < x[1])  # closes back on the break side, a candle with us
    return touch and hold

def scan_all(k5, P):
    """Every break + retest in a closed 5m history (backtest). reborn check 2 (setup) and 3 (not late) applied here."""
    out = {}
    for i in range(P["range_bars"], len(k5) - 1):
        if not _breaks(k5, i, P): continue
        for k in range(i + 1, min(len(k5), i + 1 + P["retest_bars"])):
            r = _retest_at(k5, i, k, P)
            if r is None: break
            if r:
                if k not in out:
                    sg = _signal(k5, i, k, P)
                    if not sg["late"]: out[k] = sg
                break
    return [out[k] for k in sorted(out)]

def scan_last(k5, P):
    """Live: a signal only if the retest is the LAST closed 5m bar. Returns (signal or None, reason)."""
    k = len(k5) - 1
    for i in range(k - 1, max(P["range_bars"] - 1, k - 1 - P["retest_bars"]), -1):
        if not _breaks(k5, i, P): continue
        first = None
        for kk in range(i + 1, min(len(k5), i + 1 + P["retest_bars"])):
            r = _retest_at(k5, i, kk, P)
            if r is None: break
            if r: first = kk; break
        if first == k:
            sg = _signal(k5, i, k, P)
            return (None, "late") if sg["late"] else (sg, "setup")
    return None, "no setup"

def window(t_ms, market="CRYPTO"):
    """Alex's windows from tools/supercomputer/schedule.py (imported, never copied): CRYPTO 15:00-19:00 full + 22:00-01:00 half,
    NASDAQ 16:30-18:30; Mon-Fri Athens."""
    t = dt.datetime.fromtimestamp(t_ms / 1000, schedule.TZ)
    try: return schedule.now(t, market)
    except TypeError: return schedule.now(t)  # an older schedule.py without per-market windows

def idx_after(m1, t):
    ts = [b[0] for b in m1] if not hasattr(m1, "_ts") else m1._ts
    i = bisect.bisect_left(ts, t)
    return i if i < len(m1) else None

class Bars(list):
    """A list of bars with a cached open-time index and rolling-range cache (backtest speed; same answers as plain lists)."""
    def __init__(s, it): super().__init__(it); s._ts = [b[0] for b in s]; s._hl = {}

def alo_fill(m1, i, side, px, nbars, away):
    """ALO resting at px from bar i: fills only when a bar trades THROUGH px; cancelled if price runs `away` first."""
    L = side == "long"
    for j in range(i, min(len(m1), i + nbars)):
        o, h, l = m1[j][1], m1[j][2], m1[j][3]
        if (o > px * (1 + away)) if L else (o < px * (1 - away)): return False, j
        if (l < px) if L else (h > px): return True, j
        if (h > px * (1 + away)) if L else (l < px * (1 - away)): return False, j
    return False, None

def walk1m(m1, j, side, stop, tgt, maxbars):
    """After a fill on bar j: stop checked on j itself; then bar by bar. Target is a resting maker limit (needs a trade THROUGH it)."""
    L = side == "long"
    if (m1[j][3] <= stop) if L else (m1[j][2] >= stop): return stop, j, "stop"
    end = min(len(m1) - 1, j + maxbars)
    for k in range(j + 1, end + 1):
        o, h, l = m1[k][1], m1[k][2], m1[k][3]
        if (o <= stop) if L else (o >= stop): return o, k, "stop"
        if (l <= stop) if L else (h >= stop): return stop, k, "stop"
        if (h > tgt) if L else (l < tgt): return tgt, k, "target"
    return m1[end][4], end, "time"

# ---- exchange rounding (read from hyperliquid-python-sdk 0.24.0 exchange._slippage_price and examples/rounding.py) ----
def px_round(p, sz_decimals):
    """Perp price: at most 5 significant figures AND at most 6 - szDecimals decimals; integers always allowed."""
    if p > 100_000: return float(round(p))
    return round(float(f"{p:.5g}"), 6 - sz_decimals)

def sz_floor(q, sz_decimals):
    return math.floor(q * 10 ** sz_decimals + 1e-9) / 10 ** sz_decimals

def size(equity, e, stop, sz_decimals, max_lev=5, size_factor=1.0):
    """reborn check 6: risk <= 5% of the account at the stop, notional <= 3x the account, leverage <= 5x. Window factor (half at night)."""
    risk = 0.05 * equity * size_factor
    q = min(risk / abs(e - stop), 3 * equity * size_factor / e, max_lev * equity / e)
    return sz_floor(q, sz_decimals)

def trend_for(base, base_min, kind):
    """The Trend object a parameter set asks for, built from one base series (non-strict buckets: index sessions have gaps)."""
    a, b = {"1h4h": (60, 240), "4h1d": (240, 1440)}[kind]
    return Trend(agg(base, a, base_min, strict=False), agg(base, b, base_min, strict=False), (a, b), {"1h4h": ("1h", "4h"), "4h1d": ("4h", "1d")}[kind])
