#!/usr/bin/env python3
"""Fetch Hyperliquid perp candles (15m: last 5000 bars, about 52 days; 1h: last 5000 bars, about 208 days) and hourly
funding for the meme perps plus BTC/ETH. Read-only public info API, about 1 call/s. Cache: /home/user/degen-rec/perps/*.json.gz
Field names read from a live response: candle {t,T,s,i,o,c,h,l,v,n} strings; funding {coin,fundingRate,premium,time}."""
import json, gzip, os, time, urllib.request, sys
API = "https://api.hyperliquid.xyz/info"; OUT = "/home/user/degen-rec/perps"
MEMES = ["kPEPE","kSHIB","kBONK","WIF","kFLOKI","BOME","POPCAT","TURBO","BRETT","kNEIRO","GOAT","MOODENG","PNUT",
         "PENGU","FARTCOIN","SPX","MELANIA","USELESS","PEOPLE","MEME"]   # never DOGE, never TRUMP
COINS = MEMES + ["BTC", "ETH"]
def post(body):
    for k in range(5):
        try:
            r = urllib.request.Request(API, json.dumps(body).encode(), {"Content-Type": "application/json"})
            d = json.load(urllib.request.urlopen(r, timeout=30)); time.sleep(1.0); return d
        except Exception as e:
            print("retry", e, file=sys.stderr); time.sleep(5 * (k + 1))
    raise SystemExit("API failed")
def save(name, d):
    with gzip.open(f"{OUT}/{name}.json.gz", "wt") as f: json.dump(d, f)
def load(name):
    with gzip.open(f"{OUT}/{name}.json.gz", "rt") as f: return json.load(f)
def candles(coin, iv, days):
    now = int(time.time() * 1000)
    d = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": now - days * 86400000, "endTime": now}})
    return [[c["t"], float(c["o"]), float(c["h"]), float(c["l"]), float(c["c"]), float(c["v"])] for c in d]
def funding(coin, days):
    now = int(time.time() * 1000); st = now - days * 86400000; out = []
    while st < now:
        d = post({"type": "fundingHistory", "coin": coin, "startTime": st})
        if not d: break
        out += [[x["time"], float(x["fundingRate"])] for x in d]
        nst = d[-1]["time"] + 1
        if nst <= st or len(d) < 500: break
        st = nst
    return out
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for c in COINS:
        save(f"{c}_15m", candles(c, "15m", 60)); save(f"{c}_1h", candles(c, "1h", 215)); save(f"{c}_fund", funding(c, 215))
        print(c, len(load(f"{c}_15m")), len(load(f"{c}_1h")), len(load(f"{c}_fund")), flush=True)
