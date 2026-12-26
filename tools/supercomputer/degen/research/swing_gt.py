"""GeckoTerminal public API helper for the swing study (25 Nov 2026). Rate-limited (~30/min): sleeps, retries 429.
OHLCV rows as returned by the API: [ts, open, high, low, close, volume_usd], newest first. Public API: last 180 days only."""
import json, time, gzip, os, urllib.request, urllib.error
BASE = "https://api.geckoterminal.com/api/v2"
CACHE = "/home/user/degen-rec/swing"
_last = [0.0]
def get(path, gap=2.6, tries=8):
    for i in range(tries):
        w = gap - (time.time() - _last[0])
        if w > 0: time.sleep(w)
        _last[0] = time.time()
        req = urllib.request.Request(BASE + path, headers={"Accept": "application/json", "User-Agent": "swing-study/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r: d = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(15 + 10 * i); continue
            if e.code in (500, 502, 503, 504): time.sleep(5); continue
            raise
        except Exception: time.sleep(5); continue
        if isinstance(d, dict) and "status" in d and "data" not in d:   # 429 delivered with 200 body
            time.sleep(15 + 10 * i); continue
        return d
    raise RuntimeError("gave up " + path)
def save(name, obj):
    os.makedirs(CACHE, exist_ok=True)
    with gzip.open(os.path.join(CACHE, name), "wt") as f: json.dump(obj, f, separators=(",", ":"))
def load(name):
    p = os.path.join(CACHE, name)
    if not os.path.exists(p): return None
    with gzip.open(p, "rt") as f: return json.load(f)
def ohlcv(pool, tf="minute", agg=5, limit=1000, before=None, token=None):
    q = f"/networks/solana/pools/{pool}/ohlcv/{tf}?aggregate={agg}&limit={limit}&currency=usd"
    if before: q += f"&before_timestamp={int(before)}"
    if token: q += f"&token={token}"
    return get(q)["data"]["attributes"]["ohlcv_list"]
