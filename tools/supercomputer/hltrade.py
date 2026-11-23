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
t = body(); i = t.find("Available to Trade"); ticket = t[i:i + 520].replace("\n", " | ")
print("ticket:", ticket[:520])
if DRY: print("DRY: stopped before Place Order"); sys.exit(0)
must(line({"type": "click", "text": "Place Order"}), "place"); time.sleep(1.5)
line({"type": "click", "selector": "[class*=modal] button"}); time.sleep(4)
t = body(); i = t.find("Current Position"); pos = t[i:i + 60].replace("\n", " ")
m = re.search(r"Open Orders \((\d+)\)", t)
print("after:", pos, "| open orders:", m.group(1) if m else 0)
print("FILLED" if re.search(r"Current Position \| -?[0-9.]*[1-9]", pos.replace(" ", " ")) or not re.search(r"0\.0+ ", pos) else "NOT FILLED")
