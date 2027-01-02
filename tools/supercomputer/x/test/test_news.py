# python3 -m unittest discover -s tools/supercomputer/x/test -p "test_news.py"
import datetime as dt, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); X = os.path.dirname(HERE); sys.path.insert(0, X)
os.environ.setdefault("X_TMP", tempfile.mkdtemp()); os.environ.setdefault("X_JOURNAL_DIR", tempfile.mkdtemp())
import core, news  # noqa: E402
NY = core.ZoneInfo("America/New_York")
def ts(s): return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=NY).timestamp()
# real rows copied from ff_calendar_thisweek.json read 12 Dec 2026 (shape and values)
ROWS = [
    {"title": "Federal Funds Rate", "country": "USD", "date": "2026-12-09T14:00:00-05:00", "impact": "High"},
    {"title": "CPI m/m", "country": "USD", "date": "2026-12-10T08:30:00-05:00", "impact": "High"},
    {"title": "Unemployment Claims", "country": "USD", "date": "2026-12-10T08:30:00-05:00", "impact": "Medium"},
    {"title": "German ZEW", "country": "EUR", "date": "2026-12-08T05:00:00-05:00", "impact": "High"},
]
class News(unittest.TestCase):
    def test_parse_keeps_usd_high_only(self):
        ev = news.parse(ROWS); self.assertEqual([e[1] for e in ev], ["Federal Funds Rate", "CPI m/m"])
    def test_blocks_inside_window_only(self):
        self.assertTrue(news.check(ts("2026-12-10 08:25"), 10, 10, rows=ROWS)["blocked"])
        self.assertTrue(news.check(ts("2026-12-10 08:40"), 10, 10, rows=ROWS)["blocked"])
        self.assertFalse(news.check(ts("2026-12-10 08:41"), 10, 10, rows=ROWS)["blocked"])
        self.assertFalse(news.check(ts("2026-12-10 08:19"), 10, 10, rows=ROWS)["blocked"])
        self.assertFalse(news.check(ts("2026-12-08 05:00"), 10, 10, rows=ROWS)["blocked"])      # EUR is not in the list
    def test_unknown_calendar_blocks_usual_release_minutes(self):
        def broken(): raise OSError("no network")
        os.environ["X_CLOCK"] = "2026-12-14 15:30"; core._OFF = None                           # Monday 08:30 New York
        try:
            for f in os.listdir(os.environ["X_TMP"]):
                if f.startswith("x-news-week"): os.remove(os.path.join(os.environ["X_TMP"], f))
            r = news.check(ts("2026-12-14 08:31"), 10, 10, fetch=broken)
            self.assertEqual((r["calendar"], r["blocked"]), ("unknown", True))
            self.assertFalse(news.check(ts("2026-12-14 09:00"), 10, 10, fetch=broken)["blocked"])
        finally:
            os.environ.pop("X_CLOCK", None); core._OFF = None
    def test_last_weeks_file_is_not_this_weeks(self):
        self.assertTrue(news.covers(ROWS, ts("2026-12-11 12:00")))
        self.assertFalse(news.covers(ROWS, ts("2026-12-14 12:00")))
if __name__ == "__main__": unittest.main()
