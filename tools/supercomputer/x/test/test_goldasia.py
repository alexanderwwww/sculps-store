# The live gold_asia signal must take exactly the trades the backtest took (same bars -> same entries, stops, targets).
# python3 -m unittest discover -s tools/supercomputer/x/test -p "test_goldasia.py"   (needs GOLD_1M=<npy of t,o,h,l,c>; skipped otherwise)
import os, sys, unittest, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); X = os.path.dirname(HERE); sys.path.insert(0, X)
import goldasia as G  # noqa: E402
class GoldAsia(unittest.TestCase):
    def test_synthetic_sweep_and_reclaim(self):
        NY = G.NY; bars = []
        def add(y, mo, d, hh, mm, o, h, l, c):
            bars.append((int(dt.datetime(y, mo, d, hh, mm, tzinfo=NY).timestamp() * 1000), o, h, l, c))
        for m in range(8 * 60, 17 * 60):                       # Thursday NY session: range 100-110
            add(2026, 12, 10, m // 60, m % 60, 105, 110 if m == 600 else 106, 100 if m == 700 else 104, 105)
        add(2026, 12, 10, 18, 0, 105, 106, 104, 105)            # Asia opens (belongs to Friday's session)
        for i, (h, l, c) in enumerate([(111, 105, 110.8), (112, 110, 111), (111.5, 108, 109)]):   # sweep, still above, closes back inside
            for k in range(5): add(2026, 12, 10, 19, i * 5 + k, c, h if k == 2 else c, l if k == 3 else c, c)
        now = int(dt.datetime(2026, 12, 10, 19, 15, tzinfo=NY).timestamp() * 1000)
        s = G.signal(bars, now)
        self.assertEqual(s["side"], "sell"); self.assertAlmostEqual(s["entry"], 109); self.assertAlmostEqual(s["target"], 100)
        self.assertAlmostEqual(s["stop"], 112 + 0.0001 * 109)
        self.assertIsNone(G.signal(bars, now - 5 * 60000))      # before the reclaim candle closed: nothing yet
    @unittest.skipUnless(os.environ.get("GOLD_1M"), "set GOLD_1M to the Kraken index npy to compare with the backtest")
    def test_matches_backtest_trades(self):
        import json, numpy as np
        a = np.load(os.environ["GOLD_1M"]); spread = float(os.environ.get("SPREAD_HALF", "0.125"))
        bars = [(int(r[0]), r[1] - spread, r[2] - spread, r[3] - spread, r[4] - spread) for r in a]
        exp = json.load(open(os.environ["BT_TRADES"]))
        got = []; seen = set()
        for i in range(0, len(bars), 5):                        # replay: ask the signal every 5 minutes, as the bot would
            now = bars[i][0] + 60000
            d = G.tday(now)
            if d in seen or not G.in_window(now): continue
            lo = max(0, i - 4000); s = G.signal(bars[lo:i + 1], now)
            if s: seen.add(d); got.append((str(d), s["side"][0].upper(), round(s["entry"], 2), round(s["stop"], 2), round(s["target"], 2)))
        exp2 = [(e["day"], e["side"], e["entry"], e["sl"], e["tp"]) for e in exp]
        self.assertEqual(len(got), len(exp2)); self.assertEqual(got, exp2)
if __name__ == "__main__": unittest.main()
