# CRT 9:45 test (reel Alex sent 23 Nov 2026). Previous 4H candle (NY-aligned from 18:00: the 02:00-06:00 ET candle when it is
# 09:45). Between 06:00 and 09:45 ET: low taken (and not the high) -> long; high taken (not the low) -> short.
# Enter at the open of the 09:46 two-minute candle, target the far side of the 4H candle, stop beyond the sweep extreme.
# Data: Yahoo 2m bars (last ~60 days). Cost per trade in price units given per symbol.
import json, sys, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
def bars(sym):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=2m&range=60d"
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"user-agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
    q = j["indicators"]["quote"][0]; out = []
    for i, t in enumerate(j["timestamp"]):
        if None in (q["open"][i], q["high"][i], q["low"][i], q["close"][i]): continue
        out.append((dt.datetime.fromtimestamp(t, NY), q["open"][i], q["high"][i], q["low"][i], q["close"][i]))
    return out
def run(sym, cost, maxR=None):
    B = bars(sym); days = sorted({b[0].date() for b in B if b[0].weekday() < 5}); res = []
    for d in days:
        D = [b for b in B if b[0].date() == d]
        p4 = [b for b in D if 2 <= b[0].hour < 6]
        pre = [b for b in D if 6 <= b[0].hour and (b[0].hour, b[0].minute) < (9, 46)]
        post = [b for b in D if (b[0].hour, b[0].minute) >= (9, 46) and b[0].hour < 16]
        if len(p4) < 60 or len(pre) < 60 or not post: continue
        H, L = max(b[2] for b in p4), min(b[3] for b in p4)
        ph, pl = max(b[2] for b in pre), min(b[3] for b in pre)
        if (pl < L) == (ph > H): continue
        e = post[0][1]
        if pl < L: side, stop, tgt = 1, pl, H
        else: side, stop, tgt = -1, ph, L
        risk = (e - stop) * side
        if risk <= 0 or (tgt - e) * side <= 0: continue
        out = None
        for b in post:
            if (b[3] <= stop if side > 0 else b[2] >= stop): out = -1; break
            if (b[2] >= tgt if side > 0 else b[3] <= tgt): out = (tgt - e) * side / risk; break
        if out is None: out = (post[-1][4] - e) * side / risk
        out -= cost / risk; res.append((str(d), side, round(out, 2), round((tgt - e) * side / risk, 2)))
    n = len(res); s = sum(r[2] for r in res); w = sum(1 for r in res if r[2] > 0)
    print(f"{sym}: {n} trades, wins {w}, avg {s / n if n else 0:+.2f}R, total {s:+.1f}R")
    for r in res[-8:]: print("   ", r)
for sym, cost in [("NQ=F", 1.0), ("ES=F", 0.5), ("GC=F", 0.4), ("BTC-USD", 30.0)]:
    try: run(sym, cost)
    except Exception as ex: print(sym, "err", ex)
