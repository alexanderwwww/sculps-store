"""chartread v3: deep history for Alex's own markets (Nasdaq 100 and gold), so his XYZ100 / NQ / GOLD charts find look-alikes.
  python3 -I fetch_deep.py OUTDIR [from=2020-01-01]
Sources (public, no key):
  * Dukascopy datafeed, one file of 1-minute bid candles per UTC day: USATECHIDXUSD (Nasdaq 100 cash index CFD) and XAUUSD (spot gold).
    Record = >5i f: seconds into the day, open, close, low, high (x1000), volume. Closed hours come as flat zero-volume candles:
    those are dropped, so a match never slides over a weekend of flat line. Aggregated here to 5m/15m/1h/4h (UTC-aligned).
  * Yahoo NQ=F, MNQ=F, GC=F, MGC=F: 5m/15m (60 days, all Yahoo keeps), 1h (730 days); plus NQ=F 1h stitched (see stitch()).
  * Hyperliquid xyz:XYZ100 / xyz:GOLD (5,000 newest candles per timeframe) and Kraken Futures PF_US100USD / PF_XAUUSD (since listing,
    paged 2,000 at a time) -- the two venues his Kraken Prop XYZ100/GOLD prices come from.
Writes OUTDIR/<name>.npz with t (ms, int64) and ohlcv (float32), the same format as fetch.py."""
import json, lzma, os, struct, subprocess, sys, time, datetime as dt, concurrent.futures as cf
import numpy as np
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
START = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date(2020, 1, 1)
CACHE = os.path.join(OUT, "_duka"); os.makedirs(CACHE, exist_ok=True)

def curl(url, data=None, tries=8, binary=False):
    for i in range(tries):
        cmd = ["curl", "-s", "-m", "40", "-A", "Mozilla/5.0", "-w", "\n%{http_code}", url]
        if data: cmd[1:1] = ["-H", "content-type: application/json", "--data-binary", data]
        r = subprocess.run(cmd, capture_output=True)
        body, _, code = r.stdout.rpartition(b"\n")
        if code == b"200": return body if binary else json.loads(body)
        if code == b"404": return None
        time.sleep(1.5 + i * 2)
    return "FAIL"

def save(name, t, a):
    t = np.asarray(t, np.int64); a = np.asarray(a, np.float64)
    if len(t) < 300: print("skip", name, len(t), flush=True); return
    _, idx = np.unique(t, return_index=True); t, a = t[idx], a[idx]
    good = (a[:, :4] > 0).all(1) & np.isfinite(a[:, :4]).all(1)
    np.savez_compressed(os.path.join(OUT, name + ".npz"), t=t[good], ohlcv=a[good].astype(np.float32))
    print("saved", name, int(good.sum()), time.strftime("%Y-%m-%d", time.gmtime(t[good][0] / 1000)), "->", time.strftime("%Y-%m-%d", time.gmtime(t[good][-1] / 1000)), flush=True)

def agg(t, a, ms):
    """t ms, a [o,h,l,c,v] -> UTC-aligned bars of ms"""
    k = t // ms; cut = np.r_[0, np.nonzero(np.diff(k))[0] + 1]; end = np.r_[cut[1:], len(t)]
    o = a[cut, 0]; c = a[end - 1, 3]
    h = np.maximum.reduceat(a[:, 1], cut); l = np.minimum.reduceat(a[:, 2], cut); v = np.add.reduceat(a[:, 4], cut)
    return k[cut] * ms, np.column_stack([o, h, l, c, v])

# ---------------------------------------------------------------- Dukascopy
def bi5(url, t0):
    """one Dukascopy candle file -> rows t(ms) o h l c v, closed hours (flat, zero volume) dropped; None = not fetched (retry later)"""
    b = curl(url, binary=True)
    if b == "FAIL": return None
    if not b: return np.zeros((0, 6))
    raw = lzma.decompress(b); n = len(raw) // 24
    r = np.array(struct.unpack(">" + "5if" * n, raw), dtype=np.float64).reshape(n, 6)
    rows = np.column_stack([(t0 + r[:, 0]) * 1000, r[:, 1] / 1e3, r[:, 4] / 1e3, r[:, 3] / 1e3, r[:, 2] / 1e3, r[:, 5]])
    return rows[rows[:, 5] > 0]

def cached(key, fn):
    f = os.path.join(CACHE, key + ".npy")
    if os.path.exists(f): return np.load(f)
    rows = fn()
    if rows is not None: np.save(f, rows)
    return rows

def utc(y, m, d=1): return dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp()

SYMS = (("USATECHIDXUSD", "NAS100"), ("XAUUSD", "XAUUSD"))
def dukascopy(hour_from=2014, min_from=dt.date(2025, 1, 1), minutes=None):
    """1h/4h from the monthly hour-candle files (since hour_from); 5m/15m from the daily minute-candle files, newest day first,
    both markets interleaved, until `minutes` of wall time are used (the datafeed answers ~1 request in 2 through this
    container's proxy, ~10 s each). Files are cached, so a second run continues where this one stopped."""
    stop = time.time() + 60 * (minutes or 1e9)
    today = dt.date.today()
    months = [(y, m) for y in range(hour_from, today.year + 1) for m in range(1, 13) if (y, m) <= (today.year, today.month)]
    hjobs = [(sym, ym) for ym in months for sym, _ in SYMS]
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda j: cached(f"{j[0]}_h_{j[1][0]}-{j[1][1]:02d}", lambda: bi5(
            f"https://datafeed.dukascopy.com/datafeed/{j[0]}/{j[1][0]}/{j[1][1] - 1:02d}/BID_candles_hour_1.bi5", utc(*j[1]))), hjobs))
    days = [today - dt.timedelta(k) for k in range(1, (today - min_from).days + 1)]
    djobs = [(sym, d) for d in days if d.weekday() != 5 for sym, _ in SYMS]
    def one(j):
        if time.time() > stop and not os.path.exists(os.path.join(CACHE, f"{j[0]}_m_{j[1].isoformat()}.npy")): return None
        d = j[1]
        return cached(f"{j[0]}_m_{d.isoformat()}", lambda: bi5(
            f"https://datafeed.dukascopy.com/datafeed/{j[0]}/{d.year}/{d.month - 1:02d}/{d.day:02d}/BID_candles_min_1.bi5", utc(d.year, d.month, d.day)))
    with cf.ThreadPoolExecutor(8) as ex: list(ex.map(one, djobs))
    for sym, name in SYMS:
        load = lambda pre: [np.load(os.path.join(CACHE, f)) for f in sorted(os.listdir(CACHE)) if f.startswith(f"{sym}_{pre}_")]
        hp, mp = load("h"), load("m")
        print(sym, "months", len(hp), "of", len(months), "| minute days", len(mp), flush=True)
        # a minute day the datafeed never answered is a gap in the series, like a weekend
        for parts, tfs in ((hp, (("1h", 36e5), ("4h", 144e5))), (mp, (("5m", 3e5), ("15m", 9e5)))):
            parts = [p for p in parts if len(p)]
            if not parts: continue
            m = np.concatenate(parts); m = m[np.argsort(m[:, 0])]
            t = m[:, 0].astype(np.int64); a = m[:, 1:6]
            for tf, ms in tfs: tt, aa = agg(t, a, int(ms)); save(f"duka_{name}_{tf}", tt, aa)

# ---------------------------------------------------------------- Yahoo
def yahoo(sym, iv, rng):
    j = curl(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval={iv}&range={rng}")
    try:
        r = j["chart"]["result"][0]; q = r["indicators"]["quote"][0]
        rows = [[t * 1000, o, h, l, c, v or 0] for t, o, h, l, c, v in zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]) if None not in (o, h, l, c)]
        a = np.array(rows, float); return a[:, 0].astype(np.int64), a[:, 1:6]
    except Exception as e: print("yahoo fail", sym, iv, e, flush=True); return None

def stitch(fut, cash):
    """NQ=F jumps at every quarterly roll (the next contract trades a quarter of carry higher). Ratio back-adjustment: at each roll
    the futures/cash basis steps; older bars are scaled by that step, so the series is one continuous market. Roll = the day the
    daily median basis (vs ^NDX, same hours) moves by more than 0.25% inside the roll weeks (Mar/Jun/Sep/Dec, days 5-20)."""
    # daily closes (NQ=F 1d vs ^NDX 1d): the cash index's hourly bars start at :30 and never line up with the futures' :00 bars
    (tf, af), ((tdf, adf), (tdc, adc)) = fut, cash
    ci = {int(t // 864e5): c for t, c in zip(tdc, adc[:, 3])}
    day = tf // 864e5; med = {}
    for t, c in zip(tdf, adf[:, 3]):
        x = ci.get(int(t // 864e5))
        if x: med[int(t // 864e5)] = c / x
    ds = sorted(med)
    adj = np.ones(len(tf)); rolls = []
    for a, b in zip(ds, ds[1:]):
        D = dt.datetime.fromtimestamp(b * 86400, dt.timezone.utc).date()
        step = med[b] / med[a]
        if D.month in (3, 6, 9, 12) and 5 <= D.day <= 20 and abs(step - 1) > 0.0025:
            adj[day < b] *= step; rolls.append((D.isoformat(), round((step - 1) * 100, 3)))
    a = af.copy(); a[:, :4] *= adj[:, None]
    print("NQ=F rolls stitched:", rolls, flush=True)
    return tf, a

# ---------------------------------------------------------------- Hyperliquid xyz + Kraken Futures
def hl(coin, iv):
    j = curl("https://api.hyperliquid.xyz/info", json.dumps({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": 0}}))
    if isinstance(j, list) and j:
        a = np.array([[c["t"], float(c["o"]), float(c["h"]), float(c["l"]), float(c["c"]), float(c["v"])] for c in j])
        save(f"hl_{coin.replace(':', '-')}_{iv}", a[:, 0], a[:, 1:6])

def kraken(sym, iv):
    ms = {"5m": 3e5, "15m": 9e5, "1h": 36e5, "4h": 144e5}[iv]; rows = []; frm = 1704067200
    while True:
        j = curl(f"https://futures.kraken.com/api/charts/v1/trade/{sym}/{iv}?from={frm}&to={int(time.time())}")
        if not isinstance(j, dict) or not j.get("candles"): break
        rows += [[c["time"], float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"]), float(c.get("volume", 0))] for c in j["candles"]]
        if not j.get("more_candles"): break
        frm = int(j["candles"][-1]["time"] // 1000 + ms // 1000)
    if rows: a = np.array(rows); save(f"kraken_{sym}_{iv}", a[:, 0], a[:, 1:6])

if __name__ == "__main__":
    what = sys.argv[3] if len(sys.argv) > 3 else "all"
    if what in ("all", "live"):
        for c in ("xyz:XYZ100", "xyz:GOLD"):
            for iv in ("5m", "15m", "1h", "4h"): hl(c, iv)
        for s in ("PF_US100USD", "PF_XAUUSD"):
            for iv in ("5m", "15m", "1h", "4h"): kraken(s, iv)
    if what in ("all", "live", "yahoo"):
        for s in ("NQ=F", "MNQ=F", "GC=F", "MGC=F"):
            n = s.replace("=", "")
            for iv, rng in (("5m", "60d"), ("15m", "60d")):
                r = yahoo(s, iv, rng); r and save(f"yahoo_{n}_{iv}", *r)
            r = yahoo(s, "60m", "730d")
            if r:
                save(f"yahoo_{n}_1h", *r)
                if s == "NQ=F":
                    fd, cd = yahoo("NQ=F", "1d", "5y"), yahoo("^NDX", "1d", "5y")
                    if fd and cd: save("yahoo_NQFstitched_1h", *stitch(r, (fd, cd)))
            time.sleep(2)
    if what in ("all", "duka"):
        dukascopy(minutes=float(os.environ.get("DUKA_MINUTES", "0")) or None)
    print("DONE", flush=True)
