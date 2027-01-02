# Today's CRT 9:45 call from Kraken's own futures candles (the venue Alex trades). Run at/after 09:46 New York (16:46 Athens).
#   python3 today.py PF_XBTUSD PF_XAUUSD
# Rule (the version that held up in the test, see SKILL.md): previous 4H candle = 02:00-06:00 New York. Between 06:00 and 09:45
# price swept exactly one side AND the 09:45 close is back inside the 4H range. Swept the low -> LONG, target the 4H high,
# stop under the sweep low. Swept the high -> SHORT, target the 4H low, stop over the sweep high. Otherwise: no trade today.
import json, sys, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
NY, ATH = ZoneInfo("America/New_York"), ZoneInfo("Europe/Athens")
def candles(sym, frm):
    u = f"https://futures.kraken.com/api/charts/v1/trade/{sym}/1m?from={int(frm)}"
    c = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"user-agent": "crt"}), timeout=20))["candles"]
    return [(dt.datetime.fromtimestamp(x["time"] / 1000, NY), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])) for x in c]
now = dt.datetime.now(NY); day = now.date()
start = dt.datetime(day.year, day.month, day.day, 2, 0, tzinfo=NY).timestamp()
for sym in sys.argv[1:] or ["PF_XBTUSD", "PF_XAUUSD"]:
    C = []; frm = start
    while True:  # the API returns a limited number of candles per call
        part = candles(sym, frm); part = [x for x in part if not C or x[0] > C[-1][0]]
        if not part: break
        C += part; frm = part[-1][0].timestamp() + 60
        if len(part) < 50 or C[-1][0] >= now - dt.timedelta(minutes=2): break
    p4 = [x for x in C if 2 <= x[0].hour < 6]; pre = [x for x in C if 6 <= x[0].hour and (x[0].hour, x[0].minute) < (9, 45)]
    at = [x for x in C if (x[0].hour, x[0].minute) == (9, 44)]
    if len(p4) < 100 or len(pre) < 100 or not at: print(json.dumps({"sym": sym, "call": None, "why": "not enough candles yet", "n": len(C)})); continue
    H, L = max(x[2] for x in p4), min(x[3] for x in p4); ph, pl = max(x[2] for x in pre), min(x[3] for x in pre); last = at[-1][4]
    r = {"sym": sym, "range4h": [L, H], "sweptLow": pl < L, "sweptHigh": ph > H, "close945": last, "price": C[-1][4],
         "athens": dt.datetime.now(ATH).strftime("%H:%M")}
    if (pl < L) == (ph > H): r.update(call=None, why="swept both sides or neither")
    elif not (L < last < H): r.update(call=None, why="09:45 close is not back inside the 4H range")
    else:
        side = "long" if pl < L else "short"; buf = (H - L) * 0.03
        stop = pl - buf if side == "long" else ph + buf; tgt = H if side == "long" else L; e = C[-1][4]
        risk = abs(e - stop); rr = abs(tgt - e) / risk if risk else 0
        r.update(call=side, entry=e, stop=round(stop, 2), target=tgt, R=round(rr, 2), sizeFor100usd=round(100 / risk, 4) if risk else None)
        if (tgt - e) * (1 if side == "long" else -1) <= 0: r.update(call=None, why="price already at the target")
        elif (e - stop) * (1 if side == "long" else -1) <= 0: r.update(call=None, why="price is already past the stop")
    print(json.dumps(r))
