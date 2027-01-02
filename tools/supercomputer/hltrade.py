# ΑΠΟΛΛΩΝ
# Hyperliquid through the cursor (Alex, 24 Nov 2026: "you're gonna do it with a cursor, not with API"). The page is driven
# through the agent line; nothing here signs or calls an order endpoint. What happened is READ BACK from Hyperliquid's public
# info API (clearinghouseState, frontendOpenOrders, orderStatus), never assumed: a line timeout is never success.
#   python3 hltrade.py <COIN> <long|short> <size> <tp> <sl> [--limit <px> | --post-only] [--lev N] [--dry]
#     --limit <px>   limit order at px; --post-only: limit at the best bid (long) / ask (short), time in force ALO
#     --dry          fills the ticket and stops before Place Order (on a local test line it presses, see x/core.local_line)
# As a module (X uses it): HLPage(host).ticket(...), .submit(), .cancel_all(coin), .close(coin); readback(...) below.
import json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "x")); sys.path.insert(0, HERE)
import core
from core import CursorError

def info(body):
    sys.path.insert(0, os.path.join(HERE, "x")); import marketdata
    return marketdata.info(body)

class HLPage:
    """The Hyperliquid trade page, by the words Alex sees. Selectors proven on his real page on 23 Nov (market orders): the
    side buttons "Buy / Long" / "Sell / Short", the "Market" tab right of x=1100, the size box (first wide text input right of
    x=1300), "Take Profit / Stop Loss", "TP Price" / "SL Price", "Place Order", the "Confirm Order" card.
    NOT yet seen on his page (24 Nov, built from the same words; the first live run is `x/run.py --probe`): the "Limit" tab,
    the price box, the time-in-force chooser (GTC -> ALO), the "Cancel" button of an open order, the "Market" close of a
    position row and its confirm."""
    def __init__(s, host=None, out=print):
        s.host = host or os.environ.get("X_HL_HOST") or "app.hyperliquid.xyz"; s.out = out
    def cmd(s, c, wait=20): return core.line({"host": s.host, **c}, wait)
    def do(s, c, what, wait=20):
        r = s.cmd(c, wait)
        if os.environ.get("X_DEBUG"): print("HL", what, json.dumps(c)[:160], "->", json.dumps({k: v for k, v in r.items() if k not in ("controls", "jpeg")})[:300], file=sys.stderr, flush=True)
        return core.must(r, what)
    def body(s): return s.do({"type": "read", "selector": "body", "max": 12000}, "read the page").get("text", "")
    def js(s, code, what): return s.do({"type": "eval", "js": code}, what).get("value")
    def goto(s, coin):
        p = s.cmd({"type": "ping"}, 10)
        if p.get("url", "").startswith(f"/trade/{coin}"): return
        s.do({"type": "go", "url": f"/trade/{coin}"}, "open the market")
        for _ in range(40):
            time.sleep(0.5); p = s.cmd({"type": "ping"}, 5)
            if p.get("url", "").startswith(f"/trade/{coin}") and "Place Order" in s.body(): break
        else: raise CursorError(f"the {coin} trade page did not load")
        s.cmd({"type": "clear"})
    def tab(s, word):
        els = s.do({"type": "query", "selector": "div,span,button", "max": 3000}, "find the order tabs").get("els", [])
        mk = [e for e in els if (e.get("text") or "").strip() == word and (e.get("rect") or [0])[0] > 1100]
        if not mk: raise CursorError(f'no "{word}" tab on the order ticket')
        x, y, w, h = mk[0]["rect"]; s.do({"type": "click", "point": [x + w // 2, y + h // 2], "expect": word}, f"{word} tab"); time.sleep(0.5)
    def leverage(s, lev):
        # the Adjust Leverage box: the input of the SMALLEST visible element that says 'Adjust Leverage' (a fixed dialog has no offsetParent,
        # and an ancestor walk from any input reaches <body>, which also 'contains' the words: the sim typed 5 into the ticket, 24 Nov 2026)
        now = s.js("(()=>{const b=[...document.querySelectorAll('button')].find(b=>b.offsetParent&&/^\\d+x$/.test(b.innerText.trim())&&b.getBoundingClientRect().x>1500);return b?b.innerText.trim():null})()", "read leverage")
        if now == f"{lev}x": return now
        s.js("[...document.querySelectorAll('button')].find(b=>b.offsetParent&&/^\\d+x$/.test(b.innerText.trim())&&b.getBoundingClientRect().x>1500).click()", "open leverage"); time.sleep(1.2)
        s.js("(()=>{document.querySelectorAll('#sc-lev').forEach(e=>e.removeAttribute('id'));const t=[...document.querySelectorAll('body *')].filter(e=>e.getClientRects().length&&/Adjust Leverage/.test(e.innerText||'')).sort((a,b)=>(a.innerText||'').length-(b.innerText||'').length)[0];let p=t;while(p&&!p.querySelector('input'))p=p.parentElement;const i=p&&[...p.querySelectorAll('input')].find(x=>x.getClientRects().length&&!/^(checkbox|range|radio|hidden)$/.test(x.type));if(i)i.id='sc-lev';return !!i})()", "find leverage box")
        s.do({"type": "fill", "selector": "#sc-lev", "value": str(lev)}, "leverage"); time.sleep(0.5)
        s.js("(()=>{const i=document.getElementById('sc-lev');let p=i;for(let k=0;k<10&&p;k++){p=p.parentElement;const b=p&&[...p.querySelectorAll('button')].find(b=>/^Confirm$/.test(b.innerText.trim()));if(b){b.click();return true}}return false})()", "confirm leverage"); time.sleep(2)
        got = s.js("(()=>{const b=[...document.querySelectorAll('button')].find(b=>b.offsetParent&&/^\\d+x$/.test(b.innerText.trim())&&b.getBoundingClientRect().x>1500);return b?b.innerText.trim():null})()", "read leverage")
        if got != f"{lev}x": raise CursorError(f"leverage: page shows {got}, wanted {lev}x")
        return got
    # inputs of the ticket are tagged by the words of their own box (Price / Size), never by position alone
    TAG = ("(()=>{const ins=[...document.querySelectorAll('input')].filter(x=>x.offsetParent&&x.type!=='checkbox'&&x.getBoundingClientRect().x>1300&&x.getBoundingClientRect().width>100);"
           "const own=(i)=>{let p=i.parentElement;for(let k=0;k<4&&p;k++){if(p.querySelectorAll('input').length===1&&p.innerText.trim())return p.innerText.trim();p=p.parentElement}return (i.placeholder||'')};"
           "const r={};for(const i of ins){const t=own(i)+' '+(i.placeholder||'');if(/^\\s*Price|Price \\(/.test(t)&&!r.price){i.id='sc-price';r.price=1}else if(/Size/.test(t)&&!r.size){i.id='sc-size';r.size=1}}"
           "if(!r.size&&ins.length){const i=ins[r.price?1:0];if(i){i.id='sc-size';r.size=1}}return JSON.stringify(r)})()")
    def ticket(s, coin, side, size, tp, sl, kind="market", price=None, lev=None):
        s.goto(coin)
        s.do({"type": "click", "text": "Buy / Long" if side == "long" else "Sell / Short"}, "side")
        if lev: s.leverage(lev)
        s.tab("Limit" if kind == "limit" else "Market")
        tags = json.loads(s.js(s.TAG, "find the ticket boxes") or "{}")
        if kind == "limit":
            if not tags.get("price"): raise CursorError("no Price box on the Limit ticket")
            s.do({"type": "fill", "selector": "#sc-price", "value": str(price)}, "limit price")
            # time in force: the chooser shows GTC; post-only is ALO (Add Liquidity Only). Refuse if it is not there.
            t = s.body()
            if "ALO" not in t.split("Place Order")[0][-600:]:
                s.do({"type": "click", "text": "GTC"}, "time in force chooser (GTC)"); time.sleep(0.4)
                s.do({"type": "click", "text": "ALO"}, "post only (ALO)"); time.sleep(0.4)
        if not tags.get("size"): raise CursorError("no Size box on the ticket")
        if s.js(s.RO, "read Reduce Only") == "on": s.do({"type": "click", "text": "Reduce Only"}, "reduce only off (an entry is never reduce-only)"); time.sleep(0.4)
        s.do({"type": "fill", "selector": "#sc-size", "value": str(size)}, "size")
        if "TP Price" not in s.body(): s.do({"type": "click", "text": "Take Profit / Stop Loss"}, "tp/sl checkbox"); time.sleep(0.6)
        if tp is not None: s.do({"type": "fill", "label": "TP Price", "value": str(tp)}, "take profit")  # whale_copy: stop only on the ticket
        s.do({"type": "fill", "label": "SL Price", "value": str(sl)}, "stop loss")
        t = s.body(); i = t.find("Available to Trade")
        return t[i:i + 600].replace("\n", " | ") if i >= 0 else t[-600:]
    RO = ("(()=>{const l=[...document.querySelectorAll('label,span,div')].find(e=>e.getClientRects().length&&e.children.length===0&&e.innerText.trim()==='Reduce Only');if(!l)return 'none';"
          "let p=l;for(let k=0;k<4&&p;k++){const i=p.querySelector('input[type=checkbox]');if(i)return i.checked?'on':'off';const a=p.querySelector('[aria-checked]')||(p.hasAttribute&&p.hasAttribute('aria-checked')?p:null);"
          "if(a)return a.getAttribute('aria-checked')==='true'?'on':'off';p=p.parentElement}return 'unknown'})()")
    def reduce_limit(s, coin, side, size, px):
        """A reduce-only GTC LIMIT on the closing side (whale_copy's take profit legs). TO VERIFY on Alex's page (probe lists
        "Reduce Only"): the Reduce Only box, GTC chosen back after an ALO entry. Returns the page's message (None = accepted)."""
        s.goto(coin)
        s.do({"type": "click", "text": "Buy / Long" if side == "long" else "Sell / Short"}, "side")
        s.tab("Limit")
        tags = json.loads(s.js(s.TAG, "find the ticket boxes") or "{}")
        if not tags.get("price") or not tags.get("size"): raise CursorError("no Price/Size box on the Limit ticket")
        s.do({"type": "fill", "selector": "#sc-price", "value": str(px)}, "take profit price")
        seg = s.body().split("Place Order")[0][-600:]
        if "ALO" in seg and "GTC" not in seg:  # an earlier post-only entry left ALO chosen: a take profit rests as GTC
            s.do({"type": "click", "text": "ALO"}, "time in force chooser (ALO)"); time.sleep(0.4)
            s.do({"type": "click", "text": "GTC"}, "good till cancel (GTC)"); time.sleep(0.4)
        s.do({"type": "fill", "selector": "#sc-size", "value": str(size)}, "take profit size")
        if "TP Price" in s.body(): s.do({"type": "click", "text": "Take Profit / Stop Loss"}, "tp/sl off"); time.sleep(0.4)
        if s.js(s.RO, "read Reduce Only") != "on": s.do({"type": "click", "text": "Reduce Only"}, "reduce only"); time.sleep(0.4)
        ro = s.js(s.RO, "read Reduce Only")
        if ro == "off" or ro == "none": raise CursorError(f"Reduce Only is {ro} on the ticket: take profit not sent")
        return s.submit()
    def leaf(s, word, minx):
        """Click the innermost visible element reading exactly `word` right of x=minx (the ticket column): "Pro" is three nested
        divs on the real page (24 Nov), and "Stop Market" is also an order type in the Open Orders rows (left of the ticket)."""
        js = ("JSON.stringify([...document.querySelectorAll('div,span,button')].filter(e=>e.children.length===0&&e.getClientRects().length&&e.innerText&&e.innerText.trim()===%s"
              "&&e.getBoundingClientRect().x>%d).map(e=>{const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})[0]||null)") % (json.dumps(word), minx)
        pt = json.loads(s.js(js, f"find {word}") or "null")
        if not pt: raise CursorError(f'no "{word}" on the order ticket')
        s.do({"type": "click", "point": [int(pt[0]), int(pt[1])], "expect": word}, word)
    def stop_market(s, coin, side, size, trigger):
        """A reduce-only STOP MARKET (the CRT trail's stop): Pro -> Stop Market, "Trigger Price (USDC)", Size, Reduce Only, Place
        Order. Words read on Alex's real page 24 Nov 17:08 (read-only: the menu Scale / Stop Limit / Stop Market / Take Limit /
        Take Market / TWAP, the "Trigger Price (USDC)" box). Returns the page's message (None = accepted); read back by the caller."""
        s.goto(coin)
        s.do({"type": "click", "text": "Buy / Long" if side == "long" else "Sell / Short"}, "side")
        s.leaf("Pro", 1500); time.sleep(0.4)
        s.leaf("Stop Market", 1500); time.sleep(0.5)
        tags = json.loads(s.js(s.TAG, "find the ticket boxes") or "{}")
        if not tags.get("price") or not tags.get("size"): raise CursorError("no Trigger Price/Size box on the Stop Market ticket")
        s.do({"type": "fill", "selector": "#sc-price", "value": str(trigger)}, "trigger price")
        s.do({"type": "fill", "selector": "#sc-size", "value": str(size)}, "stop size")
        if "TP Price" in s.body().split("Place Order")[0][-800:]: s.do({"type": "click", "text": "Take Profit / Stop Loss"}, "tp/sl off"); time.sleep(0.4)
        if s.js(s.RO, "read Reduce Only") != "on": s.do({"type": "click", "text": "Reduce Only"}, "reduce only"); time.sleep(0.4)
        ro = s.js(s.RO, "read Reduce Only")
        if ro != "on": raise CursorError(f"Reduce Only is {ro} on the Stop Market ticket: stop not sent")
        return s.submit()
    def submit(s):
        """Place Order, then the Confirm Order card's own Buy/Sell button (never the X). Returns any message the page shows."""
        s.do({"type": "click", "text": "Place Order"}, "place"); time.sleep(1.5)
        t0 = s.body()
        if "Confirm Order" in t0:
            js = ("JSON.stringify((()=>{const h=[...document.querySelectorAll('div')].filter(d=>d.offsetParent&&/^Confirm Order/.test(d.innerText.trim())).pop();"
                  "let m=h;while(m&&!m.querySelector('button'))m=m.parentElement;const b=m&&[...m.querySelectorAll('button')].find(x=>/buy|long|sell|short/i.test(x.innerText));"
                  "if(!b)return null;const r=b.getBoundingClientRect();return [b.innerText.trim(),r.x+r.width*0.85,r.y+r.height/2]})())")
            cb = json.loads(s.js(js, "find the confirm button") or "null")
            if not cb: raise CursorError("no Buy/Sell button on the Confirm Order card")
            s.do({"type": "click", "point": [int(cb[1]), int(cb[2])]}, "confirm"); time.sleep(1.5)
        t = s.body()
        m = re.search(r"(Post only order would have immediately matched[^\n]*|Order must have minimum value[^\n]*|Insufficient margin[^\n]*|Order could not[^\n]*)", t)
        return m.group(1) if m else None
    def _row_button(s, coin, word, prices=None):
        """Centre of the leaf control reading exactly `word` in a VISIBLE table row that names `coin` (only the open tab's rows
        show) and, with `prices`, shows one of those prices (so only X's own order rows are ever touched)."""
        js = ("JSON.stringify((()=>{const P=%s;for(const r of document.querySelectorAll('tr,[role=row]')){if(!r.offsetParent||!r.innerText.split(/\\s+/).some(w=>%s.includes(w)))continue;"
              "if(P){const n=(r.innerText.match(/[0-9][0-9,]*(?:\\.[0-9]+)?/g)||[]).map(x=>+x.replace(/,/g,''));if(!P.some(p=>n.some(v=>Math.abs(v-p)<=Math.abs(p)*1e-6)))continue}"
              "const b=[...r.querySelectorAll('button,[role=button],a,div,span')].find(b=>b.children.length===0&&b.innerText.trim()===%s);"
              "if(b){const q=b.getBoundingClientRect();return [q.x+q.width/2,q.y+q.height/2]}}return null})())") % (json.dumps(prices), json.dumps(sorted({coin, coin.split(":")[-1]})), json.dumps(word))
        return json.loads(s.js(js, f"find {word} for {coin}") or "null")
    def cancel_all(s, coin, prices=None):
        """Open orders on this coin, ONLY those at `prices` when given (X's own): the Open Orders tab, the row's own Cancel.
        Checked after by the info API."""
        try: s.do({"type": "click", "text": "Open Orders", "allowRow": True}, "open orders tab")
        except CursorError:
            s.do({"type": "click", "selector": "[data-tab=orders]"}, "open orders tab")
        time.sleep(0.6); n = 0
        for _ in range(6):
            pt = s._row_button(coin, "Cancel", prices)
            if not pt: break
            s.do({"type": "click", "point": [int(pt[0]), int(pt[1])], "allowRow": True}, "cancel"); time.sleep(1.0); n += 1
        return n
    def close(s, coin):
        """The position row's own Market close and its confirm. Checked after by the info API."""
        try: s.do({"type": "click", "text": "Positions", "allowRow": True}, "positions tab")
        except CursorError: pass
        time.sleep(0.6)
        pt = s._row_button(coin, "Market")
        if not pt: raise CursorError(f"no Market close on the {coin} position row")
        s.do({"type": "click", "point": [int(pt[0]), int(pt[1])], "allowRow": True}, "market close"); time.sleep(1.0)
        # (a position:fixed dialog has no offsetParent: visibility is read from getClientRects, found by the simulation 24 Nov)
        if "Market Close" in s.body() or "Confirm" in s.body():
            js = ("JSON.stringify((()=>{const d=[...document.querySelectorAll('[role=dialog],[class*=modal]')].filter(x=>x.getClientRects().length).pop();if(!d)return null;"
                  "const b=[...d.querySelectorAll('button')].find(b=>/^(Market Close|Confirm|Close)$/i.test(b.innerText.trim()));if(!b)return null;const r=b.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})())")
            cb = json.loads(s.js(js, "find the close confirm") or "null")
            if cb: s.do({"type": "click", "point": [int(cb[0]), int(cb[1])], "allowRow": True}, "confirm close"); time.sleep(1.0)

# ---------------- read back, from Hyperliquid itself (public info API, read-only) ----------------
def dex_of(coin):
    """A HIP-3 market carries its dex in its name ("xyz:XYZ100"); its positions and orders are only listed with "dex": "xyz"."""
    return {"dex": coin.split(":")[0]} if coin and ":" in coin else {}
def position(addr, coin):
    for p in info({"type": "clearinghouseState", "user": addr, **dex_of(coin)}).get("assetPositions", []):
        if p["position"]["coin"] == coin: return float(p["position"]["szi"]), float(p["position"].get("entryPx") or 0)
    return 0.0, 0.0
def open_orders(addr, coin=None): return [o for o in info({"type": "frontendOpenOrders", "user": addr, **dex_of(coin)}) if coin is None or o["coin"] == coin]
def protections(addr, coin, side, entry):
    close_side = "A" if side == "long" else "B"; tp = []; sl = []
    for o in open_orders(addr, coin):
        if not o.get("reduceOnly") or o.get("side") != close_side: continue
        px = float(o.get("triggerPx") or 0) if o.get("isTrigger") else float(o["limitPx"])
        (tp if (px > entry) == (side == "long") else sl).append(dict(oid=o["oid"], px=px, sz=float(o["sz"])))
    return dict(tp=tp, sl=sl)
def entry_order(addr, coin, side, px, sz):
    want = "B" if side == "long" else "A"
    for o in open_orders(addr, coin):
        if o.get("reduceOnly") or o.get("isTrigger") or o.get("side") != want: continue
        if abs(float(o["limitPx"]) - float(px)) <= abs(float(px)) * 1e-6 and abs(float(o["origSz"] if "origSz" in o else o["sz"]) - float(sz)) <= float(sz) * 1e-6 + 1e-12: return o
    return None
def readback(addr, coin, side, sz, px, before, secs=15):
    """After Place Order: 'filled' (the position moved by at least half the size), 'resting' (our limit is on the book), or
    'none'. Polled for `secs`; 'none' is a failure, never success."""
    end = time.time() + secs
    while True:
        p, e = position(addr, coin)
        if abs(p - before) >= abs(float(sz)) * 0.5: return dict(state="filled", position=p, entry=e)
        if px is not None:
            o = entry_order(addr, coin, side, px, sz)
            if o: return dict(state="resting", oid=o["oid"], order=o, position=p)
        if time.time() > end: return dict(state="none", position=p)
        time.sleep(1.0)

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 5: sys.exit(__doc__ or "usage: hltrade.py COIN long|short size tp sl [--limit px|--post-only] [--lev N] [--dry]")
    COIN, SIDE, SIZE, TP, SL = a[:5]; DRY = "--dry" in a
    LEV = a[a.index("--lev") + 1] if "--lev" in a else None
    addr = core.settings()["accounts"]["hyperliquid"]["address"]
    kind, PX = "market", None
    if "--limit" in a: kind, PX = "limit", a[a.index("--limit") + 1]
    if "--post-only" in a:
        sys.path.insert(0, os.path.join(HERE, "x")); import marketdata
        bid, ask = marketdata.book(COIN); kind, PX = "limit", (bid if SIDE == "long" else ask)
    pg = HLPage()
    try:
        before, _ = position(addr, COIN); print("position before:", before)
        print("ticket:", pg.ticket(COIN, SIDE, SIZE, TP, SL, kind=kind, price=PX, lev=LEV))
        if DRY and not core.local_line(): print("DRY: stopped before Place Order"); sys.exit(0)
        msg = pg.submit()
        if msg: print("REFUSED BY THE PAGE:", msg); sys.exit(1)
        rb = readback(addr, COIN, SIDE, SIZE, PX, before)
        print("read back:", json.dumps(rb)[:400])
        if rb["state"] == "filled":
            pr = protections(addr, COIN, SIDE, rb["entry"]); print("TP/SL on the exchange:", pr)
            sys.exit(0 if pr["tp"] and pr["sl"] else 3)
        sys.exit(0 if rb["state"] == "resting" else 2)
    except CursorError as e: sys.exit(f"STOPPED: {e}")
