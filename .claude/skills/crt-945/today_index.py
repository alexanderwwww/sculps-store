# Today's CRT 9:45 call on the index futures it was made for (Alex, 23 Nov 2026: "day trade today on TradingView, train, test the
# strategies, then we get funded"). Yahoo 2m bars of NQ=F / ES=F (CME data on Yahoo can run ~10 min late: run at 09:57 New York,
# 16:57 Athens, and enter at the live price only if it is still on the right side of the stop). Same rule as today.py: previous
# 4H = 02:00-06:00 New York; 06:00-09:45 swept exactly one side; the 09:45 close is back inside -> trade toward the far side.
#   python3 today_index.py NQ=F ES=F
import json, sys, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
TV = {"NQ=F": "OANDA:NAS100USD", "ES=F": "OANDA:SPX500USD"}
for sym in sys.argv[1:] or ["NQ=F", "ES=F"]:
    j = json.load(urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=2m&range=1d", headers={"user-agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
    q = j["indicators"]["quote"][0]; B = []
    for i, t in enumerate(j["timestamp"]):
        if None in (q["open"][i], q["high"][i], q["low"][i], q["close"][i]): continue
        B.append((dt.datetime.fromtimestamp(t, NY), q["open"][i], q["high"][i], q["low"][i], q["close"][i]))
    d = dt.datetime.now(NY).date(); B = [b for b in B if b[0].date() == d]
    p4 = [b for b in B if 2 <= b[0].hour < 6]; pre = [b for b in B if 6 <= b[0].hour and (b[0].hour, b[0].minute) < (9, 46)]
    r = {"sym": sym, "tv": TV.get(sym), "lastBar": B[-1][0].strftime("%H:%M NY") if B else None}
    if len(p4) < 60 or len(pre) < 60: r.update(call=None, why=f"not enough bars yet ({len(p4)}/{len(pre)})"); print(json.dumps(r)); continue
    H, L = max(b[2] for b in p4), min(b[3] for b in p4); ph, pl = max(b[2] for b in pre), min(b[3] for b in pre); last = pre[-1][4]; px = B[-1][4]
    r.update(range4h=[L, H], sweptLow=pl < L, sweptHigh=ph > H, close945=last, price=px)
    if (pl < L) == (ph > H): r.update(call=None, why="swept both sides or neither")
    elif not (L < last < H): r.update(call=None, why="09:45 close not back inside the 4H range")
    else:
        s = 1 if pl < L else -1; stop = (pl if s > 0 else ph) - s * 0.03 * (H - L); tgt = H if s > 0 else L
        if (px - stop) * s <= 0: r.update(call=None, why="price already past the stop")
        elif (tgt - px) * s <= 0: r.update(call=None, why="price already at the target")
        else: r.update(call="long" if s > 0 else "short", entry=px, stop=round(stop, 2), target=tgt, R=round(abs(tgt - px) / abs(px - stop), 2))
    print(json.dumps(r))
