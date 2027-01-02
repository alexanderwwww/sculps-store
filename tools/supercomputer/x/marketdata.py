# Public, read-only market data for X: Binance 1m history already on disk (hlscalp/data), Hyperliquid's public info API
# (candles, funding, l2Book, open interest). No key, no signing, no order endpoint. X_HL_INFO points it at a stand-in in tests.
import glob, json, os, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, "data"); HIST = os.path.join(HERE, "..", "hlscalp", "data")
MIN = 60_000; DAY = 86_400_000
def info_url(): return os.environ.get("X_HL_INFO", "https://api.hyperliquid.xyz/info")
def info(body, timeout=15):
    r = urllib.request.Request(info_url(), data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    for i in range(4):
        try: return json.load(urllib.request.urlopen(r, timeout=timeout))
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == 3: raise
            time.sleep(2 * (i + 1))
def candles(coin, interval, start_ms, end_ms=None):
    """Hyperliquid candleSnapshot -> [(t, o, h, l, c, v)] (t = bar open, ms)."""
    rows = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": interval, "startTime": int(start_ms), "endTime": int(end_ms or time.time() * 1000)}})
    return [(int(b["t"]), float(b["o"]), float(b["h"]), float(b["l"]), float(b["c"]), float(b["v"])) for b in rows]
def book(coin):
    l = info({"type": "l2Book", "coin": coin})["levels"]; return float(l[0][0]["px"]), float(l[1][0]["px"])
def hist1m(coin):
    """Binance USDT-perp 1m bars from disk, every month file in order (the 24-month set the council used)."""
    out = []
    for f in sorted(glob.glob(os.path.join(HIST, f"bv_{coin}USDT_1m_*.json"))): out += json.load(open(f))
    out.sort(key=lambda b: b[0]); ded = []; last = -1
    for b in out:
        if b[0] > last: ded.append(tuple(b)); last = b[0]
    return ded
def agg(bars, mins):
    out = []; span = mins * MIN
    for b in bars:
        k = b[0] - b[0] % span
        if out and out[-1][0] == k: o = out[-1]; out[-1] = (k, o[1], max(o[2], b[2]), min(o[3], b[3]), b[4], o[5] + b[5])
        else: out.append((k, b[1], b[2], b[3], b[4], b[5]))
    return out
def funding(coin, start_ms, end_ms=None, cache=True):
    """Hyperliquid hourly funding [(t_ms, rate)], cached in x/data. Positive = longs pay shorts."""
    os.makedirs(DATA, exist_ok=True); f = os.path.join(DATA, f"funding_{coin}.json"); rows = json.load(open(f)) if cache and os.path.exists(f) else []
    end_ms = end_ms or int(time.time() * 1000); t = rows[-1][0] + 1 if rows else int(start_ms)
    while t < end_ms - 3_600_000:
        got = info({"type": "fundingHistory", "coin": coin, "startTime": t})
        if not got: break
        rows += [(int(x["time"]), float(x["fundingRate"])) for x in got]; t = rows[-1][0] + 1
        if len(got) < 400: break
    if cache: json.dump(rows, open(f, "w"))
    return [r for r in rows if start_ms <= r[0] <= end_ms]
def sma(xs, n): return [None if i + 1 < n else sum(xs[i + 1 - n:i + 1]) / n for i in range(len(xs))]
def ema(xs, n):
    a = 2 / (n + 1); out = []; e = None
    for x in xs: e = x if e is None else e + a * (x - e); out.append(e)
    return out
def atr(bars, n=14):
    tr = [max(b[2] - b[3], abs(b[2] - bars[i - 1][4]), abs(b[3] - bars[i - 1][4])) if i else b[2] - b[3] for i, b in enumerate(bars)]
    return sma(tr, n)
