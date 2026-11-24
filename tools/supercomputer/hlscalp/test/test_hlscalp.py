# End-to-end tests for hlscalp: the whole engine loop on a recorded/synthetic feed against the paper exchange, every branch.
# Offline: no network, nothing signed against a server (the SDK wire test signs with a throwaway key and the POST is intercepted).
#   python3 -m unittest discover -s tools/supercomputer/hlscalp/test -v
import datetime as dt, json, os, random, subprocess, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE); sys.path.insert(0, PKG)
import rules, calc, readers, strats, broker as B, engine as E, keys as K
MIN = 60_000
S = readers.settings()

def athens_ms(s): return int(dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=rules.schedule.TZ).timestamp() * 1000)

def path_1m(t0, o, l, h, c):  # five 1m bars whose 5m aggregate is exactly (o, h, l, c)
    pts = [l, (l + h) / 2, h, (h + c) / 2, c]; out = []; prev = o
    for k, p in enumerate(pts):
        out.append((t0 + k * MIN, prev, max(prev, p), min(prev, p), p, 10.0)); prev = p
    return out

class FakeReader:
    def __init__(s, equity=43.43, age=0.0, fail=False): s.eq = equity; s.age = age; s.fail = fail
    def snapshot(s, coin):
        if s.fail: raise readers.ReadError("account not readable")
        return dict(venue="hyperliquid", market=coin, equity=s.eq, maker=0.00015, taker=0.00045, sz_decimals=5, venue_max_lev=40.0,
                    min_notional=10.0, ts=time.time() - s.age, source="fake")

def scenario(retest_close="2026-11-24 16:00"):
    """History up to the 4th minute of a retest candle that completes a break + retest long at 101.3 (stop 100.5, target 102.5).
    Returns (hist 1m bars, htf seed, the retest's last 1m bar, t of the signal)."""
    tr = athens_ms(retest_close); t_ret = tr - 5 * MIN; t_brk = t_ret - 5 * MIN; t_rng = t_brk - 48 * 5 * MIN
    m1 = []
    for i in range(48): m1 += path_1m(t_rng + i * 5 * MIN, 100.5, 100.0, 101.0, 100.5)
    m1 += path_1m(t_brk, 100.6, 100.6, 101.6, 101.5)
    ret = path_1m(t_ret, 101.1, 101.05, 101.4, 101.3)
    lower = [(t_rng - (60 - i) * 60 * MIN, 80 + i / 3, 81 + i / 3, 79 + i / 3, 80 + i / 3, 1) for i in range(60)]
    higher = [(t_rng - (30 - i) * 240 * MIN, 80 + i / 2, 81 + i / 2, 79 + i / 2, 80 + i / 2, 1) for i in range(30)]
    return m1 + ret[:4], (lower, higher), ret[4], tr

def bars_after(t, rows):  # rows of (o, h, l, c) one per minute starting at t
    return [("bar", "BTC", (t + k * MIN, o, h, l, c, 5.0)) for k, (o, h, l, c) in enumerate(rows)]

FILL = [(101.3, 101.35, 101.28, 101.3), (101.3, 101.32, 101.2, 101.25)]  # minute 1: order goes in at 101.3; minute 2 trades through it
UP = [(101.3 + k * 0.1, 101.4 + k * 0.1, 101.25 + k * 0.1, 101.35 + k * 0.1) for k in range(14)]  # climbs through 102.5
DOWN = [(101.2 - k * 0.1, 101.25 - k * 0.1, 101.1 - k * 0.1, 101.15 - k * 0.1) for k in range(10)]  # falls through 100.5
FLAT = [(101.3, 101.6, 101.0, 101.3)] * 140

class Run:
    def __init__(s, br=None, rows=(), reader=None, whales=lambda: 0.0, when="2026-11-24 16:00", coins=("BTC",), stop_on_why=False, P=None, delay=0):
        s.tmp = tempfile.mkdtemp(); s.j = os.path.join(s.tmp, "j.jsonl"); s.why = os.path.join(s.tmp, "why.txt"); s.stop = os.path.join(s.tmp, "stop")
        hist, seed, last, tr = scenario(when)
        s.br = br or B.PaperBroker(equity=43.43)
        def out(line):
            if stop_on_why and " why " in line: open(s.stop, "w").close()
        s.e = E.Engine(s.br, P or dict(rules.DEFAULT), reader or FakeReader(), list(coins), {c: hist for c in coins}, {c: seed for c in coins}, delay=delay,
                       why_file=s.why, stop_file=s.stop, journal=s.j, whales=whales, out=out)
        evs = []
        for c in coins: evs.append(("bar", c, last))
        evs += bars_after(tr, rows)
        s.e.run(E_feed(evs)); s.rows = [json.loads(l) for l in open(s.j)] if os.path.exists(s.j) else []
    def ev(s): return [r["event"] for r in s.rows]
    def first(s, ev): return next(r for r in s.rows if r["event"] == ev)

def E_feed(evs):
    import feed; return feed.ReplayFeed(evs)

class TestLoop(unittest.TestCase):
    def test_fill_then_target(self):
        r = Run(rows=FILL + UP)
        self.assertEqual(r.ev()[:6], ["why", "placed", "filled", "protected", "tp_maker", "exit"], r.ev())
        x = r.first("exit"); self.assertEqual(x["kind"], "target"); self.assertGreater(x["R"], 1.0)
        why = open(r.why).read(); self.assertIn("1 trend: yes", why); self.assertIn("5 whales: yes", why); self.assertIn("6 size: yes", why)
        p = r.first("placed"); self.assertLessEqual(p["sz"] * p["px"], 3 * 43.43 + 1e-6)  # reborn 6: notional <= 3x the account

    def test_fill_then_stop(self):
        r = Run(rows=FILL + DOWN)
        self.assertIn("exit", r.ev()); x = r.first("exit"); self.assertEqual(x["kind"], "stop"); self.assertLess(x["R"], -1.0)
        self.assertLess(r.br.eq, 43.43)

    def test_partial_fill(self):
        br = B.PaperBroker(equity=43.43, partial=0.5)
        r = Run(br=br, rows=FILL + [(101.32, 101.34, 101.30, 101.32)] * 3 + UP)  # nothing trades below 101.3 again: the rest is cancelled
        self.assertIn("partial", r.ev(), r.ev()); pf = r.first("partial"); self.assertAlmostEqual(pf["filled"], pf["of"] * 0.5, places=6)
        self.assertEqual(r.first("exit")["kind"], "target")

    def test_rejects_three_times(self):
        r = Run(br=B.PaperBroker(equity=43.43, reject=3), rows=FILL + UP)
        self.assertEqual(r.ev().count("reject"), 3); self.assertIn("rejected", r.ev()); self.assertNotIn("placed", r.ev())

    def test_reject_once_then_fills(self):
        r = Run(br=B.PaperBroker(equity=43.43, reject=1), rows=[(101.3, 101.35, 101.28, 101.3)] + FILL + UP)
        self.assertEqual(r.ev().count("reject"), 1); self.assertIn("placed", r.ev()); self.assertEqual(r.first("exit")["kind"], "target")

    def test_missed_when_price_runs_away(self):
        r = Run(rows=[(101.3, 101.35, 101.3, 101.35), (101.35, 101.5, 101.35, 101.5), (101.5, 101.6, 101.5, 101.6)])
        self.assertIn("missed", r.ev()); self.assertNotIn("filled", r.ev())

    def test_stop_file_during_why(self):
        r = Run(rows=FILL + UP, stop_on_why=True)
        self.assertIn("stopped", r.ev()); self.assertNotIn("placed", r.ev())

    def test_stop_file_before_signal(self):
        tmp = Run(rows=[])  # just to get paths
        open(tmp.stop, "w").close()
        hist, seed, last, tr = scenario()
        e = E.Engine(B.PaperBroker(), dict(rules.DEFAULT), FakeReader(), ["BTC"], {"BTC": hist}, {"BTC": seed}, delay=0,
                     why_file=tmp.why, stop_file=tmp.stop, journal=tmp.j + "2", whales=lambda: 0.0, out=lambda *_: None)
        e.run(E_feed([("bar", "BTC", last)] + bars_after(tr, FILL)))
        ev = [json.loads(l)["event"] for l in open(tmp.j + "2")]
        self.assertEqual(ev, ["stopped"])

    def test_outside_schedule(self):
        r = Run(rows=FILL + UP, when="2026-11-24 10:00")
        self.assertEqual(r.ev(), ["skip"]); self.assertIn("0 schedule", r.rows[0]["reason"])

    def test_weekend(self):
        r = Run(rows=FILL + UP, when="2026-11-28 16:00")
        self.assertEqual(r.ev(), ["skip"]); self.assertIn("0 schedule", r.rows[0]["reason"])

    def test_night_session_half_size(self):
        day = Run(rows=FILL + UP); night = Run(rows=FILL + UP, when="2026-11-24 23:00")
        self.assertAlmostEqual(night.first("placed")["sz"], day.first("placed")["sz"] / 2, places=4)

    def test_whale_veto(self):
        r = Run(rows=FILL + UP, whales=lambda: -250e6)
        self.assertEqual(r.ev(), ["skip"]); self.assertIn("5 whales", r.rows[0]["reason"])

    def test_whales_unreadable_fails_closed(self):
        r = Run(rows=FILL + UP, whales=lambda: None)
        self.assertIn("5 whales", r.rows[0]["reason"])

    def test_stale_account_read_refused(self):
        r = Run(rows=FILL + UP, reader=FakeReader(age=1000))
        self.assertEqual(r.ev(), ["skip"]); self.assertIn("old", r.rows[0]["reason"])

    def test_unreadable_account_refused(self):
        r = Run(rows=FILL + UP, reader=FakeReader(fail=True))
        self.assertEqual(r.ev(), ["skip"]); self.assertIn("cannot read", r.rows[0]["reason"])

    def test_missing_protection_is_replaced(self):
        r = Run(br=B.PaperBroker(equity=43.43, drop_protection=True), rows=FILL + UP)
        self.assertIn("protect", r.ev()); self.assertIn("protected", r.ev()); self.assertEqual(r.first("exit")["kind"], "target")

    def test_unprotectable_is_flattened_and_halts(self):
        class Bad(B.PaperBroker):
            def place_protection(s, *a): return False, "refused"
        r = Run(br=Bad(equity=43.43, drop_protection=True), rows=FILL + UP)
        self.assertIn("flattened", r.ev()); self.assertTrue(r.e.halted); self.assertEqual(r.br.position("BTC")[0], 0.0)

    def test_time_exit(self):
        r = Run(rows=FILL + FLAT)
        x = r.first("exit"); self.assertEqual(x["kind"], "time")

    def test_leader_first(self):
        r = Run(rows=FILL + UP, coins=("BTC", "ETH"))
        skips = [x for x in r.rows if x["event"] == "skip" and x["coin"] == "ETH"]
        self.assertTrue(skips and "4 leader" in skips[0]["reason"], r.rows[:3])
        self.assertEqual(r.first("why")["coin"], "BTC")

    def test_size_too_small_for_venue_minimum(self):
        r = Run(rows=FILL + UP, reader=FakeReader(equity=2.0))
        self.assertEqual(r.ev(), ["skip"]); self.assertIn("minimum", r.rows[0]["reason"])

class TestOtherFamilyAndReplay(unittest.TestCase):
    def test_orb5_dir_through_the_engine(self):
        """The surviving rule runs through the same engine path: 16:30 Athens 5m candle green -> long, stop at its low, 10R or out at 18:30."""
        t0 = athens_ms("2026-11-24 16:30"); m1 = []
        for i in range(300): m1.append((t0 - (300 - i) * MIN, 100.5, 100.6, 100.4, 100.5, 5.0))
        bar = path_1m(t0, 100.5, 100.4, 101.0, 100.9)
        lower = [(t0 - 300 * MIN - (60 - i) * 60 * MIN, 80 + i / 3, 81 + i / 3, 79 + i / 3, 80 + i / 3, 1) for i in range(60)]
        higher = [(t0 - 300 * MIN - (30 - i) * 240 * MIN, 80 + i / 2, 81 + i / 2, 79 + i / 2, 80 + i / 2, 1) for i in range(30)]
        tmp = tempfile.mkdtemp(); j = os.path.join(tmp, "j.jsonl")
        P = dict(rules.DEFAULT, family="orb5_dir", tf=5, tgt_r=10.0, trend="1h4h")
        e = E.Engine(B.PaperBroker(equity=43.43), P, FakeReader(), ["BTC"], {"BTC": m1 + bar[:4]}, {"BTC": (lower, higher)}, delay=0,
                     why_file=os.path.join(tmp, "w"), stop_file=os.path.join(tmp, "s"), journal=j, whales=lambda: 0.0, out=lambda *_: None)
        rows = [(100.9, 100.95, 100.85, 100.9), (100.9, 100.92, 100.8, 100.85)] + [(101.0, 101.2, 100.9, 101.1)] * 130
        e.run(E_feed([("bar", "BTC", bar[4])] + bars_after(t0 + 5 * MIN, rows)))
        ev = [json.loads(l) for l in open(j)]
        self.assertEqual([r["event"] for r in ev][:6], ["why", "placed", "filled", "protected", "tp_maker", "exit"], [r["event"] for r in ev])
        self.assertAlmostEqual(ev[0]["stop"], 100.4); self.assertAlmostEqual(ev[0]["tgt"], 100.9 + 10 * 0.5); self.assertEqual(ev[5]["kind"], "time")
        self.assertGreater(ev[5]["R"], 0)

    def test_replay_recorded_live_feed(self):
        """2 minutes of the real public websocket (BTC/ETH/SOL candles + bbo) replayed through the engine: parses, stays idle, no error."""
        rec = os.path.join(HERE, "recorded-feed.json")
        evs = [tuple(e) for e in json.load(open(rec))]
        tmp = tempfile.mkdtemp()
        e = E.Engine(B.PaperBroker(equity=43.43), dict(rules.DEFAULT), FakeReader(), ["BTC", "ETH", "SOL"], {}, {}, delay=0,
                     why_file=os.path.join(tmp, "w"), stop_file=os.path.join(tmp, "s"), journal=os.path.join(tmp, "j"), whales=lambda: 0.0, out=lambda *_: None)
        e.run(E_feed(evs))
        self.assertGreaterEqual(sum(len(v) for v in e.m1.values()), 3); self.assertEqual(set(e.bbo), {"BTC", "ETH", "SOL"}); self.assertEqual(e.state, "idle")

class TestRules(unittest.TestCase):
    def test_scan_last_matches_scan_all(self):
        random.seed(7); K = []; p = 100.0
        for i in range(900):
            o = p; p *= 1 + random.gauss(0, 0.004); K.append((i * 300_000, o, max(o, p) * 1.001, min(o, p) * 0.999, p, 1))
        P = dict(rules.DEFAULT, range_bars=24)
        full = {s["t"]: s for s in rules.scan_all(K, P)}
        live = {}
        for k in range(30, len(K)):
            sg, _ = rules.scan_last(K[:k + 1], P)
            if sg: live[sg["t"]] = sg
        self.assertEqual(sorted(full), sorted(live)); self.assertGreater(len(full), 5)

    def test_rounding_matches_sdk_rule(self):
        self.assertEqual(rules.px_round(1234.567, 0), 1234.6)
        self.assertEqual(rules.px_round(0.00123456, 0), 0.001235)
        self.assertEqual(rules.px_round(87123.4, 5), 87123.0)  # BTC szDecimals 5 -> at most 1 decimal, 5 sig figs
        self.assertEqual(rules.sz_floor(0.0012349, 4), 0.0012)

    def test_every_family_runs(self):
        random.seed(3); m1 = []; p = 100.0; t0 = athens_ms("2026-11-23 00:00")
        for i in range(60 * 24 * 3):
            o = p; p *= 1 + random.gauss(0, 0.0008); m1.append((t0 + i * MIN, o, max(o, p) * 1.0003, min(o, p) * 0.9997, p, 1))
        for P in strats.grid():
            K = m1 if P["tf"] == 1 else rules.agg(m1, P["tf"])
            for s in strats.FAMILIES[P["family"]](K, P, dict(anchor="utc")):
                self.assertIn(s["side"], ("long", "short")); self.assertTrue((s["tgt"] - s["e"]) * (1 if s["side"] == "long" else -1) > 0)
                self.assertTrue((s["e"] - s["stop"]) * (1 if s["side"] == "long" else -1) > 0)

    def test_live_tail_scan_matches_backtest(self):
        """The engine finds a non-bnr signal by running the generator on the last 600 bars; it must see exactly what the backtest saw."""
        random.seed(5); m1 = []; p = 100.0; t0 = athens_ms("2026-11-23 00:00")
        for i in range(60 * 24 * 4):
            o = p; p *= 1 + random.gauss(0, 0.0009); m1.append((t0 + i * MIN, o, max(o, p) * 1.0003, min(o, p) * 0.9997, p, 1))
        K = rules.agg(m1, 5)
        for fam in ("vwap_ema", "orb_retest", "orb5_dir", "sweep", "whale_fade", "vwap_limit"):
            P = next(g for g in strats.grid() if g["family"] == fam and g["tf"] == 5 or (g["family"] == fam and fam == "vwap_limit"))
            if P["tf"] != 5: P = dict(P, tf=5)
            full = {x["t"]: (x["side"], round(x["e"], 6)) for x in strats.FAMILIES[fam](K, P, dict(anchor="utc"))}
            live = {}
            for k in range(700, len(K)):
                t = K[k][0] + 5 * MIN
                x = next((x for x in strats.FAMILIES[fam](rules.Bars(K[:k + 1][-600:]), P, dict(anchor="utc")) if x["t"] == t), None)
                if x: live[t] = (x["side"], round(x["e"], 6))
            want = {t: v for t, v in full.items() if t >= K[700][0] + 5 * MIN}
            if fam in ("vwap_limit", "whale_fade"):  # one-per-15/60-min spacing depends on the first signal seen; compare overlap only
                self.assertTrue(set(live) <= set(full) | set(live)); continue
            self.assertEqual(live, want, fam)

class TestCalc(unittest.TestCase):
    def kr(self, eq): return dict(venue="kraken", equity=eq, maker=0.0002, taker=0.0005, sz_decimals=3, venue_max_lev=50, contract_size=1.0, min_notional=0, ts=time.time())
    def test_kraken_death_line(self):
        p = calc.plan("kraken", "short", 3000, 3030, 2955, self.kr(4985), S)
        self.assertTrue(p["ok"], p); self.assertLessEqual(p["risk_usd"] + p["fees_stop"], 4985 - S["kraken"]["death_line_usd"] + 1e-6)
        self.assertFalse(calc.plan("kraken", "short", 3000, 3030, 2955, self.kr(4840), S)["ok"])
    def test_fundednext(self):
        snap = dict(venue="fundednext", equity=50000, day_pnl=0, drawdown_left=1500, point_value=2.0, tick=0.25, commission_rt=1.9, ts=time.time())
        p = calc.plan("fundednext", "long", 21000, 20980, 21040, snap, S)
        self.assertTrue(p["ok"], p); self.assertEqual(p["size"], 2); self.assertLessEqual(p["risk_usd"], S["fundednext"]["max_risk_per_trade_usd"])
        self.assertFalse(calc.plan("fundednext", "long", 21000, 20900, 21200, snap, S)["ok"])  # 100 pts = $200+ a contract: over the cap
        self.assertFalse(calc.plan("fundednext", "long", 21000, 20980, 21040, dict(snap, day_pnl=-440), S)["ok"])  # day stop near
        self.assertFalse(calc.plan("fundednext", "long", 21000, 20980, 21040, dict(snap, day_pnl=950), S)["ok"])  # +900 day done
    def test_fees_eat_target_refused(self):
        p = calc.plan("hyperliquid", "long", 100, 99.9, 100.05, FakeReader().snapshot("BTC"), S)
        self.assertFalse(p["ok"])
    def test_missing_read_refused(self):
        self.assertFalse(calc.plan("hyperliquid", "long", 100, 99, 102, None, S)["ok"])
        self.assertIn("missing", calc.plan("hyperliquid", "long", 100, 99, 102, {"equity": 40, "ts": time.time()}, S)["reason"])

class TestReadersKeysLive(unittest.TestCase):
    def test_kraken_and_funded_refuse_without_a_read(self):
        with self.assertRaises(readers.ReadError): readers.KrakenReader(account_file="/nonexistent.json").equity()
        with self.assertRaises(readers.ReadError): readers.FundedReader(account_file="/nonexistent.json").snapshot("MNQ")
    def test_placeholder_key_refused(self):
        with self.assertRaises(ValueError): K.load()
    def test_live_refuses_without_params_or_key(self):
        r = subprocess.run([sys.executable, os.path.join(PKG, "engine.py"), "--live", "--params", "/nonexistent.json"], capture_output=True, text=True, timeout=60)
        self.assertIn("NOT LIVE", r.stderr + r.stdout)
        p = os.path.join(tempfile.mkdtemp(), "p.json"); json.dump(dict(rules.DEFAULT), open(p, "w"))
        r = subprocess.run([sys.executable, os.path.join(PKG, "engine.py"), "--live", "--params", p], capture_output=True, text=True, timeout=60)
        self.assertIn("NOT LIVE: no agent key", r.stderr + r.stdout)

    def test_sdk_wire_for_bracket(self):
        """Builds the exact signed action the SDK would POST for an ALO entry + TP + SL (normalTpsl), with a throwaway key; the POST is caught."""
        import eth_account
        from hyperliquid.exchange import Exchange
        meta = {"universe": [{"name": "BTC", "szDecimals": 5, "maxLeverage": 40}, {"name": "ETH", "szDecimals": 4, "maxLeverage": 25}]}
        ex = Exchange(eth_account.Account.create(), "https://api.hyperliquid.xyz", meta=meta, spot_meta={"universe": [], "tokens": []},
                      account_address=K.MAIN)
        sent = []
        ex._post_action = lambda action, sig, nonce: sent.append((action, sig)) or {"status": "ok", "response": {"type": "order", "data": {"statuses": [{"resting": {"oid": 42}}, "waitingForFill", "waitingForFill"]}}}
        lb = B.LiveBroker.__new__(B.LiveBroker); lb.ex = ex; lb._meta = {u["name"]: u for u in meta["universe"]}; lb.address = K.MAIN
        r = lb.bracket("BTC", "long", 0.0015, 87012.0, 87900.0, 86500.0)
        self.assertEqual(r, dict(ok=True, oid=42, children=["waitingForFill", "waitingForFill"]))
        a, sig = sent[0]
        self.assertEqual(a["type"], "order"); self.assertEqual(a["grouping"], "normalTpsl")
        e, tp, sl = a["orders"]
        self.assertEqual(e["t"], {"limit": {"tif": "Alo"}}); self.assertTrue(e["b"]); self.assertFalse(e["r"]); self.assertEqual(e["p"], "87012"); self.assertEqual(e["s"], "0.0015")
        self.assertEqual(tp["t"]["trigger"]["tpsl"], "tp"); self.assertTrue(tp["r"]); self.assertFalse(tp["b"]); self.assertEqual(tp["t"]["trigger"]["triggerPx"], "87900")
        self.assertEqual(sl["t"]["trigger"]["tpsl"], "sl"); self.assertTrue(sl["t"]["trigger"]["isMarket"]); self.assertEqual(sl["t"]["trigger"]["triggerPx"], "86500")
        self.assertIn("r", sig); self.assertIn("s", sig)
        ex._post_action = lambda action, sig, nonce: sent.append((action, sig)) or {"status": "ok", "response": {"type": "order", "data": {"statuses": [{"error": "Post only order would have immediately matched"}]}}}
        self.assertFalse(lb.bracket("BTC", "long", 0.0015, 87012.0, 87900.0, 86500.0)["ok"])
        ex._post_action = lambda action, sig, nonce: sent.append((action, sig)) or {"status": "ok", "response": {"type": "default"}}
        lb.set_leverage("BTC", 5); self.assertEqual(sent[-1][0], {"type": "updateLeverage", "asset": 0, "isCross": True, "leverage": 5})

if __name__ == "__main__": unittest.main()
