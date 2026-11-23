# ΑΠΟΛΛΩΝ
# Fast meme trade on GMGN through the cursor line (Alex, 23 Nov 2026: "memes you gotta trade them fast no bs … they are not stable
# and u dont hold them, pump and dump"). One coin: buy 0.052 SOL, watch the price every few seconds, sell 100% on the first of:
# +25%, a 12% drop from the best price after +10%, -15%, or 12 minutes. Every element is found again before each click (GMGN
# moves the panel after a reload), and every click names the exact text it expects, so it never presses the wrong thing.
#   python3 memetrade.py <CA> [--sol 0.052] [--dry]
import json, sys, time, urllib.request
AG = "https://daytrader.gardenbuddystore.workers.dev/agent"
CA = sys.argv[1]; A = sys.argv[2:]; SOL = A[A.index("--sol") + 1] if "--sol" in A else "0.052"; DRY = "--dry" in A
TP, TRAIL_ARM, TRAIL, SL, MAX_MIN = 0.25, 0.10, 0.12, -0.15, 12
def http(u, b=None):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, data=b.encode() if b else None, headers={"content-type": "application/json", "user-agent": "memetrade"}), timeout=20))
def line(cmd, wait=20):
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
    x, y, w, h = e["rect"]; r = line({"type": "click", "point": [x + w // 2, y + h // 2], "expect": (e.get("text") or "").strip()})
    if not r.get("clicked"): raise SystemExit(f"click failed on {e.get('text')!r}: {r.get('error')}")
    time.sleep(1.2)
def tab(name): click(find(lambda t, r: t == name and 80 <= r[2] <= 110))
def price():
    p = http("https://api.dexscreener.com/latest/dex/tokens/" + CA).get("pairs") or []
    p = max(p, key=lambda x: (x.get("liquidity") or {}).get("usd", 0)); return float(p["priceUsd"]), p
def holding():
    tab("Sell"); ty = find(lambda t, r: t == "Sell" and 80 <= r[2] <= 110)["rect"][1]  # the holding sits one row under the tabs
    e = find(lambda t, r: ty + 25 <= r[1] <= ty + 50 and r[0] > 1560 and r[2] < 120 and t[:1].isdigit())
    t = (e.get("text") or "0").split()[0] if e else "0"; m = {"K": 1e3, "M": 1e6, "B": 1e9}
    return float(t[:-1]) * m[t[-1]] if t[-1] in m else float(t.replace(",", "") or 0)
line({"type": "go", "url": f"/sol/token/{CA}"}); time.sleep(12)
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
_, P = price(); liq = (P.get("liquidity") or {}).get("usd", 0); age = (time.time() * 1000 - (P.get("pairCreatedAt") or 0)) / 60000
soc = ((P.get("info") or {}).get("socials") or []) + ((P.get("info") or {}).get("websites") or [])
bad = [x for x, ok in [("top 10 > 30%", (M["Top 10"] or 99) <= 30), ("dev > 5%", (M["DEV"] or 0) <= 5), ("insiders > 10%", (M["Insiders"] or 0) <= 10),
       ("snipers > 10%", (M["Snipers"] or 0) <= 10), ("phishing > 5%", (M["Phishing"] or 0) <= 5), ("holders < 300", (M["Holders"] or 0) >= 300),
       ("liquidity < $25K", liq >= 25_000), ("younger than 20 min", age >= 20), ("no X or website", bool(soc))] if not ok]
log("research:", M, f"liq ${liq:,.0f}", f"age {age:.0f} min", "socials", len(soc))
if bad and "--force" not in A: log("REFUSED:", ", ".join(bad)); sys.exit(3)
tab("Buy"); click(find(lambda t, r: t == SOL and r[2] < 80))
import re
b = find(lambda t, r: re.fullmatch(r"Buy\s+(?:[\ue000-\uf8ff]\s*)?" + re.escape(SOL) + r"\s*\(\$[\d.,]+\)", t) and r[2] > 250 and r[3] <= 40)
if not b: raise SystemExit("no Buy button showing the amount " + SOL)
log("buy button:", b["text"])
if DRY: log("dry run: stopped at the button"); sys.exit(0)
p0, _ = price(); click(b); time.sleep(5)
have = holding(); log("bought" if have > 0 else "NOT BOUGHT", have, "tokens at about $", p0)
if have <= 0: sys.exit(2)
best, t0 = p0, time.time()
while True:
    try: p, P = price()
    except Exception: time.sleep(4); continue
    best = max(best, p); g = p / p0 - 1; why = None
    if g >= TP: why = f"take profit {g:+.0%}"
    elif best / p0 - 1 >= TRAIL_ARM and p <= best * (1 - TRAIL): why = f"trail out {g:+.0%} (best {best / p0 - 1:+.0%})"
    elif g <= SL: why = f"stop {g:+.0%}"
    elif time.time() - t0 > MAX_MIN * 60: why = f"time out {g:+.0%}"
    if why: break
    time.sleep(4)
log("SELL:", why)
for attempt in range(3):
    tab("Sell"); click(find(lambda t, r: t == "100%" and r[2] < 80))
    s = find(lambda t, r: re.match(r"Sell\b", t) and "Auto" not in t and "Buy" not in t and r[2] > 250 and r[3] <= 40)
    if not s: raise SystemExit("no Sell button")
    click(s); time.sleep(5)
    left = holding(); log("left after sell:", left)
    if left <= have * 0.01: break
p1, _ = price(); log(f"DONE {CA} entry ${p0:.8g} exit ~${p1:.8g} move {p1 / p0 - 1:+.1%} (before the ~5% fees)")
