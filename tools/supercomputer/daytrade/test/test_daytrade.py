# python3 -m unittest discover -s tools/supercomputer/daytrade/test
# Drives the whole road: prints -> footprint candles -> a frozen system's signal -> paper entry at the next print + 1 tick ->
# stop / target / time / session-flat exits with the exact $ for 1 and 2 MNQ; plus the TradingView mirror's safety rules
# (never close a row that is not exactly ours) on a fake page, and a replay of REAL recorded XYZ100 prints if one exists.
import datetime as dt, glob, json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import footprint as F, systems as S, paper as P, bot as B, tvpaper as TVP

ATH = P.ATH


def ms(y, m, d, hh, mi, ss=0): return int(dt.datetime(y, m, d, hh, mi, ss, tzinfo=ATH).timestamp() * 1000)


class Tape:
    """Synthetic prints, minute by minute (Athens time)."""
    def __init__(s, day=(2026, 11, 30)): s.day = day; s.p = []
    def minute(s, hh, mi, prints):
        n = len(prints)
        for i, (px, sz, side) in enumerate(prints): s.p.append((ms(*s.day, hh, mi, 0) + int(i * 59_000 / max(n, 1)) + 1, px, sz, side))
    def quiet(s, hh, mi, lo=100, hi=104):
        # a balanced minute that rotates between lo and hi: 1 lot each side at each price
        s.minute(hh, mi, [(px, 0.5, sd) for px in range(lo, hi + 1) for sd in ("B", "A")])


def base_tape(day=(2026, 11, 30)):
    t = Tape(day)
    for k in range(30): t.quiet(16, k)                          # pre-market 16:00-16:29: 100-104
    for k in range(30, 41): t.quiet(16, k, 101, 105)              # session 16:30-16:40: high 105
    # 16:41 the absorption candle: buyers lift it to 108 (heavy delta into the high), it closes back at 104 below 105
    t.minute(16, 41, [(103, 1, "B"), (104, 1, "B"), (105, 2, "B"), (106, 2, "B"), (107, 2, "B"), (108, 2, "B"), (108, 0.2, "A"),
                      (107, 0.8, "A"), (106, 0.6, "A"), (105, 0.6, "A"), (104, 0.8, "A")])
    return t


def run(tape):
    rows = []; e = B.Engine(rows.append)
    for x in tape.p: e.process(*x)
    return e, rows


class Footprint(unittest.TestCase):
    def test_delta_imbalance_stack(s):
        b = F.Bar(0, 1)
        for px, sz, sd in [(100, 1, "A"), (100, 1, "B"), (101, 4, "B"), (101, 1, "A"), (102, 5, "B"), (103, 6, "B"), (104, 0.1, "A")]: b.add(px, sz, sd)
        s.assertAlmostEqual(b.delta, 16 - 2.1); s.assertEqual((b.o, b.h, b.l, b.c), (100, 104, 100, 104))
        im = b.imbalances(); s.assertEqual(im.get(101), "B"); s.assertEqual(im.get(102), "B"); s.assertNotIn(100, im)
        s.assertEqual(b.stacks(), [("B", 101, 103, 3)])
        s.assertNotIn(104, im)  # 0.1 vs 0: below half the average level volume, not an imbalance

    def test_builder_closes_on_next_minute_and_5m(s):
        fb = F.Builder((1, 5)); t0 = ms(2026, 11, 30, 16, 0)
        for k in range(6): fb.add(t0 + k * 60_000 + 5, 100 + k, 1, "B")
        s.assertEqual(len(fb.closed[1]), 5); s.assertEqual(len(fb.closed[5]), 1); s.assertEqual(fb.closed[5][0].h, 104)


class Road(unittest.TestCase):
    def absorb_rows(s, rows): return [r for r in rows if r.get("system") == "absorb"]

    def test_absorb_entry_then_target(s):
        t = base_tape()
        t.minute(16, 42, [(104, 0.5, "A"), (102, 0.5, "A"), (99, 0.5, "A"), (96, 0.5, "A"), (95, 0.5, "A")])
        e, rows = run(t); a = s.absorb_rows(rows)
        ent = next(r for r in a if r["event"] == "entry"); ex = next(r for r in a if r["event"] == "exit")
        s.assertEqual(ent["side"], -1); s.assertEqual(ent["entry"], 103.75)           # next print 104 - 1 tick
        s.assertEqual(ent["stop"], 109); s.assertEqual(ent["R_pts"], 5.25); s.assertEqual(ent["target"], 95.88)
        s.assertEqual(ent["signal_athens"], "16:42:00")
        s.assertEqual(ex["exit_kind"], "target"); s.assertEqual(ex["exit"], 95.88)
        s.assertAlmostEqual(ex["pts"], 7.87, places=2); s.assertAlmostEqual(ex["usd_2"], round(7.87 * 4 - 3.6, 2), places=2)
        s.assertAlmostEqual(ex["usd_1"], round(7.87 * 2 - 1.8, 2), places=2); s.assertAlmostEqual(ex["R"], 1.5, places=1)
        s.assertIn("absorbed", ex["why_in"]); s.assertIn("target", ex["why_out"])
        s.assertTrue(any(r["event"] == "session" for r in rows))

    def test_absorb_stop_one_tick_worse(s):
        t = base_tape(); t.minute(16, 42, [(104, 0.5, "B"), (106, 0.5, "B"), (108, 0.5, "B"), (109, 0.5, "B"), (110, 0.5, "B")])
        e, rows = run(t); ex = next(r for r in s.absorb_rows(rows) if r["event"] == "exit")
        s.assertEqual(ex["exit_kind"], "stop"); s.assertEqual(ex["exit"], 109.25); s.assertEqual(ex["pts"], -5.5)
        s.assertEqual(ex["usd_2"], -25.6); s.assertEqual(ex["usd_1"], -12.8)

    def test_gap_through_stop_fills_at_the_print(s):
        t = base_tape(); t.minute(16, 42, [(104, 0.5, "B"), (112, 0.5, "B")])
        e, rows = run(t); ex = next(r for r in s.absorb_rows(rows) if r["event"] == "exit")
        s.assertEqual(ex["exit"], 112.25)

    def test_time_exit(s):
        t = base_tape()
        for k in range(42, 54): t.minute(16, k, [(104, 0.3, "B"), (104, 0.3, "A")])
        e, rows = run(t); ex = next(r for r in s.absorb_rows(rows) if r["event"] == "exit")
        s.assertEqual(ex["exit_kind"], "time"); s.assertEqual(ex["exit"], 104.25); s.assertGreaterEqual(ex["held_s"], 600)

    def test_no_signal_from_the_open_minute(s):
        t = Tape()
        for k in range(30): t.quiet(16, k)
        # 16:30 spike candle shaped like an absorption: must NOT trade (first minute after the US open)
        t.minute(16, 30, [(103, 1, "B"), (108, 4, "B"), (104, 1, "A")]); t.minute(16, 31, [(104, 0.5, "A")]); t.minute(16, 32, [(104, 0.5, "A")])
        e, rows = run(t); s.assertFalse([r for r in rows if r["event"] == "entry"])

    def test_half_day_flat_and_summary(s):
        day = (2026, 11, 27); se = P.session_for(ms(*day, 17, 0))
        s.assertTrue(se.half); s.assertEqual(se.info()["close_athens"], "20:15"); s.assertEqual(se.info()["flat_athens"], "20:10")
        s.assertIsNone(P.session_for(ms(2026, 11, 26, 17, 0)))  # Thanksgiving
        s.assertEqual(P.Session(dt.date(2026, 11, 30)).info()["close_athens"], "23:00")
        b = P.Book("absorb"); b.pos = dict(side=1, entry=100.25, stop=95, target=108, R_pts=5.25, t_in=0, in_athens="x", signal_athens="x", why_in="w", contracts=2, bar={})
        ex = b.flat(ms(*day, 20, 10), 101, "session flat")[0]
        s.assertEqual(ex["exit_kind"], "session"); s.assertEqual(ex["exit"], 100.75); s.assertEqual(ex["pts"], 0.5)

    def test_day_stop_blocks_new_entries(s):
        b = P.Book("x"); b.trades = [dict(pts=-30, usd_1=-61.8, usd_2=-500.0, R=-2)]
        bar = F.Bar(0, 1); bar.add(100, 1, "B")
        r = b.signal((1, 95, "why"), bar, 0); s.assertEqual(r["event"], "skip"); s.assertIsNone(b.pending)

    def test_stop_too_wide_is_skipped(s):
        b = P.Book("x"); bar = F.Bar(0, 1); bar.add(100, 1, "B")
        b.signal((1, 80, "w"), bar, 0); ev = b.on_print(1, 100)
        s.assertEqual(ev[0]["event"], "skip"); s.assertIsNone(b.pos)

    def test_every_system_runs_on_a_busy_tape(s):
        import random; random.seed(7); t = Tape(); px = 100
        for k in range(30, 60):
            pr = []
            for _ in range(40):
                px += random.choice((-1, 0, 1)); pr.append((px, round(random.random(), 3), random.choice("AB")))
            t.minute(16, k, pr)
        for k in range(0, 30):
            pr = []
            for _ in range(40):
                px += random.choice((-1, 0, 1)); pr.append((px, round(random.random(), 3), random.choice("AB")))
            t.minute(17, k, pr)
        e, rows = run(t)
        s.assertFalse([r for r in rows if r["event"] == "error"])
        for r in rows:
            if r["event"] == "exit": s.assertLessEqual(abs(r["R_pts"]), S.MAX_STOP); s.assertTrue(r["stop"] is not None)


class FakeTV(TVP.TV):
    def __init__(s, rows): super().__init__(line=lambda c, w=20: {"ok": 1}, log=lambda m: None); s.rows = rows; s.halts = []; s.L = True
    def table(s, tab="Positions"): return s.rows if tab == "Positions" else []
    def _halt(s, why): s.halts.append(why)


class TradingViewSafety(unittest.TestCase):
    ALEX_H = {"Symbol": "CME_MINI:MNQH2027", "Side": "Long", "Quantity": "3", "Avg fill price": "26,551.75", "Take profit": "", "Stop loss": ""}
    ALEX_Z = {"Symbol": "CME_MINI:MNQZ2026", "Side": "Short", "Quantity": "10", "Avg fill price": "26,693.50", "Take profit": "", "Stop loss": ""}

    def test_alex_rows_are_never_ours_to_close(s):
        tv = FakeTV([s.ALEX_H]); s.assertIsNone(tv.ours())  # his March position is not even read as ours
        tv = FakeTV([s.ALEX_H, s.ALEX_Z]); r = tv.close_ours(dict(side="long", qty=1, avg=26669.0))
        s.assertTrue(r.get("not_ours")); s.assertTrue(tv.halts)

    def test_place_refuses_when_any_z_row_exists(s):
        tv = FakeTV([s.ALEX_Z]); tv.ticket = lambda: dict(button="Buy 1 MNQZ2026 MARKET", paper=True)
        if os.path.exists(TVP.HALT): os.rename(TVP.HALT, TVP.HALT + ".bak")
        try:
            with s.assertRaises(TVP.TVError): tv.place(1, 1, 10, 5)
        finally:
            if os.path.exists(TVP.HALT + ".bak"): os.rename(TVP.HALT + ".bak", TVP.HALT)

    def test_halt_file_blocks_everything(s):
        open("/tmp/daytrade-tv-halt-test", "w").close(); old = TVP.HALT; TVP.HALT = "/tmp/daytrade-tv-halt-test"
        try:
            with s.assertRaises(TVP.TVError): FakeTV([]).place(1, 1, 10, 5)
        finally: TVP.HALT = old; os.remove("/tmp/daytrade-tv-halt-test")


class RealPrints(unittest.TestCase):
    def test_replay_recorded_xyz100(s):
        files = sorted(glob.glob("/home/user/degen-rec/xyz100-trades-*.jsonl"))
        if not files: s.skipTest("no recording yet")
        e = B.Engine(lambda r: None); n = 0
        for line in open(files[-1]):
            t, px, sz, side, _ = json.loads(line); e.process(t, px, sz, side); n += 1
        s.assertGreater(n, 0); s.assertGreater(len(e.fb.closed[1]), 0)
        b = e.fb.closed[1][-1]; s.assertAlmostEqual(b.vol, b.bvol + b.svol)


if __name__ == "__main__": unittest.main()
