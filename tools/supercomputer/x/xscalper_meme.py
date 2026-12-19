# X Scalper on memecoins (GMGN, Solana): the same Pine logic (xscalper.signals), BUY signals only (a meme cannot be shorted on
# GMGN), on public GeckoTerminal 5m candles of the busy pump.fun / PumpSwap / Raydium / Meteora SOL pools, aggregated to 15m/30m.
# Endpoint read and checked 24 Nov 2026: GET api.geckoterminal.com/api/v2/networks/solana/trending_pools?page=N (20 a page) and
# /pools/{address}/ohlcv/minute?aggregate=5&limit=1000&before_timestamp=T (newest first, [t, o, h, l, c, v]); ~30 calls a minute.
# Cost: the meme-scalp skill's ~5% round trip (GMGN fee, token tax, priority fee, slippage), charged on every trade. A GMGN buy is a
# swap, so the entry is the NEXT bar's open (no maker limit exists there). Exits: the script's own stop / target, else 2 h.
# It may trade only if both halves are net positive, and then only at GMGN's limits (meme-scalp: 0.05 SOL a trade).
#   python3 x/xscalper_meme.py [--pools 40] [--pages 6]
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import marketdata as M, xscalper as XS
GT = "https://api.geckoterminal.com/api/v2/networks/solana"; COST = 0.05; DIR = os.path.join(M.DATA, "meme")
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"accept": "application/json", "user-agent": "x"}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(20 * (i + 1))
def pools(n):
    out = []
    for pg in range(1, 11):
        for d in get(f"{GT}/trending_pools?page={pg}").get("data", []):
            a = d["attributes"]; dex = d["relationships"]["dex"]["data"]["id"]
            if not a["name"].endswith("/ SOL") or not any(x in dex for x in ("pump", "raydium", "meteora")): continue
            if a["address"] not in [p["address"] for p in out]: out.append(dict(address=a["address"], name=a["name"], dex=dex, created=a.get("pool_created_at")))
        time.sleep(2.1)
        if len(out) >= n: break
    return out[:n]
def bars(p, pages):
    os.makedirs(DIR, exist_ok=True); f = os.path.join(DIR, p["address"] + ".json")
    if os.path.exists(f): return json.load(open(f))
    rows = []; before = None
    for _ in range(pages):
        u = f"{GT}/pools/{p['address']}/ohlcv/minute?aggregate=5&limit=1000" + (f"&before_timestamp={before}" if before else "")
        l = (get(u).get("data") or {}).get("attributes", {}).get("ohlcv_list", []); time.sleep(2.1)
        if not l: break
        rows += l; before = min(x[0] for x in l)
        if len(l) < 1000: break
    B = sorted({int(x[0]) * 1000: (int(x[0]) * 1000, *map(float, x[1:6])) for x in rows}.values())
    json.dump(B, open(f, "w")); return B
def trades(B, max_hold_min=120):
    T = []; busy = -1; tf = (B[1][0] - B[0][0]) // 60000 if len(B) > 1 else 5
    for i, s, e, sl, tp in XS.signals(B):
        if s < 0 or i <= busy or i + 1 >= len(B): continue
        e = B[i + 1][1]; d = abs(B[i][4] - sl); sl = e - d; tp = e + 2 * d; out = None
        for k in range(i + 1, min(len(B), i + 1 + max_hold_min // tf)):
            b = B[k]
            if b[3] <= sl: out = (sl, k); break
            if b[2] >= tp: out = (tp, k); break
        if out is None: k = min(len(B) - 1, i + max_hold_min // tf); out = (B[k][4], k)
        T.append((B[i][0], out[0] / e - 1 - COST)); busy = out[1]
    return T
if __name__ == "__main__":
    a = sys.argv[1:]; n = int(a[a.index("--pools") + 1]) if "--pools" in a else 40; pages = int(a[a.index("--pages") + 1]) if "--pages" in a else 6
    P = pools(n); rep = {"pools": len(P), "cost_round_trip": COST, "rows": {}}; allT = {5: [], 15: [], 30: []}; span = []
    for p in P:
        try: B = bars(p, pages)
        except Exception as e: print("skip", p["name"], e, flush=True); continue
        if len(B) < 300: continue
        span += [B[0][0], B[-1][0]]
        for tf in (5, 15, 30): allT[tf] += trades(B if tf == 5 else M.agg(B, tf))
    import datetime as dt
    rep["from"] = str(dt.date.fromtimestamp(min(span) / 1000)) if span else None; rep["to"] = str(dt.date.fromtimestamp(max(span) / 1000)) if span else None
    for tf, T in allT.items():
        T.sort(); m = len(T) // 2
        r = dict(n=len(T), win=round(sum(x > 0 for _, x in T) / max(1, len(T)), 3), avg_net_pct=round(100 * sum(x for _, x in T) / max(1, len(T)), 2),
                 first_half_pct=round(100 * sum(x for _, x in T[:m]), 1), second_half_pct=round(100 * sum(x for _, x in T[m:]), 1))
        r["survives"] = r["first_half_pct"] > 0 and r["second_half_pct"] > 0; rep["rows"][f"{tf}m"] = r; print(f"memes {tf}m", json.dumps(r), flush=True)
    rep["verdict"] = "trades at GMGN's 0.05 SOL limit (memetrade gates)" if any(r["survives"] for r in rep["rows"].values()) else "does not survive the 5% round trip: no meme trades on it"
    json.dump(rep, open(os.path.join(M.DATA, "xscalper-meme-report.json"), "w"), indent=1); print(rep["verdict"])
