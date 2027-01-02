# python3 -m unittest discover -s tools/supercomputer/daytrade/test
# The level radar end to end: history candles -> yesterday / overnight / opening-range levels -> touch odds every minute ->
# the frozen radar signal on a real footprint tape -> paper entry at the next print + 1 tick -> target at the level or stop
# beyond the swing, the signal row in the signals log, and the rules that must block it (delta against, after the last entry
# time, the TradingView mirror never taking a radar trade). Plus the frozen model itself.
import datetime as dt, json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import radar as RD, paper as P, bot as B, systems as S
from test_daytrade import Tape, ms

NY = RD.NY


def ny(y, m, d, hh, mi): return int(dt.datetime(y, m, d, hh, mi, tzinfo=NY).timestamp() * 1000)


def history(day_prev=(2026, 11, 30), day=(2026, 12, 1)):
    """Yesterday's RTH 1m candles between 50 and 200, then an overnight drifting 60..130 up to today's open."""
    h = []; t = ny(*day_prev, 9, 30); end = ny(*day_prev, 16, 0); k = 0
    while t < end:
        lo, hi = (50, 52) if k == 10 else (198, 200) if k == 200 else (120, 122)
        h.append((t, lo, hi, lo, hi)); t += 60_000; k += 1
    t = end; end2 = ny(*day, 9, 30); k = 0
    while t < end2:
        lo, hi = (60, 61) if k == 30 else (129, 130) if k == 500 else (100, 102)
        h.append((t, lo, hi, lo, hi)); t += 60_000; k += 1
    return h


class StubModel:
    """Overnight levels 80%, everything else 10%: the test is about the road, not the fit."""
    frozen_at = "test"
    def p(s, f): return 0.8 if f[7] else 0.1


def radar(model=None): return RD.Radar(model=model or StubModel(), hist_1m=history(), atr=50.0)


def magnet_tape(day=(2026, 12, 1), turn=True, hh=16, mm=45):
    t = Tape(day)
    for k in range(30): t.quiet(16, k)                     # pre-market 100-104
    for m in range(16 * 60 + 30, hh * 60 + mm): t.quiet(*divmod(m, 60), 100, 104)   # from 16:30: opening range 100-104
    def at(i): return divmod(hh * 60 + mm + i, 60)
    for i in range(0, 4): t.quiet(*at(i), 100, 104)
    t.minute(*at(4), [(104, 0.5, "A"), (102, 0.5, "A"), (100, 0.5, "A"), (98, 0.5, "A"), (96, 0.5, "A")])            # pullback, red
    t.minute(*at(5), [(96, 0.3, "A"), (95, 0.3, "A"), (95, 0.2, "B")])                                                 # swing low 95
    side = "B" if turn else "A"
    t.minute(*at(6), [(96, 2, side), (98, 2, side), (100, 2, side), (101, 2, side)])                                  # green turn, delta
    return t, at


def run(tape, R):
    rows = []; sig = []; e = B.Engine(rows.append, radar=R, siglog=sig.append)
    for x in tape.p: e.process(*x)
    e.tick(tape.p[-1][0] + 120_000)   # close the last candle (live: the bot's 1 s clock does this)
    return e, rows, sig


class Levels(unittest.TestCase):
    def test_levels_from_history_and_opening_range(s):
        R = radar(); t, at = magnet_tape()
        e, rows, sig = run(t, R)
        s.assertEqual(R.L["YH"], 200); s.assertEqual(R.L["YL"], 50)
        s.assertEqual(R.L["ONH"], 130); s.assertEqual(R.L["ONL"], 60)
        s.assertEqual((R.L["ORH"], R.L["ORL"]), (104, 100))
        st = e.status()["radar"]; s.assertEqual([x["level"] for x in st["levels"]], list(RD.LEVELS))
        onh = next(x for x in st["levels"] if x["level"] == "ONH"); s.assertEqual(onh["odds"], 0.8); s.assertTrue(onh["magnet"])
        s.assertIn("2026-11-30", R.note)

    def test_half_day_yesterday_skips_thanksgiving(s):
        R = RD.Radar(model=StubModel(), hist_1m=[(ny(2026, 11, 25, 9, 30) + k * 60_000, 1, 2, 1, 2) for k in range(390)], atr=50)
        R.start_session(P.Session(dt.date(2026, 11, 27)))
        s.assertIn("2026-11-25", R.note); s.assertEqual(R.L.get("YH"), 2)


class Road(unittest.TestCase):
    def test_signal_entry_then_target_at_the_level(s):
        t, at = magnet_tape()
        hh, mi = at(7); t.minute(hh, mi, [(102, 0.5, "B"), (110, 0.5, "B"), (120, 0.5, "B"), (128, 0.5, "B"), (130, 0.5, "B")])
        e, rows, sig = run(t, radar())
        sg = [r for r in sig if r.get("event") == "signal"]; s.assertEqual(len(sg), 1); g = sg[0]
        s.assertEqual((g["side"], g["level"], g["target"], g["stop"], g["odds"]), ("long", "ONH", 130, 94, 0.8))
        s.assertTrue(g["taken"]); s.assertEqual(g["time_athens"], "16:52"); s.assertGreaterEqual(g["R_net"], RD.MIN_R_NET)
        for k in ("win_usd_1", "win_usd_2", "loss_usd_1", "loss_usd_2", "entry_est"): s.assertIn(k, g)
        ent = next(r for r in rows if r.get("system") == "radar" and r["event"] == "entry")
        s.assertEqual(ent["entry"], 102.25); s.assertEqual(ent["target"], 129.75); s.assertEqual(ent["contracts"], 2)
        ex = next(r for r in rows if r.get("system") == "radar" and r["event"] == "exit")
        s.assertEqual(ex["exit_kind"], "target"); s.assertEqual(ex["exit"], 129.75); s.assertEqual(ex["pts"], 27.5)
        s.assertEqual(ex["usd_2"], round(27.5 * 4 - 3.6, 2)); s.assertEqual(ex["usd_1"], round(27.5 * 2 - 1.8, 2))
        s.assertEqual(ex["level_kind"], "ONH")
        s.assertTrue(any(r.get("event") == "radar_signal" for r in rows))
        s.assertTrue(any(r.get("event") == "exit" for r in sig))
        s.assertIn("ONH", e.radar.used)
        s.assertEqual(e.status()["systems"]["radar"]["trades"], 1)

    def test_signal_then_stop_beyond_the_swing(s):
        t, at = magnet_tape()
        hh, mi = at(7); t.minute(hh, mi, [(102, 0.5, "A"), (98, 0.5, "A"), (94, 0.5, "A"), (93, 0.5, "A")])
        e, rows, sig = run(t, radar())
        ex = next(r for r in rows if r.get("system") == "radar" and r["event"] == "exit")
        s.assertEqual(ex["exit_kind"], "stop"); s.assertEqual(ex["exit"], 93.75); s.assertEqual(ex["pts"], -8.5)
        s.assertEqual(ex["usd_2"], round(-8.5 * 4 - 3.6, 2))

    def test_session_flat_if_neither(s):
        t, at = magnet_tape()
        hh, mi = at(7); t.minute(hh, mi, [(102, 0.5, "B")]); t.minute(22, 56, [(103, 0.5, "B")])   # 1 Dec: close 23:00 Athens, flat 22:55
        rows = []; e = B.Engine(rows.append, radar=radar())
        for x in t.p: e.process(*x)
        ex = next(r for r in rows if r.get("system") == "radar" and r["event"] == "exit")
        s.assertEqual(ex["exit_kind"], "session")

    def test_no_signal_when_delta_disagrees(s):
        t, at = magnet_tape(turn=False)
        e, rows, sig = run(t, radar())
        s.assertFalse([r for r in sig if r.get("event") == "signal"])
        t, at = magnet_tape(); e, rows, sig = run(t, radar())        # the same tape with buyers: it fires on the closed candle
        s.assertEqual(len([r for r in sig if r.get("event") == "signal"]), 1)

    def test_no_signal_below_70(s):
        class Low(StubModel):
            def p(s, f): return 0.69
        t, at = magnet_tape(); e, rows, sig = run(t, radar(Low()))
        s.assertFalse(sig)

    def test_no_entry_after_the_last_entry_time(s):
        # 27 Nov 2026 half day: entries end 19:45 Athens. The same setup at 19:46 must not signal.
        R = RD.Radar(model=StubModel(), hist_1m=history((2026, 11, 25), (2026, 11, 27)), atr=50.0)
        t, at = magnet_tape(day=(2026, 11, 27), hh=19, mm=40)
        e, rows, sig = run(t, R)
        s.assertEqual(e.sess.info()["entries_athens"], "16:31-19:45")
        s.assertFalse([r for r in sig if r.get("event") == "signal"])
        t2, _ = magnet_tape(day=(2026, 11, 27), hh=19, mm=30)
        R2 = RD.Radar(model=StubModel(), hist_1m=history((2026, 11, 25), (2026, 11, 27)), atr=50.0)
        e2, rows2, sig2 = run(t2, R2)
        s.assertTrue([r for r in sig2 if r.get("event") == "signal"])

    def test_tradingview_mirror_ignores_radar(s):
        class Fake: owner = None; q = []
        f = Fake(); f.halted = lambda: False
        B.TVBridge.on_event(f, dict(event="entry", system="radar", side=1, R_pts=5))
        s.assertIsNone(f.owner); s.assertEqual(f.q, [])

    def test_restore_keeps_radar_book_and_used_levels(s):
        t, at = magnet_tape()
        hh, mi = at(7); t.minute(hh, mi, [(102, 0.5, "B"), (130, 0.5, "B")])
        e, rows, sig = run(t, radar())
        d = json.loads(json.dumps(e.dump(), default=str))
        self_b = d["books"]["radar"]; s.assertEqual(len(self_b["trades"]), 1)
        b = RD.RadarBook.load(self_b); s.assertIsInstance(b, RD.RadarBook)


class FrozenModel(unittest.TestCase):
    def test_model_loads_and_is_monotone(s):
        m = RD.Model(); o, c = ny(2026, 12, 1, 9, 30), ny(2026, 12, 1, 16, 0); t = ny(2026, 12, 1, 11, 0)
        near = m.p(RD.features("YH", 110, 100, t, o, c, 300, False)); far = m.p(RD.features("YH", 400, 100, t, o, c, 300, False))
        late = m.p(RD.features("YH", 160, 100, ny(2026, 12, 1, 15, 30), o, c, 300, False)); early = m.p(RD.features("YH", 160, 100, t, o, c, 300, False))
        s.assertGreater(near, 0.7); s.assertLess(far, 0.1); s.assertLess(late, early)
        s.assertTrue(m.frozen_at.startswith("2026-11-27"))

    def test_plan_costs(s):
        pl = RD.plan(1, 100.25, 94, 130)
        s.assertEqual(pl["risk_pts"], 6.5); s.assertEqual(pl["reward_pts"], 29.5)
        s.assertEqual(pl["R_net"], round((29.5 * 2 - 1.8) / (6.5 * 2 + 1.8), 2)); s.assertEqual(pl["contracts"], 2)
        s.assertIsNone(RD.plan(1, 100.25, 60, 130))   # stop 40 pts > 30


if __name__ == "__main__":
    unittest.main()
