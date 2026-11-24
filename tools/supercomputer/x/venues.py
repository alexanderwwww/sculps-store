# Every account X trades, behind one shape: snapshot() (the live read calc needs), positions() (what is open there now),
# place(plan) and close(...). Orders go ONLY through the cursor (the Supercomputer extension driving the real page); reads are
# the public APIs or the page itself. No exchange API key exists anywhere in X.
import json, os, re, subprocess, sys, time, urllib.request
import core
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

# ---------------- Kraken Prop: the extension's own trade command (pilot + money guard) ----------------
POS_JS = r"""JSON.stringify((() => { const out = [];
 for (const t of document.querySelectorAll('table,[role=table],[role=grid]')) {
  const rows = [...t.querySelectorAll('tr,[role=row]')].map(r => [...r.querySelectorAll('th,td,[role=columnheader],[role=cell],[role=gridcell]')].map(c => c.innerText.trim()));
  if (!rows.length || !/market|symbol|contract/i.test(rows[0].join(' ')) || !/size|quantity/i.test(rows[0].join(' '))) continue;
  const h = rows[0].map(x => x.toLowerCase()), im = h.findIndex(x => /market|symbol|contract/.test(x)), is = h.findIndex(x => /^side/.test(x)), iz = h.findIndex(x => /size|quantity/.test(x));
  for (const r of rows.slice(1)) if (r.length > Math.max(im, iz)) out.push({ market: r[im], side: is >= 0 ? r[is] : '', size: r[iz] });
 } return out; })())"""
CLOSE_JS = r"""(async (base) => { const T = (e) => (e.innerText || e.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim();
 const rows = [...document.querySelectorAll('tr,[role=row]')].filter(r => r.offsetParent && new RegExp('\\b' + base + '\\b', 'i').test(r.innerText));
 for (const r of rows) { const b = [...r.querySelectorAll('button,[role=button]')].find(b => /^(close|market close|close position)$/i.test(T(b)));
  if (!b) continue; b.click(); await new Promise(z => setTimeout(z, 900));
  const d = [...document.querySelectorAll('[role=dialog],[role=alertdialog],dialog[open]')].find(x => x.getClientRects().length);
  if (d) { const ok = [...d.querySelectorAll('button')].find(x => /^(close|confirm|close position|market close)\b/i.test(T(x))); if (ok) ok.click(); }
  return 'clicked'; } return 'no close button'; })(__B__)"""
class Kraken(Venue):
    name = "kraken"
    def __init__(s, S, press):
        super().__init__(S, press); s.host = s.acct["host"]; s.file = readers.settings(core.settings_path())["kraken"]["account_file"]
    def read_page(s):
        """The account off the pro.kraken.com page (no public account API): equity -> kraken-account.json for calc."""
        # Kraken only streams the account while the tab looks focused (24 Nov: equity null in a background tab); tell the page
        # it is focused and active through CDP (no tab switch), then read.
        for m, prm in (("Emulation.setFocusEmulationEnabled", {"enabled": True}), ("Page.setWebLifecycleState", {"state": "active"})):
            try: core.line({"type": "cdp", "tab": s.host, "method": m, "params": prm}, 15)
            except Exception: pass
        p = core.must(core.line({"type": "page", "host": s.host}, 20), "read the Kraken page"); a = p.get("account") or {}
        if not a.get("equity"): raise CursorError("Kraken page shows no equity")
        pos = s.positions()
        json.dump(dict(equity=a["equity"], available=a.get("available"), balance=a.get("balance"), positions=pos, ts=time.time()), open(s.file, "w"))
        return a["equity"]
    def snapshot(s, sym="PF_XBTUSD"): return readers.KrakenReader(account_file=s.file).snapshot(sym)
    def positions(s):
        rows = json.loads(core.must(core.line({"type": "eval", "host": s.host, "js": POS_JS}, 15), "read Kraken positions").get("value") or "[]")
        out = {}
        for r in rows:
            m = re.search(r"(BTC|XBT|ETH|SOL|GOLD|XAU)", r["market"].upper())
            if not m: continue
            try: q = float(re.sub(r"[^0-9.]", "", r["size"]) or 0)
            except ValueError: q = 0
            out["BTC" if m.group(1) in ("BTC", "XBT") else m.group(1)] = -q if re.search(r"short|sell", r["side"] + r["size"], re.I) else q
        return out
    def mark(s, sym="PF_XBTUSD"): return float(_get(f"{kraken_api()}/derivatives/api/v3/tickers/{sym}")["ticker"]["markPrice"])
    def place(s, coin, side, pl, tp, sl, log):
        before = s.positions().get(coin, 0.0)
        cmd = {"type": "trade", "host": s.host, "market": coin, "side": "buy" if side > 0 else "sell", "usd": round(pl["notional"], 2), "stop": sl, "target": tp, "dry": not s.press}
        r = core.must(core.line(cmd, 60), "Kraken trade")
        if r.get("navigating"): time.sleep(6); r = core.must(core.line(cmd, 60), "Kraken trade (after the page switch)")
        res = r.get("result") if isinstance(r.get("result"), dict) else {"note": r.get("result")}
        if not s.press: log("dry_ticket", coin=coin, result=res); return dict(ok=False, state="dry", why="dry: Kraken form filled, not pressed")
        if not res.get("placed"): return dict(ok=False, state="rejected", why=json.dumps(res)[:300])
        log("placed", coin=coin, usd=cmd["usd"], tp=tp, sl=sl, order=res.get("orderId"))
        for _ in range(30):
            q = s.positions().get(coin, 0.0)
            if abs(q - before) > 0: log("filled", coin=coin, position=q); return dict(ok=True, state="open", size=abs(q - before), entry=pl["entry"])
            time.sleep(1)
        return dict(ok=False, state="unconfirmed", why="no Kraken position seen 30 s after the pilot pressed", halt=True)
    def close(s, coin, log):
        if not s.press: log("dry_close", coin=coin); return dict(ok=False, state="dry")
        v = core.must(core.line({"type": "eval", "host": s.host, "js": CLOSE_JS.replace("__B__", json.dumps("XBT|BTC" if coin == "BTC" else coin))}, 20), "Kraken close").get("value")
        time.sleep(2); left = s.positions().get(coin, 0.0)
        log("closed" if not left else "close_failed", coin=coin, page=v, left=left); return dict(ok=not left)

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
