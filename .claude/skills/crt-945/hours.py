# When does everybody trade? Average 1h range (% of price) and volume by Athens hour, last 30 days.
# BTC/ETH/SOL: Hyperliquid 1h candles. Gold: Kraken PF_XAUUSD 1h candles.
import json, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens")
def hl(coin):
    n = int(time.time() * 1000); b = json.dumps({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h", "startTime": n - 30 * 86400000, "endTime": n}}).encode()
    return [(x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["v"]) * float(x["c"])) for x in json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", b, {"content-type": "application/json"}), timeout=20))]
def kr(sym):
    out, frm = [], int(time.time()) - 30 * 86400
    while True:
        c = json.load(urllib.request.urlopen(urllib.request.Request(f"https://futures.kraken.com/api/charts/v1/trade/{sym}/1h?from={frm}", headers={"user-agent": "x"}), timeout=20))["candles"]
        c = [x for x in c if not out or x["time"] > out[-1][0]]
        if not c: break
        out += [(x["time"], float(x["open"]), float(x["high"]), float(x["low"]), float(x["volume"]) * float(x["close"])) for x in c]; frm = c[-1]["time"] // 1000 + 3600
        if len(c) < 20: break
    return out
for name, C in [("BTC", hl("BTC")), ("ETH", hl("ETH")), ("SOL", hl("SOL")), ("GOLD", kr("PF_XAUUSD"))]:
    rng, vol = {}, {}
    for t, o, h, l, v in C:
        d = dt.datetime.fromtimestamp(t / 1000, ATH)
        if d.weekday() >= 5 and name == "GOLD": continue
        rng.setdefault(d.hour, []).append((h - l) / o * 100); vol.setdefault(d.hour, []).append(v)
    avg = {k: sum(v) / len(v) for k, v in rng.items()}; av = {k: sum(v) / len(v) for k, v in vol.items()}
    mx = max(avg.values()); top = sorted(avg, key=lambda k: -avg[k])[:5]
    print(f"{name}: busiest hours (Athens) " + ", ".join(f"{k:02d}:00 ({avg[k]:.2f}%)" for k in top) + f" | quietest {min(avg, key=avg.get):02d}:00 ({min(avg.values()):.2f}%)")
    print("   " + " ".join(f"{k:02d}{'#' * round(8 * avg[k] / mx)}" for k in sorted(avg)))
