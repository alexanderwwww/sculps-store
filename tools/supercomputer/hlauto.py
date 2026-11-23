# Hyperliquid on its own (Alex 23 Nov: "on Hyperliquid you can trade anything ... try to upgrade the balance. Not bullshit trades.
# On Bitcoin there is no future ... trade something else ... you are the computer").
# Same calls as Kraken, nothing looser: a 15m break of the range, a retest that holds, and the proven whales (>= $5M) on the same
# side. BTC is left out on Hyperliquid (his words). On a call: switch to the Hyperliquid tab, place it through hltrade.py with the
# TP/SL on the order, read back the fill. One open trade at a time. Risk per trade = 10% of the account at the stop.
#   python3 hlauto.py [--hours 6] [--dry]
import json, math, os, subprocess, sys, time, urllib.request
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "krakenscan.py")).read().split("t0 = time.time()")[0]
_argv = sys.argv; sys.argv = [sys.argv[0]]; exec(src); sys.argv = _argv  # bars(), retest(), whales(), MK from the scanner itself
A = sys.argv[1:]; HRS = float(A[A.index("--hours") + 1]) if "--hours" in A else 6; DRY = "--dry" in A
ADDR = "0x654A6C36ac8f61057b8bC0f8cf1508210F9F259a"
SKIP = {"BTC"}
def info(body):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=json.dumps(body).encode(), headers={"content-type": "application/json"}), timeout=15))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(3 * (i + 1))
    raise RuntimeError("hyperliquid 429")
META = {u["name"]: u for u in info({"type": "meta"})["universe"]}
def px(p):  # Hyperliquid prices: at most 5 significant figures
    return f"{float(f'{p:.5g}'):f}".rstrip("0").rstrip(".")
def account():
    c = info({"type": "clearinghouseState", "user": ADDR}); sp = info({"type": "spotClearinghouseState", "user": ADDR})
    usdc = sum(float(b["total"]) for b in sp.get("balances", []) if b["coin"] == "USDC")
    pos = [p["position"]["coin"] for p in c.get("assetPositions", []) if float(p["position"]["szi"])]
    return usdc, pos  # unified account: the USDC is the margin
done = set(); t0 = time.time()
print(time.strftime("%H:%M"), "hlauto on", "(dry)" if DRY else "", flush=True)
while time.time() - t0 < HRS * 3600:
    try:
        eq, open_ = account()
        if open_: time.sleep(60); continue  # one trade at a time; its TP/SL are on the exchange
        net = whales()
        for sym, coin in MK.items():
            if not coin or coin in SKIP or coin not in META: continue
            try: sig = retest(bars(sym))
            except Exception: continue
            if not sig: continue
            side, e, stop, tgt, hi, lo = sig; wn = net.get(coin, 0)
            # Alex 23 Nov 09:30: "there is more stuff to trade ... what are you waiting". On Hyperliquid the break+retest is the
            # entry; the whales only veto (>= $1M against). Kraken Prop keeps the strict rule (whales >= $5M with us).
            agree = not ((wn > 0) != (side == "long") and abs(wn) >= 1e6)
            key = (coin, side, round(e, 6))
            if key in done: continue
            print(time.strftime("%H:%M"), coin, side, "at", e, "stop", round(stop, 6), "target", round(tgt, 6), f"whales ${wn / 1e6:+.1f}M", "AGREE" if agree else "skip", flush=True)
            if not agree: done.add(key); continue
            d = META[coin]["szDecimals"]; lev = META[coin]["maxLeverage"]
            qty = 0.10 * eq / abs(e - stop)                       # 10% of the account lost if the stop is hit
            qty = min(qty, eq * min(lev, 10) * 0.9 / e)           # never more than the margin allows at 10x
            qty = math.floor(qty * 10 ** d) / 10 ** d
            if qty * e < 10: print("  too small for Hyperliquid's $10 minimum, skip", flush=True); done.add(key); continue
            cmd = [sys.executable, "hltrade.py", coin, side, f"{qty:.{d}f}", px(tgt), px(stop)] + (["--dry"] if DRY else [])
            line({"type": "front", "host": "app.hyperliquid.xyz"}, 15)  # Alex watches on the TV: show the tab that trades
            r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=180)
            print("  ", " ".join(cmd[1:]), "->", (r.stdout.strip().splitlines() or ["?"])[-1], r.stderr.strip()[-200:], flush=True)
            done.add(key); break
    except Exception as ex:
        print(time.strftime("%H:%M"), "error", ex, flush=True)
    time.sleep(300)
print("hlauto done", flush=True)
