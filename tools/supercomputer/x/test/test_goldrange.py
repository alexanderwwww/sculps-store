# gold_asia_range: Asia range 18:00-02:00 NY, first break 02:00-11:00 (+-0.2), stop range middle, target edge + half range.
# python3 -m unittest discover -s tools/supercomputer/x/test -p "test_goldrange.py"
import os, sys, unittest, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import goldrange as G  # noqa: E402
NY = G.NY
def ms(y, mo, d, hh, mm): return int(dt.datetime(y, mo, d, hh, mm, tzinfo=NY).timestamp() * 1000)
def session(break_px=None, at=(3, 0)):
    """Mon 7 Dec 2026 session: 18:00 Sun .. flat 100-110 range until 02:00, then 105, a spike to break_px at `at`"""
    bars = []; t = ms(2026, 12, 6, 18, 0); end = ms(2026, 12, 7, 11, 30)
    while t < end:
        x = dt.datetime.fromtimestamp(t / 1000, NY); m = x.hour * 60 + x.minute
        if x.day == 6: hi, lo = (110.0 if m == 19 * 60 else 106.0), (100.0 if m == 20 * 60 else 104.0)
        elif m < 2 * 60: hi, lo = 106.0, 104.0
        else: hi, lo = 106.0, 104.0
        if break_px is not None and (x.hour, x.minute) == at: hi, lo = max(hi, break_px), min(lo, break_px)
        bars.append((t, 105.0, hi, lo, 105.0)); t += 60000
    return bars
class GoldRange(unittest.TestCase):
    def test_long_break(self):
        b = session(111.0); s = G.signal(b, ms(2026, 12, 7, 3, 1) + 1000)
        self.assertEqual(s["side"], "buy"); self.assertAlmostEqual(s["entry"], 110.2); self.assertAlmostEqual(s["stop"], 104.8)
        self.assertAlmostEqual(s["target"], 115.0); self.assertEqual(s["t_ms"], ms(2026, 12, 7, 3, 1))
    def test_short_break(self):
        s = G.signal(session(99.0), ms(2026, 12, 7, 3, 1) + 1000)
        self.assertEqual(s["side"], "sell"); self.assertAlmostEqual(s["entry"], 99.8); self.assertAlmostEqual(s["stop"], 105.2); self.assertAlmostEqual(s["target"], 95.0)
    def test_no_break_inside_buffer(self):
        self.assertIsNone(G.signal(session(110.1), ms(2026, 12, 7, 3, 1) + 1000))
    def test_break_inside_range_hours_does_not_trigger(self):
        self.assertIsNone(G.signal(session(111.0, at=(1, 0)), ms(2026, 12, 7, 3, 1) + 1000))
    def test_after_11_no_entry(self):
        self.assertIsNone(G.signal(session(111.0, at=(11, 5)), ms(2026, 12, 7, 11, 6) + 1000))
    def test_unfinished_minute_not_used(self):
        self.assertIsNone(G.signal(session(111.0), ms(2026, 12, 7, 3, 0) + 30000))
if __name__ == "__main__": unittest.main()
