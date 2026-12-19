# Alex's trading schedule, one source for every bot and the GTA timer banner (24 Nov 2026: "I won't remember all that, learn it
# and do a timer"; "it's also crypto, not just day trading"). Athens time, Mon-Fri.
# Crypto: 6 years of BTC 5m volume (btc-whales): 15:00-19:00 holds 29% of the day's volume, 22:00-01:00 the second turn.
# Nasdaq / funded: New York open 16:30, the 9:45 candle (crt-945) at 16:45.
import datetime as dt
from zoneinfo import ZoneInfo
TZ = ZoneInfo("Europe/Athens")
# market -> [(start, end, name, size factor)]. An end past midnight belongs to the session that started the day before.
# The windows live in Alex's ONE settings file (x/settings.json "schedule"); the values below are only the fallback if that
# file cannot be read, and they are the same council numbers (24 Nov: night 22:00-01:00 full size, day 15:00-19:00 half).
import json as _json, os as _os
_DEFAULT = {
    "CRYPTO": [("22:00", "01:00", "CRYPTO NIGHT", 1.0), ("15:00", "19:00", "CRYPTO DAY", 0.5)],
    "NASDAQ": [("16:30", "18:30", "NASDAQ TIME", 1.0)],
}
def _load():
    f = _os.environ.get("X_SETTINGS") or _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "x", "settings.json")
    try:
        sc = _json.load(open(f))["schedule"]
        return {k: [tuple(w) for w in v] for k, v in sc.items() if not k.startswith("_")}
    except Exception: return dict(_DEFAULT)
MARKETS = _load()
WINDOWS = MARKETS["CRYPTO"]  # the default for the crypto bots (hlauto, krakenscan, hlscalp)
NQ = ("16:45", "17:00")  # the Nasdaq 9:45 candle
def _m(s): h, m = s.split(":"); return int(h) * 60 + int(m)
def now(t=None, market="CRYPTO"):
    t = t or dt.datetime.now(TZ); mins = t.hour * 60 + t.minute
    for st, en, name, f in MARKETS[market]:
        a, b = _m(st), _m(en)
        if a < b: inside, day = a <= mins < b, t.weekday()
        else: inside, day = (True, t.weekday()) if mins >= a else (mins < b, (t.weekday() - 1) % 7)
        if inside and day < 5:  # the session's start day must be Mon-Fri
            return {"on": True, "name": name, "size": f}
    return {"on": False, "name": "NO TRADES", "size": 0.0}
def size(t=None, market="CRYPTO"): return now(t, market)["size"]
if __name__ == "__main__":
    for s in ["2026-11-24 14:59", "2026-11-24 15:00", "2026-11-24 16:30", "2026-11-24 18:45", "2026-11-24 19:00", "2026-11-24 23:00",
              "2026-11-25 00:30", "2026-11-25 01:00", "2026-11-28 17:00", "2026-11-28 00:30", "2026-11-29 00:30"]:
        t = dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        print(s, "crypto", now(t)["name"], size(t), "| nasdaq", now(t, "NASDAQ")["name"])
