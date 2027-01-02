# python3 -m unittest discover -s tools/supercomputer/daytrade/test
# The feed-gap fix (27 Nov 2026: 16:42-16:50 Athens with no prints). A REAL local websocket server speaks Hyperliquid's protocol
# (subscribe / trades / ping-pong) to the bot's real Feed on top of the real SDK WebsocketManager; the test kills the socket and
# measures how fast the feed is back and resubscribed, then the backoff with the server down. The engine half drives a paper
# short into a gap and proves the position is managed on the backfilled candles (target, stop, time) and that candles, books
# and earlier trades survive. The last test runs the whole loop: server -> Feed -> drop -> gap marker -> fill_gap -> exit.
import json, os, socket, sys, tempfile, threading, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import footprint as F, bot as B
from test_daytrade import base_tape, run, ms, Tape
from websockets.sync.server import serve


class FakeHL:
    """Hyperliquid-shaped websocket at ws://127.0.0.1:PORT/ws. Records every subscribe; kill() cuts every socket abruptly."""

    def __init__(s, port=0):
        s.subs = []; s.conns = []; s.tid = 0; s.lock = threading.Lock(); s.port = port; s.srv = None; s.start()

    def start(s):
        s.srv = serve(s.handler, "127.0.0.1", s.port); s.port = s.srv.socket.getsockname()[1]
        threading.Thread(target=s.srv.serve_forever, daemon=True).start()

    def handler(s, ws):
        with s.lock: s.conns.append(ws)
        try:
            ws.send("Websocket connection established.")
            for msg in ws:
                m = json.loads(msg)
                if m.get("method") == "ping": ws.send(json.dumps({"channel": "pong"}))
                elif m.get("method") == "subscribe": s.subs.append((time.time(), m["subscription"]))
        except Exception: pass

    def trade(s, px, t=None, side="B", sz=1.0):
        with s.lock:
            s.tid += 1; d = {"channel": "trades", "data": [{"coin": "xyz:XYZ100", "side": side, "px": str(px), "sz": str(sz), "time": t or int(time.time() * 1000), "tid": s.tid}]}
            for c in list(s.conns):
                try: c.send(json.dumps(d))
                except Exception: pass

    def kill(s):
        with s.lock:
            for c in s.conns:
                try: c.socket.shutdown(socket.SHUT_RDWR); c.socket.close()
                except Exception: pass
            s.conns = []

    def down(s): s.kill(); s.srv.shutdown(); s.srv.socket.close()

    @property
    def url(s): return f"http://127.0.0.1:{s.port}"


def wait(fn, t=15):
    end = time.time() + t
    while time.time() < end:
        v = fn()
        if v: return v
        time.sleep(0.02)
    return None


def drain(feed, kind=None, t=10):
    end = time.time() + t
    while time.time() < end:
        x = feed.get(0.05)
        if x and (kind is None or x[0] == kind): return x
    return None


class Socket(unittest.TestCase):
    def test_drop_reconnects_in_seconds_and_resubscribes(s):
        hl = FakeHL(); f = B.Feed("xyz:XYZ100", url=hl.url)
        try:
            s.assertTrue(wait(lambda: f.connected and hl.subs)); hl.trade(100)
            s.assertEqual(drain(f)[1], 100.0)
            times = []
            for k in range(3):  # three drops in a row: every one back on the first 1 s retry
                n = len(hl.subs); t0 = time.time(); hl.kill()
                g = drain(f, "gap"); s.assertIsNotNone(g, f"no gap marker after drop {k}")
                s.assertTrue(wait(lambda: len(hl.subs) > n)); times.append(time.time() - t0)
                s.assertEqual(hl.subs[-1][1], {"type": "trades", "coin": "xyz:XYZ100"})
                hl.trade(101 + k); x = drain(f); s.assertEqual(x[1], 101.0 + k)  # prints flow again after the resubscribe
            print("\n  reconnect after a killed socket (s):", [round(x, 2) for x in times])
            s.assertTrue(all(x < 3.0 for x in times), times)
            s.assertEqual(f.reconnects, 3); s.assertIn("socket closed", g[3])
        finally: f.stop(); hl.down()

    def test_open_but_silent_socket_counts_as_a_drop(s):
        hl = FakeHL(); f = B.Feed("xyz:XYZ100", url=hl.url, silence=1.5)  # live: 65 s (the SDK pings every 50 s, pongs count)
        try:
            s.assertTrue(wait(lambda: f.connected)); n = len(hl.subs)
            g = drain(f, "gap", 10); s.assertIsNotNone(g); s.assertIn("no frame", g[3]); s.assertTrue(wait(lambda: len(hl.subs) > n))
        finally: f.stop(); hl.down()

    def test_backoff_1_2_4_8_while_the_server_is_down(s):
        hl = FakeHL(); port = hl.port; f = B.Feed("xyz:XYZ100", url=hl.url)
        try:
            s.assertTrue(wait(lambda: f.connected)); t0 = time.time(); hl.down()
            s.assertTrue(wait(lambda: f.attempts >= 4, 20)); t4 = time.time() - t0  # attempts at ~0, 1, 3, 7 s
            hl2 = FakeHL(port); t_up = time.time()
            g = drain(f, "gap", 20); back = time.time() - t_up
            print(f"\n  server down {t_up - t0:.1f} s, {g[4]} attempts; back {back:.1f} s after the server returned (<= 8 s backoff)")
            s.assertGreater(t4, 6.0); s.assertLess(t4, 10.0); s.assertLessEqual(back, 9.0)
            s.assertTrue(wait(lambda: hl2.subs)); s.assertEqual(f.attempts, 0)
            hl2.down()
        finally: f.stop()


def short_in_trade():
    """base_tape's absorption short: signal 16:41, filled at 16:42:00 on the print 104 -> entry 103.75, stop 109, target 95.88."""
    t = base_tape(); t.minute(16, 42, [(104, 0.5, "A")]); e, rows = run(t)
    pos = e.books["absorb"].pos; assert pos and pos["entry"] == 103.75, pos
    return e, rows


def candle(hh, mi, o, h, l, c, v=3.0): return dict(t=ms(2026, 11, 30, hh, mi), o=o, h=h, l=l, c=c, v=v)


class Gap(unittest.TestCase):
    def test_target_hit_inside_the_gap(s):
        e, rows = short_in_trade(); n1 = len(e.fb.closed[1]); bars = len(e.ctx.bars)
        cs = [candle(16, 42, 104, 104, 103, 103), candle(16, 43, 103, 104, 99, 100), candle(16, 44, 100, 101, 95, 96), candle(16, 45, 96, 97, 95, 96)]
        info = e.backfill(cs, ms(2026, 11, 30, 16, 46, 5), "test drop")
        ex = [r for r in rows if r.get("event") == "exit" and r["system"] == "absorb"]
        s.assertEqual(len(ex), 1); s.assertEqual(ex[0]["exit_kind"], "target"); s.assertEqual(ex[0]["exit"], 95.88)
        s.assertIn("feed gap", ex[0]["why_out"]); s.assertIn("candle", ex[0]["backfill"]); s.assertEqual(ex[0]["out_athens"], "16:44:30")
        s.assertIs(e.books["absorb"].trades[-1], ex[0])  # the book's own record carries the mark
        s.assertEqual(info["candles"], 3); s.assertEqual(info["candle_minutes_athens"], ["16:43", "16:44", "16:45"])
        s.assertEqual(len(e.fb.closed[1]), n1 + 4)  # the partial 16:42 bar + 3 candle-only
        s.assertTrue(all(getattr(b, "candle_only", False) for b in e.fb.closed[1][-3:]))
        s.assertFalse(getattr(e.fb.closed[1][-4], "candle_only", False))
        s.assertEqual(len(e.ctx.bars), bars + 4); s.assertEqual(e.ctx.SL, 95)  # session low moved through the gap
        # prints after the gap: the reconnect batch's old prints are dropped from candles, new minute builds normally
        e.process(ms(2026, 11, 30, 16, 45, 30), 96, 1, "B"); s.assertIsNone(e.fb.cur[1])
        e.process(ms(2026, 11, 30, 16, 46, 10), 97, 1, "B"); s.assertEqual(e.fb.cur[1].t0, ms(2026, 11, 30, 16, 46))
        e.process(ms(2026, 11, 30, 16, 47, 1), 97, 1, "A")
        s.assertEqual(e.fb.closed[1][-1].vol, 1.0); s.assertFalse(getattr(e.fb.closed[1][-1], "candle_only", False))

    def test_stop_first_when_both_inside_one_candle(s):
        e, rows = short_in_trade()
        e.backfill([candle(16, 43, 104, 110, 90, 95)], ms(2026, 11, 30, 16, 44, 2), "test")
        ex = next(r for r in rows if r.get("event") == "exit" and r["system"] == "absorb")
        s.assertEqual(ex["exit_kind"], "stop"); s.assertEqual(ex["exit"], 109.25)

    def test_gap_open_through_the_stop_fills_at_the_open(s):
        e, rows = short_in_trade()
        e.backfill([candle(16, 43, 104, 105, 103, 104), candle(16, 44, 112, 113, 111, 112)], ms(2026, 11, 30, 16, 45, 2), "test")
        ex = next(r for r in rows if r.get("event") == "exit" and r["system"] == "absorb")
        s.assertEqual(ex["exit"], 112.25); s.assertEqual(ex["out_athens"], "16:44:00")

    def test_time_exit_on_candles(s):
        e, rows = short_in_trade()
        cs = [candle(16, k, 104, 105, 103, 104) for k in range(43, 56)]
        e.backfill(cs, ms(2026, 11, 30, 16, 56, 5), "test")
        ex = next(r for r in rows if r.get("event") == "exit" and r["system"] == "absorb")
        s.assertEqual(ex["exit_kind"], "time"); s.assertEqual(ex["out_athens"], "16:52:00"); s.assertEqual(ex["exit"], 104.25)

    def test_pending_entry_is_dropped_and_no_signal_on_candles(s):
        t = base_tape(); e, rows = run(t)  # 16:41 absorption candle closed by... nothing yet: close it with tick
        e.tick(ms(2026, 11, 30, 16, 42, 0)); s.assertIsNotNone(e.books["absorb"].pending)
        e.last_t = ms(2026, 11, 30, 16, 41, 59)
        n_sig = e.signals
        e.backfill([candle(16, 42, 104, 120, 80, 100, 50), candle(16, 43, 100, 130, 70, 100, 50)], ms(2026, 11, 30, 16, 44, 1), "test")
        s.assertIsNone(e.books["absorb"].pending); s.assertIsNone(e.books["absorb"].pos)
        s.assertTrue(any(r.get("event") == "skip" and "feed gap" in r.get("why", "") for r in rows))
        s.assertEqual(e.signals, n_sig)

    def test_warm_puts_gap_candles_back(s):
        d = tempfile.mkdtemp(); old = B.REC_DIR; B.REC_DIR = d
        try:
            e, rows = short_in_trade()
            pr = [x for x in base_tape().p] + [(ms(2026, 11, 30, 16, 42) + 1, 104, 0.5, "A"), (ms(2026, 11, 30, 16, 46, 2), 97, 1, "B")]
            with open(B.rec_path(pr[0][0]), "w") as f:
                for i, (t, px, sz, sd) in enumerate(pr): f.write(json.dumps([t, px, sz, sd, i]) + "\n")
            with open(B.gap_path(pr[0][0]), "w") as f:
                for k in (43, 44, 45): f.write(json.dumps([ms(2026, 11, 30, 16, k), 100, 101, 95, 96, 2.0]) + "\n")
            e2 = B.Engine(); B.warm(e2, now=ms(2026, 11, 30, 16, 47, 30)); e2.tick(ms(2026, 11, 30, 16, 47, 30))
            mins = [(F.Bar.__name__ if not getattr(b, "candle_only", False) else "candle", b.t0) for b in e2.fb.closed[1][-5:]]
            s.assertEqual([k for k, _ in mins], ["Bar", "candle", "candle", "candle", "Bar"], mins)
        finally: B.REC_DIR = old


class WholeLoop(unittest.TestCase):
    def test_socket_killed_mid_trade_then_backfilled_target(s):
        """Server -> Feed -> Engine; the socket dies with the short open; the gap marker triggers fill_gap (candleSnapshot faked
        with the minutes the server 'missed'), the target is found on the backfilled candle, books and candles survive."""
        hl = FakeHL(); f = B.Feed("xyz:XYZ100", url=hl.url); jr = []
        try:
            e, rows = short_in_trade(); trades_before = list(e.books["absorb"].trades); n1 = len(e.fb.closed[1])
            s.assertTrue(wait(lambda: f.connected))
            # the live clock is the tape's: now = 16:46:05 on the tape day
            now = ms(2026, 11, 30, 16, 46, 5)
            cs = [candle(16, 43, 103, 104, 99, 100), candle(16, 44, 100, 101, 95, 96), candle(16, 45, 96, 97, 95, 96)]
            t_kill = time.time(); hl.kill()
            g = drain(f, "gap"); s.assertIsNotNone(g); back = time.time() - t_kill
            row = B.fill_gap(e, now, f"websocket drop ({g[3]})", jr.append, fetch=lambda a, b: cs)
            hl.trade(97, t=ms(2026, 11, 30, 16, 46, 6)); x = drain(f)
            e.process(*x[:4])
            ex = [r for r in rows if r.get("event") == "exit" and r["system"] == "absorb"]
            print(f"\n  whole loop: socket killed -> back in {back:.2f} s; gap row: {row['candles']} candles {row['candle_minutes_athens']}; exit {ex[0]['exit_kind']} {ex[0]['exit']} at {ex[0]['out_athens']}")
            s.assertLess(back, 3.0); s.assertEqual(ex[0]["exit_kind"], "target"); s.assertEqual(jr[0]["event"], "feed_gap")
            s.assertEqual(e.books["absorb"].trades[:len(trades_before)], trades_before)
            s.assertEqual(len(e.fb.closed[1]), n1 + 4); s.assertEqual(e.last_px, 97.0)
        finally: f.stop(); hl.down()


if __name__ == "__main__": unittest.main()
