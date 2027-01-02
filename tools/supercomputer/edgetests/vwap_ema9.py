import json, urllib.request, time, datetime as dt
from zoneinfo import ZoneInfo
def hl(body):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=json.dumps(body).encode(), headers={"content-type": "application/json"}), timeout=20))
        except Exception: time.sleep(3 * (i + 1))
def bars_hl(coin, iv, days):
    now = int(time.time() * 1000); st = now - days * 86400000; K = []
    while st < now:
        c = hl({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": st, "endTime": now}})
        if not c: break
        K += [(x["t"] // 1000, float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"])) for x in c if x["T"] < now and (not K or x["t"] // 1000 > K[-1][0])]
        st = c[-1]["T"] + 1
        if len(c) < 100: break
    return K
def bars_y(sym, iv):
    j = json.load(urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval={iv}&range=60d", headers={"user-agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
    q = j["indicators"]["quote"][0]
    return [(t, q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i] or 0) for i, t in enumerate(j["timestamp"]) if q["close"][i] is not None]
def run(K, cost, sess_key, both=True):
    ema = None; a = 2 / 10; pv = vv = 0; sess = None; pos = 0; ent = 0; R = []; prev_d = None
    for t, o, h, l, c, v in K:
        s = sess_key(t)
        if s != sess: sess = s; pv = vv = 0
        tp = (h + l + c) / 3; pv += tp * max(v, 1e-9); vv += max(v, 1e-9); vw = pv / vv
        ema = c if ema is None else ema + a * (c - ema)
        d = 1 if ema > vw else -1
        if pos == 1 and c < ema: R.append(c / ent - 1 - cost); pos = 0
        elif pos == -1 and c > ema: R.append(ent / c - 1 - cost); pos = 0
        if pos == 0 and prev_d is not None:
            if d == 1 and c > ema: pos, ent = 1, c
            elif both and d == -1 and c < ema: pos, ent = -1, c
        prev_d = d
    return R
def show(name, R):
    if not R: print(name, "no trades"); return
    n = len(R); h = n * 2 // 3; f = lambda X: sum(X) / len(X) * 1e4 if X else 0
    print(f"{name:28s} trades {n:5d} win {sum(r > 0 for r in R) / n:.0%} avg {f(R):+.1f}bp  first2/3 {f(R[:h]):+.1f}bp last1/3 {f(R[h:]):+.1f}bp  total {sum(R) * 100:+.1f}%")
utc_day = lambda t: t // 86400
ny_day = lambda t: dt.datetime.fromtimestamp(t, ZoneInfo("America/New_York")).date()
for coin in ["BTC", "ETH", "SOL", "HYPE", "XRP"]:
    for iv, days in (("5m", 17), ("15m", 50)):
        K = bars_hl(coin, iv, days)
        show(f"{coin} {iv} long+short", run(K, 0.0011, utc_day)); show(f"{coin} {iv} long only", run(K, 0.0011, utc_day, False))
for sym in ["NQ=F", "ES=F"]:
    K = bars_y(sym, "5m"); pt = 0.25 if sym == "ES=F" else 0.25
    show(f"{sym} 5m long+short", run(K, 0.00012, ny_day)); show(f"{sym} 5m long only", run(K, 0.00012, ny_day, False))
