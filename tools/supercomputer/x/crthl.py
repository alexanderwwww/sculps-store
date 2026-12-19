# CRT 9:45 ON HYPERLIQUID (Alex, 24 Nov 2026 17:00 Athens: "trade it, bro"; then "trade the move as long as it goes").
# The Nasdaq candle trade he made by hand on Kraken (+$30), traded by X on his Hyperliquid account, xyz:XYZ100 (HIP-3, Unified
# Account: the spot USDC is the margin, read on the real page 24 Nov: "Cross 20x Unified, Available to Trade 43.43 USDC").
#   Range: the Hyperliquid 4h candle 10:00-14:00 Athens (08:00-12:00 UTC). Sweep: 14:00-16:45 Athens, price trades beyond ONE side.
#   The 15m candle 16:30-16:45 Athens (09:30-09:45 New York) closes back inside: above the low after a low sweep -> LONG, below the
#   high after a high sweep -> SHORT. Market order at 16:46. Stop 15 points beyond the sweep extreme, on the ticket.
#   TP1: half at the range midpoint (reduce-only limit). Then the stop goes to entry and the rest trails 0.5% from the best price,
#   as long as the move runs; out at 22:55 Athens (US close) if still open. Before TP1: out at market at 18:30 Athens.
#   Size: the account at the coin's max leverage (meta, live), capped so the stop loses at most 25% of the account.
#   No setup, a weekend or a US market holiday / half day (settings) = no trade, and no tab.
# Orders ONLY through the cursor on app.hyperliquid.xyz (hltrade.HLPage); every result read back from the public info API (the
# xyz dex needs "dex": "xyz" on clearinghouseState / frontendOpenOrders; hltrade adds it from the coin's name).
# The tab (never-again: one tab per job): ONE background tab, opened at 16:40 Athens on /trade/xyz:XYZ100, closed when the day is
# done. A background tab is not drawn by Chrome (24 Nov whale_copy ACE: no order book, Place Order did nothing). Measured on the
# real page 24 Nov 17:05: hidden tab rAF 0 frames / empty book; a CDP screencast alone: still 0; Emulation.setFocusEmulationEnabled +
# Page.setWebLifecycleState active: visibilityState "visible", 57-176 frames in 3 s, live book. So drawn() = those (+ a tiny
# screencast), only while acting; undrawn() between actions. Before Place Order the book must be on the page near the API price.
import datetime as dt, json, math, os, time
from zoneinfo import ZoneInfo
import core, marketdata as M
from core import CursorError, journal, status
JOB = "crt_hl"; UTC = dt.timezone.utc; NY = ZoneInfo("America/New_York"); MIN = 60_000; H4 = 240 * MIN

def state_path(): return os.path.join(core.jdir(), "crt-hl-state.json")
def load():
    try: return json.load(open(state_path()))
    except Exception: return {}
def save(st):
    os.makedirs(core.jdir(), exist_ok=True); p = state_path() + ".tmp"; json.dump(st, open(p, "w"), indent=1, default=str); os.replace(p, state_path())

# ---------------- pure pieces (unit-tested in x/test/test_x.py on the real 23/24 Nov candles) ----------------
def hm(s): h, m = s.split(":"); return int(h), int(m)
def ny_ms(day, hhmm): return int(dt.datetime(day.year, day.month, day.day, *hm(hhmm), tzinfo=NY).timestamp() * 1000)
def ath(ms): return dt.datetime.fromtimestamp(ms / 1000, core.TZ).strftime("%H:%M")
def floor_to(x, d): f = 10 ** d; return math.floor(x * f + 1e-9) / f
def nyday(now_ms): return dt.datetime.fromtimestamp(now_ms / 1000, NY).date()

def trading_day(day, P):
    """(True, '') on a US trading weekday; (False, why) on a weekend or a date in settings skip_days (holidays, half days)."""
    if day.weekday() >= 5: return False, "weekend"
    why = (P.get("skip_days") or {}).get(day.isoformat())
    return (False, why) if why else (True, "")

def setup(B4, B15, day, P):
    """The CRT 9:45 setup on CLOSED candles. Returns (signal or None, why)."""
    r0 = int(dt.datetime(day.year, day.month, day.day, *hm(P["range_utc"]), tzinfo=UTC).timestamp() * 1000)
    rng = next((b for b in B4 if b[0] == r0), None)
    if not rng: return None, f"no closed 4h candle {ath(r0)}-{ath(r0 + H4)} Athens"
    Hi, Lo = rng[2], rng[3]; d0 = ny_ms(day, P["decide_ny"]); end = d0 + 15 * MIN
    sw = [b for b in B15 if r0 + H4 <= b[0] < end]; need = (end - r0 - H4) // (15 * MIN)
    if len(sw) != need or sw[-1][0] != d0: return None, f"only {len(sw)} of the {need} 15m candles {ath(r0 + H4)}-{ath(end)} Athens are posted"
    lo = min(b[3] for b in sw); hi = max(b[2] for b in sw); c = sw[-1][4]
    base = f"range {ath(r0)}-{ath(r0 + H4)} {Lo:g}-{Hi:g}; {ath(r0 + H4)}-{ath(end)} low {lo:g} high {hi:g}; {ath(d0)} candle closed {c:g}"
    if lo < Lo and hi > Hi: return None, f"swept both sides ({base})"
    if lo >= Lo and hi <= Hi: return None, f"no sweep ({base})"
    side = 1 if lo < Lo else -1
    if not (Lo < c < Hi): return None, f"the {ath(d0)} candle did not close back inside ({base})"
    sweep = lo if side > 0 else hi; stop = sweep - side * P["stop_beyond_pts"]
    return dict(side=side, H=Hi, L=Lo, mid=(Hi + Lo) / 2, sweep=sweep, stop=stop, close=c, t=end, day=day.isoformat(), base=base), "ok"

def size_plan(eq, free, lev, px, stop, taker, slip, d, P, min_notional=10.0):
    """The account at the coin's max leverage (margin_use of the free margin), capped so the stop (+ both fees) loses at most
    max_loss_pct of the account. TP1 is half; both halves must clear the $10 minimum. The stop must sit well before liquidation."""
    dist = abs(px - stop); per = dist + (px + stop) * (taker + slip)
    q_risk = P["max_loss_pct"] * eq / per; q_margin = free * P["margin_use"] * lev / px
    q = floor_to(min(q_risk, q_margin), d); half = floor_to(q * P["tp1_frac"], d); N = q * px
    if N < min_notional or half * px < min_notional or (q - half) * px < min_notional:
        return dict(ok=False, reason=f"${eq:.2f} at {lev}x gives {q} = ${N:.2f}: a half is under the ${min_notional:g} minimum order")
    d_liq = (eq - N * taker) / N - 1 / (2 * lev)  # cross, the whole account behind it: equity over notional minus maintenance (1 / 2x max lev)
    if dist / px >= 0.8 * d_liq: return dict(ok=False, reason=f"stop {dist / px:.2%} away is past 80% of the way to liquidation ({d_liq:.2%})")
    return dict(ok=True, size=q, half=half, notional=round(N, 2), lev=lev, loss_usd=round(q * per, 2), d_liq=d_liq,
                cap="25% loss cap" if q_risk < q_margin else "margin at max leverage", margin=round(N / lev, 2))

def trail_stop(side, entry, best, pct): return max(entry, best * (1 - pct)) if side > 0 else min(entry, best * (1 + pct))

class CrtHL:
    def __init__(s, x):
        s.x = x; s.S = x.S; s.P = x.S["strategies"][JOB]; s.coin = s.P["coin"]; s.st = load(); s._meta = None
        s.host = os.environ.get("X_HL_HOST") or s.S["accounts"]["hyperliquid"]["host"]; s.addr = s.S["accounts"]["hyperliquid"]["address"]
        import hltrade, rules; s.H = hltrade; s.R = rules; s.pg = hltrade.HLPage(s.host)
        s.short = s.coin.split(":")[-1]
    def save(s): save(s.st)
    def J(s, ev, **kw): return journal(JOB, ev, venue="hyperliquid", coin=s.coin, **kw)
    def meta(s):
        if not s._meta:
            dex = s.coin.split(":")[0] if ":" in s.coin else None
            s._meta = next(u for u in M.info({"type": "meta", **({"dex": dex} if dex else {})})["universe"] if u["name"] == s.coin)
        return s._meta
    def lev(s): return int(s.meta()["maxLeverage"]) if s.P["leverage"] == "max" else int(s.P["leverage"])
    def account(s):
        """Equity and free margin, read live. Unified Account: the spot USDC is the margin for every dex (perps accountValue reads 0)."""
        mode = M.info({"type": "userAbstraction", "user": s.addr})
        usdc = sum(float(b["total"]) for b in M.info({"type": "spotClearinghouseState", "user": s.addr}).get("balances", []) if b["coin"] == "USDC")
        dex = s.coin.split(":")[0] if ":" in s.coin else None
        cs = [M.info({"type": "clearinghouseState", "user": s.addr})] + ([M.info({"type": "clearinghouseState", "user": s.addr, "dex": dex})] if dex else [])
        used = sum(float(c["marginSummary"]["totalMarginUsed"]) for c in cs)
        eq = usdc if mode == "unifiedAccount" else sum(float(c["marginSummary"]["accountValue"]) for c in cs)
        fee = M.info({"type": "userFees", "user": s.addr})
        return dict(equity=eq, free=eq - used, mode=mode, taker=float(fee["userCrossRate"]))
    def pos(s): return s.H.position(s.addr, s.coin)
    def orders(s): return s.H.open_orders(s.addr, s.coin)

    # ---------------- the ONE tab ----------------
    def tabs(s):
        for _ in range(3):  # an empty answer is not "no tabs": never open on an empty list
            t = core.line({"type": "tabs"}, 20).get("tabs") or []
            if t: return t
        return None
    def url(s): return ("http://" if s.host.startswith(("127.0.0.1", "localhost")) else "https://") + s.host + "/trade/" + s.coin
    def ensure_tab(s):
        tabs = s.tabs()
        if tabs is None: raise CursorError("the line did not list Chrome's tabs: no tab opened")
        mine = [t for t in tabs if s.host in (t.get("url") or "")]
        if mine:
            t = next((t for t in mine if t["id"] == s.st.get("tab")), None) or next((t for t in mine if ("/trade/" + s.coin) in (t.get("url") or "")), mine[0])
            if s.st.get("tab") != t["id"]: s.st.update(tab=t["id"], tab_owned=s.st.get("tab_owned") if s.st.get("tab") == t["id"] else False); s.save(); s.J("tab", reuse=t["id"], hl_tabs=len(mine), tabs=len(tabs))
            if ("/trade/" + s.coin) not in (t.get("url") or ""): core.must(s.cdp("Page.navigate", {"url": s.url()}), "open the XYZ100 market"); time.sleep(3)
            return t["id"]
        if time.time() - s.st.get("tab_opened_t", 0) < 600: raise CursorError(f"no Hyperliquid tab listed and one was opened {time.time() - s.st['tab_opened_t']:.0f} s ago: not opening another")
        r = core.line({"type": "open", "url": s.url(), "active": False}, 20); tid = (r.get("opened") or {}).get("id")
        if tid is None: raise CursorError(f"could not open the Hyperliquid tab: {str(r)[:120]}")
        s.st.update(tab=tid, tab_owned=True, tab_opened_t=time.time()); s.save(); time.sleep(3)
        after = s.tabs() or []
        s.J("tab_open", id=tid, tabs_before=len(tabs), tabs_after=len(after), hl_tabs=len([t for t in after if s.host in (t.get("url") or "")]))
        return tid
    def close_tab(s):
        tid = s.st.get("tab")
        if tid is None: return
        if s.st.get("tab_owned"):
            r = core.line({"type": "close", "tab": tid}, 15)
            ok = "closed" in r or "no tab" in str(r).lower(); s.J("tab_close", id=tid, result="closed" if ok else str(r)[:120])
            if not ok: return  # kept in the state: closed on the next poll, and no second tab opens while it is listed
            s.st["tab_opened_t"] = 0  # X closed its own tab: tomorrow may open one again
        else: s.undrawn()
        s.st.update(tab=None, tab_owned=False); s.save()
    def cdp(s, method, params=None): return core.line({"type": "cdp", "tab": s.st.get("tab"), "method": method, "params": params or {}, "timeout": 4000}, 8)
    def drawn(s):
        for m, p in (("Emulation.setFocusEmulationEnabled", {"enabled": True}), ("Page.setWebLifecycleState", {"state": "active"}),
                     ("Page.startScreencast", {"format": "jpeg", "quality": 5, "maxWidth": 160, "maxHeight": 120, "everyNthFrame": 60})): s.cdp(m, p)
    def undrawn(s):
        if s.st.get("tab") is None: return
        for m, p in (("Page.stopScreencast", {}), ("Emulation.setFocusEmulationEnabled", {"enabled": False})): s.cdp(m, p)
    # drawn = visible + animation frames running + a book near the API price (an undrawn tab keeps its LAST book in the DOM: measured
    # on the real page 24 Nov 17:32, 17 stale rows with visibilityState "hidden", so the rows alone prove nothing)
    RENDER = ("(px=>new Promise(res=>{let f=0;const k=()=>{f++;requestAnimationFrame(k)};requestAnimationFrame(k);setTimeout(()=>{const b=document.body.innerText;const i=b.indexOf('Order Book');"
              "const L=i<0?[]:b.slice(i,i+1500).split('\\n').slice(0,60);const n=L.map(x=>+x.replace(/,/g,'')).filter(v=>v&&Math.abs(v-px)<=px*0.02);"
              "res(JSON.stringify({vis:document.visibilityState,frames:f,path:location.pathname,book:n.length,first:n[0]||null}))},500)}))(%s)")
    def rendering(s, px):
        r = core.line({"type": "eval", "tab": s.st.get("tab"), "js": s.RENDER % json.dumps(px), "timeout": 4000}, 8)
        try: v = json.loads(r.get("value") or "{}")
        except Exception: v = {}
        return v.get("vis") == "visible" and v.get("frames", 0) > 0 and v.get("book", 0) >= 4 and v.get("path", "").endswith(s.coin), v or {"answer": str(r)[:120]}
    def wait_drawn(s, px, secs=20):
        """Draw the tab and wait until the page shows a live order book near the API price (the 24 Nov ACE order failed without it)."""
        t0 = time.time(); i = 0; v = None
        while time.time() - t0 < secs:
            if i % 4 == 0: s.drawn()
            ok, v = s.rendering(px); i += 1
            if ok: return True, v
            time.sleep(0.5)
        return False, v

    # ---------------- every poll ----------------
    def tick(s):
        P = s.P; now = core.now_ms(); day = nyday(now); A = lambda ms: ath(ms)
        if not P.get("on"): return status("crt-hl", "off in settings")
        acct = s.S["accounts"]["hyperliquid"]
        if acct.get("hold") and JOB not in acct.get("hold_except", []): return status("crt-hl", "off: Hyperliquid on hold")
        if s.st.get("halted"): return status("crt-hl", f"HALTED: {s.st['halted']} (Claude checks it before anything else)")
        t = s.st.get("trade")
        if t: return s.manage(t, now)
        if s.st.get("day") != day.isoformat(): s.st = dict(day=day.isoformat(), tab=s.st.get("tab"), tab_owned=s.st.get("tab_owned"), tab_opened_t=s.st.get("tab_opened_t", 0)); s.save()
        ok, why = trading_day(day, P)
        if not ok:
            if not s.st.get("skipped"): s.st["skipped"] = why; s.save(); s.J("skip", day=day.isoformat(), reason=f"no trade today: {why}")
            if s.st.get("tab"): s.close_tab()
            return status("crt-hl", f"no trade today ({day:%a %d %b}): {why}")
        t_open, d0 = ny_ms(day, P["tab_open_ny"]), ny_ms(day, P["decide_ny"]); t_dec = d0 + 15 * MIN; t_in = ny_ms(day, P["enter_ny"])
        if s.st.get("done"):
            if s.st.get("tab"): s.close_tab()
            return status("crt-hl", f"done today: {s.st['done']}")
        if now < t_open: return status("crt-hl", f"today {A(t_open)}: open the XYZ100 tab; {A(t_dec)}: read the {A(d0)} candle; {A(t_in)}: enter if it is a setup")
        RT = P.get("entry_mode") == "retest"
        t_last = ny_ms(day, P.get("retest_until_ny", "11:00")) if RT else t_in + P["late_min"] * MIN
        if now > t_last:
            return s.finish(f"late: no {'retest' if RT else 'entry'} by {A(t_last)} ({A(now)}), no trade")
        if not s.st.get("prep"):
            try: s.prep()
            except CursorError as e: s.J("prep_failed", why=str(e)); return status("crt-hl", f"prep failed, retrying: {e}")
        if now < t_dec: return status("crt-hl", f"tab ready ({s.st.get('prep')}); waits for the {A(d0)} candle to close at {A(t_dec)}")
        B4 = [b for b in M.candles(s.coin, "4h", t_dec - 3 * 86_400_000, now) if b[0] + H4 <= now]
        B15 = [b for b in M.candles(s.coin, "15m", t_dec - 86_400_000, now) if b[0] + 15 * MIN <= now]
        sig, why = setup(B4, B15, day, P)
        if not sig and "are posted" in why: return status("crt-hl", f"waiting: {why}")
        if not sig: s.J("no_setup", day=day.isoformat(), reason=why); return s.finish(f"no setup: {why}")
        if not s.st.get("setup"): s.st["setup"] = sig; s.save(); s.J("setup", **{k: v for k, v in sig.items() if k != "t"})
        if RT:
            # Alex 25 Nov 16:00: "do it when the candle does the retest; after one candle, don't enter right away on the 9:45 candle,
            # wait to see where it drives". The NEXT 15m candle (16:45-17:00 Athens) must close in the trade's direction, beyond the
            # 9:45 candle's close; then the entry waits for price to come back to that close (within retest_tol) and holds the
            # usual checks (stop not hit, midpoint not passed). No retest by retest_until_ny: no trade.
            sd = sig["side"]; c1 = next((b for b in B15 if b[0] == sig["t"]), None)
            if not c1: return status("crt-hl", f"setup {'LONG' if sd > 0 else 'SHORT'} ({sig['base']}); waits for the {A(sig['t'])} candle to close at {A(sig['t'] + 15 * MIN)}")
            if not s.st.get("confirmed"):
                if (c1[4] - sig["close"]) * sd <= 0:
                    s.J("no_confirm", c1=c1[4], close=sig["close"]); return s.finish(f"no confirmation: the {A(sig['t'])} candle closed {c1[4]:g}, not beyond {sig['close']:g}")
                s.st["confirmed"] = c1[4]; s.save(); s.J("confirmed", c1=c1[4], level=sig["close"])
            try: px, bid, ask = s.live_px(sd)
            except Exception as e: return status("crt-hl", f"cannot read the price ({e}); retrying")
            lvl = sig["close"]; tol = float(P.get("retest_tol", 0.0005))
            if (px - lvl * (1 + sd * tol)) * sd > 0:
                return status("crt-hl", f"{'LONG' if sd > 0 else 'SHORT'} confirmed ({c1[4]:g}); waits for the retest of {lvl:g} (now {px:g}) until {A(t_last)}")
            s.J("retest", px=px, level=lvl)
            return s.enter(sig, now)
        return s.enter(sig, t_in)
    def finish(s, why):
        s.st["done"] = why; s.save(); s.J("done", why=why)
        if s.st.get("tab"): s.close_tab()
        return status("crt-hl", f"done today: {why}")

    def prep(s):
        """16:40 Athens: the ONE tab, drawn until the book shows, the coin's max leverage set on the page (no order), undrawn."""
        s.ensure_tab(); bid, ask = M.book(s.coin)
        ok, v = s.wait_drawn((bid + ask) / 2, 30)
        if not ok: s.undrawn(); raise CursorError(f"the XYZ100 page shows no order book after 30 s: {v}")
        lev = s.lev(); got = None
        if s.x.press and not s.pos()[0]:
            s.pg.goto(s.coin); got = s.pg.leverage(lev)
        s.undrawn(); s.st["prep"] = f"book drawn ({v.get('book')} rows), leverage {got or 'not changed (dry)'}"; s.save()
        s.J("prep", page=v, leverage=got, max_leverage=lev)

    # ---------------- 16:46: the entry ----------------
    def live_px(s, side):
        bid, ask = M.book(s.coin); return (ask if side > 0 else bid), bid, ask
    def valid(s, sig, px):
        sd = sig["side"]
        if (px - sig["stop"]) * sd <= 0: return f"price {px:g} is already through the stop {sig['stop']:g}"
        if (sig["mid"] - px) * sd <= 0: return f"price {px:g} already ran past the midpoint {sig['mid']:g} (late)"
        return None
    def enter(s, sig, t_in):
        P = s.P; sd = sig["side"]; sdw = "long" if sd > 0 else "short"
        if os.path.exists(core.tmp("hl-stop")): return status("crt-hl", f"{core.tmp('hl-stop')} exists: not entering")
        try:
            p, _ = s.pos(); oo = s.orders()
            if p or oo: return s.finish(f"the account already holds {p:g} {s.short} / {len(oo)} order(s) X did not open: never touched")
            a = s.account(); px, bid, ask = s.live_px(sd); lev = s.lev(); d = int(s.meta()["szDecimals"])
        except Exception as e: return status("crt-hl", f"cannot read the account live ({e}); retrying")
        bad = s.valid(sig, px)
        if bad: return s.finish(f"skip: {bad}")
        pl = size_plan(a["equity"], a["free"], lev, px, sig["stop"], a["taker"], s.S["all"]["taker_slippage"], d, P)
        if not pl["ok"]: return s.finish("skip: " + pl["reason"])
        stop = s.R.px_round(sig["stop"], d); tp1 = s.R.px_round(sig["mid"], d)
        lines = [f"CRT 9:45 {sdw.upper()} {s.short} on Hyperliquid at market ~{px:g} ({ath(t_in)} Athens)",
                 f"{sig['base']}: swept the {'low' if sd > 0 else 'high'} to {sig['sweep']:g} and closed back inside",
                 f"size {pl['size']} {s.short} = ${pl['notional']:.2f} at {lev}x (margin ${pl['margin']:.2f} of ${a['free']:.2f}), {pl['cap']}",
                 f"stop {stop:g} ({P['stop_beyond_pts']} pts beyond the sweep), loss at the stop ~${pl['loss_usd']:.2f} (cap {P['max_loss_pct']:.0%} of ${a['equity']:.2f})",
                 f"TP1: half ({pl['half']}) at the midpoint {tp1:g}; then the stop goes to entry and the rest trails {P['trail_pct']:.1%} from the best price until {ath(ny_ms(nyday(core.now_ms()), P['close_ny']))}",
                 f"before TP1: out at market at {ath(ny_ms(nyday(core.now_ms()), P['time_exit_ny']))}",
                 "Alex 24 Nov: \"trade it, bro\" / \"trade the move as long as it goes\""]
        wait = max(float(os.environ.get("X_WHY_DELAY", P["why_delay_s"])), (t_in - core.now_ms()) / 1000)
        if s.st.get("tab"):
            try: s.drawn()
            except Exception: pass
        if not core.show_why(JOB, lines, s.host if s.x.press else None, wait): return s.finish("hl-stop appeared during the WHY wait: not placed")
        try: px, bid, ask = s.live_px(sd); a = s.account()
        except Exception as e: return status("crt-hl", f"cannot re-read the price after the WHY ({e}); retrying")
        bad = s.valid(sig, px)
        if bad: return s.finish(f"skip after the WHY: {bad}")
        pl = size_plan(a["equity"], a["free"], lev, px, sig["stop"], a["taker"], s.S["all"]["taker_slippage"], d, P)
        if not pl["ok"]: return s.finish("skip after the WHY: " + pl["reason"])
        try:
            with core.Lock("hyperliquid"): res = s.place(sd, pl, px, stop, tp1, d)
        except core.Busy as b: return status("crt-hl", f"{b}; retrying")
        except CursorError as e: res = dict(ok=False, state="error", why=str(e), retry="drawn" in str(e))
        try: s.undrawn()
        except Exception: pass
        if res.get("halt"): s.st["halted"] = res["why"]; s.save()
        if not res.get("ok"):
            s.J("not_placed", state=res.get("state"), why=res.get("why"))
            if res.get("retry"): return status("crt-hl", f"not placed: {res['why']}; retrying until the late limit")
            return s.finish(f"not placed: {res.get('why')}")
        s.st["trade"] = dict(side=sd, entry=res["entry"], size=res["size"], size_now=res["size"], half=pl["half"], stop=res["sl"], tp1=tp1, tp1_done=False,
                             best=res["entry"], at=core.now_s(), risk_usd=pl["loss_usd"], lev=lev, d=d, last_ms=core.now_ms(), stops=[res["sl"]])
        s.save(); s.J("open", side="long" if sd > 0 else "short", entry=res["entry"], size=res["size"], sl=res["sl"], tp1=tp1, lev=lev, risk_usd=pl["loss_usd"], tp1_on=res.get("tp1_on"))
        return status("crt-hl", f"{'LONG' if sd > 0 else 'SHORT'} {res['size']} {s.short} @ {res['entry']:g}, SL {res['sl']:g}, TP1 {tp1:g}")
    def place(s, sd, pl, px, stop, tp1, d):
        side = "long" if sd > 0 else "short"; cside = "short" if sd > 0 else "long"
        if s.st.get("tab") is None: s.ensure_tab()
        ok, v = s.wait_drawn(px)
        if not ok: return dict(ok=False, state="undrawn", why=f"the Hyperliquid page is not drawn (no live order book: {v}): nothing sent", retry=True)
        s.pg.goto(s.coin)
        if s.x.press: s.pg.leverage(pl["lev"])
        before, _ = s.pos()
        t = s.pg.ticket(s.coin, side, pl["size"], None, stop, kind="market")
        if not s.x.press: s.J("dry_ticket", ticket=t, size=pl["size"], sl=stop, lev=pl["lev"]); return dict(ok=False, state="dry", why="dry: ticket filled, Place Order not pressed")
        msg = s.pg.submit()
        if msg: return dict(ok=False, state="rejected", why=msg)
        rb = s.H.readback(s.addr, s.coin, side, pl["size"], None, before)
        if rb["state"] != "filled": return dict(ok=False, state="unconfirmed", why="NOT CONFIRMED: no position on the exchange after Place Order", halt=True)
        p, entry = s.pos(); s.J("filled", position=p, entry=entry, of=pl["size"])
        pr = s.H.protections(s.addr, s.coin, side, entry)
        if not (pr["sl"] and sum(o["sz"] for o in pr["sl"]) >= abs(p) * 0.999):
            s.J("unprotected", seen=pr); c = s.flatten(); return dict(ok=False, state="flattened", why=f"the stop is not on the exchange after the fill: closed ({c}) and halted", halt=True)
        slx = pr["sl"][0]["px"]; liq = s.liq()
        if liq and ((slx <= liq) if sd > 0 else (slx >= liq)):
            s.J("stop_beyond_liquidation", sl=slx, liq=liq); c = s.flatten(); return dict(ok=False, state="flattened", why=f"the stop {slx} sits beyond the liquidation price {liq}: closed ({c}) and halted", halt=True)
        on = False
        for attempt in (1, 2):
            try: m = s.pg.reduce_limit(s.coin, cside, pl["half"], tp1)
            except CursorError as ex: m = str(ex)
            on = any(not o.get("isTrigger") and o.get("reduceOnly") and abs(float(o["limitPx"]) - tp1) <= tp1 * 1e-6 for o in s.orders())
            if on: break
            s.J("tp1_reject", attempt=attempt, error=m)
        s.J("protected" if on else "tp1_missing", sl=slx, liq=liq, tp1=tp1 if on else None)
        return dict(ok=True, entry=entry, size=round(abs(p), d), sl=slx, tp1_on=on)
    def liq(s):
        dex = s.coin.split(":")[0] if ":" in s.coin else None
        try: return next((float(p["position"].get("liquidationPx") or 0) for p in M.info({"type": "clearinghouseState", "user": s.addr, **({"dex": dex} if dex else {})}).get("assetPositions", []) if p["position"]["coin"] == s.coin), 0.0)
        except Exception: return 0.0
    def flatten(s):
        """The position row's own Market close, read back from the exchange (up to 12 s)."""
        try: s.pg.close(s.coin)
        except CursorError as e: return f"close failed: {e}"
        for _ in range(12):
            if not s.pos()[0]: return "flat"
            time.sleep(1)
        return "STILL OPEN"

    # ---------------- the open trade ----------------
    def mine(s, t):
        """X's own resting orders on the coin (by price: TP1 and every stop X placed), never anything else."""
        want = set(round(x, 6) for x in t.get("stops", []) + ([t["tp1"]] if not t.get("tp1_done") else []))
        return [o for o in s.orders() if round(float(o.get("triggerPx") if o.get("isTrigger") else o["limitPx"]), 6) in want]
    def cleanup(s, t):
        left = s.mine(t)
        if left:
            s.pg.cancel_all(s.coin, prices=[float(o.get("triggerPx") if o.get("isTrigger") else o["limitPx"]) for o in left])
        return len(left)
    def move_stop(s, t, new, why):
        """The new stop goes on first (Stop Market, reduce-only, the rest of the size), is read back, THEN X's old stop is
        cancelled by its price: the position is never without a stop."""
        sd = t["side"]; cside = "short" if sd > 0 else "long"; new = s.R.px_round(new, t["d"]); old = t["stop"]
        if not s.x.press: s.J("dry_stop_move", frm=old, to=new, why=why); t["stop"] = new; s.save(); return True
        try:
            with core.Lock("hyperliquid"):
                ok, v = s.wait_drawn(new)
                if not ok: s.J("stop_move_failed", frm=old, to=new, why=f"page not drawn: {v}"); return False
                m = s.pg.stop_market(s.coin, cside, t["size_now"], new)
                on = [o for o in s.orders() if o.get("isTrigger") and o.get("reduceOnly") and abs(float(o.get("triggerPx") or 0) - new) <= new * 1e-6]
                if not on: s.J("stop_move_failed", frm=old, to=new, why=m or "the new stop is not on the exchange"); return False
                t["stops"] = sorted(set(t.get("stops", []) + [new])); t["stop"] = new; s.save()
                olds = [x for x in t["stops"] if x != new]
                if olds: s.pg.cancel_all(s.coin, prices=olds)
                left = [o for o in s.orders() if o.get("isTrigger") and any(abs(float(o.get("triggerPx") or 0) - x) <= x * 1e-6 for x in olds)]
                t["stops"] = [new] + [float(o.get("triggerPx")) for o in left]; s.save()
                s.J("stop_moved", frm=old, to=new, why=why, old_left=len(left))
                return True
        except (core.Busy, CursorError) as e: s.J("stop_move_failed", frm=old, to=new, why=str(e)); return False
        finally:
            try: s.undrawn()
            except Exception: pass
    def exit(s, t, kind, why, close=False):
        if close:
            if not s.x.press: s.J("dry_close", why=why); return status("crt-hl", f"dry: would close now ({why})")
            try:
                with core.Lock("hyperliquid"):
                    s.wait_drawn(M.book(s.coin)[0]); r = s.flatten()
                    if r != "flat": s.J("close_failed", why=r); return status("crt-hl", f"CLOSE FAILED ({r}); retrying")
            except (core.Busy, CursorError) as e: s.J("close_failed", why=str(e)); return status("crt-hl", f"CLOSE FAILED ({e}); retrying")
        try:
            with core.Lock("hyperliquid"):
                if s.st.get("tab") and s.mine(t): s.wait_drawn(M.book(s.coin)[0], 10); s.cleanup(t)
        except Exception as e: s.J("cleanup_failed", why=str(e))
        time.sleep(1 if close else 0)
        try: fl = [x for x in s.H.info({"type": "userFillsByTime", "user": s.addr, "startTime": int(t["at"] * 1000) - 60_000}) if x.get("coin") == s.coin]
        except Exception: fl = []
        cl = [x for x in fl if str(x.get("dir", "")).startswith("Close")]
        usd = sum(float(x.get("closedPnl") or 0) for x in cl) - sum(float(x.get("fee") or 0) for x in fl)
        px = float(cl[-1]["px"]) if cl else None
        s.st.pop("trade", None); s.save()
        s.J("exit", rule=JOB, mode="live", kind=kind, px=px, usd=round(usd, 4), R=round(usd / max(t.get("risk_usd") or 1e-9, 1e-9), 3), why=why, tp1_done=t.get("tp1_done"))
        return s.finish(f"{kind}: {why}, {'+' if usd >= 0 else '-'}${abs(usd):.2f}")
    def manage(s, t, now):
        P = s.P; sd = t["side"]; day = dt.date.fromisoformat(s.st.get("day") or nyday(now).isoformat())
        try: p, _ = s.pos(); bid, ask = M.book(s.coin)
        except Exception as e: return status("crt-hl", f"cannot read the position ({e})")
        if not p: return s.exit(t, "trail" if t.get("tp1_done") else "stop", "closed on the exchange by its own stop (fills read back)")
        if not t["tp1_done"] and abs(p) <= t["size"] - t["half"] * 0.999:
            t["tp1_done"] = True; t["size_now"] = round(abs(p), t["d"]); t["best"] = max(t["best"], t["tp1"]) if sd > 0 else min(t["best"], t["tp1"]); s.save()
            s.J("tp1", left=abs(p), tp1=t["tp1"]); s.move_stop(t, t["entry"], "TP1 filled: stop to entry")
        t["size_now"] = round(abs(p), t["d"])  # typed on the page: never a float tail like 0.017699999999999997
        if now >= ny_ms(day, P["close_ny"]): return s.exit(t, "close", f"{ath(ny_ms(day, P['close_ny']))} Athens: US close, out at market", close=True)
        if not t["tp1_done"]:
            if now >= ny_ms(day, P["time_exit_ny"]): return s.exit(t, "time", f"{ath(ny_ms(day, P['time_exit_ny']))} Athens and TP1 not filled: out at market", close=True)
            return status("crt-hl", f"{'LONG' if sd > 0 else 'SHORT'} {abs(p):g} {s.short} @ {t['entry']:g}, SL {t['stop']:g}, TP1 {t['tp1']:g}, out at {ath(ny_ms(day, P['time_exit_ny']))} if not hit; now {(bid + ask) / 2:g}")
        try: B = M.candles(s.coin, "1m", t.get("last_ms", now) - MIN, now)
        except Exception: B = []
        xs = [(b[2] if sd > 0 else b[3]) for b in B] + [(bid + ask) / 2]
        t["best"] = max([t["best"]] + xs) if sd > 0 else min([t["best"]] + xs); t["last_ms"] = now; s.save()
        want = s.R.px_round(trail_stop(sd, t["entry"], t["best"], P["trail_pct"]), t["d"])
        if (want - (bid if sd > 0 else ask)) * sd >= 0:
            return s.exit(t, "trail", f"price {bid if sd > 0 else ask:g} is through the trail {want:g} (best {t['best']:g})", close=True)
        if (want - t["stop"]) * sd >= P["trail_step_pct"] * want: s.move_stop(t, want, f"trail {P['trail_pct']:.1%} from the best {t['best']:g}")
        return status("crt-hl", f"{'LONG' if sd > 0 else 'SHORT'} {abs(p):g} {s.short} @ {t['entry']:g}, TP1 done, stop {t['stop']:g} trails {P['trail_pct']:.1%} from the best {t['best']:g}, out at {ath(ny_ms(day, P['close_ny']))}")
