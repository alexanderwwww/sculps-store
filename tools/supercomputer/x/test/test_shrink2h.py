# shrink_green_2h: three green 2h candles with shrinking bodies -> buy; candles anchored at 18:00 NY; nothing while CME is closed.
# python3 -m unittest discover -s tools/supercomputer/x/test -p "test_shrink2h.py"
import os, sys, unittest, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import shrink2h as S  # noqa: E402
NY = S.NY
def ms(y, mo, d, hh, mm): return int(dt.datetime(y, mo, d, hh, mm, tzinfo=NY).timestamp() * 1000)
def build(bodies, start=(2026, 12, 8, 18, 0)):
    """one 1-minute bar per minute; each 2h candle opens at p and closes at p+body, range +-20 around it"""
    bars = []; p = 100.0; t = ms(*start)
    for b in bodies:
        for k in range(120):
            o = p + b * k / 120; c = p + b * (k + 1) / 120
            bars.append((t, o, max(o, c) + (20 if k == 60 else 0), min(o, c) - (20 if k == 61 else 0), c)); t += 60000
        p += b
    return bars, t
class Shrink(unittest.TestCase):
    def test_buy_after_three_shrinking_green(self):
        bars, end = build([-10, 10] * 8 + [30, 20, 10])
        s = S.signal(bars, end + 60000)
        self.assertIsNotNone(s); self.assertEqual(s["side"], "buy"); self.assertEqual(s["t_ms"], end)
        self.assertAlmostEqual(s["stop_dist"], 3 * S.atr(S.candles(bars, end + 60000)))
        self.assertAlmostEqual(s["target"] - s["entry"], 0.25 * S.atr(S.candles(bars, end + 60000)))
    def test_no_signal_when_not_shrinking_or_red(self):
        for tail in ([10, 20, 30], [30, 20, -10], [30, 30, 10]):
            bars, end = build([-10, 10] * 8 + tail); self.assertIsNone(S.signal(bars, end + 60000), tail)
    def test_unfinished_candle_not_used(self):
        bars, end = build([-10, 10] * 8 + [30, 20, 10]); self.assertIsNone(S.signal(bars[:-1], end - 60000))
    def test_closed_market(self):
        self.assertFalse(S.market_open(ms(2026, 12, 12, 12, 0)))      # Saturday
        self.assertFalse(S.market_open(ms(2026, 12, 9, 17, 30)))       # daily break
        self.assertTrue(S.market_open(ms(2026, 12, 9, 10, 0)))
if __name__ == "__main__": unittest.main()
