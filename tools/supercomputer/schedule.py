# Alex's trading schedule, one source for every bot and the TRADING TIME banner (24 Nov 2026: "I won't remember all that, learn it
# and do a timer"). Athens time, Mon-Fri. From 6 years of BTC 5m volume (btc-whales) and the CRT 9:45 test. reborn/SKILL.md has the table.
import datetime as dt
from zoneinfo import ZoneInfo
TZ = ZoneInfo("Europe/Athens")
# (start "HH:MM", end "HH:MM", name, size factor). An end past midnight belongs to the window that started the day before.
WINDOWS = [("16:30", "18:30", "TRADING TIME", 1.0), ("22:00", "01:00", "NIGHT SESSION", 0.5)]
NQ = ("16:45", "17:00")  # the Nasdaq 9:45 candle, inside the main window
def _m(s): h, m = s.split(":"); return int(h) * 60 + int(m)
def now(t=None):
    t = t or dt.datetime.now(TZ); mins = t.hour * 60 + t.minute
    for st, en, name, f in WINDOWS:
        a, b = _m(st), _m(en)
        if a < b: inside, day = a <= mins < b, t.weekday()
        else: inside, day = (mins >= a, t.weekday()) if mins >= a else (mins < b, (t.weekday() - 1) % 7)
        if inside and day < 5:  # the session's start day must be Mon-Fri
            return {"on": True, "name": name, "size": f}
    return {"on": False, "name": "NO TRADES", "size": 0.0}
def size(t=None): return now(t)["size"]
if __name__ == "__main__":
    for s in ["2026-11-24 16:29", "2026-11-24 16:30", "2026-11-24 18:29", "2026-11-24 18:30", "2026-11-24 23:00", "2026-11-25 00:30",
              "2026-11-25 01:00", "2026-11-28 17:00", "2026-11-28 23:00", "2026-11-29 00:30", "2026-11-28 00:30", "2026-11-30 17:00"]:
        print(s, now(dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)))
