# X news: the high-impact economic calendar, so no futures rule enters (or holds) through red-folder news.
#   Why: Lucid's own rules (support.lucidtrading.com article 11404728, read 12 Dec 2026): "Trading red folder news on the
#   LucidDaily is a hard breach"; Flex, Pro and Direct allow it. Red folder = ForexFactory "High" impact.
#   Source: ForexFactory's public weekly JSON (nfs.faireconomy.media/ff_calendar_thisweek.json; fields title, country, date with
#   the New York offset, impact High/Medium/Low/Holiday; read 12 Dec 2026). Fetched at most once an hour, cached under X_TMP.
#   If the calendar cannot be read for the current week, the answer is "unknown" and the caller blocks the usual US release
#   windows (FALLBACK) instead of trading blind.
import datetime as dt, json, os, time, urllib.request
import core
URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
NY = core.ZoneInfo("America/New_York")
# the usual US release minutes (New York clock), used only when the calendar is unknown: 08:30 data, 10:00 data, 14:00 Fed
FALLBACK = [(8, 30), (10, 0), (14, 0)]

def _cache(): return core.tmp("x-news-week.json")

def _fetch():
    req = urllib.request.Request(os.environ.get("X_NEWS_URL", URL), headers={"User-Agent": "Mozilla/5.0"})  # X_NEWS_URL: the simulation's stand-in
    with urllib.request.urlopen(req, timeout=20) as r: return json.loads(r.read().decode())

def parse(rows, countries=("USD",), impacts=("High",)):
    """calendar rows -> sorted [(epoch_s, title, country, impact)] for the chosen countries and impacts"""
    out = []
    for e in rows or []:
        try:
            if e.get("country") not in countries or e.get("impact") not in impacts: continue
            t = dt.datetime.fromisoformat(e["date"]).timestamp()
            out.append((t, e.get("title", "?"), e.get("country"), e.get("impact")))
        except Exception: continue
    return sorted(out)

def covers(rows, t_s):
    """True when the calendar holds events in the same Sunday-Saturday week as t_s (New York clock)"""
    d = dt.datetime.fromtimestamp(t_s, NY).date(); start = d - dt.timedelta(days=(d.weekday() + 1) % 7)
    for e in rows or []:
        try:
            ed = dt.datetime.fromisoformat(e["date"]).astimezone(NY).date()
            if start <= ed < start + dt.timedelta(days=7): return True
        except Exception: continue
    return False

def calendar(max_age_s=3600, fetch=None):
    """the week's rows, or None when the current week cannot be read. fetch= is injectable for tests and the simulation."""
    p = _cache(); rows = None
    try:
        if time.time() - os.stat(p).st_mtime < max_age_s: rows = json.load(open(p))
    except Exception: rows = None
    if rows is None or not covers(rows, core.now_s()):
        try:
            got = (fetch or _fetch)()
            if isinstance(got, list):
                json.dump(got, open(p + ".tmp", "w")); os.replace(p + ".tmp", p); rows = got
        except Exception as e:
            core.journal("news", "calendar_error", error=str(e)[:200])
            try: rows = json.load(open(p))
            except Exception: rows = None
    return rows if rows is not None and covers(rows, core.now_s()) else None

def window(t_s, events, before_min, after_min):
    """the event whose [t - before, t + after] window holds t_s, else None"""
    for (et, title, c, imp) in events:
        if et - before_min * 60 <= t_s <= et + after_min * 60: return {"t": et, "title": title, "country": c, "impact": imp}
    return None

def fallback_window(t_s, before_min, after_min):
    d = dt.datetime.fromtimestamp(t_s, NY)
    if d.weekday() >= 5: return None
    for h, m in FALLBACK:
        et = d.replace(hour=h, minute=m, second=0, microsecond=0).timestamp()
        if et - before_min * 60 <= t_s <= et + after_min * 60: return {"t": et, "title": f"usual {h:02d}:{m:02d} New York release (calendar unknown)", "country": "USD", "impact": "High?"}
    return None

def check(t_s=None, before_min=10, after_min=10, countries=("USD",), rows=None, fetch=None):
    """-> {"blocked": bool, "event": {...}|None, "calendar": "ok"|"unknown"}. Blocks inside any High event window; with no
    calendar for this week, blocks the usual US release windows."""
    t_s = core.now_s() if t_s is None else t_s
    rows = calendar(fetch=fetch) if rows is None else rows
    if rows is None:
        ev = fallback_window(t_s, before_min, after_min)
        return {"blocked": ev is not None, "event": ev, "calendar": "unknown"}
    ev = window(t_s, parse(rows, countries), before_min, after_min)
    return {"blocked": ev is not None, "event": ev, "calendar": "ok"}

def next_event(t_s=None, countries=("USD",), rows=None, fetch=None):
    t_s = core.now_s() if t_s is None else t_s
    rows = calendar(fetch=fetch) if rows is None else rows
    for (et, title, c, imp) in parse(rows, countries):
        if et >= t_s: return {"t": et, "title": title, "in_min": round((et - t_s) / 60, 1)}
    return None
