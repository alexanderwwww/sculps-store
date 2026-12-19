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
        self.assertEqual((S["hyperliquid"]["risk_pct_per_stop"], S["hyperliquid"]["max_leverage"]), (0.015, 20))  # Alex 24 Nov: 20x on Hyperliquid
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

class HLScalp(unittest.TestCase):
    """The 24/7 leveraged dip scalp (Alex, 24 Nov 2026)."""
    def setUp(s):
        import subprocess, datetime as dt
        s.now = int(dt.datetime(2026, 11, 24, 22, 15, tzinfo=schedule.TZ).timestamp() * 1000) + 10_000
        s.d = json.loads(subprocess.run([sys.executable, SCEN, "scalp", "2026-11-24 22:15"], capture_output=True, text=True).stdout)
        s.P = core.settings()["strategies"]["hl_scalp"]
    def bars(s, c, iv, mins): return ST.closed([tuple(b) for b in s.d[c][iv]], mins, s.now)
    def test_limits_in_settings(s):
        S = core.settings(); P = S["strategies"]["hl_scalp"]
        s.assertLessEqual(P["leverage"], S["all"]["leverage_cap"]); s.assertLessEqual(P["risk_pct_per_stop"], 0.015); s.assertEqual(P["day_floor_pct"], 0.06)
        s.assertFalse(P["on"]); s.assertNotIn("hl_scalp", S["live_override"])  # Alex 24 Nov ~14:45: hold the Hyperliquid money for the Nasdaq candle
    def test_dip_fires_only_on_the_dip_coin_with_the_trend(s):
        tf = s.P["tf"]; iv = f"{tf}m"
        sig, why = ST.hl_scalp(s.bars("ETH", iv, tf), s.bars("ETH", "1h", 60), s.bars("ETH", "4h", 240), s.now, s.P)
        s.assertIsNotNone(sig, why); s.assertEqual(sig["side"], "long"); s.assertLess(sig["stop"], sig["e"]); s.assertGreater(sig["tgt"], sig["e"])
        s.assertAlmostEqual(sig["tgt"] - sig["e"], s.P["tgt_r"] * (sig["e"] - sig["stop"]), places=6)
        sig, why = ST.hl_scalp(s.bars("BTC", iv, tf), s.bars("BTC", "1h", 60), s.bars("BTC", "4h", 240), s.now, s.P); s.assertIsNone(sig)
        down = [(t, o, h, l, c * 0.5, v) for t, o, h, l, c, v in s.bars("ETH", "4h", 240)][:-1] + [s.bars("ETH", "4h", 240)[-1][:4] + (1.0, 1)]
        sig, why = ST.hl_scalp(s.bars("ETH", iv, tf), s.bars("ETH", "1h", 60), down, s.now, s.P); s.assertIsNone(sig); s.assertIn("against", why)
        sig, why = ST.hl_scalp(s.bars("ETH", iv, tf), s.bars("ETH", "1h", 60), s.bars("ETH", "4h", 240), s.now + 120_000, s.P); s.assertIsNone(sig); s.assertIn("stale", why)
    def test_gate_late_stop_cost(s):
        import strats
        g = lambda px, tgt=101.0: strats.dip_gate("long", 100.0, 99.0, tgt, px, 0.00015, 0.00045, 0.0002, 0.0015)
        s.assertTrue(g(100.0)[0]); s.assertIn("late", g(100.6)[1]); s.assertIn("through the stop", g(98.9)[1])
        ok, why = g(100.0, tgt=100.2); s.assertFalse(ok); s.assertIn("3x", why)  # 0.20% target < 3 x 0.08% round trip
        s.assertTrue(strats.dip_gate("short", 100.0, 101.0, 99.0, 100.0, 0.00015, 0.00045, 0.0002, 0.0015)[0])
    def test_calc_caps_a_rules_own_limits(s):
        snap = dict(equity=1000.0, maker=0.00015, taker=0.00045, sz_decimals=4, venue_max_lev=25.0, min_notional=10.0, ts=time.time())
        pl = calc.plan("hyperliquid", "long", 3000.0, 2985.0, 3015.0, snap, readers.settings(), limits=dict(max_leverage=20, risk_pct_per_stop=0.5))
        s.assertTrue(pl["ok"], pl.get("reason")); s.assertEqual(pl["leverage"], 20); s.assertLessEqual(pl["risk_usd"], 1000 * 0.05 + 1e-9)  # cap = settings all.leverage_cap (Alex: 20x)
        s.assertLessEqual(pl["notional"], 20 * 1000 + 1e-6)
        pl = calc.plan("hyperliquid", "long", 3000.0, 2985.0, 3015.0, snap, readers.settings(), limits=dict(max_leverage=5, risk_pct_per_stop=0.015))
        s.assertLessEqual(pl["risk_usd"], 15.0 + 1e-9); s.assertEqual(pl["leverage"], 5)
    def test_same_signal_as_the_backtest(s):
        import strats
        tf = s.P["tf"]; B = s.bars("ETH", f"{tf}m", tf)
        a = [g for g in strats.dip(B, s.P, {}) if g["t"] == B[-1][0] + tf * 60_000]
        sig, _ = ST.hl_scalp(B, s.bars("ETH", "1h", 60), s.bars("ETH", "4h", 240), s.now, s.P)
        s.assertEqual((a[0]["e"], a[0]["stop"], a[0]["tgt"]), (sig["e"], sig["stop"], sig["tgt"]))

class AuditFixes(unittest.TestCase):
    """Coordinator audit, 24 Nov 2026."""
    def test_kraken_portfolio_plain_text(self):
        import pagecursor, re
        W = pagecursor.words(core.settings(), "kraken"); self.assertTrue(re.search(W["equity"], "Portfolio", re.I))
        pg = pagecursor.Page.__new__(pagecursor.Page)
        pg.values = lambda: {"values": [], "money": [{"text": "4,984.84 USD", "value": 4984.84, "control": False, "inForm": False}, {"text": "1 USD", "value": 1.0, "control": True, "inForm": True}]}
        self.assertEqual(pg.account(W)["equity"], 4984.84)
    def test_schedule_refusal_keeps_the_signal(self):
        import run
        self.assertTrue(run.schedule_refusal({"event": "refused", "reason": "outside Alex's schedule"}))
        for r in (None, {"event": "refused", "reason": "whale veto"}, {"event": "open"}, {"event": "skip", "reason": "x"}): self.assertFalse(run.schedule_refusal(r))
    def test_opening_range_keeps_the_loop(self):
        import run
        for clock, want in (("2026-11-24 16:34", True), ("2026-11-24 16:42", False), ("2026-11-24 16:20", False), ("2026-11-28 16:35", False)):
            core._OFF = None; os.environ["X_CLOCK"] = clock
            try: self.assertEqual(run.X.quiet_for_open(None), want, clock)
            finally: del os.environ["X_CLOCK"]; core._OFF = None
        self.assertLess(run.X.JOBS.index("orb"), run.X.JOBS.index("daily_trend")); self.assertLess(run.X.JOBS.index("mnq"), run.X.JOBS.index("orb"))
    def test_worker_restarts_on_changed_settings(self):
        import subprocess, shutil
        d = tempfile.mkdtemp(); sp = os.path.join(d, "settings.json"); shutil.copy(core.settings_path(), sp)
        env = dict(os.environ, X_TMP=d, X_JOURNAL_DIR=d, X_SETTINGS=sp, X_CLOCK="2026-11-24 12:00")
        p = subprocess.Popen([sys.executable, os.path.join(X, "run.py"), "--child", "--jobs", "council", "--every", "0.5"], env=env)
        time.sleep(3); os.utime(sp, (time.time() + 5, time.time() + 5))
        self.assertEqual(p.wait(timeout=20), 3)
        self.assertTrue(any(r["event"] == "reload" for r in core.read_journal(os.path.join(d, "x-journal.jsonl"))))
    def test_cycles_run_without_x_tmp_never_touches_tmp(self):
        import subprocess
        env = {k: v for k, v in os.environ.items() if k not in ("X_TMP", "X_JOURNAL_DIR")}; env["X_CLOCK"] = "2026-11-24 12:00"
        r = subprocess.run([sys.executable, os.path.join(X, "run.py"), "--cycles", "1", "--jobs", "council"], env=env, capture_output=True, text=True, timeout=60)
        self.assertIn("test run: X_TMP=", r.stderr)

class Learn(unittest.TestCase):
    def test_grade_needs_both_halves(self):
        self.assertEqual(learn.grade([(i, 1.0, 1) for i in range(40)], 30)["verdict"], "both halves positive")
        self.assertEqual(learn.grade([(i, 1.0 if i < 20 else -2.0, 1) for i in range(40)], 30)["verdict"], "fails a half")
        self.assertEqual(learn.grade([(i, 1.0, 1) for i in range(5)], 30)["verdict"], "too few trades")
    def test_touch_fills_only_30_percent(self):
        B = [(0, 100, 100, 100, 100, 1), (1, 100, 100.5, 99.99, 100.2, 1)] + [(k, 100.2, 103, 100.1, 102, 1) for k in range(2, 6)]
        T = learn.simulate(B, [(0, 1, 100.0, 99.0, 102.0, 10)], {})
        self.assertEqual(T[0][2], 0.3)


class WhaleCopyRule(unittest.TestCase):
    """Alex, 24 Nov 2026 13:05: copy the 7 whales, first mover wins, max leverage, stop 2% / 80% to liquidation, TPs +15/+50/+100% ROE."""
    def test_settings(s):
        import whalecopy as W
        S = core.settings(); P = S["strategies"]["whale_copy"]
        s.assertEqual(len(P["wallets"]), 7); s.assertEqual(P["leverage"], "max"); s.assertEqual(P["max_positions"], 1)
        s.assertEqual((P["stop_pct"], P["stop_liq_frac"], P["tp_roe"], P["exit_reduce"], P["why_delay_s"]), (0.02, 0.8, [0.15, 0.5, 1.0], 0.5, 5))
        s.assertFalse(P["on"]); s.assertNotIn("whale_copy", S["live_override"]); s.assertFalse(S["strategies"]["hl_scalp"]["on"])  # on hold (Alex ~14:45)
        s.assertTrue(S["accounts"]["hyperliquid"]["hold"]); s.assertEqual(S["strategies"]["orb_btc"]["venues"], ["kraken"]); s.assertFalse(S["strategies"]["daily_trend"]["on"])
        tiers = {w["a"] for w in json.load(open(os.path.join(core.ROOT, ".claude/skills/btc-whales/tiers.json")))["whales"]}
        for w in P["wallets"]: s.assertIn(w["a"], tiers)
    def test_new_opens_only_flat_or_flip(s):
        import whalecopy as W
        s.assertEqual(W.new_opens({"BTC": 5}, {"BTC": 7, "ETH": -2, "SOL": 3}), [("ETH", -2, 0.0), ("SOL", 3, 0.0)])
        s.assertEqual(W.new_opens({"BTC": 5}, {"BTC": -1}), [("BTC", -1, 5)])
        s.assertEqual(W.new_opens({"BTC": 5}, {}), [])
    def test_banned(s):
        import whalecopy as W
        for c in ("DOGE", "kDOGE", "TRUMP", "doge"): s.assertTrue(W.banned(c, {"DOGE", "TRUMP"}), c)
        for c in ("BTC", "KAITO"): s.assertFalse(W.banned(c, {"DOGE", "TRUMP"}), c)
    def test_exit(s):
        import whalecopy as W
        s.assertIsNone(W.exit_reason(1, 10, 6, 0.5)); s.assertIn("cut", W.exit_reason(1, 10, 5, 0.5))
        s.assertIn("flipped", W.exit_reason(1, 10, -1, 0.5)); s.assertIn("closed", W.exit_reason(-1, 10, 0, 0.5))
    def test_stop_before_liquidation(s):
        import whalecopy as W
        P = core.settings()["strategies"]["whale_copy"]
        p = W.size_plan(43.44, 40, 60000, 0.00045, 5, P)  # BTC 40x: liquidation ~1.5% away -> stop at 80% of it, not 2%
        s.assertTrue(p["ok"]); s.assertLess(p["stop_d"], 0.02); s.assertAlmostEqual(p["stop_d"], 0.8 * p["d_liq"])
        s.assertLessEqual(p["notional"], 43.44 * 40 * 0.9 + 1e-6); s.assertGreater(p["notional"], 43.44 * 40 * 0.89)
        p = W.size_plan(43.44, 3, 100, 0.00045, 2, P); s.assertEqual(p["stop_d"], 0.02)  # low leverage: the 2% stop is closer
        s.assertFalse(W.size_plan(0.2, 40, 60000, 0.00045, 5, P)["ok"])  # under the $10 minimum
    def test_tp_legs(s):
        import whalecopy as W, rules
        L = W.tp_legs(0.026, 5, 60000, 1, 40, [0.15, 0.5, 1.0], rules.px_round)
        s.assertEqual([g["px"] for g in L], [60225.0, 60750.0, 61500.0]); s.assertAlmostEqual(sum(g["sz"] for g in L), 0.026)
        L = W.tp_legs(0.026, 5, 60000, -1, 40, [0.15, 0.5, 1.0], rules.px_round); s.assertEqual(L[0]["px"], 59775.0)
        L = W.tp_legs(0.0004, 5, 60000, 1, 40, [0.15, 0.5, 1.0], rules.px_round)  # $24: thirds under $10 fold into the next level
        s.assertTrue(all(g["sz"] * g["px"] >= 10 for g in L)); s.assertAlmostEqual(sum(g["sz"] for g in L), 0.0004)

class CrtHL(unittest.TestCase):
    """The CRT 9:45 rule on the REAL Hyperliquid xyz:XYZ100 candles of 23 and 24 Nov 2026 (x/test/xyz100-real.json)."""
    def setUp(s):
        import crthl, datetime as dt; s.C = crthl; s.dt = dt
        R = json.load(open(os.path.join(HERE, "xyz100-real.json"))); s.B4, s.B15 = R["4h"], R["15m"]
        s.P = json.load(open(os.path.join(X, "settings.json")))["strategies"]["crt_hl"]
    def test_24_nov_is_alex_long(s):
        sig, why = s.C.setup(s.B4, s.B15, s.dt.date(2026, 11, 24), s.P)
        s.assertEqual(why, "ok"); s.assertEqual(sig["side"], 1)
        s.assertEqual((sig["L"], sig["H"], sig["sweep"], sig["stop"], sig["mid"], sig["close"]), (26202.0, 26812.0, 26085.0, 26070.0, 26507.0, 26307.0))
    def test_23_nov_swept_both_sides(s):
        sig, why = s.C.setup(s.B4, s.B15, s.dt.date(2026, 11, 23), s.P)
        s.assertIsNone(sig); s.assertTrue(why.startswith("swept both sides"), why)
    def test_candle_not_posted_yet(s):
        sig, why = s.C.setup(s.B4, [b for b in s.B15 if b[0] < 1795530600000], s.dt.date(2026, 11, 24), s.P)  # the 16:30 candle missing
        s.assertIsNone(sig); s.assertIn("are posted", why)
    def test_holidays_and_weekends(s):
        d = s.dt.date
        s.assertEqual(s.C.trading_day(d(2026, 11, 25), s.P), (True, ""))
        s.assertIn("Thanksgiving", s.C.trading_day(d(2026, 11, 26), s.P)[1]); s.assertIn("half day", s.C.trading_day(d(2026, 11, 27), s.P)[1])
        s.assertEqual(s.C.trading_day(d(2026, 11, 28), s.P), (False, "weekend"))
    def test_size_43_dollars_30x_loss_cap(s):
        pl = s.C.size_plan(43.44, 43.44, 30, 26342.0, 26070.0, 0.00045, 0.0002, 4, s.P)
        s.assertTrue(pl["ok"], pl); s.assertLessEqual(pl["loss_usd"], 0.25 * 43.44 + 1e-9); s.assertLessEqual(pl["notional"], 43.44 * 0.95 * 30)
        s.assertGreaterEqual(pl["half"] * 26342, 10); s.assertEqual(pl["cap"], "25% loss cap")
        wide = s.C.size_plan(43.44, 43.44, 30, 26342.0, 25800.0, 0.00045, 0.0002, 4, s.P)  # a 542 pt stop: smaller size, same cap
        s.assertLess(wide["size"], pl["size"]); s.assertLessEqual(wide["loss_usd"], 0.25 * 43.44 + 1e-9)
        for st in (26070.0, 25800.0, 25200.0): # the 25% cap keeps every stop well before liquidation (cross, the whole $43 behind it)
            q = s.C.size_plan(43.44, 43.44, 30, 26342.0, st, 0.00045, 0.0002, 4, s.P); s.assertTrue(q["ok"]); s.assertLess((26342 - st) / 26342, 0.8 * q["d_liq"])
    def test_trail(s):
        s.assertEqual(s.C.trail_stop(1, 26342, 26400, 0.005), 26342)  # never below entry after TP1
        s.assertAlmostEqual(s.C.trail_stop(1, 26342, 26800, 0.005), 26666.0); s.assertAlmostEqual(s.C.trail_stop(-1, 26342, 26000, 0.005), 26130.0)
    def test_only_hyperliquid_rule(s):
        S = json.load(open(os.path.join(X, "settings.json"))); A = S["accounts"]["hyperliquid"]
        s.assertTrue(A["hold"]); s.assertEqual(A["hold_except"], ["crt_hl"])
        hl_rules = [r for r in S["live_override"] if r.split(":")[0] in ("crt_hl", "daily_trend", "hl_scalp", "whale_copy") or r.endswith(":hyperliquid")]
        s.assertEqual(hl_rules, ["crt_hl"]); s.assertFalse(S["strategies"]["hl_scalp"]["on"]); s.assertFalse(S["strategies"]["whale_copy"]["on"]); s.assertFalse(S["strategies"]["daily_trend"]["on"])
        s.assertEqual(S["strategies"]["orb_btc"]["venues"], ["kraken"])

if __name__ == "__main__": unittest.main()
