# ΑΠΟΛΛΩΝ
# Kraken call finder (Alex, 23 Nov 2026: "you can trade other stuff besides BTC, whatever is a good call and safe on Kraken").
# Every 15 minutes, on Kraken's most traded perps (never DOGE): Alex's rule on 15m Kraken candles (12h range inside 4%, a close
# out of it, a retest of the edge that closes back on the break side, on the LAST closed candle), inside a busy window
# (15:00-19:00 or 22:00-01:00 Athens), and the proven whales (btc-whales/tiers.json, refreshed each hour) net on the same side.
# Prints the call and exits so Claude can size it to the $4,850 death line and place it. No orders here.
#   python3 krakenscan.py [--hours 1.9] [--any-hour]
import os as _o, sys as _s  # RETIRED 24 Nov 2026 (council): Supercomputer X (tools/supercomputer/x/run.py) trades this account now;
if _o.environ.get("X_OLD_BOT") != "1": _s.exit("retired: Supercomputer X trades this account (python3 tools/supercomputer/x/run.py). X_OLD_BOT=1 runs the old bot.")  # one bot per account
import json, os, subprocess, sys, time, urllib.request, datetime as dt
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import schedule
from zoneinfo import ZoneInfo
HERE = os.path.dirname(os.path.abspath(__file__)); TIERS = os.path.join(HERE, "..", "..", ".claude", "skills", "btc-whales")
A = sys.argv[1:]; HOURS = float(A[A.index("--hours") + 1]) if "--hours" in A else 1.9; ANY = "--any-hour" in A
MK = {"PF_XBTUSD": "BTC", "PF_ETHUSD": "ETH", "PF_SOLUSD": "SOL", "PF_HYPEUSD": "HYPE", "PF_ZECUSD": "ZEC", "PF_XRPUSD": "XRP",
      "PF_NEARUSD": "NEAR", "PF_ADAUSD": "ADA", "PF_XAUUSD": None, "PF_SUIUSD": "SUI", "PF_LINKUSD": "LINK", "PF_AAVEUSD": "AAVE"}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"user-agent": "krakenscan"}), timeout=20))
def bars(sym):
    now = int(time.time()); c = get(f"https://futures.kraken.com/api/charts/v1/trade/{sym}/15m?from={now - 30 * 3600}")["candles"]
    return [(x["time"], float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])) for x in c if x["time"] // 1000 + 900 <= now]
def retest(K):
    for i in range(max(48, len(K) - 25), len(K) - 1):
        w = K[i - 48:i]; hi, lo = max(x[2] for x in w), min(x[3] for x in w)
        if (hi - lo) / lo > 0.04 or not (K[i][4] > hi or K[i][4] < lo): continue
        s = 1 if K[i][4] > hi else -1; edge = hi if s > 0 else lo
        for k in range(i + 1, len(K)):
            x = K[k]
            if (s > 0 and x[4] < lo) or (s < 0 and x[4] > hi): break
            if ((x[3] <= edge * 1.0015) if s > 0 else (x[2] >= edge * 0.9985)) and ((x[4] > edge and x[4] > x[1]) if s > 0 else (x[4] < edge and x[4] < x[1])):
                if k == len(K) - 1:
                    # a retest candle that closes already past the target is not an entry (ZEC 23 Nov 14:00 UTC: long at 846 with the
                    # target at 832); the move is gone, so there is no trade
                    if s * (x[4] - (edge + s * (hi - lo))) >= 0: return None
                    return ("long" if s > 0 else "short", x[4], edge - s * 0.5 * (hi - lo), edge + s * (hi - lo), hi, lo)
                break
    return None
def htf_ok(sym, side):
    now = int(time.time())
    for tf, back in (("4h", 30 * 4 * 3600), ("1d", 40 * 86400)):
        try: c = get(f"https://futures.kraken.com/api/charts/v1/trade/{sym}/{tf}?from={now - back}")["candles"]
        except Exception: return False
        cl = [float(x["close"]) for x in c][-21:-1]
        if len(cl) < 20: return False
        avg = sum(cl) / len(cl)
        if (side == "long") != (cl[-1] > avg): return False
    return True
def whales():
    f = os.path.join(TIERS, "tiers.json")
    if not os.path.exists(f) or time.time() - os.path.getmtime(f) > 3600: subprocess.run([sys.executable, "tiers.py"], cwd=TIERS, capture_output=True, timeout=300)
    net = {}
    for w in json.load(open(f))["whales"]:
        for c, q, v, u in w["pos"]: net[c] = net.get(c, 0) + (abs(v) if q > 0 else -abs(v))
    return net
t0 = time.time()
while time.time() - t0 < HOURS * 3600:
    h = dt.datetime.now(ZoneInfo("Europe/Athens")).hour
    if ANY or schedule.size() > 0:  # Alex's schedule (schedule.py), Mon-Fri
        net = whales()
        for sym, coin in MK.items():
            try: sig = retest(bars(sym))
            except Exception: continue
            if not sig: continue
            side, e, stop, tgt, hi, lo = sig; wn = net.get(coin, 0) if coin else 0
            agree = (wn > 0) == (side == "long") and abs(wn) >= 5e6
            # Alex 24 Nov after the WLD stop: "you traded long when it was trending down". Never against the bigger trend:
            # the 4h and the daily close must both sit on the trade's side of their 20-bar average.
            agree = agree and htf_ok(sym, side)
            print(time.strftime("%H:%M"), f"{sym} break-retest {side} at {e} (range {lo}-{hi}); proven whales net ${wn / 1e6:+.1f}M", "AGREE" if agree else "do not agree, skip", flush=True)
            if agree:
                print(json.dumps({"sym": sym, "side": side, "entry": e, "stop": round(stop, 6), "target": round(tgt, 6), "whales": round(wn)})); sys.exit(0)
    time.sleep(900)
print("no Kraken call")
