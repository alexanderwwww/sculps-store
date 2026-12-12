# ΑΠΟΛΛΩΝ
# Let him drive (Alex, 23 Nov 2026: "copy his moves on TradingView first, then let's give it a try … always stay safe even with
# him; if something goes wrong go out and take profit"). Follows ONE proven whale (Tier S #2 0xecb63caa…) on BTC, ETH, SOL:
# - he opens or flips a position  -> we open the same side on TradingView paper (stop 1.5%, target 2%)
# - he closes or cuts it by half+ -> we close ours at once (take the profit or stop the loss)
# - ours hits its own stop/target -> done, wait for his next move
# Every move is logged to .claude/skills/btc-whales/copy-log.md. Paper first; Kraken only after the paper record is good.
#   python3 whalecopy.py [--hours 1.9] [--now]   (--now: also copy the positions he already holds)
import json, os, subprocess, sys, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); LOG = os.path.join(HERE, "..", "..", ".claude", "skills", "btc-whales", "copy-log.md")
# 23 Nov 2026: the research worker (btc-whales/proven.py) found Tier S #2 0xecb63caa is a MARKET MAKER (thousands of fills a
# day, its net position flips with its quotes), so it is not copyable. Followed now: the two proven DIRECTIONAL traders, each
# on its own coins: 0x15a4f009 (1 losing month in 10, 61% wins, ~28 h holds; trades ETH) and 0x8e096995 (Tier S, $61M all-time,
# swing; trades BTC). When both hold a coin on opposite sides, we stay out of it.
WHALES = ["0x15a4f009bb324a3fb9e36137136b201e3fe0dfdb", "0x8e096995c3e4a3f0bc5b3ea1cba94de2aa4d70c9"]; TV = {"BTC": "CRYPTO:BTCUSD", "ETH": "CRYPTO:ETHUSD", "SOL": "CRYPTO:SOLUSD"}
AG = "https://daytrader.gardenbuddystore.workers.dev/agent"
A = sys.argv[1:]; HOURS = float(A[A.index("--hours") + 1]) if "--hours" in A else 1.9
def hl(b):
    for k in range(5):  # Hyperliquid answers 429 when busy: wait and ask again
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(b).encode(), {"content-type": "application/json"}), timeout=20))
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == 4: raise
            time.sleep(3 + 4 * k)
def http(u, b=None): return json.load(urllib.request.urlopen(urllib.request.Request(u, data=b.encode() if b else None, headers={"content-type": "application/json", "user-agent": "copy"}), timeout=20))
def line(cmd, wait=20):
    import os
    if os.path.exists('/tmp/quiet'):
        if cmd.get('type') in ('front', 'look'): return {'skipped': 'quiet'}
        if cmd.get('type') == 'click': cmd = {**cmd, 'look': False}  # never front a tab while Alex watches (24 Nov)
    c = http(f"{AG}/cmd", json.dumps({"host": "www.tradingview.com", **cmd}))
    for _ in range(wait * 2):
        time.sleep(0.5)
        for r in http(f"{AG}/results").get("results", []):
            if r.get("id") == c["id"]: return r
    return {"error": "no answer"}
def note(s):
    from datetime import datetime; from zoneinfo import ZoneInfo
    t = datetime.now(ZoneInfo("Europe/Athens")).strftime("%Y-%m-%d %H:%M")
    print(t, s, flush=True); open(LOG, "a").write(f"- {t} Athens · {s}\n")
def his():
    out = {}
    for w in WHALES:
        s = hl({"type": "clearinghouseState", "user": w}); time.sleep(0.3)
        for p in s.get("assetPositions", []):
            q = p["position"]
            if q["coin"] not in TV: continue
            sz, e = float(q["szi"]), float(q["entryPx"])
            if q["coin"] in out and out[q["coin"]][0] * sz < 0: out[q["coin"]] = (0.0, 0.0)  # they disagree: out
            elif q["coin"] in out: out[q["coin"]] = (out[q["coin"]][0] + sz, e)
            else: out[q["coin"]] = (sz, e)
    return {c: v for c, v in out.items() if v[0] != 0}
def ours():
    import fcntl; L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX)
    rows = line({"type": "read", "selector": "tbody"}, 25).get("text", "").split("\n")
    # the table puts the symbol on its own line, so a symbol anywhere in the positions table = we hold it (05:04 restart
    # copied all three again because it looked for "Short" on the same line)
    return {c: True for c in TV if any(TV[c] in r for r in rows)}
def open_copy(coin, side):
    e = float(hl({"type": "allMids"})[coin]); s = 1 if side == "long" else -1; dec = 0 if e > 1000 else 2
    tp, sl = round(e * (1 + s * 0.02), dec), round(e * (1 - s * 0.015), dec)
    r = subprocess.run([sys.executable, os.path.join(HERE, "papertrade.py"), TV[coin], side, "5", str(tp), str(sl)], capture_output=True, text=True, timeout=170)
    note(f"COPY {coin} {side.upper()} at ~{e} (tp {tp}, sl {sl}) -> " + ("paper placed" if "placed" in r.stdout else "paper NOT placed " + r.stdout[-120:]))
def close_copy(coin, why):
    import fcntl; L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX)
    rows = line({"type": "read", "selector": "tbody"}, 25).get("text", "").split("\n"); rows = [r for r in rows if r.strip()]
    idx = next((i for i, r in enumerate(rows) if TV[coin] in r), None)
    if idx is None: note(f"{coin}: he {why}, ours already closed"); return
    line({"type": "click", "selector": f"tbody tr:nth-child({idx + 1}) [data-name=close-settings-cell-button]", "allowRow": True}); time.sleep(2)
    r = line({"type": "click", "selector": "[role=dialog] [data-name=submit-button]"}); time.sleep(3)
    note(f"CLOSE {coin}: he {why} -> " + ("closed" if r.get("clicked") else "close FAILED " + str(r.get("error"))[:80]))
prev = his(); note("start, he holds " + ", ".join(f"{c} {'LONG' if q > 0 else 'SHORT'} {abs(q):g} from {e}" for c, (q, e) in prev.items()))
if "--now" in A:
    mine = ours()
    for c, (q, e) in prev.items():
        if c not in mine: open_copy(c, "long" if q > 0 else "short")
t0 = time.time()
while time.time() - t0 < HOURS * 3600:
    time.sleep(20)
    try: cur = his()
    except Exception: continue
    for c in TV:
        a, b = prev.get(c, (0, 0))[0], cur.get(c, (0, 0))[0]
        if a == b: continue
        if b != 0 and (a == 0 or a * b < 0):                       # he opened or flipped
            if a * b < 0: close_copy(c, "flipped")
            open_copy(c, "long" if b > 0 else "short")
        elif a != 0 and (b == 0 or abs(b) <= abs(a) * 0.5):        # he closed or cut it by half or more
            close_copy(c, "closed" if b == 0 else f"cut {abs(a):g} -> {abs(b):g}")
        elif abs(b) > abs(a) * 1.3: note(f"{c}: he added, {abs(a):g} -> {abs(b):g} (we hold ours)")
    prev = cur
note("copier stopped (time limit), positions stay with their stops")
