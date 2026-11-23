# ΑΠΟΛΛΩΝ
# One Hyperliquid trade through the cursor line, every step checked (Alex 23 Nov: "always check if your trade goes through").
#   python3 hltrade.py <COIN> <long|short> <size in coins> <tp> <sl> [--dry]
# Steps: market page -> side -> Market -> Size -> TP/SL -> Place Order -> confirm -> READ BACK the position and the TP/SL orders.
# --dry stops right before Place Order and prints what the ticket shows.
import json, re, sys, time, urllib.request
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line as _line
H = "app.hyperliquid.xyz"; COIN, SIDE, SIZE, TP, SL = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]; DRY = "--dry" in sys.argv
def line(c, w=20): return _line({"host": H, **c}, w)
def body(): return line({"type": "read", "selector": "body", "max": 8000}).get("text", "")
def position(t=None):
    # The ticket's "Current Position" as a signed float (None when the page does not show it). innerText puts newlines/tabs/nbsp
    # between the label and the number, so any whitespace (or a " | ") is allowed; commas are thousands separators.
    t = body() if t is None else t
    m = re.search(r"Current Position[\s|]*(-?[0-9][0-9,]*(?:\.[0-9]+)?)", t)
    return float(m.group(1).replace(",", "")) if m else None
def filled(before, after, size):
    # FILLED only when the position moved by at least half the ordered size (either sign: a short may read as -size), so an old
    # position, a missing panel, or "10.00000 SOL" can never be mistaken for a fill or a non-fill.
    if before is None or after is None: return False
    return abs(after - before) >= abs(float(size)) * 0.5
def must(r, what):
    if r.get("error"): sys.exit(f"STOPPED at {what}: {r['error']}")
    return r
if not DRY: open("/tmp/screen-hold", "w").close(); line({"type": "front"})  # the TV rotator holds on this tab
line({"type": "go", "url": f"/trade/{COIN}"}); time.sleep(10); line({"type": "clear"})
must(line({"type": "click", "text": "Buy / Long" if SIDE == "long" else "Sell / Short"}), "side")
mk = [e for e in line({"type": "query", "selector": "div,span,button", "max": 3000}).get("els", []) if (e.get("text") or "").strip() == "Market" and (e.get("rect") or [0])[0] > 1100]
if mk: x, y, w, h = mk[0]["rect"]; line({"type": "click", "point": [x + w // 2, y + h // 2], "expect": "Market"})
time.sleep(0.6)
# --lev N: set this coin's leverage first (Alex 23 Nov: "go 70 percent, full leverage"). The leverage button sits under an
# overlay at the top right, so it is clicked in the page itself; the dialog's own input gets an id, then Confirm, then read back.
LEV = sys.argv[sys.argv.index("--lev") + 1] if "--lev" in sys.argv else None
if LEV:
    def levnow(): return line({"type": "eval", "js": "(()=>{const b=[...document.querySelectorAll('button')].find(b=>b.offsetParent&&/^\\d+x$/.test(b.innerText.trim())&&b.getBoundingClientRect().x>1500);return b?b.innerText.trim():null})()"}).get("value")
    if levnow() != f"{LEV}x" and DRY: print("DRY: leverage is", levnow(), "would set", f"{LEV}x")  # a dry run never changes the account
    elif levnow() != f"{LEV}x":
        line({"type": "eval", "js": "[...document.querySelectorAll('button')].find(b=>b.offsetParent&&/^\\d+x$/.test(b.innerText.trim())&&b.getBoundingClientRect().x>1500).click()"}); time.sleep(1.2)
        line({"type": "eval", "js": "(()=>{const i=[...document.querySelectorAll('input')].find(x=>{if(!x.offsetParent)return false;let p=x;for(let k=0;k<8&&p;k++){p=p.parentElement;if(p&&/Adjust Leverage/.test(p.innerText))return true}return false});if(i)i.id='sc-lev';return !!i})()"})
        must(line({"type": "fill", "selector": "#sc-lev", "value": LEV}), "leverage"); time.sleep(0.5)
        line({"type": "eval", "js": "(()=>{const i=document.getElementById('sc-lev');let p=i;for(let k=0;k<10&&p;k++){p=p.parentElement;const b=p&&[...p.querySelectorAll('button')].find(b=>/^Confirm$/.test(b.innerText.trim()));if(b){b.click();return true}}return false})()"}); time.sleep(2.5)
        if levnow() != f"{LEV}x": sys.exit(f"STOPPED at leverage: page shows {levnow()}, wanted {LEV}x")
    print("leverage", levnow())
# the page's first <input> is a hidden one at 0,0 (seen 23 Nov on the SOL sale), so the size goes in by its "Size" label
# "Size" is also a column header, so the order ticket's size box (the first visible text input on the right side) gets an id first
line({"type": "eval", "js": "(()=>{const i=[...document.querySelectorAll('input')].filter(x=>x.offsetParent&&x.type!=='checkbox'&&x.getBoundingClientRect().x>1300&&x.getBoundingClientRect().width>100)[0];if(i)i.id='sc-size';return !!i})()"})
must(line({"type": "fill", "selector": "#sc-size", "value": SIZE}), "size")
# TP/SL boxes only exist after the "Take Profit / Stop Loss" checkbox is ticked
if "TP Price" not in body(): must(line({"type": "click", "text": "Take Profit / Stop Loss"}), "tp/sl checkbox"); time.sleep(0.8)
must(line({"type": "fill", "label": "TP Price", "value": TP}), "take profit")
must(line({"type": "fill", "label": "SL Price", "value": SL}), "stop loss")
before = position(); print("position before:", before)
t = body(); i = t.find("Available to Trade"); ticket = t[i:i + 520].replace("\n", " | ")
print("ticket:", ticket[:520])
if DRY: print("DRY: stopped before Place Order"); sys.exit(0)
if before is None: sys.exit("STOPPED before Place Order: no Current Position on the ticket, the fill could not be checked")
must(line({"type": "click", "text": "Place Order"}), "place"); time.sleep(1.5)
time.sleep(1); t0 = body()
if "Confirm Order" in t0:  # the confirm card's action button reads Buy/Long or Sell/Short; the first modal button is the X, never click by position
    js = ("JSON.stringify((()=>{const h=[...document.querySelectorAll('div')].filter(d=>d.offsetParent&&/^Confirm Order/.test(d.innerText.trim())).pop();"
          "let m=h;while(m&&!m.querySelector('button'))m=m.parentElement;const b=m&&[...m.querySelectorAll('button')].find(x=>/buy|long|sell|short/i.test(x.innerText));"
          "if(!b)return null;const r=b.getBoundingClientRect();return [b.innerText.trim(),r.x+r.width*0.85,r.y+r.height/2]})())")
    cb = json.loads(line({"type": "eval", "js": js}).get("value") or "null")
    if not cb: sys.exit("STOPPED at confirm: no Buy/Sell button on the Confirm Order card")
    print("confirm button:", cb[0]); must(line({"type": "click", "point": [int(cb[1]), int(cb[2])]}), "confirm")
time.sleep(4)
t = body(); after = position(t)
m = re.search(r"Open Orders \((\d+)\)", t)
print("after:", "position", before, "->", after, "| open orders:", m.group(1) if m else 0)
if after is None: print("NOT CONFIRMED: no Current Position on the page"); sys.exit(2)
print("FILLED" if filled(before, after, SIZE) else "NOT FILLED"); sys.exit(0 if filled(before, after, SIZE) else 1)
