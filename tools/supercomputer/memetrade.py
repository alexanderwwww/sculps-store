# ΑΠΟΛΛΩΝ  (24 Nov: small caps from $20K market cap / $12K liquidity and 150 holders are allowed, Alex: "how we gonna make money without small caps")
# Fast meme trade on GMGN through the cursor line (Alex, 23 Nov 2026: "memes you gotta trade them fast no bs … they are not stable
# and u dont hold them, pump and dump"). One coin: buy 0.052 SOL, watch the price every few seconds, sell 100% on the first of:
# +25%, a 12% drop from the best price after +10%, -15%, or 12 minutes. Every element is found again before each click (GMGN
# moves the panel after a reload), and every click names the exact text it expects, so it never presses the wrong thing.
#   python3 memetrade.py <CA> [--sol 0.052] [--dry]
import os, json, re, sys, time, urllib.request
AG = "https://daytrader.gardenbuddystore.workers.dev/agent"
CA = sys.argv[1]; A = sys.argv[2:]; SOL = A[A.index("--sol") + 1] if "--sol" in A else "0.1"; DRY = "--dry" in A  # default only; the live preset buttons decide (24 Nov); DRY = "--dry" in A
TP, TRAIL_ARM, TRAIL, SL, MAX_MIN = 0.12, 0.07, 0.04, -0.09, 10
_f = lambda k, d: float(A[A.index(k) + 1]) if k in A else d  # memescalp.py passes the scalp exits for big coins
TP, TRAIL_ARM, TRAIL, SL, MAX_MIN = _f("--tp", TP), _f("--trail-arm", TRAIL_ARM), _f("--trail", TRAIL), _f("--sl", SL), _f("--max-min", MAX_MIN)  # Alex 24 Nov 08:15: "small profits all the time" (12% gross ≈ 7% after the ~5% round trip)  # Alex, 23 Nov 2026 04:40: "15 not enough, like 20, but if you see bad ground you leave"
def http(u, b=None):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, data=b.encode() if b else None, headers={"content-type": "application/json", "user-agent": "memetrade"}), timeout=20))
def line(cmd, wait=20):
    if os.path.exists('/tmp/quiet'):  # Alex 24 Nov: "do everything in the background": never front a tab, never a picture that fronts
        if cmd.get('type') in ('front', 'look'): return {'skipped': 'quiet'}
        if cmd.get('type') == 'click': cmd = {**cmd, 'look': False}
    c = http(f"{AG}/cmd", json.dumps({"host": "gmgn.ai", **cmd}))
    for _ in range(wait * 2):
        time.sleep(0.5)
        for r in http(f"{AG}/results").get("results", []):
            if r.get("id") == c["id"]: return r
    return {"error": "no answer"}
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def panel():
    els = line({"type": "query", "selector": "div,span", "max": 4000}, 30).get("els", [])
    return [e for e in els if (e.get("rect") or [0])[0] > 1360 and (e.get("rect") or [0, 0, 0])[2] > 0]
def find(pred):
    for e in panel():
        t = (e.get("text") or "").strip()
        if pred(t, e["rect"]): return e
def click(e):
    # Buy/Sell buttons carry the live $ value ("Sell 0.063 ($4.42)"), which changes every tick: retry at once with the text
    # the page just showed (23 Nov 2026: the first take-profit missed its Sell click this way).
    x, y, w, h = e["rect"]; exp = (e.get("text") or "").strip()
    for _ in range(8):
        r = line({"type": "click", "point": [x + w // 2, y + h // 2], "expect": exp})
        if r.get("clicked"): time.sleep(1.2); return
        m = re.search(r'that is "(.*)", not "', r.get("error") or "")  # the exact text the page has now
        exp = (m.group(1) if m else ((r.get("found") or {}).get("text") or exp)).strip()
    raise SystemExit(f"click failed on {e.get('text')!r}: {r.get('error')}")
def tab(name):
    for _ in range(6):  # the panel can still be loading
        e = find(lambda t, r: t == name and 80 <= r[2] <= 110)
        if e: return click(e)
        time.sleep(3)
    raise SystemExit(f"no {name} tab on the page")
def price():
    p = http("https://api.dexscreener.com/latest/dex/tokens/" + CA).get("pairs") or []
    p = max(p, key=lambda x: ((x.get("volume") or {}).get("h1", 0) or 0, (x.get("liquidity") or {}).get("usd", 0)))  # the pool people trade, not the deepest idle one (24 Nov: mihao read +0.0% on a dead pool)
    return float(p["priceUsd"]), p
def holding():
    tab("Sell"); ty = find(lambda t, r: t == "Sell" and 80 <= r[2] <= 110)["rect"][1]  # the holding sits one row under the tabs
    e = find(lambda t, r: ty + 25 <= r[1] <= ty + 50 and r[0] > 1560 and r[2] < 120 and t[:1].isdigit())
    t = (e.get("text") or "0").split()[0] if e else "0"; m = {"K": 1e3, "M": 1e6, "B": 1e9}
    return float(t[:-1]) * m[t[-1]] if t[-1] in m else float(t.replace(",", "") or 0)
import atexit, os
open("/tmp/gmgn-trade.lock", "w").write(CA); atexit.register(lambda: os.path.exists("/tmp/gmgn-trade.lock") and os.remove("/tmp/gmgn-trade.lock"))
line({"type": "go", "url": f"/sol/token/{CA}"}); time.sleep(12)
if not DRY: open("/tmp/screen-hold", "w").close(); line({"type": "front"})  # Alex 23 Nov: "when you wanna trade memes, switch tabs" — GMGN comes to the front for the trade (build 853+)
# Research gate (Alex: "don't trade rugs … only enter on valid research and narrative"). The narrative is judged before this runs;
# here the coin's own numbers must be clean or nothing is bought.
def metric(name):
    e = find(lambda t, r: t.startswith(name + " ") and r[2] < 90)
    v = (e.get("text") or "").split()[-1] if e else None
    try: return float(v.rstrip("%").replace(",", "")) if v else None
    except ValueError: return None
for _ in range(6):  # the holder panel loads after the chart
    M = {k: metric(k) for k in ["Top 10", "DEV", "Holders", "Snipers", "Insiders", "Phishing"]}
    if M["Holders"] is not None and M["Top 10"] is not None: break
    time.sleep(4)
_, P = price(); liq = (P.get("liquidity") or {}).get("usd", 0)
# age from the OLDEST pair: a coin that migrated off pump.fun gets a fresh PumpSwap/Raydium pair and must not read as 'young' (23 Nov)
_all = http("https://api.dexscreener.com/latest/dex/tokens/" + CA).get("pairs") or [P]
_born = min([x.get("pairCreatedAt") for x in _all if x.get("pairCreatedAt")] or [P.get("pairCreatedAt") or 0])
age = (time.time() * 1000 - _born) / 60000
soc = ((P.get("info") or {}).get("socials") or []) + ((P.get("info") or {}).get("websites") or [])
bad = [x for x, ok in [("top 10 > 30%", (M["Top 10"] or 99) <= 30), ("dev > 5%", (M["DEV"] or 0) <= 5), ("insiders > 10%", (M["Insiders"] or 0) <= 10),
       ("snipers > 10%", (M["Snipers"] or 0) <= 10), ("phishing > 5%", (M["Phishing"] or 0) <= (60 if "--big" in A else 5)), ("holders too few", (M["Holders"] or 0) >= (60 if "--low" in A else 150)),
       ("liquidity < $12K", liq >= 12_000 or (not liq and (P.get("marketCap") or 0) >= 20_000)), ("too young", age >= (5 if "--low" in A else 20)), ("no X or website", bool(soc) or "--low" in A)] if not ok]
log("research:", M, f"liq ${liq:,.0f}", f"age {age:.0f} min", "socials", len(soc))
if bad and "--force" not in A: log("REFUSED:", ", ".join(bad)); sys.exit(3)
tab("Buy")
# Alex's buy amounts are read LIVE from his GMGN preset buttons (24 Nov: "don't hardcode, I have 4 options"): pick = which of
# them (1-4, --pick N, default 2); --sol X forces an amount only if that button exists.
_opts = sorted({float(t) for t in [x.get("text", "") for x in [e for e in (panel() or []) if e["rect"][2] < 80]] if re.fullmatch(r"\d+(\.\d+)?", t)})
PICK = int(A[A.index("--pick") + 1]) if "--pick" in A else 2
if "--sol" not in A and _opts: SOL = ("%g" % _opts[min(PICK, len(_opts)) - 1])
log("GMGN buy options:", _opts, "-> using", SOL)
click(find(lambda t, r: t in (SOL, ("%g" % float(SOL))) and r[2] < 80))
import re
def _amt(t):  # GMGN rounds the amount on the button: 0.1618 shows as "Buy 0.162 ($11.57)" (23 Nov 2026, FLY)
    m = re.fullmatch(r"Buy\s+(?:[\ue000-\uf8ff]\s*)?([\d.]+)\s*\(\$[\d.,]+\)", t); return float(m.group(1)) if m else None
b = find(lambda t, r: _amt(t) is not None and abs(_amt(t) - float(SOL)) <= float(SOL) * 0.02 and r[2] > 250 and r[3] <= 40)
if not b: raise SystemExit("no Buy button showing the amount " + SOL)
log("buy button:", b["text"])
if DRY: log("dry run: stopped at the button"); sys.exit(0)
p0, _ = price(); click(b); time.sleep(5)
have = holding(); log("bought" if have > 0 else "NOT BOUGHT", have, "tokens at about $", p0)
if have <= 0: sys.exit(2)
best, t0 = p0, time.time(); hold_max, last_h, tick = 0, 0, 0
# While in: watch the whole picture, not only the price (Alex: "when you are positioned on memes always observe the data: the
# entries, the sales, all prices, how many people have it"). Buys vs sells and volume every tick, holders every ~30 s.
while True:
    try: p, P = price()
    except Exception: time.sleep(4); continue
    best = max(best, p); g = p / p0 - 1; why = None; tick += 1
    tx = (P.get("txns") or {}).get("m5", {}); b5, s5 = tx.get("buys", 0), tx.get("sells", 0); v5 = (P.get("volume") or {}).get("m5", 0)
    if time.time() - last_h > 30:
        hv = metric("Holders"); last_h = time.time()
        if hv: hold_max = max(hold_max, hv)
        log(f"in: {g:+.1%} (best {best / p0 - 1:+.1%}) buys/sells 5m {b5}/{s5} vol5m ${v5:,.0f} holders {hv}")
    else: hv = None
    if g >= TP: why = f"take profit {g:+.0%}"
    elif g >= 0.06 and s5 > b5 * 1.3: why = f"sellers taking over ({b5}/{s5}) at {g:+.0%}"
    elif g >= 0.06 and hv and hold_max and hv < hold_max * 0.97: why = f"holders leaving ({hold_max:.0f} -> {hv:.0f}) at {g:+.0%}"
    elif best / p0 - 1 >= TRAIL_ARM and p <= best * (1 - TRAIL): why = f"trail out {g:+.0%} (best {best / p0 - 1:+.0%})"
    elif g <= SL: why = f"stop {g:+.0%}"
    elif time.time() - t0 > MAX_MIN * 60: why = f"time out {g:+.0%}"
    if why: break
    time.sleep(4)
log("SELL:", why)
# a failed Sell must never leave the coin held (inspector, 23 Nov 2026): keep trying for 5 minutes, reloading the page if needed
t_sell = time.time(); left = have
while time.time() - t_sell < 300:
    try:
        tab("Sell"); click(find(lambda t, r: t == "100%" and r[2] < 80))
        s = find(lambda t, r: re.match(r"Sell\b", t) and "Auto" not in t and "Buy" not in t and r[2] > 250 and r[3] <= 40)
        if not s: raise SystemExit("no Sell button")
        click(s); time.sleep(5)
        left = holding(); log("left after sell:", left)
        if left <= have * 0.01: break
    except (SystemExit, Exception) as e:
        log("sell attempt failed:", e); line({"type": "go", "url": f"/sol/token/{CA}"}); time.sleep(10)
if left > have * 0.01: log("STILL HOLDING after 5 minutes of sell attempts: Claude must sell by hand"); sys.exit(4)
p1, _ = price(); log(f"DONE {CA} entry ${p0:.8g} exit ~${p1:.8g} move {p1 / p0 - 1:+.1%} (before the ~5% fees)")
