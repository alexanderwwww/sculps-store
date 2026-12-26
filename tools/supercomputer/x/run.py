# SUPERCOMPUTER X: one supervisor for all of Alex's trading (replaces hlauto, krakenscan, nq15, tvevery, tvscalp, whalecopy...).
#   python3 x/run.py                dry: everything runs and is journaled; on the real line the cursor fills tickets but never
#                                   presses an order button (on a local test line it presses, so the simulation is the real job)
#   python3 x/run.py --live         real orders, through the cursor only, for rules whose learn status is "live" (or that Alex put
#                                   in settings live_override). Paper rules keep paper-trading beside them.
#   python3 x/run.py --probe        read-only: what the cursor sees on each venue page (the selectors marked to-verify), no clicks
#   python3 x/run.py --pine         one-time: put the X Scalper indicator on the TradingView chart (x/pine_install.py)
#   options: --jobs a,b  --cycles N (stop after N rounds; tests)  --every S (seconds between rounds, default 20)
# It starts, repairs (a frozen tab is replaced from the extension's background, never fronted) and resumes itself (state in
# trading-why/x-state.json: what X opened, so it never touches anything it did not open). Status: /tmp/x-status.txt, one line a job.
import json, os, subprocess, sys, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import core
from core import CursorError, journal, status
import marketdata as M, strategies as ST, learn, venues, spy as SPY, schedule
import readers, calc, threading
import whalecopy, crthl

class X:
    def __init__(s, live=False, jobs=None):
        s.S = core.settings(); s.live = live; s.press = live or core.local_line()
        s.mode = "live" if live else "dry"; s.V = {}; s.spy = SPY.Spy(s.S); s.st = core.load_state(); s.jobs = jobs; s.repaired = {}
        s.wc = None; s.wc_lock = threading.Lock(); s.wc_thread = False
        s.crt = None; s.crt_lock = threading.Lock(); s.crt_thread = False
        s.fut_v = None; s.fut_lock = threading.Lock(); s.fut_thread = False
        s.delay = float(os.environ.get("X_WHY_DELAY", s.S["all"]["why_delay_s"]))
        journal("x", "start", mode=s.mode, press=s.press, line=core.line_url(), jobs=jobs)
    def v(s, name):
        if name not in s.V: s.V[name] = venues.make(name, s.S, s.press)
        return s.V[name]
    def save(s): core.save_state(s.st)

    # ---------------- the one road every trade takes ----------------
    def enter(s, rule, venue, coin, side, e, stop, tgt, size_factor, checks, market=None, crypto=True, gate=None, limits=None):
        J = lambda ev, **kw: journal(rule, ev, **{"venue": venue, "coin": coin, "side": "long" if side > 0 else "short", **kw})
        st = learn.status_of(rule); paper = st != "live"  # a live rule takes the cursor road; in dry the cursor stops before pressing (real line)
        if venue == "tvpaper": paper = False  # TradingView paper IS paper money: the cursor places it there
        if st not in ("paper", "live"): return J("skip", reason=f"rule status {st}")
        if rule in s.st["open"]: return None
        if s.S["accounts"].get(venue, {}).get("hold"): return J("refused", reason=f"{venue} on hold: {s.S['accounts'][venue].get('_hold', 'Alex holds this account')[:120]}")
        if venue == "hyperliquid" and whalecopy.holding(): return J("skip", reason="whale_copy holds the Hyperliquid account (whole margin): no other rule enters")
        if s.st["halted"].get(venue): return J("skip", reason=f"{venue} halted after an unconfirmed order: Claude checks it before anything else")
        if os.path.exists(core.tmp("hl-stop")): return J("stopped", reason=f"{core.tmp('hl-stop')} exists")
        if size_factor <= 0: return J("refused", reason="outside Alex's schedule", checks=checks)
        if crypto:
            ok, why = s.spy.veto(coin, side); checks["whales"] = why
            if not ok: return J("refused", reason="whale veto: " + why, checks=checks)
        V = s.v(venue)
        lk = dict(limits=limits) if limits else {}  # a rule's own leverage / risk % (calc caps them at reborn's 5x / 5%)
        pl = V.plan(side, e, stop, tgt, market or coin, size_factor, entry_maker=venue == "hyperliquid", **lk)
        if not pl.get("ok"): return J("refused", reason=pl.get("reason"), plan=pl, checks=checks)
        if not paper:
            try:
                theirs = V.positions().get(coin)
                if theirs: return J("skip", reason=f"{venue} already has a {coin} position X did not open: never touched")
            except Exception as ex: return J("refused", reason=f"cannot read {venue} positions ({ex})")
        lines = [f"{'PAPER ' if paper else ''}{'LONG' if side > 0 else 'SHORT'} {coin} on {venue} @ {e:.6g}  stop {stop:.6g}  target {tgt:.6g}",
                 f"size {pl['size']} risk ${pl['risk_usd']:.2f}  fees ${pl['fees_target']:.2f}  net {pl['net_r_target']:+.2f}R  ({rule}, {st})",
                 *[f"{k}: {v}" for k, v in checks.items()]]
        if not core.show_why(rule, lines, None if paper else V.host, 0 if paper else s.delay):
            return J("stopped", reason="hl-stop appeared during the WHY wait, not placed")
        if gate:  # a scalp re-checks the price AFTER the WHY wait (late, through the stop, 3x cost) and is re-sized at that price
            try: gok, gwhy, gpx = gate()
            except Exception as ex: gok, gwhy, gpx = False, f"cannot read the price after the WHY wait ({ex})", None
            if not gok: return J("skip", reason=gwhy)
            pl = V.plan(side, gpx, stop, tgt, market or coin, size_factor, entry_maker=venue == "hyperliquid", **lk)
            if not pl.get("ok"): return J("refused", reason=pl.get("reason"), plan=pl, checks=checks)
            e = gpx; J("gate", why=gwhy, px=gpx, plan=pl)
        if paper:
            s.st["open"][rule] = dict(venue=venue, coin=coin, side=side, e=e, stop=stop, tgt=tgt, plan=pl, mode="paper", at=core.now_s(), filled=False)
            s.save(); return J("paper_open", e=e, stop=stop, tgt=tgt, plan=pl)
        try:
            with core.Lock(venue):
                res = V.place(coin, side, pl, tgt, stop, lambda ev, **kw: J(ev, **kw))
        except core.Busy as b: return J("skip", reason=str(b))
        except CursorError as ex: res = dict(ok=False, state="error", why=str(ex), halt="Place" in str(ex) or "confirm" in str(ex))
        if res.get("halt"): s.st["halted"][venue] = res.get("why"); s.save()
        if not res["ok"]: return J("not_placed", state=res["state"], why=res.get("why"))
        s.st["open"][rule] = dict(venue=venue, coin=coin, side=side, e=res.get("entry") or e, stop=stop, tgt=tgt, plan=pl, mode="live", at=core.now_s(), size=res.get("size"))
        s.save(); return J("open", entry=res.get("entry"), size=res.get("size"))

    def exit(s, rule, kind, px, why, usd=None):
        o = s.st["open"].get(rule)
        if not o: return
        J = lambda ev, **kw: journal(rule, ev, **{"venue": o["venue"], "coin": o["coin"], **kw})
        if o["mode"] == "live" and kind in ("flip", "time"):
            try:
                with core.Lock(o["venue"]): r = s.v(o["venue"]).close(o["coin"], J)
            except (core.Busy, CursorError) as ex: return J("close_failed", why=str(ex))
            if not r.get("ok"): return
        fee = o["plan"].get("fees_target", 0)
        sd = o["side"]; d = abs(o["e"] - o["stop"]) or 1e-9
        R = ((px - o["e"]) * sd) / d - (o["plan"].get("fees_stop", 0) if kind != "target" else fee) / max(o["plan"].get("risk_usd", 1e-9), 1e-9)
        if usd is None: usd = R * o["plan"].get("risk_usd", 0)
        else: R = usd / max(o["plan"].get("risk_usd", 1e-9), 1e-9)  # the exchange's own closedPnl minus fees, read back
        dp = s.st.setdefault("day_pnl", {}); day = core.athens().strftime("%Y-%m-%d")
        if dp.get("date") != day: dp.clear(); dp["date"] = day
        dp[rule] = round(dp.get(rule, 0.0) + usd, 4)
        del s.st["open"][rule]; s.save()
        return J("exit", rule=rule, mode=o["mode"], kind=kind, px=px, R=round(R, 3), usd=round(usd, 2), why=why)

    def manage_paper(s, rule, bars1m):
        """A paper order fills only when a later 1m bar trades THROUGH its limit (within the venue's wait); then stop/target."""
        o = s.st["open"].get(rule)
        if not o or o["mode"] != "paper": return
        sd = o["side"]; after = [b for b in bars1m if b[0] >= o["at"] * 1000]
        if not o["filled"]:
            wait = s.S["accounts"].get(o["venue"], {}).get("limit_wait_s", 120)
            hit = next((b for b in after if ((b[3] < o["e"]) if sd > 0 else (b[2] > o["e"]))), None)
            if hit and hit[0] <= (o["at"] + max(wait, 60)) * 1000: o["filled"] = True; o["fill_t"] = hit[0]; s.save(); journal(rule, "paper_filled", px=o["e"])
            elif core.now_s() - o["at"] > max(wait, 60) + 60: del s.st["open"][rule]; s.save(); return journal(rule, "paper_missed", reason="limit not traded through")
            else: return
        for b in [b for b in after if b[0] >= o.get("fill_t", 0)]:
            if (b[3] <= o["stop"]) if sd > 0 else (b[2] >= o["stop"]): return s.exit(rule, "stop", o["stop"], "paper stop")
            if (b[2] > o["tgt"]) if sd > 0 else (b[3] < o["tgt"]): return s.exit(rule, "target", o["tgt"], "paper target")

    def manage_live(s, rule, last_px):
        """A live trade gone from the account was closed by its own TP or SL on the exchange."""
        o = s.st["open"].get(rule)
        if not o or o["mode"] != "live": return
        try: pos = s.v(o["venue"]).positions().get(o["coin"])
        except Exception: return
        if not pos:
            fl = None
            try:  # the exchange's own fills say which side closed it, at what price, for how much (userFillsByTime: dir, px, closedPnl, fee)
                b = getattr(s.v(o["venue"]), "b", None)
                if b: fl = [x for x in b.fills_since(o["coin"], int(o["at"] * 1000) - 600_000) if x.get("coin") == o["coin"]]
            except Exception: fl = None
            cl = [x for x in (fl or []) if str(x.get("dir", "")).startswith("Close")]
            if cl:
                q = sum(float(x["sz"]) for x in cl); px = sum(float(x["px"]) * float(x["sz"]) for x in cl) / q
                usd = sum(float(x.get("closedPnl") or 0) for x in cl) - sum(float(x.get("fee") or 0) for x in fl)
                kind = "target" if abs(px - o["tgt"]) < abs(px - o["stop"]) else "stop"
                return s.exit(rule, kind, px, "closed on the exchange by its own TP/SL (fills read back)", usd=round(usd, 4))
            kind = "target" if (last_px - o["tgt"]) * o["side"] >= -abs(o["tgt"]) * 0.001 else "stop"
            s.exit(rule, kind, o["tgt"] if kind == "target" else o["stop"], "position gone from the account (TP/SL on the exchange)")

    # ---------------- jobs ----------------
    def job_whale_copy(s):
        """Alex, 24 Nov 2026 13:05: "Copy trade all 7 of them ... whoever moves first ... full leverage" (x/whalecopy.py). Live it
        runs in its own thread every strategies.whale_copy.poll_s seconds (a round of the other jobs takes ~70 s)."""
        if learn.status_of("whale_copy") != "live": return status("whale-copy", "not live (add whale_copy to live_override)")
        with s.wc_lock:
            if s.wc is None: s.wc = whalecopy.WhaleCopy(s)
            s.wc.tick()
    def wc_loop(s):
        while True:
            t0 = time.time()
            try: s.job_whale_copy()
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"; status("whale-copy", "ERROR " + msg[:160]); journal("x", "job_error", which="whale_copy", error=msg, trace=traceback.format_exc()[-800:])
            time.sleep(max(0.5, float(s.S["strategies"]["whale_copy"].get("poll_s", 3)) - (time.time() - t0)))
    def job_crt_hl(s):
        """Alex, 24 Nov 2026 17:00: "trade it, bro" (x/crthl.py): the CRT 9:45 Nasdaq candle on Hyperliquid xyz:XYZ100. Live it
        runs in its own thread every strategies.crt_hl.poll_s seconds, so 16:46 is never late behind a ~70 s round."""
        if learn.status_of("crt_hl") != "live": return status("crt-hl", "not live (add crt_hl to live_override)")
        with s.crt_lock:
            if s.crt is None: s.crt = crthl.CrtHL(s)
            s.crt.tick()
    def crt_loop(s):
        while True:
            t0 = time.time()
            try: s.job_crt_hl()
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"; status("crt-hl", "ERROR " + msg[:160]); journal("x", "job_error", which="crt_hl", error=msg, trace=traceback.format_exc()[-800:])
            time.sleep(max(0.5, float(s.S["strategies"]["crt_hl"].get("poll_s", 5)) - (time.time() - t0)))
    def job_futures(s):
        """Alex, 12 Dec 2026: "build something so you can trade yourself ... the whole session ... we do it Monday" (x/futures.py):
        every futures rule on the Lucid account (venue x/tvfut.py). Live it runs in its own thread every futures.poll_s seconds,
        so a 5-minute candle close is acted on at once; a rule presses only when its mode is "live" (Alex's switch)."""
        import futures, tvfut
        F = s.S.get("futures") or {}
        if not F.get("on"): return status("futures", "off (settings futures.on)")
        with s.fut_lock:
            if s.fut_v is None: s.fut_v = tvfut.LucidTV(s.S, s.press)
            futures.cycle(F, venue=s.fut_v, why_delay=s.delay)
    def fut_loop(s):
        while True:
            t0 = time.time()
            try: s.job_futures()
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"; status("futures", "ERROR " + msg[:160]); journal("x", "job_error", which="futures", error=msg, trace=traceback.format_exc()[-800:])
            time.sleep(max(0.5, float((s.S.get("futures") or {}).get("poll_s", 5)) - (time.time() - t0)))
    def job_kraken_read(s):
        try: eq = s.v("kraken").read_page(); status("kraken-read", f"equity ${eq:,.2f} -> {os.path.basename(s.v('kraken').file)}")
        except CursorError as e: status("kraken-read", f"NOT READ: {e}"); s.repair("kraken", str(e))
    def job_whales(s): s.spy.tick()
    def job_daily_trend(s):
        P = s.S["strategies"]["daily_trend"]
        if not P.get("on", True) or s.S["accounts"].get(P["venue"], {}).get("hold"): return status("daily-trend", f"off: {P['venue']} on hold (Alex: hold the Hyperliquid money for the Nasdaq candle)")
        now = core.now_ms(); w = schedule.now(core.athens(), "CRYPTO"); out = []
        for c in P["coins"]:
            rule = f"daily_trend:{c}"
            D = ST.closed(M.candles(c, "1d", now - 60 * M.DAY, now), 1440, now); B15 = ST.closed(M.candles(c, "15m", now - 3 * M.DAY, now), 15, now)
            sig = ST.daily_trend(D, B15, P)
            if not sig: out.append(f"{c} no data"); continue
            o = s.st["open"].get(rule); last = B15[-1][4]
            if o and o["side"] != sig["side"]: s.exit(rule, "flip", last, f"daily close crossed its {P['ma_days']}-day average")
            if o and o["mode"] == "paper": s.manage_paper(rule, M.candles(c, "1m", int(o["at"] * 1000) - 60_000, now))
            if o and o["mode"] == "live": s.manage_live(rule, last)
            pb = sig["pullback"]; side_w = "long" if sig["side"] > 0 else "short"
            if pb and rule not in s.st["open"] and s.st.get("last_pb", {}).get(rule) != pb["t"]:
                checks = {"1 daily trend": f"close {sig['close']:.6g} vs 20d avg {sig['ma']:.6g}: {side_w}", "2 setup": f"15m dip to EMA20 {pb['ema']:.6g} held",
                          "6 size": f"{w['name']} x{w['size']}", "7 TP/SL": "on the order, read back after the fill"}
                if s.quiet_for_open(): out.append(f"{c} waits: the 16:35 opening-range minute keeps the loop"); continue
                r = s.enter(rule, P["venue"], c, sig["side"], pb["e"], pb["stop"], pb["tgt"], w["size"], checks)
                if not schedule_refusal(r): s.st.setdefault("last_pb", {})[rule] = pb["t"]; s.save()  # a schedule refusal keeps the signal for the window
            out.append(f"{c} {side_w}{' open' if rule in s.st['open'] else ''}")
        status("daily-trend", ", ".join(out))
    def job_orb(s):
        P = s.S["strategies"]["orb_btc"]; now = core.now_ms(); c = P["coin"]; w = schedule.now(core.athens(), "CRYPTO")
        B5 = ST.closed(M.candles(c, "5m", now - 6 * 3600_000, now), 5, now)
        B1h = ST.closed(M.candles(c, "1h", now - 40 * 3600_000, now), 60, now); B4h = ST.closed(M.candles(c, "4h", now - 160 * 3600_000, now), 240, now)
        for venue in P["venues"]:
            rule = f"orb_btc:{venue}"; o = s.st["open"].get(rule)
            if o:
                if ST.at_or_after(P["flat_at"], now) or core.now_s() - o["at"] > 3 * 3600: s.exit(rule, "time", B5[-1][4], f"out at {P['flat_at']}")
                elif o["mode"] == "paper": s.manage_paper(rule, M.candles(c, "1m", int(o["at"] * 1000) - 60_000, now))
                else: s.manage_live(rule, B5[-1][4])
        sig, why = ST.orb(B5, B1h, B4h, now, P)
        if not sig: return status("orb", why)
        for venue in P["venues"]:
            rule = f"orb_btc:{venue}"
            if s.st.get("last_orb", {}).get(rule) == sig["t"]: continue
            s.st.setdefault("last_orb", {})[rule] = sig["t"]; s.save()
            e, stop, tgt, mk = sig["e"], sig["stop"], sig["tgt"], c
            if venue == "kraken":  # Kraken's own price: the same distances, scaled to its mark
                try: K = s.v("kraken"); k = K.mark(c) / e; mk = K.instrument(c)["symbol"]  # the symbol, read live off Kraken's instrument list
                except Exception as ex: journal(rule, "refused", reason=f"no Kraken mark price ({ex})"); continue
                e, stop, tgt = e * k, stop * k, tgt * k
            checks = {"1 trend": sig["trend"], "2 setup": f"16:30 5m bar {'green' if sig['side'] > 0 else 'red'} {sig['bar'][1]:.6g}->{sig['bar'][4]:.6g}", "6 size": f"{w['name']} x{w['size']}"}
            s.enter(rule, venue, c, sig["side"], e, stop, tgt, w["size"], checks, market=mk)
        status("orb", f"16:30 bar -> {'long' if sig['side'] > 0 else 'short'}")
    def job_hl_scalp(s):
        """The 24/7 leveraged dip scalp (Alex, 24 Nov 2026: "Apply the same rules on Hyperliquid ... you can scalp ... with leverage").
        Every round: manage the one open scalp (TP/SL on the exchange, out at market after max_hold_min), then the day floor (-6% of
        the day's starting equity stops THIS rule until tomorrow, Athens), then BTC, ETH, SOL in that order (the leader first)."""
        P = s.S["strategies"]["hl_scalp"]; rule = "hl_scalp"; now = core.now_ms(); tf = P["tf"]
        if not P.get("on"): return status("hl-scalp", "off in settings")
        o = s.st["open"].get(rule)
        if o:
            B1 = M.candles(o["coin"], "1m", int(o["at"] * 1000) - 60_000, now); last = B1[-1][4] if B1 else o["e"]
            if o["mode"] == "paper": s.manage_paper(rule, B1)
            else: s.manage_live(rule, last)  # first: did its own TP/SL close it on the exchange?
            if rule in s.st["open"] and core.now_s() - o["at"] > P["max_hold_min"] * 60: s.exit(rule, "time", last, f"out at market after {P['max_hold_min']} min")
            o = s.st["open"].get(rule)
            if o: return status("hl-scalp", f"{o['coin']} {'long' if o['side'] > 0 else 'short'} open @ {o['e']:.6g}, TP {o['tgt']:.6g}, SL {o['stop']:.6g}")
        V = s.v(P["venue"]); day = core.athens().strftime("%Y-%m-%d"); D = s.st.get("hl_scalp_day") or {}
        if D.get("day") != day:
            D = dict(day=day, eq0=V.snapshot(P["coins"][0])["equity"], stopped=None); s.st["hl_scalp_day"] = D; s.save()
            journal(rule, "day_start", equity=D["eq0"])
        if D.get("stopped"): return status("hl-scalp", f"stopped for the day: {D['stopped']}")
        lost = -min(0.0, (s.st.get("day_pnl", {}).get(rule, 0.0) if s.st.get("day_pnl", {}).get("date") == day else 0.0))
        eq = V.snapshot(P["coins"][0])["equity"]; floor = P["day_floor_pct"] * D["eq0"]
        if lost >= floor or D["eq0"] - eq >= floor:
            D["stopped"] = f"day down ${max(lost, D['eq0'] - eq):.2f} >= {P['day_floor_pct']:.0%} of ${D['eq0']:.2f}"; s.save()
            journal(rule, "day_floor", reason=D["stopped"], rule_pnl=-lost, equity=eq, eq0=D["eq0"]); return status("hl-scalp", "stopped for the day: " + D["stopped"])
        A = s.S["all"]; lim = dict(max_leverage=P["leverage"], risk_pct_per_stop=P["risk_pct_per_stop"]); out = []
        for c in P["coins"]:
            B = ST.closed(M.candles(c, f"{tf}m", now - 600 * tf * M.MIN, now), tf, now)
            B1h = ST.closed(M.candles(c, "1h", now - 40 * 3600_000, now), 60, now); B4h = ST.closed(M.candles(c, "4h", now - 160 * 3600_000, now), 240, now)
            sig, why = ST.hl_scalp(B, B1h, B4h, now, P)
            if not sig: out.append(f"{c} {why}"); continue
            if s.st.get("last_scalp", {}).get(c) == sig["t"]: out.append(f"{c} dip already handled"); continue
            if s.quiet_for_open(): out.append(f"{c} dip skipped: 16:33-16:41 the loop belongs to the opening range"); continue
            s.st.setdefault("last_scalp", {})[c] = sig["t"]; s.save()
            sd = 1 if sig["side"] == "long" else -1; snap = V.snapshot(c)
            ok, cwhy = strats_gate(sig, sig["e"], snap, A, P)
            if not ok: journal(rule, "skip", coin=c, reason=cwhy); out.append(f"{c} {cwhy}"); continue
            try: rest = V.b.open_orders(c)
            except Exception as ex: rest = [f"cannot read open orders ({ex})"]
            if rest: journal(rule, "skip", coin=c, reason=f"{len(rest)} order(s) already resting on {c}: a scalp is never stacked on them"); out.append(f"{c} orders resting"); continue
            def gate(c=c, sig=sig):
                bid, ask = M.book(c); px = bid if sig["side"] == "long" else ask  # the price the post-only limit will rest at
                g, w = strats_gate(sig, px, V.snapshot(c), A, P); return g, w, px
            checks = {"1 trend": sig["trend"], "2 setup": f"{tf}m {'dip to the EMA20 held' if P['dip'] == 'ema' else 'pullback held, momentum resumed'} (EMA9 {'>' if sd > 0 else '<'} EMA21, rising our way)",
                      "3 not late": "re-checked on the live price after this wait", "4 leader": f"{c} (BTC, ETH, SOL: leaders only)",
                      "cost": cwhy, "6 size": f"{P['risk_pct_per_stop']:.1%} risk, up to {P['leverage']}x, max 3x notional, 24/7 (Alex's order)",
                      "7 TP/SL": "on the order, read back after the fill", "test": P.get("_test", "")}
            s.enter(rule, P["venue"], c, sd, sig["e"], sig["stop"], sig["tgt"], 1.0, checks, gate=gate, limits=lim)
            out.append(f"{c} dip -> {sig['side']}")
            if rule in s.st["open"]: break  # one position at a time
        status("hl-scalp", ", ".join(out))
    def nq_bars(s):
        # Yahoo answers 429 to this shared IP often (88 errors in 2 h on 24 Nov), so retry with backoff and switch query1/query2.
        hosts = [venues.yahoo()] if "X_YAHOO" in os.environ else ["https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com"]
        for i in range(4):
            try: r = venues._get(f"{hosts[i % len(hosts)]}/v8/finance/chart/NQ=F?interval=5m&range=2d")["chart"]["result"][0]; break
            except Exception as e:
                if getattr(e, "code", None) != 429 or i == 3: raise
                time.sleep(2 * (i + 1))
        q = r["indicators"]["quote"][0]
        return [(int(t) * 1000, o, h, l, c, v or 0) for t, o, h, l, c, v in zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]) if None not in (o, h, l, c)]
    def job_mnq(s):
        P = s.S["strategies"]["mnq_first5"]; now = core.now_ms(); rule = f"mnq_first5:{P['venue']}"; w = schedule.now(core.athens(), "NASDAQ")
        o = s.st["open"].get(rule)
        if not o:  # nothing to manage: the bars are only needed in the entry window (same window as ST.mnq_first5)
            sig, why = ST.mnq_first5([], now, P)
            if why.startswith("not the first"): return status("mnq", why)
        B5 = ST.closed(s.nq_bars(), 5, now)
        if o:
            if ST.at_or_after(P["flat_at"], now) or core.now_s() - o["at"] > 8 * 3600: s.exit(rule, "time", B5[-1][4], f"out at {P['flat_at']}")
            else:
                try:
                    if not s.v(P["venue"]).positions(): s.exit(rule, "target" if (B5[-1][4] - o["tgt"]) * o["side"] >= 0 else "stop", B5[-1][4], "TradingView closed it at its TP/SL")
                except Exception: pass
        sig, why = ST.mnq_first5(B5, now, P)
        if not sig: return status("mnq", why)
        if s.st.get("last_mnq") == sig["t"]: return
        s.st["last_mnq"] = sig["t"]; s.save()
        s.enter(rule, P["venue"], "MNQ", sig["side"], sig["e"], sig["stop"], sig["tgt"], w["size"],
                {"2 setup": f"first 5m bar {'green' if sig['side'] > 0 else 'red'}, stop {sig['pts']:.1f} pts", "6 size": "$150/trade, day -$450/+$900 (calc)"}, market="MNQ", crypto=False)
        status("mnq", f"first bar -> {'long' if sig['side'] > 0 else 'short'}")
    def job_learned(s):
        """Every learned rule in paper or live runs here on the latest bars, through the same road."""
        if s.S["accounts"]["hyperliquid"].get("hold"): return status("learned", "off: hyperliquid on hold (Alex: hold the Hyperliquid money for the Nasdaq candle)")
        L = learn.load(); now = core.now_ms(); n = 0; w = schedule.now(core.athens(), "CRYPTO")
        for rid, r in L["rules"].items():
            if r.get("core") or r.get("status") not in ("paper", "live") or r.get("template") not in learn.TEMPLATES: continue
            c = r["coin"]; n += 1
            B15 = ST.closed(M.candles(c, "15m", now - 4 * M.DAY, now), 15, now); D = ST.closed(M.candles(c, "1d", now - 80 * M.DAY, now), 1440, now)
            if not B15 or not D: continue
            F = {t - t % learn.H: x for t, x in M.funding(c, now - 2 * M.DAY, cache=False)}
            o = s.st["open"].get(rid)
            if o and o["mode"] == "paper": s.manage_paper(rid, M.candles(c, "1m", int(o["at"] * 1000) - 60_000, now))
            if o and o["mode"] == "live": s.manage_live(rid, B15[-1][4])
            last = [g for g in learn.TEMPLATES[r["template"]](B15, D, F, r["params"]) if g[0] == len(B15) - 1]
            if last and rid not in s.st["open"] and s.st.get("last_learn", {}).get(rid) != B15[-1][0]:
                i, sd, px, sl, tp, hold = last[0]
                if s.quiet_for_open(): continue
                e = s.enter(rid, "hyperliquid", c, sd, px, sl, tp, w["size"], {"rule": f"{r['template']} {r['params']}", "backtest": json.dumps(r.get("backtest"))[:160]})
                if not schedule_refusal(e): s.st.setdefault("last_learn", {})[rid] = B15[-1][0]; s.save()
        status("learned", f"{n} learned rules watching")
    def job_learn(s):
        if core.now_s() - s.st.get("learn_at", 0) < s.S["learn"]["every_h"] * 3600: return
        s.st["learn_at"] = core.now_s(); s.save()
        subprocess.Popen([sys.executable, os.path.join(HERE, "learn.py")], stdout=open(core.tmp("x-learn.log"), "a"), stderr=subprocess.STDOUT)
        status("learn", "daily collect + test started (x-learn.log)")
    def job_council(s):
        a = core.athens()
        if a.weekday() != 6 or a.hour < 20 or s.st.get("council_day") == a.strftime("%Y-%m-%d"): return
        s.st["council_day"] = a.strftime("%Y-%m-%d"); s.save()
        subprocess.run([sys.executable, os.path.join(HERE, "council.py")], timeout=300); status("council", "weekly review written")

    def repair(s, venue, err):
        """A frozen or silent tab is replaced from the extension's background (build 856 'reload'), never brought to the front."""
        if not any(w in err for w in ("hung", "frozen", "timed out")) or time.time() - s.repaired.get(venue, 0) < 300: return
        s.repaired[venue] = time.time(); host = s.v(venue).host
        r = core.line({"type": "reload", "tab": host}, 30); journal("x", "repair", venue=venue, host=host, error=err[:200], result=r)

    JOBS = ["crt_hl", "whale_copy", "futures", "kraken_read", "whales", "mnq", "orb", "hl_scalp", "daily_trend", "learned", "learn", "council"]  # 16:35 rules first
    def quiet_for_open(s):
        """Mon-Fri 16:33-16:41 Athens: rules with a 60 s WHY wait (+ up to limit_wait_s for the fill) start no NEW entry, so the
        serial loop is free for the 16:35-16:40 opening-range entries (orb, mnq), which run first in every round."""
        a = core.athens(); m = a.hour * 60 + a.minute
        return a.weekday() < 5 and 16 * 60 + 33 <= m < 16 * 60 + 41
    def tick(s):
        for name in s.jobs or s.JOBS:
            if name == "whale_copy" and s.wc_thread: continue  # live: its own thread polls every few seconds
            if name == "crt_hl" and s.crt_thread: continue
            if name == "futures" and s.fut_thread: continue
            try: getattr(s, f"job_{name}")()
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"; status(name, "ERROR " + msg[:160]); journal("x", "job_error", which=name, error=msg, trace=traceback.format_exc()[-800:])
                for v in ("hyperliquid", "kraken", "tvpaper"):
                    if v in s.V and s.V[v].host and s.V[v].host in msg: s.repair(v, msg)

def schedule_refusal(r): return isinstance(r, dict) and r.get("event") == "refused" and "schedule" in str(r.get("reason", ""))

def watched():
    """The code and settings this worker runs: x/*.py, hlscalp/*.py, hltrade.py, schedule.py, settings.json."""
    import glob
    fs = glob.glob(os.path.join(HERE, "*.py")) + glob.glob(os.path.join(core.SC, "hlscalp", "*.py")) + [os.path.join(core.SC, f) for f in ("hltrade.py", "schedule.py")] + [core.settings_path()]
    return {f: os.path.getmtime(f) for f in fs if os.path.exists(f)}

def strats_gate(sig, px, snap, A, P):
    import strats
    return strats.dip_gate(sig["side"], sig["e"], sig["stop"], sig["tgt"], px, snap["maker"], snap["taker"], A["taker_slippage"], P["min_stop"], P.get("cost_x", 3.0))

def child(a):
    jobs = a[a.index("--jobs") + 1].split(",") if "--jobs" in a else None
    cycles = int(a[a.index("--cycles") + 1]) if "--cycles" in a else None; every = float(a[a.index("--every") + 1]) if "--every" in a else 20
    x = X(live="--live" in a, jobs=jobs); n = 0; seen = watched()
    if cycles is None and "whale_copy" in (jobs or X.JOBS) and x.S["strategies"].get("whale_copy", {}).get("on"):
        x.wc_thread = True; threading.Thread(target=x.wc_loop, daemon=True).start()
    if cycles is None and "crt_hl" in (jobs or X.JOBS) and x.S["strategies"].get("crt_hl", {}).get("on"):
        x.crt_thread = True; threading.Thread(target=x.crt_loop, daemon=True).start()
    if cycles is None and "futures" in (jobs or X.JOBS) and (x.S.get("futures") or {}).get("on"):
        x.fut_thread = True; threading.Thread(target=x.fut_loop, daemon=True).start()
    while cycles is None or n < cycles:
        x.tick(); n += 1
        now = watched(); ch = sorted(os.path.relpath(f, core.SC) for f in set(now) | set(seen) if now.get(f) != seen.get(f))
        if ch and cycles is None:
            x.wc_lock.acquire(timeout=180)  # never cut a whale copy off in the middle of an order
            x.crt_lock.acquire(timeout=180)  # nor the CRT trade (its state resumes from crt-hl-state.json)
            x.fut_lock.acquire(timeout=240)  # nor a futures order (its state resumes from x-state.json "futures")
            journal("x", "reload", changed=ch); os._exit(3)  # the supervisor starts the new code at once
        if cycles is None or n < cycles: time.sleep(every)
    journal("x", "stop", rounds=n)

def supervise(a):
    """Keeps X running: the worker restarts on any crash (5 s, then 30 s, then 60 s), and its state resumes from x-state.json."""
    back = 5
    while True:
        t0 = time.time(); rc = subprocess.call([sys.executable, os.path.abspath(__file__), "--child", *a])
        journal("x", "worker_exit", rc=rc, ran_s=round(time.time() - t0))
        if rc == 0 and "--cycles" in a: return
        if rc == 3: back = 5; time.sleep(1); continue  # code or settings changed: restart on the new files now
        back = 5 if time.time() - t0 > 600 else min(60, back * 3); time.sleep(back)

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--probe" in a: import probe; probe.main(); sys.exit()
    if "--pine" in a: import pine_install; sys.exit(pine_install.main())
    if "--cycles" in a and "X_TMP" not in os.environ:  # a test run never writes Alex's live /tmp status, state or journal
        import tempfile; os.environ["X_TMP"] = tempfile.mkdtemp(prefix="x-test-"); os.environ.setdefault("X_JOURNAL_DIR", tempfile.mkdtemp(prefix="x-test-j-"))
        print(f"test run: X_TMP={os.environ['X_TMP']} X_JOURNAL_DIR={os.environ['X_JOURNAL_DIR']}", file=sys.stderr)
    if "--child" in a or "--cycles" in a: child([x for x in a if x != "--child"])
    else: supervise(a)
