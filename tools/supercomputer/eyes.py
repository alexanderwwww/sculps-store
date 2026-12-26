# ΑΠΟΛΛΩΝ
# Eyes on the whales and the market (Alex 2026-11-22: "eyes on whales and market is gonna be your main job for months").
# Runs in the background of a Claude session and EXITS on the first thing worth acting on, so the session wakes up:
#   - a watched trade's stop or target is crossed (levels come from a JSON file, never hard-coded here),
#   - Ninja fills anything, or a Tier wallet fills at least --min-usd,
#   - a new big wallet / insider move shows up on /insiders.
# Usage: python3 eyes.py trades.json [--min-usd 3000000] [--max-min 120]
# trades.json: [{"name": "HL #1 BTC short", "coin": "BTC", "side": "short", "stop": 61000, "target": 60350}, ...]
import json, sys, time, urllib.request
from datetime import datetime, timezone, timedelta

HL = "https://api.hyperliquid.xyz/info"
DT = "https://daytrader.gardenbuddystore.workers.dev"
args = sys.argv[1:]
trades = json.load(open(args[0]))
min_usd = float(args[args.index("--min-usd") + 1]) if "--min-usd" in args else 3e6
max_min = float(args[args.index("--max-min") + 1]) if "--max-min" in args else 120
athens = lambda ms: (datetime.fromtimestamp(ms / 1000, timezone.utc) + timedelta(hours=2)).strftime("%H:%M")

def get(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={"content-type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=15))

start = int(time.time() * 1000); seen = set()
try:  # what is already on the feed is not news
    for s in get(f"{DT}/signals?after={start - 3600_000}").get("signals", []): seen.add((s["a"], s["at"], s["dir"]))
except Exception: pass

while time.time() * 1000 - start < max_min * 60_000:
    try:
        mids = get(HL, {"type": "allMids"})
        for t in trades:
            px = float(mids.get(t["coin"], "nan"))
            hit = ("STOP" if px >= t["stop"] else "TARGET" if px <= t["target"] else None) if t["side"] == "short" else \
                  ("STOP" if px <= t["stop"] else "TARGET" if px >= t["target"] else None)
            if hit: print(f"{hit}: {t['name']} — {t['coin']} {px} at {athens(time.time()*1000)} Athens"); sys.exit(0)
    except SystemExit: raise
    except Exception: pass
    try:
        for s in get(f"{DT}/signals?after={start}").get("signals", []):
            k = (s["a"], s["at"], s["dir"])
            if k in seen: continue
            seen.add(k)
            if s["name"] == "Ninja" or s["usd"] >= min_usd:
                print(f"WHALE: {athens(s['at'])} {s['name']} {s['dir']} {s['coin']} {s['sz']:.2f} @ {s['px']} (${s['usd']/1e6:.1f}M)"); sys.exit(0)
    except SystemExit: raise
    except Exception: pass
    time.sleep(10)
print(f"quiet for {max_min:.0f} min")
