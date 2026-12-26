"""Downloads the free history the pattern memory is built from. Raw candles only, compressed.
Sources (all public, no key): data-api.binance.vision klines, Yahoo Finance v8 chart, Hyperliquid candleSnapshot.
Usage: python3 fetch.py OUTDIR"""
import json, os, sys, time, urllib.request, concurrent.futures as cf
import numpy as np
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}

def get(url, data=None, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={**UA, **({"content-type": "application/json"} if data else {})})
            with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())
        except Exception as e:
            if i == tries - 1: print("FAIL", url[:120], e, flush=True); return None
            time.sleep(2 + i * 4)

def save(name, rows):
    a = np.array(rows, dtype=np.float64)
    if len(a) < 300: print("skip", name, len(a), flush=True); return
    _, idx = np.unique(a[:, 0], return_index=True); a = a[idx]
    np.savez_compressed(os.path.join(OUT, name + ".npz"), t=a[:, 0].astype(np.int64), ohlcv=a[:, 1:6].astype(np.float32))
    print("saved", name, len(a), flush=True)

BIN_START = 1502928000000  # 2017-08-17, first Binance klines
def binance(sym, iv):
    rows, start = [], BIN_START
    while True:
        k = get(f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval={iv}&startTime={start}&limit=1000")
        if not k: break
        rows += [[r[0], float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])] for r in k]
        if len(k) < 1000: break
        start = k[-1][0] + 1
    save(f"binance_{sym}_{iv}", rows)

def curl_json(url, tries=5):
    # Yahoo answers urllib with 429 but curl with 200 (seen 26 Nov 2026 from the container), so Yahoo goes through curl
    import subprocess
    for i in range(tries):
        r = subprocess.run(["curl", "-s", "-m", "40", "-A", "Mozilla/5.0", "-w", "\n%{http_code}", url], capture_output=True, text=True)
        body, _, code = r.stdout.rpartition("\n")
        if code == "200":
            try: return json.loads(body)
            except Exception: pass
        time.sleep(3 + i * 5)
    print("FAIL", url[:120], code, flush=True); return None

def yahoo(sym, iv, rng):
    span = f"period1=946684800&period2={int(time.time())}" if rng == "max" else f"range={rng}"
    j = curl_json(f"https://query{1 + (hash(sym + iv) & 1)}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?interval={iv}&{span}")
    try:
        r = j["chart"]["result"][0]; q = r["indicators"]["quote"][0]
        rows = [[t * 1000, o, h, l, c, v or 0] for t, o, h, l, c, v in zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]) if None not in (o, h, l, c)]
        save(f"yahoo_{sym.replace('=', '').replace('^', '')}_{iv}", rows)
    except Exception as e: print("yahoo fail", sym, iv, e, flush=True)
    time.sleep(3)

def hl(coin, iv):
    j = get("https://api.hyperliquid.xyz/info", json.dumps({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": 0}}).encode())
    if j: save(f"hl_{coin.replace(':', '-')}_{iv}", [[c["t"], float(c["o"]), float(c["h"]), float(c["l"]), float(c["c"]), float(c["v"])] for c in j])

import urllib.parse
if __name__ == "__main__":
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    if only == "5m":   # v2: the 5-minute charts Alex trades (Binance since 2025, Hyperliquid 5000 bars, Yahoo 60 days)
        BIN_START = 1735689600000
        with cf.ThreadPoolExecutor(3) as ex: list(ex.map(lambda p: binance(p, "5m"), ["BTCUSDT", "ETHUSDT", "SOLUSDT"]))
        for c in ["BTC", "ETH", "SOL", "xyz:XYZ100", "xyz:GOLD"]: hl(c, "5m")
        for s in ["NQ=F", "GC=F", "ES=F", "SPY", "QQQ", "AAPL", "NVDA", "TSLA", "MSFT"]: yahoo(s, "5m", "60d")
        print("DONE", flush=True); sys.exit(0)
    pairs = [] if only.startswith("yahoo") else ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","LINKUSDT","LTCUSDT","DOTUSDT","TRXUSDT","BCHUSDT","ATOMUSDT","PAXGUSDT","NEARUSDT"]
    jobs = [(p, iv) for p in pairs for iv in ("15m", "1h", "4h", "1d")]
    with cf.ThreadPoolExecutor(6) as ex: list(ex.map(lambda a: binance(*a), jobs))
    for c in ([] if only.startswith("yahoo") else ["BTC","ETH","SOL","HYPE","xyz:XYZ100","xyz:GOLD"]):
        for iv in ("15m","1h","4h"): hl(c, iv)
    ysyms = ["GC=F","NQ=F","ES=F","YM=F","CL=F","SI=F","SPY","QQQ","AAPL","NVDA","TSLA","MSFT","AMZN","META","GOOGL","^GSPC","^NDX"]
    for s in ysyms:
        yahoo(s, "1d", "max")   # range=max quietly returns 3-month bars, so daily asks for an explicit window
        if only != "yahoo-1d": yahoo(s, "1h", "730d"); yahoo(s, "15m", "60d")
    print("DONE", flush=True)
