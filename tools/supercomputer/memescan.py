# ΑΠΟΛΛΩΝ
# Meme scanner (Alex 2026-11-22: "memes are a frenzy chart … only deep dips that hold … small profits, coin to coin").
# Every 2 minutes: GMGN Trending addresses (read through the cursor line) + DexScreener numbers. Exits (to wake Claude)
# on the first coin that dumped hard and is now holding with buyers back. No buying here: Claude executes on GMGN.
#   python3 memescan.py [--max-min 240] [--skip CA,CA]
import json, sys, time, urllib.request
AG = "https://daytrader.gardenbuddystore.workers.dev/agent"
args = sys.argv[1:]; max_min = float(args[args.index("--max-min") + 1]) if "--max-min" in args else 240
skip = set((args[args.index("--skip") + 1] if "--skip" in args else "").split(","))
def http(url, body=None):
    r = urllib.request.Request(url, data=body.encode() if body else None, headers={"content-type": "application/json", "user-agent": "scanner"})
    return json.load(urllib.request.urlopen(r, timeout=20))
def line(cmd, wait=20):
    c = http(f"{AG}/cmd", json.dumps({"host": "gmgn.ai", **cmd}))
    for _ in range(wait * 2):
        time.sleep(0.5)
        for r in http(f"{AG}/results").get("results", []):
            if r.get("id") == c["id"]: return r
    return {}
t0 = time.time()
while time.time() - t0 < max_min * 60:
    try:
        line({"type": "go", "url": "/trend?chain=sol"}); time.sleep(8)
        els = line({"type": "query", "selector": 'a[href*="/sol/token/"]', "max": 60}).get("els", [])
        cas = []
        # GMGN's /trend page in a background tab only lists the Trenches sidebar (minutes-old $5K coins), so the real
        # trending list comes from GeckoTerminal's Solana trending pools (23 Nov 2026: the scanner saw 0 tradable coins for hours)
        for pg in (1, 2, 3):
            try:
                for d in http(f"https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?page={pg}").get("data", []):
                    ca = d["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
                    if ca not in cas and ca not in skip: cas.append(ca)
                time.sleep(2.1)
            except Exception: pass
        for e in els:
            ca = (e.get("href") or "").split("/sol/token/")[-1].split("?")[0]
            if ca and ca not in cas and ca not in skip: cas.append(ca)
        pairs = []
        for i in range(0, min(len(cas), 90), 30):
            try: pairs += http("https://api.dexscreener.com/latest/dex/tokens/" + ",".join(cas[i:i + 30])).get("pairs") or []
            except Exception: pass
        best = {}
        print(f"{time.strftime('%H:%M')} scanning {len(cas)} coins, {len(pairs)} pairs", file=sys.stderr, flush=True)
        for p in pairs:
            ca = p["baseToken"]["address"]
            if (p.get("liquidity") or {}).get("usd", 0) > (best.get(ca, {}).get("liquidity") or {}).get("usd", 0): best[ca] = p
        for ca, p in best.items():
            ch, tx, liq, mc = p.get("priceChange", {}), p.get("txns", {}), (p.get("liquidity") or {}).get("usd", 0), p.get("marketCap") or 0
            age_h = (time.time() * 1000 - (p.get("pairCreatedAt") or 0)) / 3.6e6
            m5, h1, h6 = ch.get("m5", 0), ch.get("h1", 0), ch.get("h6", 0); b, s = tx.get("m5", {}).get("buys", 0), tx.get("m5", {}).get("sells", 0)
            # the tested rule (meme-scalp skill): price at least 35% under its 2-hour high, then two green 5m candles
            if not (liq >= 80_000 and 300_000 <= mc <= 30_000_000 and age_h >= 2): continue
            try:
                o = json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{p['pairAddress']}/ohlcv/minute?aggregate=5&limit=30", headers={"accept": "application/json", "user-agent": "scanner"}), timeout=20))
                C = sorted((o.get("data") or {}).get("attributes", {}).get("ohlcv_list", [])); time.sleep(2.1)
            except Exception: continue
            if len(C) < 26: continue
            C = C[:-1]  # closed candles only
            hi = max(x[2] for x in C[-25:]); last, prev = C[-1], C[-2]
            if last[4] <= hi * 0.65 and last[4] > last[1] and prev[4] > prev[1]:
                print(json.dumps({"ca": ca, "sym": p["baseToken"]["symbol"], "price": p["priceUsd"], "mc": mc, "liq": round(liq), "m5": m5, "h1": h1, "h6": h6, "buys5": b, "sells5": s, "age_h": round(age_h, 1)}))
                sys.exit(0)
    except SystemExit: raise
    except Exception as e: pass
    time.sleep(110)
print("no dip-and-hold setup")
