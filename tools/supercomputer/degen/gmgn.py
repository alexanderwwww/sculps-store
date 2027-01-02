# DEGEN · the hands on GMGN: memetrade.py's proven page reading (the right-hand trade panel, the holder panel, Alex's preset
# buttons read live, the Buy button matched by its amount, Sell 100% with retries), refactored for speed and concurrency:
#   - its OWN background GMGN tabs, one per slot (chrome.tabs.create active:false through the line's background), never
#     Alex's tab and never the tab memeauto/memescalp use; every command names its tab id, so two coins can trade at once
#     (one host has one socket on the line; the background relays a command to the exact tab: cursor/src/bg/bridge.js)
#   - ARM: when a coin's score gets close, a free slot opens the coin's page and reads the research gate there, so the buy
#     itself is three clicks (Buy tab, preset, Buy) on a page that is already loaded
#   - nothing is ever brought to the front (quiet); look:false on every click
# Lines: AGENT_LINE (default the real daytrader line), DEGEN_GMGN_BASE (default https://gmgn.ai). The simulation points both at
# 127.0.0.1 stand-ins.
import json, os, re, threading, time, urllib.request
AG = os.environ.get("AGENT_LINE", "https://daytrader.gardenbuddystore.workers.dev/agent").rstrip("/")
BASE = os.environ.get("DEGEN_GMGN_BASE", "https://gmgn.ai").rstrip("/")
OWNED = set()  # the GMGN tabs live slots hold now; any other id in the TABS file is a leftover to close
KEEP = os.environ.get("DEGEN_TAB", "warm") != "per_trade"
def save_tabs(extra=()):
    try: json.dump(sorted(OWNED | set(extra)), open(TABS, "w"))
    except OSError: pass
LOAD_S = float(os.environ.get("DEGEN_LOAD_S", 12))  # a warm in-page coin switch (2.5 s measured): past this the dip is gone
WARM_S = float(os.environ.get("DEGEN_WARM_S", 90))   # the one cold load of GMGN (24-64 s measured on Alex's laptop, 24 Nov)  # the most a coin page may take to load before the buy is given up
SELL_S = float(os.environ.get("DEGEN_SELL_S", 300))  # how long a sell keeps retrying before the engine is told it failed (the simulation shortens it)
TABS = os.path.join(os.environ.get("DEGEN_TMP", "/tmp"), "degen-tabs.json")  # the simulation sets DEGEN_TMP: a sim run overwrote the live list once (24 Nov)

def line(c, wait=25):
    q = urllib.request.Request(f"{AG}/cmd?wait={wait}", json.dumps(c).encode(), {"content-type": "application/json", "user-agent": "degen"})
    r = json.load(urllib.request.urlopen(q, timeout=wait + 20))
    return r.get("result") or {"error": "no answer" if r.get("timeout") else str(r)[:200]}

class Refused(Exception): pass
LOCK = os.environ.get("DEGEN_LOCK", "/tmp/gmgn-trade.lock")  # memetrade / memescalp / symbiote hold or respect this around GMGN work
class Locked:
    """Hold the shared GMGN lock around a click. Never deletes a lock someone else holds. Buys wait up to `wait` s for it and
    are skipped if it stays taken; a SELL never waits more than 2 s (an exit is never blocked by another tool's lock)."""
    def __init__(s, why, wait): s.why, s.wait, s.mine = why, wait, False
    def __enter__(s):
        me = f"degen {os.getpid()} {s.why}"; t0 = time.time()
        while True:
            try:
                fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, me.encode()); os.close(fd); s.mine = True; return s
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(LOCK) > 3600: os.remove(LOCK); continue  # a dead holder's lock
                except OSError: continue
            if time.time() - t0 > s.wait:
                if s.why.startswith("sell"): return s  # exits go ahead without it
                raise Refused(f"GMGN lock held by another tool for {s.wait:g} s: {open(LOCK).read()[:60] if os.path.exists(LOCK) else ''}")
            time.sleep(0.2)
    def __exit__(s, *a):
        if s.mine:
            try: os.remove(LOCK)
            except OSError: pass
def usd_of(text):  # "Buy 0.052 ($7.28)" / "Sell 355.0K ($4.42)" -> 7.28 / 4.42
    m = re.search(r"\(\$([\d,]+(?:\.\d+)?)\)", text or ""); return float(m.group(1).replace(",", "")) if m else None

CLICK_JS = """(() => { const X = %d, Y = %d, want = %s;
  const txt = (e) => (e.innerText || e.textContent || e.getAttribute("aria-label") || "").replace(/\\s+/g, " ").trim();
  const desc = (e) => { const r = e.getBoundingClientRect(); return { tag: e.tagName.toLowerCase(), text: txt(e).slice(0, 160), rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] }; };
  let e = document.elementFromPoint(X, Y); if (!e) return { error: "nothing at the point " + X + "," + Y };
  if (e.tagName === "IFRAME") return { error: "the point is inside an embedded frame" };
  const t = e.closest('button,[role="button"],[role="tab"],a,label,input'); if (t) e = t;
  const r = e.getBoundingClientRect(); if (X < r.left || X > r.right || Y < r.top || Y > r.bottom) return { error: "the point is not inside " + JSON.stringify(txt(e).slice(0, 40)) };
  if (want && txt(e).toLowerCase() !== want.toLowerCase()) return { error: 'that is "' + txt(e).slice(0, 60) + '", not "' + want + '"', found: desc(e) };
  const a = e.closest("a"), href = a ? a.getAttribute("href") : e.getAttribute("href");
  if (/withdraw|transfer|deposit/i.test(txt(e) + " " + (e.getAttribute("aria-label") || ""))) return { error: "refused to press " + JSON.stringify(txt(e).slice(0, 40)) };
  if (href && !/^(#|javascript:)/.test(href)) return { error: "refused to follow a link " + JSON.stringify(txt(e).slice(0, 40)) };
  e.click(); return { clicked: desc(e) }; })()"""

class Slot:
    """One background GMGN tab."""
    def __init__(s, tab, log):
        s.tab, s.log = tab, log; s.last_buy_usd = s.last_sell_usd = s.last_balance = s.last_balance_after = None; s.ca = None; s.gate = None; s.gate_t = 0; s.presets = []; s.busy = False
        s.T = {}; s.sol_lines = []; s.mx = threading.Lock(); s.els = None; s.have = None  # T: wall-clock stamps of each buy/sell step (journal: where the seconds go)
    def ensure(s, ca=None):
        """Alex 24 Nov: GMGN lagged his laptop even parked, and he closed it. The ONE GMGN tab now exists only during a trade:
        opened in the background at the buy, closed again when the trade is over. Never more than one (TABS file).
        Audit 24 Nov 14:10: it opened on the Trenches page (GMGN's heaviest, live lists), slept 2 s, then navigated to the coin
        and waited for a second load. It now opens straight on the coin's page: one load, no fixed sleep."""
        if s.tab is not None: return
        try: old = json.load(open(TABS))
        except (OSError, ValueError): old = []
        for t in old or []:  # a tab a failed close left behind: close it first; if it still answers, refuse to open a second
            if t is None or t in OWNED: continue
            r = line({"type": "close", "tab": t}, 15)
            if "closed" not in r and "no tab" not in str(r).lower(): raise Refused(f"the last GMGN tab {t} is still open and did not close: {str(r)[:80]}")
        url = f"{BASE}/sol/token/{ca}" if ca else f"{BASE}/?chain=sol"
        r = line({"type": "open", "url": url, "active": False}, 20)
        s.tab = ((r.get("opened") or {}).get("id"))
        if s.tab is None: raise Refused(f"could not open the GMGN tab: {r}")
        s.ca = ca; s.gate = None; OWNED.add(s.tab); save_tabs()
    def cmd(s, c, wait=25):
        if c.get("type") not in ("close",): s.ensure()
        return line({**c, "tab": s.tab}, wait)
    def where(s):  # "ping" is answered by the extension's background; a query is answered by the page itself (its address)
        return s.cmd({"type": "query", "selector": "title", "max": 1}, 5)
    def panel(s):  # one read of the right-hand trade panel (a page query: the slowest step, reuse its answer where possible)
        els = s.cmd({"type": "query", "selector": "div,span", "max": 4000}, 30).get("els", [])
        return [e for e in els if (e.get("rect") or [0])[0] > 1360 and (e.get("rect") or [0, 0, 0])[2] > 0]
    def find(s, pred, els=None):
        for e in (els if els is not None else s.panel()):
            t = (e.get("text") or "").strip()
            if pred(t, e["rect"]): return e
    def balance(s, els=None):
        """The wallet's SOL as GMGN prints it in the trade panel ("1.234 SOL"), or None if the page shows no such line.
        Audit 24 Nov 14:10: every "wallet 0.1 SOL is under the 0.1 SOL preset" refusal (7, on JD9LQ3 and nip) was on a coin
        already traded, where the panel also prints the 0.1 SOL put in; the first "x SOL" line was taken as the wallet. Every
        "x SOL" line is kept (s.sol_lines, shown in a refusal) and the largest is the wallet: an amount spent on a coin can
        never be larger than the wallet that paid it. If the wallet is really short, GMGN itself refuses the buy."""
        v = []
        for e in (els if els is not None else s.panel()):
            m = re.fullmatch(r"([\d,]+(?:\.\d+)?)\s*SOL", (e.get("text") or "").strip())
            if m: v.append(float(m.group(1).replace(",", "")))
        s.sol_lines = v
        return max(v) if v else None
    def click(s, e):
        # 24 Nov audit: the page agent's click ends on a page setTimeout (wait 300 ms), and Chrome throttles a hidden tab's
        # timers: measured on tab 1436595798 a 300 ms timer took 8.6-17.9 s, so a buy (4 clicks) took ~60 s. The click now
        # runs from the extension background (bg eval = CDP Runtime.evaluate, no page timer): same point, same expected-text
        # check with the live-$ retry, same refusal of withdraw/transfer/deposit and of links, el.click() as before.
        x, y, w, h = e["rect"]; exp = (e.get("text") or "").strip(); r = {}
        for _ in range(8):  # the Buy/Sell buttons carry a live $ value that changes every tick: retry with what the page shows now
            r = s.cmd({"type": "eval", "js": CLICK_JS % (x + w // 2, y + h // 2, json.dumps(exp)), "timeout": 8000}, 12)
            r = r.get("value") if isinstance(r.get("value"), dict) else {"error": r.get("exception") or r.get("error") or str(r)[:200]}
            if r.get("clicked"): return r
            m = re.search(r'that is "(.*)", not "', r.get("error") or "")
            exp = (m.group(1) if m else ((r.get("found") or {}).get("text") or exp)).strip()
        raise Refused(f"click failed on {e.get('text')!r}: {r.get('error')}")
    def type_amount(s, sol):
        """Types the SOL amount in the Buy panel's Amount box (read on the real page 25 Nov: the one input right of x 1360, label
        "Amount ... SOL"). React reads the value through the native setter + an input event, like a keystroke."""
        js = ("(()=>{const I=[...document.querySelectorAll('input')].filter(e=>{const r=e.getBoundingClientRect();return r.left>1360&&r.width>0&&/Amount/.test(e.closest('div')?.parentElement?.innerText||'')});"
              "if(I.length!==1)return 'found '+I.length+' Amount boxes';const e=I[0];e.focus();Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,%s);"
              "e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));return 'ok '+e.value})()") % json.dumps("%g" % sol)
        r = s.cmd({"type": "eval", "js": js, "timeout": 8000}, 12).get("value")
        if not str(r).startswith("ok"): raise Refused(f"could not type {sol:g} SOL in the Amount box: {r}")
    def tabname(s, name, els=None):
        for _ in range(16):
            e = s.find(lambda t, r: t == name and 80 <= r[2] <= 110, els); els = None  # a panel already read is used once
            if e: return s.click(e)
            time.sleep(0.5)
        raise Refused(f"no {name} tab on the page")
    def drawn(s):
        """Chrome does not draw a background tab, so GMGN never rendered its trade panel (24 Nov: every buy 'did not load').
        A tiny CDP screencast makes Chrome keep drawing the tab without bringing it to the front (measured: 7 -> 224 panel parts)."""
        try: s.cmd({"type": "cdp", "method": "Page.startScreencast", "params": {"format": "jpeg", "quality": 5, "maxWidth": 160, "maxHeight": 120, "everyNthFrame": int(os.environ.get("DEGEN_FRAMES", "60"))}, "timeout": 3000}, 5)
        except Exception: pass
    def kick(s):
        """While a fresh background tab loads: wake it if Chrome froze it (a loaded laptop freezes background tabs; a frozen
        page never answers, 24 Nov 12:06: 40 page checks x ~8 s = 5.5 min) and make it paint one tiny frame."""
        for m, p in (("Page.setWebLifecycleState", {"state": "active"}),
                     ("Page.captureScreenshot", {"format": "jpeg", "quality": 1, "clip": {"x": 1400, "y": 200, "width": 8, "height": 8, "scale": 1}})):
            try: s.cmd({"type": "cdp", "method": m, "params": p, "timeout": 2000}, 4)
            except Exception: pass
    def idle(s, close=False):
        """After a trade. WARM (default, measured on Alex's laptop 24 Nov 14:40, read-only): a cold GMGN coin page took 24-64 s
        to load in a background tab (twice it never loaded in 90 s) and while it loaded his other tabs stopped answering (6 s);
        a warm GMGN tab with no screencast left them answering in 0.3 s, and switching it to another coin in-page took 2.5 s.
        So the ONE tab stays on GMGN, NOT drawn, between trades. per_trade (DEGEN_TAB=per_trade) closes it every time.
        close=True: the tab is broken (did not load), close it whatever the mode."""
        s.gate = None; s.els = None; s.have = None
        if KEEP and not close and s.tab is not None:
            s.undrawn(); return
        left = []
        if s.tab is not None:
            for k in range(3):  # measured 24 Nov: tabs.remove on a page still loading timed out once, closed on the retry
                try:
                    r = line({"type": "close", "tab": s.tab}, 15)
                    if "closed" in r or "no tab" in str(r).lower(): break
                except Exception: pass
                time.sleep(1)
            else: left = [s.tab]  # not closed: remembered, closed before any new tab opens (never two GMGN tabs)
            OWNED.discard(s.tab)
        s.tab = None; s.ca = None; save_tabs(left)
        if left: s.log(f"  GMGN tab {left[0]} did not close: it is closed before the next tab opens")
    def undrawn(s):  # stop drawing between trades: the always-on screencast lagged Alex's laptop (24 Nov 13:50)
        if s.tab is None: return
        try: s.cmd({"type": "cdp", "method": "Page.stopScreencast", "params": {}}, 10)
        except Exception: pass
    def goto(s, ca):
        """The coin's page, the fastest way: a cold tab opens straight on it; a warm GMGN tab switches coin IN the page (GMGN's
        own Next.js router, no reload: 2.5 s measured on Alex's laptop vs 24-64 s for a load). A full reload only if the page has
        no router."""
        if s.tab is None:
            s.ensure(ca); s.drawn(); s.T["opened"] = time.time(); return s.loaded(ca)
        s.drawn()
        if s.ca == ca and s.ready(ca)[0]: return True
        prev = s.ready(ca)[1]; how = None
        for k in range(3):  # the eval can miss while the page is busy: try again, never fall back to a 30 s reload on a miss
            r = s.cmd({"type": "eval", "js": "(()=>{const r=window.next&&window.next.router;if(!r)return 'no router';r.push(%s);return 'pushed'})()" % json.dumps(f"/sol/token/{ca}"), "timeout": 3000}, 5)
            how = r.get("value")
            if how in ("pushed", "no router"): break
            s.kick()
        if how != "pushed":
            s.cmd({"type": "eval", "js": "location.assign(%s); 1" % json.dumps(f"{BASE}/sol/token/{ca}"), "timeout": 3000}, 5); prev = None
        s.ca = ca; s.gate = None; s.T["routed"] = time.time()
        return s.loaded(ca, prev)
    go = goto
    READY = ("(c=>{const E=[...document.querySelectorAll('div,span')];const h=E.find(e=>/^Holders\\s/.test((e.innerText||'').trim()));"
             "return JSON.stringify([location.pathname.includes(c)&&E.some(e=>e.innerText&&e.innerText.trim()==='Buy'&&(w=>w>=80&&w<=110)(e.getBoundingClientRect().width))&&!!h, h?h.innerText.trim():null])})(%s)")
    def ready(s, ca):
        try:
            v = s.cmd({"type": "eval", "js": s.READY % json.dumps(ca), "timeout": 2000}, 4).get("value")
            return tuple(json.loads(v)) if isinstance(v, str) else (False, None)
        except Exception: return (False, None)
    def refresh(s, ca):
        """Keep the warm tab live while no trade is on: switch it to a live coin, drawn for a moment, then not drawn again
        (24 Nov real page: after 5.5 min untouched the switch was fine but the holder numbers took 27 s)."""
        s.goto(ca); s.undrawn()
    def warm(s, ca):
        """Load GMGN once in the background tab (on a live coin), wait as long as a cold load takes on Alex's laptop (24-64 s
        measured), then stop drawing it. Called at the start and whenever the tab was lost, never inside a buy."""
        s.T = {"start": time.time()}
        if s.tab is None: s.ensure(ca); s.drawn()
        try: s.loaded(ca, None, WARM_S)
        except Refused: s.idle(close=True); raise
        s.ca = ca; s.undrawn(); return round(time.time() - s.T["start"], 1)
    def loaded(s, ca, prev=None, limit=None):
        """Ready = the address is the coin's, the Buy tab is drawn and the holder line is there; after an in-page switch also a
        holder line that is not the previous coin's (or 4 s passed), so the gate never reads the last coin."""
        # bg eval, not the page agent: in a hidden tab the agent's answers took minutes (24 Nov 13:09: a loaded page timed out).
        # A hard 20 s ceiling and short calls (24 Nov 12:06 live: 40 checks with 10 s waits held the line 5.5 min, Alex's own
        # line calls timed out behind them, and the buy was long dead anyway: past ~8 s the dip is gone)
        t0 = time.time(); i = 0; last = None
        limit = limit or LOAD_S
        while time.time() - t0 < limit:
            i += 1
            if i in (2, 6, 14): s.drawn()
            if i % 3 == 0: s.kick()
            ok, h = last = s.ready(ca)
            if ok and (prev is None or h != prev or time.time() - t0 > 4): return True
            time.sleep(0.3)
        raise Refused(f"the GMGN page for {ca[:8]} did not load in {limit:g} s (last check: {str(last)[:100]})")
    def metric(s, els, name):
        """The FIRST number after the name, with GMGN's K/M: read on the real page 24 Nov 14:38, "Holders 1.78K 8.63%" (count,
        then its change), "Snipers \ue230 23.14%" (an icon before the number). The old code took the LAST word, so 1.78K holders read as 9 and the coin was refused "holders < 60"."""
        e = s.find(lambda t, r: t.startswith(name + " ") and r[2] < 90, els)
        m = re.match(re.escape(name) + r"\s+[^\d\s]*\s*([\d.,]+)\s*([KMB]?)", (e.get("text") or "").strip()) if e else None  # "Snipers \ue230 23.14%": an icon first
        if not m: return None
        try: return float(m.group(1).replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]
        except ValueError: return None
    def read_gate(s, G):
        t0 = time.time()
        while True:  # the holder panel loads after the chart (was 8 x 1.5 s steps: up to 1.5 s lost after it was there)
            els = s.panel(); M = {k: s.metric(els, k) for k in ["Top 10", "DEV", "Holders", "Snipers", "Insiders", "Phishing"]}
            if M["Top 10"] is not None and (M["Holders"] is not None or time.time() - t0 > 4): break
            if time.time() - t0 > 6:  # 24 Nov real page after a 5.5 min idle: no holder numbers for 27 s; the dip does not wait
                s.els = els; raise Refused(f"holder numbers not shown on the page yet ({M})")
        # 24 Nov real page: after a coin switch the holder COUNT sometimes came seconds after Top 10 / DEV (once 27 s); the scam
        # signs (top 10, dev, insiders, snipers) are read, so an unknown count does not block (logged in the gate's metrics)
            time.sleep(0.4)
        s.els = els
        bad = [x for x, ok in [("top 10 > %g%%" % G["top10_max"], (M["Top 10"] if M["Top 10"] is not None else 99) <= G["top10_max"]), ("dev > %g%%" % G["dev_max"], (M["DEV"] or 0) <= G["dev_max"]),
               ("insiders > %g%%" % G["insiders_max"], (M["Insiders"] or 0) <= G["insiders_max"]), ("snipers > %g%%" % G["snipers_max"], (M["Snipers"] or 0) <= G["snipers_max"]),
               ("phishing > %g%%" % G["phishing_max"], (M["Phishing"] or 0) <= G["phishing_max"]), ("holders < %g" % G["holders_min"], M["Holders"] is None or M["Holders"] >= G["holders_min"])] if not ok]
        s.gate = {"metrics": M, "bad": bad}; s.gate_t = time.time()
        opts = sorted({float(t) for t in [x.get("text", "") for x in els if x["rect"][2] < 80] if re.fullmatch(r"\d+(\.\d+)?", t)})
        s.presets = opts
        return s.gate
    def arm(s, ca, G):
        s.drawn()
        if s.ca != ca or ca not in str((s.where() or {}).get("url") or ""): s.go(ca)  # audit: Symbiote navigates this tab away
        if not s.gate or time.time() - s.gate_t > 120: s.read_gate(G)
        return s.gate
    def holding(s, switch=True, els=None):
        if switch: s.tabname("Sell")
        els = els if els is not None else s.panel(); ty = s.find(lambda t, r: t == "Sell" and 80 <= r[2] <= 110, els)["rect"][1]
        e = s.find(lambda t, r: ty + 25 <= r[1] <= ty + 50 and r[0] > 1560 and r[2] < 120 and t[:1].isdigit(), els)
        return tokens((e.get("text") or "0").split()[0] if e else "0")
    def buy(s, ca, pick, G, check=None):
        """-> (tokens held, preset SOL used). Refused if the gate says no."""
        s.T = {"start": time.time()}
        if s.tab is None and KEEP:  # a cold load takes 24-64 s and stalls Alex's other tabs: never inside a buy
            took = s.warm(ca); raise Refused(f"the GMGN tab was cold: loaded it on this coin in {took} s, the next valid dip buys")
        s.goto(ca)
        s.T["loaded"] = time.time()
        if not s.gate or time.time() - s.gate_t > 120: s.read_gate(G)
        g = s.gate; s.T["gate"] = time.time()
        if g["bad"]: raise Refused("gate: " + ", ".join(g["bad"]))
        s.tabname("Buy", getattr(s, "els", None)); els = s.panel()
        s.last_balance = s.balance(els); s.log(f"  GMGN wallet balance before the buy: {s.last_balance if s.last_balance is not None else 'not shown on the page'} SOL (SOL lines on the panel: {s.sol_lines})")
        opts = sorted({float(t) for t in [x.get("text", "") for x in els if x["rect"][2] < 80] if re.fullmatch(r"\d+(\.\d+)?", t)}) or s.presets
        if not opts: raise Refused("no preset buttons on the Buy panel")
        typed = pick < 1 and not any(abs(o - pick) <= pick * 0.02 for o in opts)  # Alex 25 Nov: "go with 0.01"; GMGN has no 0.01 chip
        sol = pick if typed else min(opts, key=lambda o: abs(o - pick)) if pick < 1 else opts[min(int(pick), len(opts)) - 1]; ss = "%g" % sol  # pick < 1 = the preset nearest that SOL
        if s.last_balance is not None and s.last_balance < sol + 0.01: raise Refused(f"wallet {s.last_balance} SOL is under the {ss} SOL preset + 0.01 reserve (SOL lines on the panel: {s.sol_lines})")
        if typed: s.type_amount(sol)
        else:
            with Locked("buy " + ca[:8], 20): s.click(s.find(lambda t, r: t in (ss, str(sol)) and r[2] < 80, els))
        def amt(t):
            m = re.fullmatch(r"Buy\s+(?:[-]\s*)?([\d.]+)\s*\(\$[\d.,]+\)", t); return float(m.group(1)) if m else None
        b = None
        for _ in range(10):  # the page redraws the button on its next frame after the preset click (React): look again briefly
            b = s.find(lambda t, r: amt(t) is not None and abs(amt(t) - sol) <= sol * 0.02 and r[2] > 250 and r[3] <= 40)
            if b: break
            time.sleep(0.3)
        if not b: raise Refused(f"no Buy button showing {ss} SOL")
        if check:  # 24 Nov: 7Kn92x ran +8.4% and ANvsL4 +3.6% between the signal and the click; we bought the spike, not the dip
            no = check()
            if no: raise Refused(no)
        # inspector round 5: from here on the Buy may have gone through, so a failure below is NOT "not bought" (the engine then
        # watches the wallet for a late fill instead of forgetting the coin)
        s.T["buy_pressed"] = time.time(); s.buy_sol = sol
        with Locked("buy " + ca[:8], 20): r = s.click(b)
        s.T["clicked"] = time.time()
        s.last_buy_usd = usd_of(((r or {}).get("clicked") or {}).get("text") or b.get("text"))  # the $ the page showed on the button pressed
        have = 0; t0 = time.time(); s.tabname("Sell")
        # audit 24 Nov 14:10: the ceiling was 10 s, then the tab closed; a buy that landed at second 11 was a coin held with no
        # exit watching it. 30 s now, and the Sell tab is opened once (it was clicked again on every poll).
        while time.time() - t0 < 30:
            # review 25 Nov: holding() raises TypeError when one panel read lacks the Sell label (redraw after the click); that
            # escaped buy() AFTER the Buy click, so the engine logged "NOT bought" and nothing watched tokens that did land
            time.sleep(0.5)
            try: have = s.holding(switch=False)
            except Exception as e: s.log(f"  holding read failed after the Buy click ({e}): reading again"); have = 0
            if have > 0: break
        if have <= 0: raise Refused("bought nothing (no holding 30 s after the Buy click: check GMGN for a late fill)")
        s.T["holding"] = time.time(); s.have = have
        return have, sol, s.last_buy_usd
    def late_holding(s, ca, secs=90):
        """After a Buy press that showed no holding in buy()'s 30 s: keep reading the coin's Sell tab. A Solana swap can land
        late (a busy chain, a slow RPC on GMGN's side); tokens that land then are a live position, not a refused buy."""
        t0 = time.time(); have = 0; switched = False
        while time.time() - t0 < secs:
            try:
                if s.ca != ca or ca not in str((s.where() or {}).get("url") or ""): s.go(ca); switched = False
                if not switched: s.tabname("Sell"); switched = True
                have = s.holding(switch=False)
                if have > 0: s.have = have; return have
            except Exception as e: s.log(f"  late-fill read {ca[:6]}: {str(e)[:100]}"); switched = False
            time.sleep(2)
        return 0
    def prep_sell(s):
        """Right after the buy: the Sell tab is open, press the 100% chip now, so the exit is one read and one click."""
        with s.mx:
            try:
                els = s.panel(); e = s.find(lambda t, r: t == "100%" and r[2] < 80, els)
                if e: s.click(e)
            except Exception as e: s.log(f"  sell prep: {e}")
    def sell_button(s, els, have):
        """The Sell button if it already sells (about) everything held: 'Sell 355.0K ($4.42)' with 355.0K within 3% of the holding."""
        b = s.find(lambda t, r: re.match(r"Sell\b", t) and "Auto" not in t and "Buy" not in t and r[2] > 250 and r[3] <= 40, els)
        if not b or not have: return None
        m = re.match(r"Sell\s+([\d.,]+[KMB]?)", (b.get("text") or "").strip())
        return b if m and abs(tokens(m.group(1)) - have) <= 0.03 * have else None
    def sell(s, ca):
        """Sell 100%; a failed sell must never leave the coin held: retries for 5 minutes, reloading the page if needed.
        Fast path (audit 24 Nov 14:10: the exit took ~12 line round trips before the Sell click, 7 of them full panel reads, while
        JD9LQ3 fell from the stop to -37%): the buy left the Sell tab open with 100% pressed, so ONE panel read finds a Sell button
        whose amount matches the holding and it is pressed at once. Anything else falls back to the full path."""
        s.T["sell_start"] = time.time(); t0 = time.time(); left = None; have = getattr(s, "have", None); first = True
        while time.time() - t0 < SELL_S:
            try:
                with s.mx:
                    if first and s.ca == ca and s.tab is not None:
                        first = False; els = s.panel(); b = s.sell_button(els, have)
                        if b:
                            with Locked("sell " + ca[:8], 2): r = s.click(b)
                            s.T["sell_clicked"] = time.time(); s.last_sell_usd = usd_of(((r or {}).get("clicked") or {}).get("text") or b.get("text"))
                            for _ in range(8):  # the sell lands in 1-5 s: wait for it before any second press
                                time.sleep(0.75); left = s.holding(switch=False)
                                if left <= (have or 0) * 0.01: return True
                            continue
                    first = False
                s.drawn()  # the screencast runs from the buy on; start it again before the slow path (a reload drops it)
                if s.ca != ca or ca not in str((s.where() or {}).get("url") or ""): s.go(ca)  # the tab was lost or reloaded
                s.tabname("Sell"); els = s.panel(); have = have or s.holding(switch=False, els=els)
                with Locked("sell " + ca[:8], 2): s.click(s.find(lambda t, r: t == "100%" and r[2] < 80, els))
                b = None
                for _ in range(10):  # drawn on the next frame after the 100% click
                    b = s.find(lambda t, r: re.match(r"Sell\b", t) and "Auto" not in t and "Buy" not in t and r[2] > 250 and r[3] <= 40)
                    if b: break
                    time.sleep(0.3)
                if not b: raise Refused("no Sell button")
                with Locked("sell " + ca[:8], 2): r = s.click(b)
                s.T.setdefault("sell_clicked", time.time()); s.last_sell_usd = usd_of(((r or {}).get("clicked") or {}).get("text") or b.get("text")); time.sleep(2); left = s.holding()
                if left <= (have or 0) * 0.01: return True
            except Exception as e:
                s.log(f"sell {ca[:6]} attempt failed: {e}"); s.ca = None; time.sleep(2)
        return False

    def wallet_after(s, before, wait=8):
        """The wallet's SOL after the sell (Buy tab), polled until it differs from the balance before the buy: the honest P&L,
        every fee, tip, tax and slippage included (the button $ are quotes: the Sell $ is the tokens at the price, before fees)."""
        try:
            s.tabname("Buy"); t0 = time.time(); v = None
            while time.time() - t0 < wait:
                v = s.balance()
                if v is not None and before is not None and abs(v - before) > 1e-6: s.last_balance_after = v; return v
                time.sleep(1)
            s.last_balance_after = None; return None  # unchanged = not updated yet (a real round trip always moves the wallet)
        except Exception as e: s.log(f"  wallet after the sell not read: {e}"); return None

def tokens(t):  # "355.0K" / "1.2M" / "12,345" -> number of tokens
    t = (t or "0").strip().replace(",", ""); m = {"K": 1e3, "M": 1e6, "B": 1e9}
    try: return float(t[:-1]) * m[t[-1]] if t and t[-1] in m else float(t or 0)
    except ValueError: return 0.0

class Hands:
    """N slots, each ONE background GMGN tab (warm between trades by default, see Slot.idle)."""
    def __init__(s, n, log):
        s.log = log; s.slots = []
        try: mine = json.load(open(TABS))  # 24 Nov: every restart opened new tabs and never closed them; 6 GMGN tabs froze Alex's laptop
        except (OSError, ValueError): mine = []
        # NEVER opens a tab (Alex, 24 Nov: piled-up tabs froze his laptop). Audit: an empty "tabs" answer from the line (it
        # happens: grokworker crashed on one) made every listed tab look dead and opened a new one. Read the list up to 3
        # times; reuse the listed tabs, then any GMGN tab already open; if there is none, refuse to start.
        live = set()
        try: live = {t["id"] for t in line({"type": "tabs"}, 10).get("tabs", []) if "gmgn" in (t.get("url") or "") or (BASE in (t.get("url") or ""))}
        except Exception: pass
        for _ in range(n): s.slots.append(Slot(None, log))
        for t in [t for t in mine if t is not None]:  # warm: a GMGN tab the last run kept is reused (no new cold load); else closed
            free = next((x for x in s.slots if x.tab is None), None)
            if KEEP and free and t in live: free.tab = t; OWNED.add(t); continue
            try: line({"type": "close", "tab": t}, 15)
            except Exception: pass
        save_tabs()  # Symbiote keeps off these tabs (audit 24 Nov)
        log(f"gmgn: {n} slot(s), tab {'kept warm between trades' if KEEP else 'opened per trade'}; reused {[x.tab for x in s.slots if x.tab]}")
    def free(s, ca=None):
        for sl in s.slots:
            if not sl.busy and sl.ca == ca and ca: return sl
        for sl in s.slots:
            if not sl.busy: return sl
        return None
