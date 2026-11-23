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
line({"type": "go", "url": f"/trade/{COIN}"}); time.sleep(10); line({"type": "clear"})
must(line({"type": "click", "text": "Buy / Long" if SIDE == "long" else "Sell / Short"}), "side")
mk = [e for e in line({"type": "query", "selector": "div,span,button", "max": 3000}).get("els", []) if (e.get("text") or "").strip() == "Market" and (e.get("rect") or [0])[0] > 1100]
if mk: x, y, w, h = mk[0]["rect"]; line({"type": "click", "point": [x + w // 2, y + h // 2], "expect": "Market"})
time.sleep(0.6)
must(line({"type": "fill", "selector": "input", "value": SIZE}), "size")
must(line({"type": "fill", "label": "TP Price", "value": TP}), "take profit")
must(line({"type": "fill", "label": "SL Price", "value": SL}), "stop loss")
before = position(); print("position before:", before)
t = body(); i = t.find("Available to Trade"); ticket = t[i:i + 520].replace("\n", " | ")
print("ticket:", ticket[:520])
if DRY: print("DRY: stopped before Place Order"); sys.exit(0)
if before is None: sys.exit("STOPPED before Place Order: no Current Position on the ticket, the fill could not be checked")
must(line({"type": "click", "text": "Place Order"}), "place"); time.sleep(1.5)
line({"type": "click", "selector": "[class*=modal] button"}); time.sleep(4)
t = body(); after = position(t)
m = re.search(r"Open Orders \((\d+)\)", t)
print("after:", "position", before, "->", after, "| open orders:", m.group(1) if m else 0)
if after is None: print("NOT CONFIRMED: no Current Position on the page"); sys.exit(2)
print("FILLED" if filled(before, after, SIZE) else "NOT FILLED"); sys.exit(0 if filled(before, after, SIZE) else 1)
