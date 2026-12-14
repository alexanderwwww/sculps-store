# X futures: the all-session futures job (Alex, 12 Dec 2026: "build something so you can trade yourself ... trade all day, the
#   whole session ... we do it Monday"). One job, many rules, each with its own window. A rule trades the Lucid account only
#   when settings futures.rules.<name>.mode == "live" (Alex's switch); otherwise it runs a PAPER book with the same exits.
#   Signals come from real-time feeds (gold: Kraken's gold index, the series the rule was tested on; Nasdaq: Hyperliquid
#   xyz:XYZ100). The setup's levels are in feed prices; at order time the bot measures the stop and the target as distances
#   from the feed's price NOW and puts them on the ticket around TradingView's own price, so the feed's basis to the CME
#   contract never matters and the levels stay where the setup put them.
#   Before every entry: the firm/bot guard (futguard.entry_ok), the news check (news.check), the WHY on the page and in the
#   journal, then the wait (touch /tmp/hl-stop to cancel). The bot keeps its own P&L (Lucid's dashboard lags 5-30 min).
#   Every decision is a journal row (job "futures"): why, entry, exit, skip, stopped, eod, halt.
import json, os, time, datetime as dt
import core, futguard as FG, news as NEWS, goldasia, shrink2h
import goldrange
JOB = "futures"

# ---------------- feeds: 1-minute bars (t_ms, o, h, l, c), cached and topped up ----------------
_CACHE = {}
def _get(url, timeout=30):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read().decode())

def _kraken_page(frm, to):
    base = os.environ.get("X_KRAKEN_CHARTS", "https://futures.kraken.com/api/charts/v1"); out = []
    for _ in range(6):
        d = _get(f"{base}/spot/PF_XAUUSD/1m?from={frm}&to={to}"); c = d.get("candles", [])
        out += [(int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])) for x in c]
        if not c or not d.get("more_candles"): break
        frm = int(c[-1]["time"]) // 1000 + 60
    return out

def _topped(key, now_s, hours, fetch):
    """the last `hours` of 1-minute bars: the first call reads them all, later calls read only from the last bar on"""
    now_s = int(now_s); old = _CACHE.get(key) or []
    if old and time.time() - _CACHE.get(key + ":at", 0) < float(os.environ.get("X_FEED_MIN_S", 12)) and old[-1][0] // 1000 > now_s - 180: return old
    _CACHE[key + ":at"] = time.time()
    if old and old[-1][0] // 1000 > now_s - 6 * 3600: new = fetch(old[-1][0] // 1000 - 300, now_s)
    else: old, new = [], fetch(now_s - hours * 3600, now_s)
    m = {b[0]: b for b in old}; m.update({b[0]: b for b in new})
    bars = [m[k] for k in sorted(m) if k >= (now_s - hours * 3600) * 1000 and k <= now_s * 1000]
    _CACHE[key] = bars; return bars

def kraken_gold_1m(hours=100, now_s=None):
    """Kraken Futures PF_XAUUSD 'spot' (the gold index) 1-minute candles. 100 h covers a weekend: Monday's Asia session needs
    Friday's New York session (49-58 h before Sunday 18:00 New York)."""
    return _topped("gold", now_s or core.now_s(), hours, _kraken_page)

def hl_1m(coin, hours=100, now_s=None):
    import marketdata as MD
    f = lambda a, b: [(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in MD.candles(coin, "1m", a * 1000, b * 1000)]
    return _topped("hl:" + coin, now_s or core.now_s(), hours, f)

FEEDS = {"gold": lambda now_s=None: kraken_gold_1m(now_s=now_s), "nasdaq": lambda now_s=None: hl_1m("xyz:XYZ100", now_s=now_s)}

# ---------------- rules: name -> how to read it ----------------
RULES = {
    "gold_asia": {"sym": "MGC", "feed": "gold", "signal": goldasia.signal, "tday": goldasia.tday, "max_hold_min": 23 * 60},
    "shrink_green_2h": {"sym": "MNQ", "feed": "nasdaq", "signal": shrink2h.signal, "tday": shrink2h.tday, "max_hold_min": 32 * 60},
    "gold_asia_range": {"sym": "MGC", "feed": "gold", "signal": goldrange.signal, "tday": goldrange.tday, "max_hold_min": 15 * 60},
}

def fee(risk, sym): f = risk["fee_rt_usd"]; return float(f.get(sym, 0.0)) if isinstance(f, dict) else float(f)
def spread(risk, sym): f = risk.get("paper_spread_pts", 0.0); return float(f.get(sym, 0.0)) if isinstance(f, dict) else float(f)
def tday(t_s): return (dt.datetime.fromtimestamp(t_s, FG.NY) + dt.timedelta(hours=6)).date().isoformat()

# ---------------- state ----------------
def _st():
    st = core.load_state(); F = st.setdefault("futures", {})
    for k, v in (("open", {}), ("done_days", {}), ("paper", {"trades": 0, "usd": 0.0}), ("acct", {}), ("pacct", {}), ("eod", {})): F.setdefault(k, v)
    return st
def book(F, plan, mode):
    a = F["acct" if mode == "live" else "pacct"]
    if not a: a.update(start_balance=float(plan["start_balance"]), eod_high=float(plan["start_balance"]), balance=float(plan["start_balance"]))
    return a
def halt_path(): return core.tmp("futures-halt")
def halted(): return open(halt_path()).read().strip() if os.path.exists(halt_path()) else None
def halt(why):
    open(halt_path(), "w").write(core.athens().strftime("%Y-%m-%d %H:%M:%S") + " " + why); core.journal(JOB, "halt", why=why)

def why_line(rule, sig, sym, contracts, risk_usd):
    return (f"{rule}: {sig['side'].upper()} {contracts} {sym} at market. {sig['why']}. Stop {sig['stop_dist']:.2f} pts, target "
            f"{sig['target_dist']:.2f} pts, risk ${risk_usd:.0f} incl. fees.")

def _flat_ms(now_s, risk):
    """the next 'flat by' minute (New York clock) as ms: before Lucid's own 16:45 auto-close"""
    x = dt.datetime.fromtimestamp(now_s, FG.NY); fm = int(risk.get("flat_min_ny", 16 * 60 + 40))
    f = x.replace(hour=fm // 60, minute=fm % 60, second=0, microsecond=0)
    if x >= f: f = f + dt.timedelta(days=1)
    return int(f.timestamp() * 1000)

def paper_fill(pos, bars, sp):
    """the paper entry: the open of the first minute at/after the planned entry time (the live order goes in after the WHY
    wait), with the stop and the target at the setup's levels. -> pos, or None when price already ran past a level."""
    for bar in bars:
        t, o, h, l, c = bar[:5]
        if t < pos["entry_at_ms"]: continue
        e = o + (sp if pos["side"] == "buy" else 0.0)
        bad = (pos["side"] == "buy" and (e <= pos["stop"] or e >= pos["target"])) or (pos["side"] == "sell" and (e + sp >= pos["stop"] or e <= pos["target"]))
        if bad: return None
        pos["entry"] = e; pos["t_ms"] = t; return pos
    return pos

def paper_exit(pos, bars, sp, cutoff_ms):
    """walk 1-minute bars after the entry: stop first if one bar touches both (as the backtest). -> None or (price, how, t_ms)"""
    for bar in bars:
        t, o, h, l, c = bar[:5]
        if t < pos["t_ms"]: continue
        if t >= cutoff_ms: return (c + (sp if pos["side"] == "sell" else 0.0), "time", t)
        if pos["side"] == "sell":
            if h + sp >= pos["stop"]: return (max(pos["stop"], o + sp), "stop", t)
            if l + sp <= pos["target"]: return (pos["target"], "target", t)
        else:
            if l <= pos["stop"]: return (min(pos["stop"], o), "stop", t)
            if h >= pos["target"]: return (pos["target"], "target", t)
    return None

def _eod(F, plan, now_s, venue):
    """17:00 New York: the end-of-day balance moves the trailing floor (once per trading day, each book)"""
    x = dt.datetime.fromtimestamp(now_s, FG.NY)
    if x.weekday() >= 5 or not (17 * 60 <= x.hour * 60 + x.minute < 18 * 60): return
    d = x.date().isoformat()
    for mode in ("paper", "live"):
        if F["eod"].get(mode) == d: continue
        a = book(F, plan, mode); bal = a.get("balance")
        if mode == "live":
            if not F["acct"].get("seen_live"): continue
            try: bal = venue.balance()[0] if venue else None
            except Exception as e: core.journal(JOB, "eod_unread", error=str(e)[:200]); continue
            if bal is None: continue
            a["balance"] = bal
        FG.end_of_day(plan, a, bal); F["eod"][mode] = d
        core.journal(JOB, "eod", book=mode, balance=round(bal, 2), eod_high=a["eod_high"], floor=round(a["floor"], 2))

def _exit(F, name, pos, usd, how, px=None, extra=None):
    a = F["acct" if pos["mode"] == "live" else "pacct"]
    FG.booked(a, usd)
    if pos["mode"] != "live": a["balance"] = round(float(a.get("balance", 0.0)) + usd, 2); F["paper"]["trades"] += 1; F["paper"]["usd"] = round(F["paper"]["usd"] + usd, 2)
    core.journal(JOB, "exit", rule=name, mode=pos["mode"], how=how, price=round(px, 2) if px is not None else None, usd=round(usd, 2),
                 R=round(usd / pos["risk_usd"], 3) if pos.get("risk_usd") else None, **(extra or {}))
    del F["open"][name]

def _manage(F, name, R, pos, bars, risk, now_s, venue):
    sym = pos["sym"]; sp = spread(risk, sym)
    cutoff = min(pos["t_ms"] + R["max_hold_min"] * 60000, _flat_ms(pos["t_ms"] / 1000, risk))
    if pos["mode"] == "paper":
        if pos.get("entry") is None:
            if paper_fill(pos, bars, sp) is None:
                core.journal(JOB, "skip", rule=name, mode="paper", why="price ran past a level during the WHY wait"); del F["open"][name]; return "ran away"
            if pos.get("entry") is None: return "paper: entry pending"
            core.journal(JOB, "entry", rule=name, mode="paper", side=pos["side"], sym=sym, contracts=pos["contracts"], entry=round(pos["entry"], 2),
                         stop=round(pos["stop"], 2), target=round(pos["target"], 2), t_ms=pos["t_ms"], risk_usd=pos["risk_usd"])
        ex = paper_exit(pos, bars, sp, cutoff)
        if not ex: return f"paper {pos['side']} {pos['contracts']} {sym} open"
        px, how, t = ex
        pts = (pos["entry"] - px) if pos["side"] == "sell" else (px - pos["entry"])
        usd = pts * FG.PV[sym] * pos["contracts"] - fee(risk, sym) * pos["contracts"]
        _exit(F, name, pos, usd, how, px, {"pts": round(pts, 2)}); return f"paper {how} {usd:+.0f}$"
    # live: the page is the truth
    if now_s - pos.get("checked", 0) < float(risk.get("live_check_s", 20)) and now_s * 1000 < cutoff: return f"live {pos['side']} {pos['contracts']} {pos['code']} open"
    pos["checked"] = now_s
    try: rows = venue.positions()
    except Exception as e: return f"live {pos['code']}: cannot read the positions ({str(e)[:80]}), holding"
    if pos["code"] in rows and now_s * 1000 >= cutoff:
        c = venue.close(sym, log=lambda ev, **k: core.journal(JOB, ev, rule=name, **k), code=pos["code"], force=True)
        if not c.get("ok"): halt(f"could not close {pos['code']} at the flat time: {c}"); return "CLOSE FAILED: halted"
        rows = {}
    if pos["code"] in rows: return f"live {pos['side']} {pos['contracts']} {pos['code']} open"
    try: bal, _ = venue.balance()
    except Exception as e: return f"live {pos['code']} gone, balance unreadable ({str(e)[:60]})"
    usd = bal - float(pos["bal_before"])
    at_tp = (pos["tp"] - pos["fill"]) * (1 if pos["side"] == "buy" else -1) * FG.PV[sym] * pos["contracts"]
    how = "time" if now_s * 1000 >= cutoff else ("target" if abs(usd - at_tp) < abs(usd + pos["risk_usd"]) else "stop")
    F["acct"]["balance"] = bal
    _exit(F, name, pos, usd, how, None, {"balance": bal, "code": pos["code"]}); return f"live {how} {usd:+.0f}$"

def cycle(S=None, now_s=None, feeds=None, venue=None, why_delay=None):
    """one look at every rule. S = settings futures block. venue = the Lucid venue (None = no live orders)."""
    S = S or core.settings()["futures"]; now_s = now_s or core.now_s(); now_ms = int(now_s * 1000); feeds = feeds or FEEDS
    st = _st(); F = st["futures"]; risk = S["risk"]; plan = S["plans"][S["plan"]]
    why_delay = core.settings()["all"]["why_delay_s"] if why_delay is None else why_delay
    _eod(F, plan, now_s, venue)
    cache = {}
    for name, R in RULES.items():
        cfg = S["rules"].get(name, {}); tag = f"{JOB}:{name}"
        risk = dict(S["risk"], **(cfg.get("risk") or {}))          # a rule may carry its own limits (shrink_green_2h: Alex's $2,000 day)
        if not cfg.get("on", False): core.status(tag, "off"); continue
        if R["feed"] not in cache:
            try: cache[R["feed"]] = feeds[R["feed"]](now_s=now_s)
            except Exception as e: core.status(tag, f"feed error {str(e)[:80]}"); continue
        bars = cache[R["feed"]]
        if F["open"].get(name):
            core.status(tag, _manage(F, name, R, F["open"][name], bars, risk, now_s, venue)); core.save_state(st); continue
        sig = R["signal"](bars, now_ms)
        if not sig: core.status(tag, "watching"); continue
        day = str(R["tday"](sig["t_ms"]))
        if F["done_days"].get(name) == day: core.status(tag, "done today"); continue
        F["done_days"][name] = day; core.save_state(st)
        if now_ms - sig["t_ms"] > int(risk.get("late_s", 90)) * 1000:     # the signal candle closed too long ago: never chase
            core.journal(JOB, "skip", rule=name, why="late: the signal candle closed " + str(round((now_ms - sig["t_ms"]) / 1000)) + " s ago"); continue
        mode = cfg.get("mode", "paper"); sym = cfg.get("sym", R["sym"]); a = book(F, plan, mode)
        if mode == "live" and venue is not None:
            h = halted()
            if h: core.journal(JOB, "skip", rule=name, why=f"live orders halted: {h}"); core.status(tag, "HALTED"); continue
            try: a["balance"], _ = venue.balance(); F["acct"]["seen_live"] = True
            except Exception as e: core.journal(JOB, "skip", rule=name, why=f"cannot read the Lucid balance: {str(e)[:160]}"); continue
        FG.new_day(a, now_s, float(a.get("balance", plan["start_balance"])))
        others = [p for n, p in F["open"].items() if p["mode"] == mode]
        open_risk = sum(p.get("risk_usd", 0.0) for p in others); open_minis = sum(p["contracts"] * FG.MINI[p["sym"]] for p in others)
        cap = int(min(plan["max_minis"] / FG.MINI[sym], risk.get("max_contracts", 99)))
        contracts = FG.size(sym, sig["stop_dist"], risk["max_risk_per_trade_usd"], fee(risk, sym), cap)
        risk_usd = sig["stop_dist"] * FG.PV[sym] * contracts + fee(risk, sym) * contracts
        nw = NEWS.check(now_s, risk.get("news_before_min", 5), risk.get("news_after_min", 5))
        R2 = dict(risk, fee_rt_usd=fee(risk, sym))
        ok, why = FG.entry_ok(plan, R2, a, sym=sym, contracts=contracts, stop_pts=sig["stop_dist"], balance=float(a.get("balance", plan["start_balance"])),
                              open_risk_usd=open_risk, open_minis=open_minis, t_s=now_s, news=nw)
        line = why_line(name, sig, sym, contracts, risk_usd)
        if not ok:
            core.journal(JOB, "skip", rule=name, mode=mode, why=why, plan=line); core.status(tag, f"skip: {why}"); core.save_state(st); continue
        if mode == "live" and venue is not None:
            if not core.show_why(JOB, [line], venue.host, why_delay):
                core.journal(JOB, "stopped", rule=name, reason=f"{core.tmp('hl-stop')} exists"); core.status(tag, "stopped by hl-stop"); continue
            try: nb = feeds[R["feed"]](now_s=core.now_s()); last = nb[-1][4]
            except Exception as e: core.journal(JOB, "skip", rule=name, why=f"feed unreadable after the WHY: {e}"); continue
            sd = (sig["stop"] - last) if sig["side"] == "sell" else (last - sig["stop"])
            td = (last - sig["target"]) if sig["side"] == "sell" else (sig["target"] - last)
            if sd <= 0 or td <= 0 or td < 0.5 * sig["target_dist"]:
                core.journal(JOB, "skip", rule=name, why=f"price ran during the WHY wait (last {last:.2f}: stop {sd:.2f} / target {td:.2f} away)"); continue
            contracts = min(contracts, FG.size(sym, sd, risk["max_risk_per_trade_usd"], fee(risk, sym), cap))
            if contracts <= 0: core.journal(JOB, "skip", rule=name, why="size 0 after the WHY wait"); continue
            res = venue.enter(sym, sig["side"], contracts, sd, td, why=line, log=lambda ev, **k: core.journal(JOB, ev, rule=name, **k))
            core.journal(JOB, "order", rule=name, result={k: v for k, v in res.items() if k != "ticket"})
            if res.get("halt"): halt(res.get("why", "?"))
            if not res.get("ok"): core.status(tag, f"{res.get('state')}: {str(res.get('why'))[:80]}"); core.save_state(st); continue
            pos = dict(mode="live", side=sig["side"], sym=sym, contracts=res["contracts"], code=res["code"], fill=res["fill"], tp=res["tp"], sl=res["sl"],
                       t_ms=core.now_ms(), risk_usd=sd * FG.PV[sym] * res["contracts"] + fee(risk, sym) * res["contracts"], bal_before=a["balance"], checked=core.now_s())
            F["open"][name] = pos; core.save_state(st)
            core.journal(JOB, "entry", rule=name, mode="live", side=pos["side"], sym=sym, code=pos["code"], contracts=pos["contracts"], fill=pos["fill"], tp=pos["tp"], sl=pos["sl"])
            core.status(tag, f"live {sig['side']} {pos['contracts']} {pos['code']}"); continue
        # paper: the same decision, the fill after the same wait
        core.journal(JOB, "why", rule=name, mode="paper", why=line, sig={k: v for k, v in sig.items() if k not in ("why", "levels")}, levels=sig.get("levels"))
        F["open"][name] = dict(mode="paper", side=sig["side"], sym=sym, contracts=contracts, entry=None, entry_at_ms=sig["t_ms"] + int(risk.get("paper_delay_s", 70)) * 1000,
                               stop=sig["stop"], target=sig["target"], t_ms=sig["t_ms"], risk_usd=risk_usd)
        core.status(tag, _manage(F, name, R, F["open"][name], bars, risk, now_s, venue) if F["open"].get(name) else "paper skipped")
        core.save_state(st)
    return st["futures"]
