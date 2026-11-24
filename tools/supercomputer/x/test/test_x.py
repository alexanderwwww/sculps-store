# Offline unit tests for Supercomputer X (the full job is x/test/sim.mjs). python3 -m unittest discover -s tools/supercomputer/x/test
import json, os, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); X = os.path.dirname(HERE); sys.path.insert(0, X)
os.environ["X_TMP"] = tempfile.mkdtemp(); os.environ["X_JOURNAL_DIR"] = tempfile.mkdtemp()
import core, strategies as ST, learn, calc, readers, schedule  # noqa: E402
SCEN = os.path.join(HERE, "scenario.py")

class Core(unittest.TestCase):
    def test_timeout_is_never_success(self):
        for bad in ({"timeout": True, "id": "x"}, {"hung": True}, {"skipped": "quiet"}, {"error": "no"}, None):
            with self.assertRaises(core.CursorError): core.must(bad, "step")
        self.assertEqual(core.must({"clicked": 1}, "step"), {"clicked": 1})
    def test_quiet_never_fronts(self):
        open(core.tmp("quiet"), "w").close()
        try: self.assertEqual(core.line({"type": "front", "host": "x"}), {"skipped": "quiet"})
        finally: os.remove(core.tmp("quiet"))
    def test_dry_presses_only_on_a_local_line(self):
        os.environ["AGENT_LINE"] = core.REAL_LINE; self.assertFalse(core.local_line())
        os.environ["AGENT_LINE"] = "http://127.0.0.1:9/agent"; self.assertTrue(core.local_line())
    def test_lock_per_account(self):
        with core.Lock("hyperliquid"):
            with self.assertRaises(core.Busy):
                with core.Lock("hyperliquid"): pass
            with core.Lock("kraken"): pass

class Settings(unittest.TestCase):
    def test_council_sizes_in_one_file(self):
        S = readers.settings()
        self.assertEqual((S["hyperliquid"]["risk_pct_per_stop"], S["hyperliquid"]["max_leverage"]), (0.015, 3))
        self.assertEqual((S["kraken"]["max_risk_per_trade_usd"], S["kraken"]["death_line_usd"]), (25, 4850))
        self.assertEqual((S["tvpaper"]["max_risk_per_trade_usd"], S["tvpaper"]["day_stop_loss_usd"], S["tvpaper"]["day_stop_profit_usd"]), (150, -450, 900))
    def test_schedule_night_full_day_half(self):
        import datetime as dt
        t = lambda s: dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=schedule.TZ)
        self.assertEqual(schedule.size(t("2026-11-24 23:00")), 1.0); self.assertEqual(schedule.size(t("2026-11-24 16:00")), 0.5)
        self.assertEqual(schedule.size(t("2026-11-24 10:00")), 0.0); self.assertEqual(schedule.size(t("2026-11-28 23:00")), 0.0)
    def test_no_exchange_api_anywhere_in_x(self):
        for f in os.listdir(X):
            if f.endswith(".py"):
                src = open(os.path.join(X, f)).read()
                for bad in ("eth_account", "hyperliquid.exchange", "private_key", "/exchange\"", "api_key"): self.assertNotIn(bad, src, f)

class Strategies(unittest.TestCase):
    def test_daily_side_and_pullback(self):
        import subprocess
        d = json.loads(subprocess.run([sys.executable, SCEN, "trend", "2026-11-24 22:15"], capture_output=True, text=True).stdout)
        import datetime as dt
        now = int(dt.datetime(2026, 11, 24, 22, 15, tzinfo=schedule.TZ).timestamp() * 1000)
        P = core.settings()["strategies"]["daily_trend"]
        e = ST.daily_trend([tuple(b) for b in d["ETH"]["1d"]], ST.closed([tuple(b) for b in d["ETH"]["15m"]], 15, now), P)
        self.assertEqual(e["side"], 1); self.assertIsNotNone(e["pullback"])
        b = ST.daily_trend([tuple(b) for b in d["BTC"]["1d"]], ST.closed([tuple(b) for b in d["BTC"]["15m"]], 15, now), P)
        self.assertIsNone(b["pullback"])
    def test_mnq_stop_fits(self):
        import datetime as dt
        from zoneinfo import ZoneInfo
        o = int(dt.datetime(2026, 11, 24, 9, 30, tzinfo=ZoneInfo("America/New_York")).timestamp() * 1000)
        P = core.settings()["strategies"]["mnq_first5"]
        s, _ = ST.mnq_first5([(o, 100, 112, 99, 110, 1)], o + 6 * 60_000, P); self.assertEqual(s["pts"], 20)  # widened to 20
        s, why = ST.mnq_first5([(o, 100, 150, 99, 145, 1)], o + 6 * 60_000, P); self.assertIsNone(s); self.assertIn("does not fit", why)

class Learn(unittest.TestCase):
    def test_grade_needs_both_halves(self):
        self.assertEqual(learn.grade([(i, 1.0, 1) for i in range(40)], 30)["verdict"], "both halves positive")
        self.assertEqual(learn.grade([(i, 1.0 if i < 20 else -2.0, 1) for i in range(40)], 30)["verdict"], "fails a half")
        self.assertEqual(learn.grade([(i, 1.0, 1) for i in range(5)], 30)["verdict"], "too few trades")
    def test_touch_fills_only_30_percent(self):
        B = [(0, 100, 100, 100, 100, 1), (1, 100, 100.5, 99.99, 100.2, 1)] + [(k, 100.2, 103, 100.1, 102, 1) for k in range(2, 6)]
        T = learn.simulate(B, [(0, 1, 100.0, 99.0, 102.0, 10)], {})
        self.assertEqual(T[0][2], 0.3)

if __name__ == "__main__": unittest.main()
