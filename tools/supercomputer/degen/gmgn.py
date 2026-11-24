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
import json, os, re, time, urllib.request
AG = os.environ.get("AGENT_LINE", "https://daytrader.gardenbuddystore.workers.dev/agent").rstrip("/")
BASE = os.environ.get("DEGEN_GMGN_BASE", "https://gmgn.ai").rstrip("/")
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
    def __init__(s, tab, log): s.tab, s.log = tab, log; s.last_buy_usd = s.last_sell_usd = s.last_balance = None; s.ca = None; s.gate = None; s.gate_t = 0; s.presets = []; s.busy = False
    def ensure(s):
        """Alex 24 Nov: GMGN lagged his laptop even parked, and he closed it. The ONE GMGN tab now exists only during a trade:
        opened in the background at the buy, closed again when the trade is over. Never more than one (TABS file)."""
        if s.tab is not None: return
        r = line({"type": "open", "url": f"{BASE}/?chain=sol", "active": False}, 20)
        s.tab = ((r.get("opened") or {}).get("id"))
        if s.tab is None: raise Refused(f"could not open the GMGN tab: {r}")
        try: json.dump([s.tab], open(TABS, "w"))
        except OSError: pass
        time.sleep(2)
    def cmd(s, c, wait=25):
        if c.get("type") not in ("close",): s.ensure()
        return line({**c, "tab": s.tab}, wait)
    def where(s):  # "ping" is answered by the extension's background; a query is answered by the page itself (its address)
        return s.cmd({"type": "query", "selector": "title", "max": 1}, 5)
    def panel(s):
        els = s.cmd({"type": "query", "selector": "div,span", "max": 4000}, 30).get("els", [])
        return [e for e in els if (e.get("rect") or [0])[0] > 1360 and (e.get("rect") or [0, 0, 0])[2] > 0]
    def find(s, pred, els=None):
        for e in (els if els is not None else s.panel()):
            t = (e.get("text") or "").strip()
            if pred(t, e["rect"]): return e
    def balance(s, els=None):
        """The wallet's SOL as GMGN prints it in the trade panel ("1.234 SOL"), or None if the page shows no such line."""
        for e in (els if els is not None else s.panel()):
            m = re.fullmatch(r"([\d,]+(?:\.\d+)?)\s*SOL", (e.get("text") or "").strip())
            if m: return float(m.group(1).replace(",", ""))
        return None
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
    def tabname(s, name):
        for _ in range(8):
            e = s.find(lambda t, r: t == name and 80 <= r[2] <= 110)
            if e: return s.click(e)
            time.sleep(1)
        raise Refused(f"no {name} tab on the page")
    def drawn(s):
        """Chrome does not draw a background tab, so GMGN never rendered its trade panel (24 Nov: every buy 'did not load').
        A tiny CDP screencast makes Chrome keep drawing the tab without bringing it to the front (measured: 7 -> 224 panel parts)."""
        try: s.cmd({"type": "cdp", "method": "Page.startScreencast", "params": {"format": "jpeg", "quality": 5, "maxWidth": 160, "maxHeight": 120, "everyNthFrame": 60}}, 10)
        except Exception: pass
    def idle(s):
        """Between trades there is NO GMGN tab: it is closed (Alex 24 Nov: GMGN lagged everything, even parked)."""
        if s.tab is not None:
            try: line({"type": "close", "tab": s.tab}, 15)
            except Exception: pass
        s.tab = None; s.ca = None; s.gate = None
        try: json.dump([], open(TABS, "w"))
        except OSError: pass
    def undrawn(s):  # stop drawing between trades: the always-on screencast lagged Alex's laptop (24 Nov 13:50)
        if s.tab is None: return
        try: s.cmd({"type": "cdp", "method": "Page.stopScreencast", "params": {}}, 10)
        except Exception: pass
    def go(s, ca):
        s.drawn()
        # bg eval, not the page's "go" (that waits on a page setTimeout(400): seconds in a hidden tab, measured 24 Nov)
        s.cmd({"type": "eval", "js": "location.assign(%s); 1" % json.dumps(f"{BASE}/sol/token/{ca}"), "timeout": 5000}, 10); s.ca = ca; s.gate = None
        time.sleep(1); s.drawn()  # a navigation can drop the screencast: start it again on the new page
        js = ("(()=>location.href.includes(%s)&&document.readyState==='complete'&&[...document.querySelectorAll('div,span')]"
              ".some(e=>e.innerText&&e.innerText.trim()==='Buy'&&(w=>w>=80&&w<=110)(e.getBoundingClientRect().width)))()" % json.dumps(ca))
        for _ in range(40):  # bg eval, not the page agent: in a hidden tab the agent's answers took minutes (24 Nov 13:09: a loaded page timed out)
            time.sleep(0.5)
            if s.cmd({"type": "eval", "js": js, "timeout": 5000}, 10).get("value") is True: return True
        raise Refused(f"the GMGN page for {ca[:8]} did not load")
    def metric(s, els, name):
        e = s.find(lambda t, r: t.startswith(name + " ") and r[2] < 90, els)
        v = (e.get("text") or "").split()[-1] if e else None
        try: return float(v.rstrip("%").replace(",", "")) if v else None
        except ValueError: return None
    def read_gate(s, G):
        for _ in range(8):  # the holder panel loads after the chart
            els = s.panel(); M = {k: s.metric(els, k) for k in ["Top 10", "DEV", "Holders", "Snipers", "Insiders", "Phishing"]}
            if M["Holders"] is not None and M["Top 10"] is not None: break
            time.sleep(1.5)
        bad = [x for x, ok in [("top 10 > %g%%" % G["top10_max"], (M["Top 10"] if M["Top 10"] is not None else 99) <= G["top10_max"]), ("dev > %g%%" % G["dev_max"], (M["DEV"] or 0) <= G["dev_max"]),
               ("insiders > %g%%" % G["insiders_max"], (M["Insiders"] or 0) <= G["insiders_max"]), ("snipers > %g%%" % G["snipers_max"], (M["Snipers"] or 0) <= G["snipers_max"]),
               ("phishing > %g%%" % G["phishing_max"], (M["Phishing"] or 0) <= G["phishing_max"]), ("holders < %g" % G["holders_min"], (M["Holders"] or 0) >= G["holders_min"])] if not ok]
        s.gate = {"metrics": M, "bad": bad}; s.gate_t = time.time()
        opts = sorted({float(t) for t in [x.get("text", "") for x in els if x["rect"][2] < 80] if re.fullmatch(r"\d+(\.\d+)?", t)})
        s.presets = opts
        return s.gate
    def arm(s, ca, G):
        s.drawn()
        if s.ca != ca or ca not in str((s.where() or {}).get("url") or ""): s.go(ca)  # audit: Symbiote navigates this tab away
        if not s.gate or time.time() - s.gate_t > 120: s.read_gate(G)
        return s.gate
    def holding(s):
        s.tabname("Sell"); els = s.panel(); ty = s.find(lambda t, r: t == "Sell" and 80 <= r[2] <= 110, els)["rect"][1]
        e = s.find(lambda t, r: ty + 25 <= r[1] <= ty + 50 and r[0] > 1560 and r[2] < 120 and t[:1].isdigit(), els)
        t = (e.get("text") or "0").split()[0] if e else "0"; m = {"K": 1e3, "M": 1e6, "B": 1e9}
        return float(t[:-1]) * m[t[-1]] if t[-1] in m else float(t.replace(",", "") or 0)
    def buy(s, ca, pick, G):
        """-> (tokens held, preset SOL used). Refused if the gate says no."""
        s.drawn(); time.sleep(0.3)
        g = s.arm(ca, G)
        if g["bad"]: raise Refused("gate: " + ", ".join(g["bad"]))
        s.tabname("Buy"); els = s.panel()
        s.last_balance = s.balance(els); s.log(f"  GMGN wallet balance before the buy: {s.last_balance if s.last_balance is not None else 'not shown on the page'} SOL")
        opts = sorted({float(t) for t in [x.get("text", "") for x in els if x["rect"][2] < 80] if re.fullmatch(r"\d+(\.\d+)?", t)}) or s.presets
        if not opts: raise Refused("no preset buttons on the Buy panel")
        sol = min(opts, key=lambda o: abs(o - pick)) if pick < 1 else opts[min(int(pick), len(opts)) - 1]; ss = "%g" % sol  # pick < 1 = the preset nearest that SOL
        if s.last_balance is not None and s.last_balance < sol + 0.01: raise Refused(f"wallet {s.last_balance} SOL is under the {ss} SOL preset + 0.01 reserve")
        with Locked("buy " + ca[:8], 20): s.click(s.find(lambda t, r: t in (ss, str(sol)) and r[2] < 80, els))
        def amt(t):
            m = re.fullmatch(r"Buy\s+(?:[-]\s*)?([\d.]+)\s*\(\$[\d.,]+\)", t); return float(m.group(1)) if m else None
        b = s.find(lambda t, r: amt(t) is not None and abs(amt(t) - sol) <= sol * 0.02 and r[2] > 250 and r[3] <= 40)
        if not b: raise Refused(f"no Buy button showing {ss} SOL")
        with Locked("buy " + ca[:8], 20): r = s.click(b)
        s.last_buy_usd = usd_of(((r or {}).get("clicked") or {}).get("text") or b.get("text"))  # the $ the page showed on the button pressed
        have = 0; t0 = time.time()
        while time.time() - t0 < 10:  # was a fixed 2 s sleep then 2 s steps: poll the holding every 0.5 s, same 10 s ceiling
            time.sleep(0.5); have = s.holding()
            if have > 0: break
        if have <= 0: raise Refused("bought nothing (no holding after the Buy click)")
        return have, sol, s.last_buy_usd
    def sell(s, ca):
        s.drawn()
        """Sell 100%; a failed sell must never leave the coin held: retries for 5 minutes, reloading the page if needed."""
        t0 = time.time(); left = None; have = None
        while time.time() - t0 < 300:
            try:
                if s.ca != ca or ca not in str((s.where() or {}).get("url") or ""): s.go(ca)  # audit: Symbiote navigates this tab away
                s.tabname("Sell"); els = s.panel(); have = have or s.holding(); els = s.panel()
                with Locked("sell " + ca[:8], 2): s.click(s.find(lambda t, r: t == "100%" and r[2] < 80, els))
                b = s.find(lambda t, r: re.match(r"Sell\b", t) and "Auto" not in t and "Buy" not in t and r[2] > 250 and r[3] <= 40)
                if not b: raise Refused("no Sell button")
                with Locked("sell " + ca[:8], 2): r = s.click(b)
                s.last_sell_usd = usd_of(((r or {}).get("clicked") or {}).get("text") or b.get("text")); time.sleep(2); left = s.holding()
                if left <= (have or 0) * 0.01: return True
            except Exception as e:
                s.log(f"sell {ca[:6]} attempt failed: {e}"); s.ca = None; time.sleep(2)
        return False

class Hands:
    """N slots; each opens its ONE background GMGN tab only for a trade and closes it after (Alex 24 Nov: GMGN lagged the laptop)."""
    def __init__(s, n, log):
        s.log = log; s.slots = []
        try: mine = json.load(open(TABS))  # 24 Nov: every restart opened new tabs and never closed them; 6 GMGN tabs froze Alex's laptop
        except (OSError, ValueError): mine = []
        # NEVER opens a tab (Alex, 24 Nov: piled-up tabs froze his laptop). Audit: an empty "tabs" answer from the line (it
        # happens: grokworker crashed on one) made every listed tab look dead and opened a new one. Read the list up to 3
        # times; reuse the listed tabs, then any GMGN tab already open; if there is none, refuse to start.
        for t in mine:  # close a GMGN tab a previous run left open
            try: line({"type": "close", "tab": t}, 15)
            except Exception: pass
        for _ in range(n): s.slots.append(Slot(None, log))  # the tab opens at the buy and closes after the trade
        try: json.dump([], open(TABS, "w"))
        except OSError: pass
        log(f"gmgn: {n} background tabs {[x.tab for x in s.slots]}")
        try: json.dump([x.tab for x in s.slots], open(TABS, "w"))  # Symbiote keeps off these tabs (audit 24 Nov)
        except OSError: pass
    def free(s, ca=None):
        for sl in s.slots:
            if not sl.busy and sl.ca == ca and ca: return sl
        for sl in s.slots:
            if not sl.busy: return sl
        return None
