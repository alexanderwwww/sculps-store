# The TV across the room shows every trading screen in turn (Alex 23 Nov: "I don't want to see one screen and wait for your
# position. I want to see all three"). Every 20 s the next tab comes to the front: Kraken, TradingView, Hyperliquid (and GMGN when
# it is open). While a trade is being placed, the trading script touches /tmp/screen-hold and the rotation waits 3 minutes on
# that tab so the order, the fill and the boxes are seen.
import os, sys, time
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line
HOSTS = ["pro.kraken.com", "www.tradingview.com", "app.hyperliquid.xyz", "gmgn.ai"]
i = 0
while True:
    try:
        if os.path.exists("/tmp/screen-hold") and time.time() - os.path.getmtime("/tmp/screen-hold") < 180: time.sleep(10); continue
        open_ = {t["url"].split("/")[2] for t in line({"type": "tabs"}, 15).get("tabs", [])}
        hs = [h for h in HOSTS if h in open_]
        if hs: h = hs[i % len(hs)]; line({"type": "front", "host": h}, 15); i += 1
    except Exception as e: print(time.strftime("%H:%M:%S"), "rotator", e, flush=True)
    time.sleep(20)
