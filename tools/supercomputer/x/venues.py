# Every account X trades, behind one shape: snapshot() (the live read calc needs), positions() (what is open there now),
# place(plan) and close(...). Orders go ONLY through the cursor (the Supercomputer extension driving the real page); reads are
# the public APIs or the page itself. No exchange API key exists anywhere in X.
import json, math, os, re, subprocess, sys, time, urllib.request
import core, pagecursor
from core import CursorError
import readers, calc
SC = core.SC

def _get(url, timeout=15): return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "x"}), timeout=timeout))
def kraken_api(): return os.environ.get("X_KRAKEN_API", "https://futures.kraken.com")
def yahoo(): return os.environ.get("X_YAHOO", "https://query1.finance.yahoo.com")

class Venue:
    name = "?"; host = None
    def __init__(s, S, press): s.S = S; s.acct = S["accounts"][s.name]; s.press = press
    def plan(s, side, e, stop, tgt, market, size_factor, **kw):
        try: snap = s.snapshot(market)
        except Exception as ex: return dict(ok=False, reason=f"cannot read the account live ({ex})")
        return calc.plan(s.name, "long" if side > 0 else "short", e, stop, tgt, snap, readers.settings(core.settings_path()), size_factor=size_factor, **kw)

# ---------------- Hyperliquid: the page through the cursor, read back from the public info API ----------------
class HL(Venue):
    name = "hyperliquid"
    def __init__(s, S, press):
        super().__init__(S, press); import broker as B
        s.addr = s.acct["address"]; s.rd = readers.HyperliquidReader(s.addr); s.b = B.CursorBroker(s.addr, press=press)
        s.host = s.b.pg.host
    def snapshot(s, coin): return s.rd.snapshot(coin)
    def positions(s):
        import marketdata as M
        c = M.info({"type": "clearinghouseState", "user": s.addr})
        return {p["position"]["coin"]: float(p["position"]["szi"]) for p in c.get("assetPositions", []) if float(p["position"]["szi"])}
    def place(s, coin, side, pl, tp, sl, log):
        """Maker post-only limit at the best bid/ask through the page, re-posted up to limit_reposts times on a post-only reject,
        cancelled after limit_wait_s or when price runs limit_away; never chased. After the fill the TP and SL must be on the
        exchange, else the position is flattened and the job halts."""
        import marketdata as M, rules
        A = s.acct; sd = "long" if side > 0 else "short"; d = s.snapshot(coin)["sz_decimals"]
        lev = int(pl["leverage"]); ok, r = s.b.set_leverage(coin, lev)
        if not ok: return dict(ok=False, state="rejected", why=f"leverage {lev}x: {r}")
        for attempt in range(1, A["limit_reposts"] + 1):
            bid, ask = M.book(coin); px = rules.px_round(bid if side > 0 else ask, d)
            res = s.b.bracket(coin, sd, pl["size"], px, rules.px_round(tp, d), rules.px_round(sl, d))
            if res.get("dry"): log("dry_ticket", coin=coin, px=px, ticket=res.get("ticket")); return dict(ok=False, state="dry", why="dry: ticket filled, Place Order not pressed")
            if res["ok"]: break
            log("reject", coin=coin, attempt=attempt, px=px, error=res["error"])
            if "NOT CONFIRMED" in res["error"] or "Post only" not in res["error"]: return dict(ok=False, state="rejected", why=res["error"])
        else: return dict(ok=False, state="rejected", why=f"{A['limit_reposts']} post-only rejects, not chasing with a market order")
        log("placed", coin=coin, px=px, size=pl["size"], tp=tp, sl=sl, lev=lev, oid=res.get("oid"))
        if res.get("oid") is not None:
            end = time.time() + A["limit_wait_s"]
            while True:
                st = s.b.status(res["oid"]); pos, _ = s.b.position(coin)
                if st["state"] == "filled" or abs(pos) >= pl["size"] * 0.999: break
                bid, ask = M.book(coin); mid = (bid + ask) / 2
                away = (mid > px * (1 + A["limit_away"])) if side > 0 else (mid < px * (1 - A["limit_away"]))
                if away or time.time() > end:
                    okc, why = s.b.cancel(coin, res["oid"]); pos, _ = s.b.position(coin)
                    if abs(pos) < 1e-12:
                        log("missed", coin=coin, reason=("price ran away" if away else f"not filled in {A['limit_wait_s']} s"), cancelled=okc, detail=why)
                        return dict(ok=False, state="missed", why="limit not filled, cancelled")
                    break  # partly filled before the cancel: protect what we have
                time.sleep(1.5)
        pos, entry = s.b.position(coin)
        log("filled", coin=coin, position=pos, entry=entry, of=pl["size"])
        pr = s.b.protections(coin, sd, entry)
        cover = lambda L: sum(o["sz"] for o in L) >= abs(pos) * 0.999
        if not (pr["tp"] and pr["sl"] and cover(pr["tp"]) and cover(pr["sl"])):
            log("unprotected", coin=coin, seen=pr)
            c = s.b.close(coin); log("flattened", coin=coin, result=c)
            return dict(ok=False, state="flattened", why="TP/SL not on the exchange after the fill: closed and halted", halt=True)
        log("protected", coin=coin, tp=[o["px"] for o in pr["tp"]], sl=[o["px"] for o in pr["sl"]])
        return dict(ok=True, state="open", size=abs(pos), entry=entry)
    def close(s, coin, log):
        if not s.press: log("dry_close", coin=coin); return dict(ok=False, state="dry")
        r = s.b.close(coin); s.b.cleanup(coin)
        log("closed" if r.get("status") == "ok" else "close_failed", coin=coin, result=r)
        return dict(ok=r.get("status") == "ok")

# ---------------- Kraken Prop: the SAME generic cursor as every venue (x/pagecursor.py), nothing Kraken-only ----------------
# Alex, 24 Nov 2026: "you hardcoded Kraken and made it suck". The old road (the extension's own `trade` command, its pilot
# and the "Supercomputer X > Net profit" bar) is retired. Here: the account is read off the page by its captions, the order
# ticket is filled by its words (page_words in settings.json), every box is read back, the confirmation is read before it
# is confirmed, and the result is read back off the page's own Positions / Orders tables. The market's symbol, tick, best
# bid/ask and name aliases come from Kraken's public futures API, live; the address pattern is accounts.kraken.market_path.
class Kraken(Venue):
    name = "kraken"
    def __init__(s, S, press):
        super().__init__(S, press); s.host = os.environ.get("X_KR_HOST") or s.acct["host"]
        s.file = readers.settings(core.settings_path())["kraken"]["account_file"]
        s.W = pagecursor.words(S, s.name); s.pg = pagecursor.Page(s.host); s._ins = (0, None)
    # ---- facts from Kraken's public API ----
    def perpetuals(s):
        if s._ins[1] is None or time.time() - s._ins[0] > 3600:
            ins = _get(f"{kraken_api()}/derivatives/api/v3/instruments")["instruments"]
            s._ins = (time.time(), [i for i in ins if i.get("type") == "flexible_futures" and str(i.get("quote", "USD")).upper() == "USD" and i.get("tradeable", True) and "lastTradingTime" not in i])
        return s._ins[1]
    def instrument(s, coin):
        hit = [i for i in s.perpetuals() if str(i.get("base") or "").upper() == coin.upper()]
        if len(hit) != 1: raise CursorError(f"Kraken has {len(hit)} USD perpetuals for {coin}")
        return hit[0]
    def ticker(s, coin): return _get(f"{kraken_api()}/derivatives/api/v3/tickers/{s.instrument(coin)['symbol']}")["ticker"]
    def aliases(s, coin):
        """Every name the page may print for this market: the coin, its instrument's base, the symbol's own code (XBT)."""
        i = s.instrument(coin); a = {coin.upper(), str(i.get("base") or "").upper()}
        m = re.match(r"^[A-Z]+_([A-Z0-9]+?)(USD|USDT|USDC)$", i["symbol"]); a.add(m.group(1) if m else "")
        return sorted(x for x in a if x)
    def coin_of(s, cell):
        toks = set(re.findall(r"[A-Z0-9]{2,12}", str(cell).upper()))
        for i in s.perpetuals():
            names = {str(i.get("base") or "").upper()}; m = re.match(r"^[A-Z]+_([A-Z0-9]+?)USD$", i["symbol"]); names.add(m.group(1) if m else "")
            if toks & (names - {""}) or i["symbol"] in toks: return str(i.get("base")).upper()
        return None
    def mark(s, coin="BTC"): return float(s.ticker(coin)["markPrice"])
    # ---- the page ----
    def read_page(s):
        """The account off the pro.kraken.com page (no public account API): equity -> kraken-account.json for calc."""
        # Kraken only streams the account while the tab looks focused (24 Nov: equity null in a background tab); tell the page
        # it is focused and active through CDP (no tab switch), then read.
        for m, prm in (("Emulation.setFocusEmulationEnabled", {"enabled": True}), ("Page.setWebLifecycleState", {"state": "active"})):
            try: core.line({"type": "cdp", "tab": s.host, "method": m, "params": prm}, 15)
            except Exception: pass
        s.pg.ready(); a = s.pg.account(s.W)
        if not a.get("equity"): raise CursorError("the Kraken page shows no equity")
        pos = s.positions()
        json.dump(dict(equity=a["equity"], available=a.get("available"), balance=a.get("balance"), positions=pos, ts=time.time(), source=a.get("equity_from") or "captions"), open(s.file, "w"))
        return a["equity"]
    def snapshot(s, sym): return readers.KrakenReader(account_file=s.file).snapshot(sym)
    def _rows(s, kind):
        s.pg.show_tab(s.W, kind); rows = s.pg.table(s.W, kind)
        if rows is None: raise CursorError(f"cannot tell the Kraken {kind}: no {kind} table and no 'none' line on screen")
        return rows
    def _col(s, row, key):
        k = next((h for h in row if h != "_cells" and re.search(s.W[key], h, re.I)), None)
        return row.get(k, "") if k else ""
    def positions(s):
        out = {}
        for r in s._rows("positions"):
            coin = s.coin_of(s._col(r, "col_market"))
            q = (pagecursor.numbers(s._col(r, "col_size")) or [0])[0]
            if not coin or not q: continue
            out[coin] = -abs(q) if re.search(s.W["short_word"], s._col(r, "col_side") + " " + s._col(r, "col_size"), re.I) or q < 0 else abs(q)
        return out
    def _row_with(s, kind, coin, *prices):
        als = s.aliases(coin)
        for r in s._rows(kind):
            cells = " ".join(r["_cells"])
            if s.coin_of(cells) != coin.upper(): continue
            ns = pagecursor.numbers(cells)
            if all(any(abs(n - p) <= abs(p) * 1e-6 + 1e-9 for n in ns) for p in prices): return r, als
        return None, als
    def goto(s, coin):
        p = s.pg.ready(); want = s.acct["market_path"].format(coin=coin.lower(), COIN=coin.upper())
        if not re.search(r"/trade/[^/?#]+", p["url"]): raise CursorError(f"the Kraken tab is not on a trade page ({p['url']})")
        path = re.sub(r"/trade/[^/?#]+", want, p["url"].split("?")[0], count=1)
        if p["url"].split("?")[0] == path: return
        core.must(core.line({"type": "eval", "tab": s.host, "js": f"setTimeout(() => location.assign({json.dumps(path)}), 200), 'going'"}, 15), "open the market")
        time.sleep(2); end = time.time() + 30
        while time.time() < end:
            try:
                if s.pg.ready(10)["url"].split("?")[0] == path: return
            except CursorError: pass
            time.sleep(1)
        raise CursorError(f"the {coin} trade page did not load")
    def place(s, coin, side, pl, tp, sl, log):
        """Maker limit at the best bid/ask through the page's own ticket (TP and SL on it), re-posted up to limit_reposts
        times on a reject, cancelled after limit_wait_s or when price runs limit_away; never chased. After the fill the TP and
        SL must show on the page, else the position is flattened and the job halts."""
        A = s.acct; sd = "long" if side > 0 else "short"; ins = s.instrument(coin); tick = float(ins["tickSize"])
        dec = max(0, -int(math.floor(math.log10(tick)))) if tick < 1 else 0
        fx = lambda x: f"{round(x / tick) * tick:.{dec}f}"
        s.goto(coin)
        before = s.positions().get(coin, 0.0); T = pagecursor.Ticket(s.pg, s.W)
        for attempt in range(1, A["limit_reposts"] + 1):
            t = s.ticker(coin); px = fx(float(t["bid"] if side > 0 else t["ask"]))
            got = T.fill(sd, "limit", px, pl["size"], fx(tp), fx(sl), coin)
            if not s.press: log("dry_ticket", coin=coin, px=px, ticket=got); return dict(ok=False, state="dry", why="dry: Kraken ticket filled and read back, not submitted")
            msg = T.submit(sd, s.aliases(coin))
            if not msg: break
            log("reject", coin=coin, attempt=attempt, px=px, error=msg)
            if not re.search(s.W["post_only_reject"], msg, re.I): return dict(ok=False, state="rejected", why=msg)
        else: return dict(ok=False, state="rejected", why=f"{A['limit_reposts']} rejects, not chasing with a market order")
        log("placed", coin=coin, px=px, size=pl["size"], tp=fx(tp), sl=fx(sl))
        # read back: the position moved, or our limit rests on the Orders table; neither = NOT CONFIRMED (halt)
        end = time.time() + 15; state = "none"
        while time.time() < end:
            if abs(s.positions().get(coin, 0.0) - before) >= pl["size"] * 0.5: state = "filled"; break
            if s._row_with("orders", coin, float(px))[0]: state = "resting"; break
            time.sleep(1)
        if state == "none": return dict(ok=False, state="unconfirmed", why="NOT CONFIRMED: no position change and no resting order on the Kraken page after the confirm", halt=True)
        if state == "resting":
            end = time.time() + A["limit_wait_s"]
            while True:
                if abs(s.positions().get(coin, 0.0) - before) >= pl["size"] * 0.999: break
                mid = (lambda t: (float(t["bid"]) + float(t["ask"])) / 2)(s.ticker(coin))
                away = (mid > float(px) * (1 + A["limit_away"])) if side > 0 else (mid < float(px) * (1 - A["limit_away"]))
                if away or time.time() > end:
                    okc, why = s.cancel(coin, float(px)); q = s.positions().get(coin, 0.0)
                    if abs(q - before) < 1e-12:
                        log("missed", coin=coin, reason=("price ran away" if away else f"not filled in {A['limit_wait_s']} s"), cancelled=okc, detail=why)
                        return dict(ok=False, state="missed", why="limit not filled, cancelled")
                    break  # partly filled before the cancel: protect what we have
                time.sleep(1.5)
        q = s.positions().get(coin, 0.0); log("filled", coin=coin, position=q, of=pl["size"])
        if not s.protected(coin, float(fx(tp)), float(fx(sl))):
            log("unprotected", coin=coin, tp=fx(tp), sl=fx(sl))
            c = s.close(coin, log, force=True); log("flattened", coin=coin, result=c)
            return dict(ok=False, state="flattened", why="TP/SL not on the Kraken page after the fill: closed and halted", halt=True)
        log("protected", coin=coin, tp=fx(tp), sl=fx(sl))
        return dict(ok=True, state="open", size=abs(q - before), entry=float(px))
    def protected(s, coin, tp, sl):
        """The TP and the SL each show on the page: as open orders on this market at those prices, or on the position's row."""
        if s._row_with("orders", coin, tp)[0] and s._row_with("orders", coin, sl)[0]: return True
        return bool(s._row_with("positions", coin, tp, sl)[0])
    def cancel(s, coin, px):
        r, als = s._row_with("orders", coin, px)
        if not r: return True, "not on the Orders table"
        err = None
        for a in als:
            try: s.pg.click("cancel the order", match=s.W["cancel"], row=[a, px]); err = None; break
            except CursorError as e: err = str(e)
        time.sleep(1.0)
        if s._row_with("orders", coin, px)[0]: return False, err or "still on the Orders table"
        return True, "gone from the Orders table"
    def close(s, coin, log, force=False):
        if not s.press and not force: log("dry_close", coin=coin); return dict(ok=False, state="dry")
        r, als = s._row_with("positions", coin)
        if not r: left = 0.0
        else:
            err = None
            for a in als:
                try: s.pg.click("close the position", match=s.W["close"], row=[a]); err = None; break
                except CursorError as e: err = str(e)
            if err: log("close_failed", coin=coin, page=err); return dict(ok=False)
            time.sleep(1.0)
            try: s.pg.click("confirm the close", match=s.W["confirm_close"], within=s.W["dialog"])
            except CursorError as e: log("close_confirm", coin=coin, note=str(e))
            for _ in range(12):
                left = s.positions().get(coin, 0.0)
                if not left: break
                time.sleep(1)
        log("closed" if not left else "close_failed", coin=coin, left=left); return dict(ok=not left)

# ---------------- TradingView paper (Nasdaq, sized as the funded MNQ) ----------------
class TV(Venue):
    name = "tvpaper"
    def __init__(s, S, press): super().__init__(S, press); s.host = os.environ.get("X_TV_HOST") or s.acct["host"]
    def equity(s):
        t = core.must(core.line({"type": "read", "host": s.host, "selector": "body", "max": 20000}, 20), "read TradingView").get("text", "")
        m = re.search(r"Equity\s*\n?\s*([−\-]?[\d,]+\.\d+)", t)
        if not m: raise CursorError("TradingView shows no paper Equity")
        return float(m.group(1).replace(",", "").replace("−", "-"))
    def day_pnl(s):
        today = core.athens().strftime("%Y-%m-%d")
        return sum(r.get("usd") or 0 for r in core.read_journal() if r.get("venue") == "tvpaper" and r.get("event") == "exit" and str(r.get("athens", "")).startswith(today))
    def snapshot(s, market="MNQ"):
        A = s.acct
        return dict(venue="tvpaper", market=market, equity=s.equity(), day_pnl=s.day_pnl(), drawdown_left=1e9, point_value=A["point_value"], tick=A["tick"],
                    commission_rt=A["commission_rt_per_contract"], ts=time.time(), source="TradingView paper page + X journal")
    def positions(s):
        rows = core.line({"type": "read", "host": s.host, "selector": "tbody"}, 20).get("text", "")
        return {"MNQ": 1.0} if s.acct["symbol"] in rows else {}
    def _paper(s, args):
        env = dict(os.environ, X_HAS_TV_LOCK="1", AGENT_LINE=core.line_url())
        return subprocess.run([sys.executable, os.path.join(SC, "papertrade.py")] + args, capture_output=True, text=True, timeout=400, env=env)
    def place(s, coin, side, pl, tp, sl, log):
        if not s.press: log("dry_ticket", coin=coin, units=pl["size"] * s.acct["units_per_contract"]); return dict(ok=False, state="dry", why="dry: not sent to TradingView")
        units = int(pl["size"] * s.acct["units_per_contract"])
        r = s._paper([s.acct["symbol"], "long" if side > 0 else "short", f"{units}u", f"{tp:.1f}", f"{sl:.1f}", f"{pl['entry']:.2f}"])
        log("papertrade", rc=r.returncode, out=r.stdout[-600:], err=r.stderr[-300:])
        if r.returncode != 0: return dict(ok=False, state="rejected" if r.returncode == 1 else "unconfirmed", why=(r.stdout + r.stderr)[-300:], halt=r.returncode == 2)
        log("filled", coin=coin, units=units); return dict(ok=True, state="open", size=pl["size"], entry=pl["entry"])
    def close(s, coin, log):
        if not s.press: log("dry_close", coin=coin); return dict(ok=False, state="dry")
        r = s._paper(["--close", s.acct["symbol"]]); log("closed" if r.returncode == 0 else "close_failed", coin=coin, out=r.stdout[-300:])
        return dict(ok=r.returncode == 0)

class Funded(Venue):
    name = "fundednext"
    def snapshot(s, market="MNQ"): return readers.FundedReader(account_file=s.acct["account_file"]).snapshot(market)
    def positions(s): return {}
    def place(s, *a, **k): return dict(ok=False, state="rejected", why="FundedNext is not connected: no trade")
    def close(s, *a, **k): return dict(ok=False)

def make(name, S, press): return {"hyperliquid": HL, "kraken": Kraken, "tvpaper": TV, "fundednext": Funded}[name](S, press)
