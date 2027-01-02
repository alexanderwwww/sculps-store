# Price feeds for hlscalp. Both yield the same events:
#   ("bar", coin, (t, o, h, l, c, v))   a CLOSED 1m candle
#   ("bbo", coin, bid, ask, t_ms)       best bid / ask
# WsFeed: Hyperliquid's public websocket through the SDK's WebsocketManager (subscriptions "candle" 1m and "bbo", read from
# hyperliquid/websocket_manager.py + utils/types.py). No polling. ReplayFeed: a recorded list of the same events (tests, replays).
import json, queue, time, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from broker import info, API

def history(coin, minutes=4800):
    """Closed 1m bars to start from (public candleSnapshot; Hyperliquid serves the last 5000)."""
    now = int(time.time() * 1000)
    c = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1m", "startTime": now - minutes * 60_000, "endTime": now}}, timeout=30)
    return [(x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"])) for x in c if x["T"] < now]

def history_tf(coin, iv, days):
    now = int(time.time() * 1000)
    c = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": now - days * 86_400_000, "endTime": now}}, timeout=30)
    return [(x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"])) for x in c if x["T"] < now]

class ReplayFeed:
    def __init__(s, events): s.ev = list(events)
    def __iter__(s): return iter(s.ev)
    def stop(s): pass

class WsFeed:
    def __init__(s, coins):
        from hyperliquid.websocket_manager import WebsocketManager
        s.q = queue.Queue(); s.cur = {}; s.ws = WebsocketManager(API); s.ws.start()
        for c in coins:
            s.ws.subscribe({"type": "candle", "coin": c, "interval": "1m"}, s._candle)
            s.ws.subscribe({"type": "bbo", "coin": c}, s._bbo)
        s.alive = time.time()
    def _candle(s, m):
        d = m["data"]; c = d["s"]; b = (int(d["t"]), float(d["o"]), float(d["h"]), float(d["l"]), float(d["c"]), float(d["v"]))
        prev = s.cur.get(c)
        if prev and b[0] > prev[0]: s.q.put(("bar", c, prev))  # a new minute opened: the previous candle is final
        s.cur[c] = b; s.alive = time.time()
    def _bbo(s, m):
        d = m["data"]; bid, ask = d["bbo"]
        if bid and ask: s.q.put(("bbo", d["coin"], float(bid["px"]), float(ask["px"]), int(d["time"]))); s.alive = time.time()
    def __iter__(s):
        while True:
            try: yield s.q.get(timeout=5)
            except queue.Empty:
                if time.time() - s.alive > 120: raise RuntimeError("websocket silent for 2 minutes")
                yield ("tick", None, int(time.time() * 1000))
    def stop(s): s.ws.stop()

def record(coins, seconds, path):
    """Save `seconds` of live events to a JSON file (for replay tests on real data)."""
    f = WsFeed(coins); out = []; t0 = time.time()
    for ev in f:
        if ev[0] != "tick": out.append(ev)
        if time.time() - t0 > seconds: break
    f.stop(); json.dump(out, open(path, "w"))
    return len(out)
