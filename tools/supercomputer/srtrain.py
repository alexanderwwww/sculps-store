# setuprush.com scalping trainer (Alex 24 Nov 01:45: "first setuprush.com and train on scalping"). It plays the game on the open
# setuprush tab with real touches (Chrome's own mouse events through the extension's debugger): when the game names a setup, it
# rides it the setup's way (hold = long, hold + slide down = short), cashes out on +profit or when the setup is wrong, and logs
# every round (setup name, side, seconds held, result). The game replays recorded candles and simulated fills: no money moves.
# What it learns (which named setups pay) goes to trading-why/setuprush-journal.jsonl and is checked against real data in edge-lab.
#   python3 srtrain.py [--rounds 50]
import json, os, re, sys, time
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line
H = "setuprush.com"; HERE = os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[sys.argv.index("--rounds") + 1]) if "--rounds" in sys.argv else 50
J = os.path.join(HERE, "..", "..", ".claude", "skills", "trading-why", "setuprush-journal.jsonl")
BEAR = re.compile(r"BEAR|DOUBLE TOP|HEAD & SHOULDERS(?!.*INVERSE)|EVENING|SHOOTING|DARK CLOUD|BLACK CROWS|RISING WEDGE|DOWNSIDE", re.I)
BULL = re.compile(r"BULL|DOUBLE BOTTOM|INVERSE|MORNING|HAMMER|PIERCING|WHITE SOLDIERS|FALLING WEDGE|UPSIDE", re.I)
def ev(t, x, y): return line({"type": "cdp", "host": H, "method": "Input.dispatchMouseEvent", "params": {"type": t, "x": x, "y": y, "button": "left", "clickCount": 1}}, 10)
def txt(): return (line({"type": "eval", "host": H, "js": "document.body.innerText.replace(/\\s+/g,' ').slice(0,260)"}, 10).get("value") or "")
def pnl(t):
    m = re.search(r"P&L\s*([+−-]?\$?[\d,.]+%?)", t); return m.group(1) if m else None
def setup(t):  # the game's own label, e.g. "BEARISH DOWNSIDE TASUKI GAP", shown after the timer
    m = re.search(r"PRO \d:\d\d \d+ (.+?) ORDER BOOK", t)
    s = m.group(1).strip() if m else ""
    return "" if re.search(r"WATCH FOR SETUPS|RELEASE|Space|Before it turns|ROUND|GAME OVER", s, re.I) else s
X, Y = 650, 500
done = 0
print(time.strftime("%H:%M"), "srtrain on", flush=True)
while done < N:
    open("/tmp/screen-hold", "w").close()  # keep the TV on the game while it trains
    t = txt()
    if "/play" not in (line({"type": "eval", "host": H, "js": "location.pathname"}, 10).get("value") or ""): line({"type": "go", "host": H, "url": "/play"}); time.sleep(8); continue
    s = setup(t)
    if not s: time.sleep(1.5); continue
    side = "short" if BEAR.search(s) else ("long" if BULL.search(s) else None)
    if not side: time.sleep(1.5); continue
    before = pnl(t); ev("mouseMoved", X, Y); ev("mousePressed", X, Y)
    if side == "short":
        for dy in (20, 40, 60, 80): ev("mouseMoved", X, Y + dy); time.sleep(0.05)
    t0 = time.time(); res = "time"
    while time.time() - t0 < 20:  # ride up to 20 s of game time, cash out early once in profit
        time.sleep(1.5); cur = txt()
        if re.search(r"\bWIN\b|\+\$[1-9]", cur): res = "win"; break
        if re.search(r"LOSS|−\$|-\$", cur) and time.time() - t0 > 6: res = "loss"; break
    ev("mouseReleased", X, Y + (80 if side == "short" else 0)); time.sleep(2)
    after = txt()
    rec = {"t": int(time.time()), "setup": s, "side": side, "held_s": round(time.time() - t0, 1), "result": res, "pnl_before": before, "pnl_after": pnl(after)}
    open(J, "a").write(json.dumps(rec) + "\n"); done += 1
    print(time.strftime("%H:%M:%S"), json.dumps(rec), flush=True)
    time.sleep(3)
