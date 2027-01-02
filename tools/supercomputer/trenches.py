# ΑΠΟΛΛΩΝ
# Trenches watcher (Alex 2026-11-23: "you go on the trenches and you see what's moving. If something is interesting and is a
# good meme, you make extensive research and the chart is good, only then you trade … all the time until small profits").
# Every minute: the coins on GMGN Trenches (read through the cursor line), their live numbers from DexScreener, kept over
# time. Wakes Claude (prints and exits) when a coin is MOVING: market cap up hard over the last 10 minutes, past $30K, buyers
# ahead of sellers, still trading. No buying here: Claude researches the coin (holders, dev, socials, chart) and decides.
#   python3 trenches.py [--max-min 240] [--skip CA,CA]
import json, sys, time, urllib.request
AG = "https://daytrader.gardenbuddystore.workers.dev/agent"
args = sys.argv[1:]; max_min = float(args[args.index("--max-min") + 1]) if "--max-min" in args else 240
skip = set((args[args.index("--skip") + 1] if "--skip" in args else "").split(","))
def http(url, body=None):
    r = urllib.request.Request(url, data=body.encode() if body else None, headers={"content-type": "application/json", "user-agent": "trenches"})
    return json.load(urllib.request.urlopen(r, timeout=20))
def line(cmd, wait=20):
    c = http(f"{AG}/cmd", json.dumps({"host": "gmgn.ai", **cmd}))
    for _ in range(wait * 2):
        time.sleep(0.5)
        for r in http(f"{AG}/results").get("results", []):
            if r.get("id") == c["id"]: return r
    return {}
hist = {}  # ca -> [(t, mc)]
t0 = time.time(); went = 0
while time.time() - t0 < max_min * 60:
    try:
        import os
        LOCK = "/tmp/gmgn-trade.lock"  # memetrade.py holds the GMGN tab while it trades: never navigate it away (23 Nov 2026, Hedge)
        if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 3600: time.sleep(30); continue
        if time.time() - went > 600: line({"type": "go", "url": "/?chain=sol"}); went = time.time(); time.sleep(15)
        cas = []  # the Trenches cards are <div href="/sol/token/…">, not <a>: an a[...] selector saw only the sidebar (23 Nov fix)
        for e in line({"type": "query", "selector": '[href*="/sol/token/"]', "max": 200}).get("els", []):
            ca = (e.get("href") or "").split("/sol/token/")[-1].split("?")[0]
            if ca and ca not in cas and ca not in skip: cas.append(ca)
        for ca in list(hist): 
            if ca not in cas and time.time() - hist[ca][-1][0] < 1800: cas.append(ca)  # keep following coins that left the list
        pairs = []
        for i in range(0, min(len(cas), 90), 30):
            try: pairs += http("https://api.dexscreener.com/latest/dex/tokens/" + ",".join(cas[i:i + 30])).get("pairs") or []
            except Exception: pass
        best = {}
        for p in pairs:
            ca = p["baseToken"]["address"]
            if (p.get("liquidity") or {}).get("usd", 0) >= (best.get(ca, {}).get("liquidity") or {}).get("usd", 0): best[ca] = p
        now = time.time()
        print(f"{time.strftime('%H:%M')} trenches {len(cas)} coins, {len(best)} priced", file=sys.stderr, flush=True)
        for ca, p in best.items():
            mc = p.get("marketCap") or p.get("fdv") or 0; h = hist.setdefault(ca, []); h.append((now, mc)); del h[:-40]
            old = [m for t, m in h if now - t >= 480]
            if not old: continue
            tx = (p.get("txns") or {}).get("m5", {}); b, s = tx.get("buys", 0), tx.get("sells", 0)
            vol5 = (p.get("volume") or {}).get("m5", 0); liq = (p.get("liquidity") or {}).get("usd", 0)
            has_soc = bool(((p.get("info") or {}).get("socials") or []) + ((p.get("info") or {}).get("websites") or []))
            # wake only for coins that could pass the research gate (23 Nov: PRIVI, Hippos, CrimeCat, PCRY were all junk or rugs)
            if mc >= 30_000 and mc >= 2 * old[-1] and b > s and b >= 30 and vol5 >= 5_000 and (liq >= 20_000 or (not liq and mc >= 30_000)) and has_soc:  # curve coins carry no liquidity figure
                print(json.dumps({"ca": ca, "sym": p["baseToken"]["symbol"], "name": p["baseToken"].get("name"), "mc": mc, "mc10m_ago": old[-1], "liq": round(liq),
                                  "vol5m": vol5, "buys5": b, "sells5": s, "m5": (p.get("priceChange") or {}).get("m5"), "url": p.get("url"), "pair": p.get("pairAddress"),
                                  "socials": [x.get("url") for x in ((p.get("info") or {}).get("socials") or [])] + [x.get("url") for x in ((p.get("info") or {}).get("websites") or [])]}))
                sys.exit(0)
    except SystemExit: raise
    except Exception as e: print("err", e, file=sys.stderr, flush=True)
    time.sleep(60)
print("nothing moved")
