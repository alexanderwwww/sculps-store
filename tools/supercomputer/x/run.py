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
import readers, calc

class X:
    def __init__(s, live=False, jobs=None):
        s.S = core.settings(); s.live = live; s.press = live or core.local_line()
        s.mode = "live" if live else "dry"; s.V = {}; s.spy = SPY.Spy(s.S); s.st = core.load_state(); s.jobs = jobs; s.repaired = {}
        s.delay = float(os.environ.get("X_WHY_DELAY", s.S["all"]["why_delay_s"]))
        journal("x", "start", mode=s.mode, press=s.press, line=core.line_url(), jobs=jobs)
    def v(s, name):
        if name not in s.V: s.V[name] = venues.make(name, s.S, s.press)
        return s.V[name]
    def save(s): core.save_state(s.st)

    # ---------------- the one road every trade takes ----------------
    def enter(s, rule, venue, coin, side, e, stop, tgt, size_factor, checks, market=None, crypto=True):
        J = lambda ev, **kw: journal(rule, ev, **{"venue": venue, "coin": coin, "side": "long" if side > 0 else "short", **kw})
        st = learn.status_of(rule); paper = st != "live"  # a live rule takes the cursor road; in dry the cursor stops before pressing (real line)
        if venue == "tvpaper": paper = False  # TradingView paper IS paper money: the cursor places it there
        if st not in ("paper", "live"): return J("skip", reason=f"rule status {st}")
        if rule in s.st["open"]: return None
        if s.st["halted"].get(venue): return J("skip", reason=f"{venue} halted after an unconfirmed order: Claude checks it before anything else")
        if os.path.exists(core.tmp("hl-stop")): return J("stopped", reason=f"{core.tmp('hl-stop')} exists")
        if size_factor <= 0: return J("refused", reason="outside Alex's schedule", checks=checks)
        if crypto:
            ok, why = s.spy.veto(coin, side); checks["whales"] = why
            if not ok: return J("refused", reason="whale veto: " + why, checks=checks)
        V = s.v(venue)
        pl = V.plan(side, e, stop, tgt, market or coin, size_factor, entry_maker=venue == "hyperliquid")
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

    def exit(s, rule, kind, px, why):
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
        usd = R * o["plan"].get("risk_usd", 0)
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
            kind = "target" if (last_px - o["tgt"]) * o["side"] >= -abs(o["tgt"]) * 0.001 else "stop"
            s.exit(rule, kind, o["tgt"] if kind == "target" else o["stop"], "position gone from the account (TP/SL on the exchange)")

    # ---------------- jobs ----------------
    def job_kraken_read(s):
        try: eq = s.v("kraken").read_page(); status("kraken-read", f"equity ${eq:,.2f} -> {os.path.basename(s.v('kraken').file)}")
        except CursorError as e: status("kraken-read", f"NOT READ: {e}"); s.repair("kraken", str(e))
    def job_whales(s): s.spy.tick()
    def job_daily_trend(s):
        P = s.S["strategies"]["daily_trend"]; now = core.now_ms(); w = schedule.now(core.athens(), "CRYPTO"); out = []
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
                s.st.setdefault("last_pb", {})[rule] = pb["t"]; s.save()
                checks = {"1 daily trend": f"close {sig['close']:.6g} vs 20d avg {sig['ma']:.6g}: {side_w}", "2 setup": f"15m dip to EMA20 {pb['ema']:.6g} held",
                          "6 size": f"{w['name']} x{w['size']}", "7 TP/SL": "on the order, read back after the fill"}
                s.enter(rule, P["venue"], c, sig["side"], pb["e"], pb["stop"], pb["tgt"], w["size"], checks)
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
                s.st.setdefault("last_learn", {})[rid] = B15[-1][0]; s.save(); i, sd, px, sl, tp, hold = last[0]
                s.enter(rid, "hyperliquid", c, sd, px, sl, tp, w["size"], {"rule": f"{r['template']} {r['params']}", "backtest": json.dumps(r.get("backtest"))[:160]})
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

    JOBS = ["kraken_read", "whales", "daily_trend", "orb", "mnq", "learned", "learn", "council"]
    def tick(s):
        for name in s.jobs or s.JOBS:
            try: getattr(s, f"job_{name}")()
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"; status(name, "ERROR " + msg[:160]); journal("x", "job_error", which=name, error=msg, trace=traceback.format_exc()[-800:])
                for v in ("hyperliquid", "kraken", "tvpaper"):
                    if v in s.V and s.V[v].host and s.V[v].host in msg: s.repair(v, msg)

def child(a):
    jobs = a[a.index("--jobs") + 1].split(",") if "--jobs" in a else None
    cycles = int(a[a.index("--cycles") + 1]) if "--cycles" in a else None; every = float(a[a.index("--every") + 1]) if "--every" in a else 20
    x = X(live="--live" in a, jobs=jobs); n = 0
    while cycles is None or n < cycles:
        x.tick(); n += 1
        if cycles is None or n < cycles: time.sleep(every)
    journal("x", "stop", rounds=n)

def supervise(a):
    """Keeps X running: the worker restarts on any crash (5 s, then 30 s, then 60 s), and its state resumes from x-state.json."""
    back = 5
    while True:
        t0 = time.time(); rc = subprocess.call([sys.executable, os.path.abspath(__file__), "--child", *a])
        journal("x", "worker_exit", rc=rc, ran_s=round(time.time() - t0))
        if rc == 0 and "--cycles" in a: return
        back = 5 if time.time() - t0 > 600 else min(60, back * 3); time.sleep(back)

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--probe" in a: import probe; probe.main(); sys.exit()
    if "--pine" in a: import pine_install; sys.exit(pine_install.main())
    if "--child" in a or "--cycles" in a: child([x for x in a if x != "--child"])
    else: supervise(a)
