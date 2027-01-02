# ΑΠΟΛΛΩΝ
# SYMBIOTE (Alex, 23 Nov 2026: "What do you mean 43-44 coins? You have Symbiote, he trades all coins.")
# One long-running process that sees EVERY pump.fun launch (PumpPortal subscribeNewToken, free, ~9-10 a minute) plus the GMGN
# Trenches coins, keeps each mint 6 hours, prices them through DexScreener every minute, paper-tracks all of them (launch market
# cap, peak, last) so we learn what share of launches really move, and flags the movers with the same wake rule as trenches.py.
#   queue  : /tmp/symbiote-movers.jsonl  (one JSON line per flag, same keys trenches.py prints; touched every sweep = heartbeat)
#   stats  : .claude/skills/meme-scalp/symbiote-stats.json
#   office : POST kind "seen" to daytrader /memes for each flag
# Paper only: it never buys. Mayhem-mode and non-SOL-quoted coins are tracked but never flagged (they are fake movers, see
# aquarius-trader skill "Symbiote flags REAL MOVES only").
#   python3 symbiote.py [--minutes 0 (= forever)] [--no-gmgn]
import asyncio, json, os, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); A = sys.argv[1:]
MINUTES = float(A[A.index("--minutes") + 1]) if "--minutes" in A else 0
GMGN = "--no-gmgn" not in A
QUEUE = "/tmp/symbiote-movers.jsonl"
STATS = os.path.join(HERE, "..", "..", ".claude", "skills", "meme-scalp", "symbiote-stats.json")
AG = "https://daytrader.gardenbuddystore.workers.dev/agent"
WSS = "wss://pumpportal.fun/api/data"
KEEP_S = 6 * 3600          # every mint is kept 6 hours
MAX_COINS = 8000           # memory bound (~10/min x 6 h = 3,600 expected)
DS_BUDGET = 50             # DexScreener calls per sweep (asked to stay near 60 a minute)
WSOL = "So11111111111111111111111111111111111111112"
try:
    import websockets
except ImportError:  # one-time self-install so a fresh machine never stops here
    import subprocess; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "websockets"]); import websockets

def log(s): print(time.strftime("%H:%M:%S"), s, file=sys.stderr, flush=True)
def http(url, body=None, timeout=20):
    r = urllib.request.Request(url, data=body.encode() if body else None, headers={"content-type": "application/json", "accept": "application/json", "user-agent": "symbiote"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))
def feed(kind, sym, text, chg=None):
    try: http("https://daytrader.gardenbuddystore.workers.dev/memes", json.dumps({"kind": kind, "sym": sym, "text": text, "chg": chg}), 10)
    except Exception: pass

coins = {}   # mint -> dict(t, sym, name, src, mayhem, pool, mc0, mc1 (first DexScreener mc), peak, last, hist [(t, mc)], ...)
lock = threading.Lock()
cnt = {"launches": 0, "ws_reconnects": 0, "gmgn_seen": 0, "flags": 0, "ds_calls": 0, "ds_errors": 0}
sol_usd = [0.0]

# ---------- 1. every pump.fun launch ----------
def on_launch(j):
    m = j.get("mint")
    if not m or j.get("txType") != "create": return
    with lock:
        if m in coins: return
        cnt["launches"] += 1
        coins[m] = {"t": time.time(), "sym": j.get("symbol"), "name": j.get("name"), "src": "pump", "mayhem": bool(j.get("is_mayhem_mode")),
                    "pool": j.get("pool"), "mcsol0": j.get("marketCapSol"), "mc0": None, "mc1": None, "peak": 0, "last": None, "hist": [], "seen": 0}
async def ws_loop():
    while True:
        try:
            async with websockets.connect(WSS, ping_interval=None, close_timeout=5, max_size=2 ** 20) as ws:  # no pings: PumpPortal dropped a pinging client (23 Nov)
                await ws.send(json.dumps({"method": "subscribeNewToken"}))
                log("pumpportal: subscribed")
                async for raw in ws:
                    try: on_launch(json.loads(raw))
                    except Exception: pass
        except Exception as e:
            cnt["ws_reconnects"] += 1; log(f"pumpportal dropped ({str(e)[:80]}), reconnecting"); await asyncio.sleep(3)
threading.Thread(target=lambda: asyncio.run(ws_loop()), daemon=True).start()

# ---------- 2. the GMGN Trenches coins (same reading as trenches.py) ----------
def line(cmd, wait=20):
    c = http(f"{AG}/cmd", json.dumps({**own_tab(), **cmd}))
    for _ in range(wait * 2):
        time.sleep(0.5)
        for r in http(f"{AG}/results").get("results", []):
            if r.get("id") == c["id"]: return r
    return {}
_tab = [None]
def own_tab():
    """A GMGN tab that is NOT one of the meme engine's (/tmp/degen-tabs.json): navigating the engine's tab broke its armed coin (audit 24 Nov)."""
    try: busy = set(json.load(open("/tmp/degen-tabs.json")))
    except (OSError, ValueError): busy = set()
    if _tab[0] and _tab[0] not in busy: return {"tab": _tab[0]}
    try:
        c = http(f"{AG}/cmd", json.dumps({"type": "tabs"}))
        for _ in range(20):
            time.sleep(0.5)
            for r in http(f"{AG}/results").get("results", []):
                if r.get("id") == c["id"]:
                    for t in r.get("tabs", []):
                        if "gmgn.ai" in t.get("url", "") and t["id"] not in busy: _tab[0] = t["id"]; return {"tab": t["id"]}
                    return {"host": "gmgn.ai"} if not busy else {"tab": -1}
    except Exception: pass
    return {"tab": -1} if busy else {"host": "gmgn.ai"}
went = [0.0]
def gmgn_cas():
    LOCK = "/tmp/gmgn-trade.lock"  # memetrade.py holds the GMGN tab while it trades or checks: never navigate it away
    if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 3600: return []
    if time.time() - went[0] > 600: line({"type": "go", "url": "/?chain=sol"}); went[0] = time.time(); time.sleep(15)
    out = []
    for e in line({"type": "query", "selector": '[href*="/sol/token/"]', "max": 200}).get("els", []):
        ca = (e.get("href") or "").split("/sol/token/")[-1].split("?")[0]
        if ca and ca not in out: out.append(ca)
    return out

# ---------- 3. price, paper-track, flag ----------
cursor = [0]; flagged = {}  # mint -> time of last flag
def pick(now):
    """Which mints get a DexScreener read this sweep: GMGN + young + alive first, the quiet rest by rotation."""
    with lock: items = list(coins.items())
    hot, cold = [], []
    for m, c in items:
        age = now - c["t"]; last = c["last"] or 0
        if c["src"] == "gmgn" or age < 1800 or last >= 8_000 or (c.get("vol5") or 0) > 0: hot.append(m)
        elif c["mc1"] is None and age > 3 * 3600: continue  # never got a pair in 3 hours: not worth a call
        else: cold.append(m)
    hot.sort(key=lambda m: -(coins[m]["last"] or 0))
    room = DS_BUDGET * 30 - len(hot)
    if room > 0 and cold:
        s = cursor[0] % len(cold); sel = (cold[s:] + cold[:s])[:room]; cursor[0] = s + len(sel)
    else: sel = []
    return (hot + sel)[:DS_BUDGET * 30]
def price_sol():
    try:
        p = http(f"https://api.dexscreener.com/latest/dex/tokens/{WSOL}").get("pairs") or []
        p = [x for x in p if x.get("quoteToken", {}).get("symbol") in ("USDC", "USDT") and x.get("baseToken", {}).get("address") == WSOL]
        if p: sol_usd[0] = float(max(p, key=lambda x: (x.get("liquidity") or {}).get("usd", 0))["priceUsd"])
    except Exception: pass
def sweep():
    now = time.time(); t_sw = time.time()
    if not sol_usd[0] or int(now) % 600 < 65: price_sol()
    if GMGN:
        try:
            g = gmgn_cas()
            with lock:
                for ca in g:
                    if ca not in coins:
                        cnt["gmgn_seen"] += 1
                        coins[ca] = {"t": now, "sym": None, "name": None, "src": "gmgn", "mayhem": False, "pool": None, "mcsol0": None, "mc0": None, "mc1": None, "peak": 0, "last": None, "hist": [], "seen": 0}
                    coins[ca]["gm"] = now
        except Exception as e: log(f"gmgn line: {str(e)[:80]}")
    with lock:  # forget mints older than 6 h, keep memory bounded
        for m in [m for m, c in coins.items() if now - c["t"] > KEEP_S]: del coins[m]
        for m in [m for m, t in flagged.items() if now - t > 3600]: del flagged[m]
        if len(coins) > MAX_COINS:
            for m in sorted(coins, key=lambda m: coins[m]["t"])[:len(coins) - MAX_COINS]: del coins[m]
        for m, c in coins.items():  # launch market cap in USD, from PumpPortal's SOL figure
            if c["mc0"] is None and c["mcsol0"] and sol_usd[0]: c["mc0"] = c["mcsol0"] * sol_usd[0]
    mints = pick(now); best = {}; calls = 0
    for i in range(0, len(mints), 30):
        if calls >= DS_BUDGET: break
        t_call = time.time()
        try: ps = http("https://api.dexscreener.com/latest/dex/tokens/" + ",".join(mints[i:i + 30])).get("pairs") or []
        except Exception as e:
            cnt["ds_errors"] += 1; ps = []
            if "429" in str(e): log("dexscreener 429, pausing the sweep"); time.sleep(20); break
        calls += 1; cnt["ds_calls"] += 1
        for p in ps:
            ca = (p.get("baseToken") or {}).get("address")
            if not ca: continue
            b = best.setdefault(ca, {"p": None, "oldest": None})
            if b["p"] is None or (p.get("liquidity") or {}).get("usd", 0) >= (b["p"].get("liquidity") or {}).get("usd", 0): b["p"] = p
            pc = p.get("pairCreatedAt")
            if pc and (b["oldest"] is None or pc < b["oldest"]): b["oldest"] = pc
        time.sleep(max(0, 1.0 - (time.time() - t_call)))  # at most 1 call a second = 60 a minute
    flags = []; now = time.time()
    with lock:
        for ca, b in best.items():
            c = coins.get(ca); p = b["p"]
            if not c or not p: continue
            mc = p.get("marketCap") or p.get("fdv") or 0
            c["sym"] = c["sym"] or p["baseToken"].get("symbol"); c["name"] = c["name"] or p["baseToken"].get("name")
            if c["mc1"] is None: c["mc1"] = mc; c["t1"] = now
            c["last"] = mc; c["peak"] = max(c["peak"], mc); c["dex"] = p.get("dexId"); c["seen"] += 1
            c["solq"] = (p.get("quoteToken") or {}).get("address") == WSOL
            liq = (p.get("liquidity") or {}).get("usd", 0); c["liq"] = liq
            tx = (p.get("txns") or {}).get("m5", {}); bu, se = tx.get("buys", 0), tx.get("sells", 0)
            vol5 = (p.get("volume") or {}).get("m5", 0); c["vol5"] = vol5
            c["bu"], c["se"], c["pair"] = bu, se, p.get("pairAddress")
            h = c["hist"]; h.append((now, mc)); del h[:-20]  # ~20 minutes of samples
            old = [m for t, m in h if now - t >= 480]
            soc = [x.get("url") for x in ((p.get("info") or {}).get("socials") or [])] + [x.get("url") for x in ((p.get("info") or {}).get("websites") or [])]
            if not old or c["mayhem"] or not c["solq"]: continue  # fake movers never wake anyone
            if now - flagged.get(ca, 0) < 3600: continue
            # the exact wake rule of trenches.py
            # "go full memes" (Alex, 23 Nov 08:57): the wake bar is lowered so many more movers reach the gate; the research gate
            # (holders, snipers, insiders, phishing, socials) and the retest-only entry still decide every buy
            if mc >= 15_000 and mc >= 1.3 * old[-1] and bu > se and bu >= 15 and vol5 >= 2_000 and (liq >= 10_000 or (not liq and mc >= 15_000)) and soc:  # curve coins carry no liquidity figure
                flagged[ca] = now; cnt["flags"] += 1
                flags.append({"ca": ca, "sym": p["baseToken"]["symbol"], "name": p["baseToken"].get("name"), "mc": mc, "mc10m_ago": old[-1], "liq": round(liq),
                              "vol5m": vol5, "buys5": bu, "sells5": se, "m5": (p.get("priceChange") or {}).get("m5"), "url": p.get("url"), "pair": p.get("pairAddress"),
                              "socials": soc, "src": c["src"], "at": round(now), "oldest_pair_at": b["oldest"]})
    with open(QUEUE, "a") as f:
        for x in flags: f.write(json.dumps(x) + "\n")
    # the low-cap scalper's list (Alex 24 Nov: "scalp the lower caps, 20K-100K, ready to bond"): every live SOL coin in range
    try:
        live = [{"ca": ca, "sym": c.get("sym"), "mc": c["last"], "liq": c.get("liq", 0), "bu": c.get("bu", 0), "se": c.get("se", 0), "vol5": c.get("vol5", 0), "pair": c.get("pair"), "dex": c.get("dex")}
                for ca, c in coins.items() if c.get("last") and 15_000 <= c["last"] <= 150_000 and c.get("solq") and not c.get("mayhem")]
        json.dump({"at": round(now), "coins": live}, open("/tmp/symbiote-live.json.tmp", "w")); os.replace("/tmp/symbiote-live.json.tmp", "/tmp/symbiote-live.json")
    except Exception as e: log(f"live list: {e}")
    os.utime(QUEUE, None)  # heartbeat: memeauto falls back to trenches.py when this file is older than 3 minutes
    trim_queue()
    for x in flags:
        log(f"MOVER {x['sym']} mc ${x['mc']:,.0f} (10 min ago ${x['mc10m_ago']:,.0f}) liq ${x['liq']:,.0f}")
        feed("seen", x["sym"], f"{x['sym']} moving: mc ${x['mc'] / 1e3:,.0f}K, liq ${x['liq'] / 1e3:,.0f}K", x.get("m5"))
    write_stats(len(mints), len(best), calls, time.time() - t_sw)
def trim_queue():
    try:
        L = open(QUEUE).read().splitlines()
        if len(L) > 500: open(QUEUE, "w").write("\n".join(L[-300:]) + "\n")
    except OSError: pass
started = time.time()
def write_stats(asked, priced_now, calls, secs):
    with lock: cs = list(coins.values())
    pump = [c for c in cs if c["src"] == "pump"]
    def base(c): return c["mc0"] or c["mc1"]
    priced = [c for c in cs if c["mc1"] is not None]
    def part(L):  # one block per source, so pump.fun launches are never mixed with the GMGN list
        P = [c for c in L if c["mc1"] is not None]; r = [c["last"] / base(c) - 1 for c in P if base(c) and c["last"] is not None]
        return {"coins": len(L), "priced": len(P), "moved_2x": sum(1 for c in P if base(c) and c["peak"] >= 2 * base(c)),
                "moved_5x": sum(1 for c in P if base(c) and c["peak"] >= 5 * base(c)), "reached_30k": sum(1 for c in P if c["peak"] >= 30_000),
                "rugged_80pct_off_peak": sum(1 for c in P if c["peak"] and c["last"] is not None and c["last"] <= 0.2 * c["peak"] and c["peak"] >= 1.2 * (base(c) or c["peak"])),
                "paper_avg_return": round(sum(r) / len(r), 3) if r else None, "paper_winners": sum(1 for x in r if x > 0)}
    mv = lambda k: sum(1 for c in priced if base(c) and c["peak"] >= k * base(c))
    rug = sum(1 for c in priced if c["peak"] and c["last"] is not None and c["last"] <= 0.2 * c["peak"] and c["peak"] >= 1.2 * (base(c) or c["peak"]))
    dead = sum(1 for c in priced if c["last"] is not None and base(c) and c["last"] < 0.5 * base(c))
    paper = [c["last"] / base(c) - 1 for c in priced if base(c) and c["last"] is not None]
    s = {"updated": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()), "updated_utc": int(time.time()), "running_min": round((time.time() - started) / 60, 1),
         "window": "last 6 hours of launches (rolling)", "since_start": dict(cnt),
         "tracked": len(cs), "pump_launches": len(pump), "gmgn_coins": len(cs) - len(pump),
         "mayhem": sum(1 for c in pump if c["mayhem"]), "priced": len(priced), "priced_share": round(len(priced) / max(len(cs), 1), 3),
         "migrated": sum(1 for c in priced if c.get("dex") and c["dex"] != "pumpfun"), "non_sol_quote": sum(1 for c in priced if c.get("solq") is False),
         "moved_2x": mv(2), "moved_5x": mv(5), "moved_10x": mv(10), "reached_30k": sum(1 for c in priced if c["peak"] >= 30_000),
         "rugged_80pct_off_peak": rug, "rugged_90pct_off_peak": sum(1 for c in priced if c["peak"] and c["last"] is not None and c["last"] <= 0.1 * c["peak"]),
         "below_half_of_launch": dead,
         "paper_all_coins": {"n": len(paper), "avg_return": round(sum(paper) / len(paper), 3) if paper else None,
                             "winners": sum(1 for r in paper if r > 0), "median": round(sorted(paper)[len(paper) // 2], 3) if paper else None},
         "pump_fun_launches": part(pump), "gmgn_trenches": part([c for c in cs if c["src"] == "gmgn"]),
         "flags_queued": cnt["flags"], "last_sweep": {"asked": asked, "priced": priced_now, "dexscreener_calls": calls, "seconds": round(secs, 1)}, "sol_usd": sol_usd[0]}
    try:
        os.makedirs(os.path.dirname(STATS), exist_ok=True); tmp = STATS + ".tmp"
        json.dump(s, open(tmp, "w"), indent=1); os.replace(tmp, STATS)
    except OSError as e: log(f"stats write failed: {e}")
    log(f"sweep: tracked {s['tracked']} (launches {cnt['launches']}, gmgn {s['gmgn_coins']}), asked {asked}, priced now {priced_now}, ever priced {s['priced']}, 2x {s['moved_2x']}, flags {cnt['flags']}, {calls} calls {secs:.0f}s")

time.sleep(5)  # let the socket fill first
while not MINUTES or time.time() - started < MINUTES * 60:
    t = time.time()
    try: sweep()
    except Exception as e: log(f"sweep error: {e}")
    time.sleep(max(5, 60 - (time.time() - t)))
log("symbiote stopped (time limit)")
