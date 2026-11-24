# Feeds the big PnL screen (daytrader /screen): every 20 s reads Alex's own TradingView paper account and Kraken Prop account
# off his tabs (read only, no clicks) and posts the numbers. Takes /tmp/tv.lock for the TradingView read.
import fcntl, json, re, sys, time, urllib.request
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line
def num(s): return float(s.replace(",", "").replace("−", "-").replace("−", "-"))
def tv():
    L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX)
    s = line({"type": "read", "host": "www.tradingview.com", "selector": "body"}, 20).get("text", "")
    g = lambda k: (lambda m: num(m.group(1)) if m else None)(re.search(k + r"\s*\n?\s*([−\-]?[\d,]+\.\d+)", s))
    rows = [x.strip() for x in line({"type": "read", "host": "www.tradingview.com", "selector": "tbody"}, 20).get("text", "").split("\n") if x.strip()]
    pos = [f"{rows[i].split(':')[-1]} {rows[i + 1]} {rows[i + 2]}" for i in range(len(rows) - 2) if re.match(r"^[A-Z_]+:[A-Z0-9]+$", rows[i]) and rows[i + 1] in ("Long", "Short")]
    return {"equity": g("Equity"), "realized": g("Realized PnL"), "unrealized": g("Unrealized PnL"), "positions": pos[:4]}
def kr():
    p = line({"type": "page", "host": "pro.kraken.com"}, 20); a = p.get("account") or {}
    # open positions: the Side cells of Kraken's positions table ("Long"/"Short"), read off the page itself
    try: sides = json.loads(line({"type": "eval", "host": "pro.kraken.com", "js": "JSON.stringify([...document.querySelectorAll('div,td,span')].filter(e => !e.children.length && /^(Long|Short)$/.test(e.textContent.trim()) && e.getBoundingClientRect().top > 600).map(e => e.textContent.trim()))"}, 15).get("value") or "[]")
    except Exception: sides = None  # unknown, not "no trade": a failed read must not fire a fake PAID/STOPPED OUT pop-up
    return {"equity": a.get("equity"), "balance": a.get("balance"), "positions": sides}
# THE WIDGET (Alex 23 Nov: "an extra widget PnL for each trading thing that I'm gonna be able to see on the white space of the
# TV"): a big box drawn into the empty top-left of the TradingView chart and of the Kraken page, updated by this feeder every
# 20 s through the line (no fetch from the page, so the sites' own security rules cannot block it).
WIDGET = r"""((d) => { let w = document.getElementById('sc-pnl');
 if (!w) { w = document.createElement('div'); w.id = 'sc-pnl'; document.body.appendChild(w);
  w.style.cssText = 'position:fixed;left:%(left)s;top:%(top)s;z-index:2147483000;pointer-events:none;font:800 34px -apple-system,BlinkMacSystemFont,Inter,sans-serif;padding:18px 26px;border-radius:22px;background:rgba(10,10,18,.88);color:#f4f3ff;box-shadow:0 10px 40px rgba(0,0,0,.35);min-width:360px'; }
 const f = (n) => n == null ? '—' : (n < 0 ? '−' : '+') + '$' + Math.abs(n).toLocaleString('en-US', {maximumFractionDigits: 0});
 const c = (n) => n == null ? '#f4f3ff' : n >= 0 ? '#2ee07a' : '#ff4d5e';
 const lg = [...document.images].find(i => /s3-symbol-logo|icons-uni/.test(i.src) && i.getBoundingClientRect().top < 200);
 let nm = ''; try { nm = TradingViewApi.activeChart().symbol().split(':').pop(); } catch (e) { const q = location.pathname.split('/'); nm = (/hyperliquid/.test(location.host) ? (q[2] || 'HYPERLIQUID') : q.pop()).toUpperCase(); }
 if (/hyperliquid/.test(location.host) && !%(tag)s) nm = 'HYPERLIQUID';  // a coin name with no trade open read as a position (Alex 23 Nov)
 nm = nm.replace(/^NAS100USD$/, 'NASDAQ 100').replace(/-USD$|USDT?$/, '');
 const hd = `<div style="display:flex;align-items:center;gap:16px;margin-bottom:6px">${lg ? `<img src="${lg.src}" style="width:58px;height:58px;border-radius:50%%;background:#fff">` : ''}<span style="font-size:46px;letter-spacing:.02em">${nm}</span>${%(tag)s ? `<span style="font:800 20px Inter,sans-serif;padding:6px 14px;border-radius:12px;background:${/SHORT/.test(%(tag)s) ? '#ff4d5e' : '#2ee07a'};color:#0a0a12">${%(tag)s}</span>` : ''}</div>`;
 // countdown to the next 15m candle close = when the bots decide; ticks every second on its own (Alex: "prepare the visuals")
 if (!window.__scTick) window.__scTick = setInterval(() => { const e = document.getElementById('sc-cd'); if (!e) return; const s = 900 - Math.floor(Date.now() / 1000) %% 900;
   e.textContent = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s %% 60).padStart(2, '0'); e.style.color = s <= 10 ? '#ffd23f' : '#f4f3ff'; e.style.transform = s <= 10 ? 'scale(1.15)' : 'none'; }, 250);
 const cd = `<div style="display:flex;align-items:center;gap:12px;margin-top:10px"><span style="font:700 14px Inter,sans-serif;letter-spacing:.14em;color:#2ee07a">NEXT CHECK</span><span id="sc-cd" style="font:900 30px Inter,sans-serif;transition:transform .2s">--:--</span></div>`;
 w.innerHTML = hd + `<div style="display:%(disp)s;gap:44px;align-items:flex-end">` + d.map(r => `<div><div style="font:700 14px -apple-system,Inter,sans-serif;letter-spacing:.14em;color:#2ee07a;margin-top:6px">${r[0]}</div><div style="font-size:${r[3]||52}px;color:${c(r[2])}">${r[1]}</div></div>`).join('') + '</div>' + cd;
 return 'ok'; })(%(rows)s)"""
# THE MONEY POP-UP (Alex 23 Nov: "the profit money should be a pop up on the chart like GTA, crazy good"): when a trade opens
# or closes, a huge number rises over the chart and fades: green +$ for a win, red -$ for a loss, white for an opened trade.
POPUP = r"""((t, col, sub) => {
 // a full-width dark band across the screen, the number counting up in heavy slanted gold/red letters with a black outline,
 // a cash "ka-ching" made in the browser, then it slides away (Alex 23 Nov: "more like GTA")
 const amt = parseFloat(String(t).replace(/[^0-9.]/g, '')) || 0, money = /\$/.test(t), sign = t.trim()[0];
 if (!document.getElementById('sc-pop-css')) { const st = document.createElement('style'); st.id = 'sc-pop-css';
  st.textContent = '@keyframes scband{0%{opacity:0;transform:translateY(-50%) scaleY(0)}8%{opacity:1;transform:translateY(-50%) scaleY(1)}85%{opacity:1}100%{opacity:0;transform:translateY(-50%) scaleY(1)}}@keyframes scin{0%{transform:scale(2.4);opacity:0}14%{transform:scale(1);opacity:1}100%{transform:scale(1.04)}}';
  document.head.appendChild(st); }
 const band = document.createElement('div'); band.style.cssText = 'position:fixed;left:0;right:0;top:42%;z-index:2147483001;pointer-events:none;text-align:center;padding:26px 0 30px;background:linear-gradient(90deg,rgba(0,0,0,0),rgba(0,0,0,.82) 18%,rgba(0,0,0,.82) 82%,rgba(0,0,0,0));animation:scband 5.2s ease-out forwards';
 const big = document.createElement('div'); big.style.cssText = 'font:400 170px Pricedown,Impact,"Arial Black",sans-serif;letter-spacing:.03em;color:' + col + ';-webkit-text-stroke:4px #000;text-shadow:6px 6px 0 #000;animation:scin .9s cubic-bezier(.2,1.6,.4,1) forwards';
 const small = document.createElement('div'); small.style.cssText = 'font:400 64px Pricedown,Impact,"Arial Black",sans-serif;letter-spacing:.06em;color:#fff;-webkit-text-stroke:2px #000;text-shadow:4px 4px 0 #000;margin-top:4px'; small.textContent = sub || '';
 band.appendChild(big); band.appendChild(small); document.body.appendChild(band);
 if (money) { const t0 = performance.now(); const tick = (n) => { const k = Math.min(1, (n - t0) / 1100); big.textContent = sign + '$' + (amt * k).toFixed(2); if (k < 1) requestAnimationFrame(tick); }; requestAnimationFrame(tick); } else big.textContent = t;
 try { const a = new (window.AudioContext || window.webkitAudioContext)(); const beep = (f, at, d) => { const o = a.createOscillator(), g = a.createGain(); o.type = 'square'; o.frequency.value = f; g.gain.setValueAtTime(.08, a.currentTime + at); g.gain.exponentialRampToValueAtTime(.001, a.currentTime + at + d); o.connect(g); g.connect(a.destination); o.start(a.currentTime + at); o.stop(a.currentTime + at + d); };
  if (sign === '-' || sign === '−') { beep(330, 0, .25); beep(220, .22, .5); } else { beep(988, 0, .09); beep(1319, .09, .35); beep(1568, .3, .45); } } catch (e) {}
 setTimeout(() => band.remove(), 5300); return 'pop'; })(__ARGS__)"""
# Pricedown (Typodermic, free font, the classic game-money look Alex asked for). Kept local in fonts/ (not committed) and handed
# to the page once as raw bytes, so the sites' font rules cannot block it.
FONTB64 = None
def font(host):
    global FONTB64
    try:
        if line({"type": "eval", "host": host, "js": "!!window.__scFont"}, 10).get("value"): return
        if FONTB64 is None:
            import base64, os
            f = os.path.join(os.path.dirname(os.path.abspath(globals().get("__file__", "/home/user/sculps-store/tools/supercomputer/pnlfeed.py"))), "fonts", "pricedown.otf")
            if not os.path.exists(f):  # rebuild after a fresh clone: the zip from dafont holds "Pricedown Bl.otf"
                import io, zipfile; z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen("https://dl.dafont.com/dl/?f=pricedown", timeout=30).read()))
                os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "wb").write(z.read([n for n in z.namelist() if n.lower().endswith(".otf")][0]))
            FONTB64 = base64.b64encode(open(f, "rb").read()).decode()
        line({"type": "eval", "host": host, "js": "(async()=>{const b=Uint8Array.from(atob('" + FONTB64 + "'),c=>c.charCodeAt(0));const ff=new FontFace('Pricedown',b.buffer);await ff.load();document.fonts.add(ff);window.__scFont=1;return 1})()"}, 20)
    except Exception as e: print("font", e, flush=True)
def popup(host, text, color, sub=""):
    font(host)
    try: return line({"type": "front", "host": host}, 10) and line({"type": "eval", "host": host, "js": POPUP.replace("__ARGS__", ", ".join(json.dumps(x) for x in (text, color, sub)))}, 10).get("value")
    except Exception as e: return str(e)
def banner(host):  # TRADING TIME banner (Alex 24 Nov: "do a timer for when we trade, make it obvious"); ticks by itself, reinjected after a reload
    try:
        if line({"type": "eval", "host": host, "js": "!!(window.__scTime&&document.getElementById('sc-time'))"}, 10).get("value"): return
        font(host)
        import schedule as _sch, os as _os
        js = open(_os.path.join(_os.path.dirname(_os.path.abspath(globals().get("__file__", "/home/user/sculps-store/tools/supercomputer/pnlfeed.py"))), "banner.js")).read()
        js = js.replace("__WIN__", json.dumps(_sch.WINDOWS)).replace("__NQ__", json.dumps(list(_sch.NQ)))
        line({"type": "eval", "host": host, "js": js}, 10)
    except Exception as e: print("banner", e, flush=True)
OPEN = {}  # venue -> (positions, equity when the trade opened)
def watch(venue, host, pos, eq):
    if eq is None or pos is None: return  # a missed read is not a trade opening or closing
    was = OPEN.get(venue)
    if pos and not (was and was[0]):
        OPEN[venue] = (pos, eq); open("/tmp/screen-hold", "w").close()  # hold the rotator first, so it cannot move off the tab mid pop-up
        popup(host, (pos[0] if isinstance(pos[0], str) else str(pos[0])).upper(), "#ffffff", "TRADE ON")
    elif not pos and was and was[0]:
        d = round(eq - was[1], 2); OPEN[venue] = ([], eq); open("/tmp/screen-hold", "w").close()
        popup(host, ("+" if d >= 0 else "−") + f"${abs(d):,.2f}", "#5fd35f" if d >= 0 else "#ff4d5e", "PAID" if d >= 0 else "STOPPED OUT")
    elif not was: OPEN[venue] = (pos, eq)
def widget(host, rows, left="90px", top="120px", disp="block", tag=""):
    js = WIDGET % {"disp": disp, "tag": json.dumps(tag), "left": json.dumps(left)[1:-1], "top": json.dumps(top)[1:-1], "rows": json.dumps(rows)}
    try: return line({"type": "eval", "host": host, "js": js}, 15).get("value")
    except Exception as e: return str(e)
def tag(pos):  # "LONG" / "SHORT" chip next to the name while a trade is open
    if not pos: return ""
    x = json.dumps(pos[0]).upper()
    return "SHORT" if ("SHORT" in x or "SELL" in x or "-" in x.split("SIZE")[-1][:6]) else "LONG"
def money(n): return "—" if n is None else ("−" if n < 0 else "+") + "$" + f"{abs(n):,.2f}"
HLADDR = "0x654A6C36ac8f61057b8bC0f8cf1508210F9F259a"  # Alex's new Hyperliquid (Windows), 23 Nov
HLSTART = 55.33  # its value in dollars when it was handed over (0.7699 SOL); P&L counts from here
def hlpost(t):
    r = urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=json.dumps({"type": t, "user": HLADDR}).encode(), headers={"content-type": "application/json"}), timeout=15)
    return json.load(r)
def hl():  # straight from Hyperliquid's API: perps account + spot coins at live prices
    c = hlpost("clearinghouseState"); sp = hlpost("spotClearinghouseState")
    mids = json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=b'{"type":"allMids"}', headers={"content-type": "application/json"}), timeout=15))
    alias = {"USOL": "SOL", "UBTC": "BTC", "UETH": "ETH"}
    spot = sum(float(b["total"]) * (1.0 if b["coin"] in ("USDC", "USDT0", "USDH") else float(mids.get(alias.get(b["coin"], b["coin"]), 0))) for b in sp.get("balances", []))
    pos = [p["position"] for p in c.get("assetPositions", []) if float(p["position"]["szi"])]
    upnl = sum(float(p["unrealizedPnl"]) for p in pos)
    return {"equity": round(spot + (float(c["marginSummary"]["accountValue"]) if not any(b["coin"] == "USDC" for b in sp.get("balances", [])) else 0) , 2), "unrealized": round(upnl, 2) if pos else None,
            "positions": [("SHORT " if float(p["szi"]) < 0 else "LONG ") + p["coin"] for p in pos]}
KSTART = 4984.84  # Kraken equity when the TV screen started (23 Nov 2026); P&L counts from here
while True:
    out = {}
    try: out["tv"] = tv()
    except Exception as e: print("tv", e, flush=True)
    try: out["kraken"] = kr()
    except Exception as e: print("kraken", e, flush=True)
    try: urllib.request.urlopen(urllib.request.Request("https://daytrader.gardenbuddystore.workers.dev/pnl", data=json.dumps(out).encode(), headers={"content-type": "application/json", "user-agent": "pnlfeed"}), timeout=15)
    except Exception as e: print("post", e, flush=True)
    try: out["hl"] = hl()
    except Exception as e: print("hl", e, flush=True)
    t, k = out.get("tv") or {}, out.get("kraken") or {}
    tvp = (t["equity"] - 100000) if t.get("equity") is not None else None
    # Alex 23 Nov: "I just want to see my real P&L ... the P&L running when you make a trade". So: total P&L since the start,
    # and while a trade is open, that trade's running P&L. No equity, no death line, no goal on the TV.
    keq, kbal = k.get("equity"), k.get("balance")
    kpnl = round(keq - KSTART, 2) if keq else None
    kopen = round(keq - kbal, 2) if (keq and kbal and k.get("positions")) else None
    rows_tv = [["P&L", money(tvp), tvp, 64]] + ([["TRADE RUNNING", money(t.get("unrealized")), t.get("unrealized"), 44]] if t.get("positions") else [])
    rows_kr = [["P&L", money(kpnl), kpnl, 64]] + ([["TRADE RUNNING", money(kopen), kopen, 44]] if kopen is not None else [])
    # TradingView's sale/Copilot pop-ups cover the chart on the TV (Alex 23 Nov: "close this Black Friday shit, don't make me
    # stand up"): every 20 s press their close button
    POP = "(()=>{let n=0;for(const re of [/Sale ends in/,/Get AI Copilot/,/% off/]){const els=[...document.querySelectorAll('body *')].filter(e=>!e.closest('#sc-pnl')&&re.test(e.innerText||'')&&e.getBoundingClientRect().width>200);if(!els.length)continue;let t=els[els.length-1];while(t.parentElement&&t.parentElement!==document.body){const st=getComputedStyle(t.parentElement);if(st.position==='fixed'){t=t.parentElement;break}t=t.parentElement}const x=t.querySelector('[class*=close],[aria-label*=lose]');if(x){x.click();n++}}return n})()"
    # line() raises on any agent HTTP hiccup and this block sat outside every try, so one failed call ended the whole feeder
    L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX)
    try: line({"type": "eval", "host": "www.tradingview.com", "js": POP}, 10); r1 = widget("www.tradingview.com", rows_tv, "80px", "150px", tag=tag(t.get("positions")))  # over the volume bars, bottom-left: the zoomed candles stay clear
    except Exception as e: print("popups", e, flush=True)
    finally: L.close()  # release the TradingView lock (a missing close here froze this feeder and nq15 on 23 Nov)
    watch("kraken", "pro.kraken.com", k.get("positions"), keq)
    r2 = widget("pro.kraken.com", rows_kr, "420px", "660px", "flex", tag(k.get("positions")))  # the empty positions area under the chart, not on the candles
    h = out.get("hl") or {}
    if h.get("equity") is not None:
        hp = round(h["equity"] - HLSTART, 2)
        why = None
        if h.get("positions"):
            try: why = json.load(open("/tmp/hl-trade.json")).get("why")
            except Exception: why = None
        rows_hl = [["BALANCE", f"${h['equity']:,.2f}", None, 64], ["P&L", money(hp), hp, 40]] + ([["TRADE RUNNING", money(h["unrealized"]), h["unrealized"], 40]] if h.get("unrealized") is not None else []) + ([["WHY", why, None, 20]] if why else [])
        watch("hl", "app.hyperliquid.xyz", h.get("positions"), h["equity"])
        widget("app.hyperliquid.xyz", rows_hl, "420px", "560px", "flex", tag(h.get("positions")))
    for _h in ("www.tradingview.com", "pro.kraken.com", "app.hyperliquid.xyz"): banner(_h)
    print(time.strftime("%H:%M:%S"), json.dumps(out)[:200], flush=True); time.sleep(20)

