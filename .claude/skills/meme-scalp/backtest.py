# ΑΠΟΛΛΩΝ
# Which meme scalping rule wins after costs? Solana trending/top pools from GeckoTerminal, 5m candles (~3 days each),
# round-trip cost 5% (GMGN fee ~1% each way + token tax + priority/slippage). Run: python3 -I backtest.py
import json, time, urllib.request, random, statistics
G = "https://api.geckoterminal.com/api/v2"
def get(u):
    for _ in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"accept": "application/json", "user-agent": "research"}), timeout=30))
        except Exception: time.sleep(3)
    return {}
pools = []
for path in ["networks/solana/trending_pools?page=1", "networks/solana/trending_pools?page=2", "networks/solana/pools?page=1&sort=h24_volume_usd_desc"]:
    for p in get(f"{G}/{path}").get("data", []):
        a = p["attributes"]; liq = float(a.get("reserve_in_usd") or 0)
        name = a.get("name", "")
        if liq > 50_000 and not any(x in name for x in ("USDC", "USDT", "SOL / USD")) and p["id"] not in [q[0] for q in pools]: pools.append((p["id"].split("_", 1)[1], name, liq))
    time.sleep(1.5)
pools = pools[:35]
COST = 0.05
def candles(addr):
    d = get(f"{G}/networks/solana/pools/{addr}/ohlcv/minute?aggregate=5&limit=1000&currency=usd")
    l = (d.get("data") or {}).get("attributes", {}).get("ohlcv_list", [])
    return sorted([(int(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5])) for x in l])  # t o h l c v
def sim(C, i, tp, sl, hold=24):
    e = C[i + 1][1] if i + 1 < len(C) else None
    if not e: return None
    for k in range(i + 1, min(len(C), i + 1 + hold)):
        t, o, h, l, c, v = C[k]
        if l <= e * (1 - sl): return -sl - COST
        if h >= e * (1 + tp): return tp - COST
    return C[min(len(C) - 1, i + hold)][4] / e - 1 - COST
def ladder(C, i, sl=0.10, steps=((0.10, 0.25), (0.20, 0.25), (0.40, 0.25)), trail=0.20, hold=72):
    # Alex: take profit in steps (10%, 20%, 40% …), let the rest run with a trailing stop (a 10,000% runner stays in)
    e = C[i + 1][1] if i + 1 < len(C) else None
    if not e: return None
    left, got, peak, stop, k0 = 1.0, 0.0, e, e * (1 - sl), i + 1
    nxt = list(steps)
    for k in range(k0, min(len(C), k0 + hold)):
        t, o, h, l, c, v = C[k]
        if l <= stop: return got + left * (stop / e - 1) - COST
        while nxt and h >= e * (1 + nxt[0][0]): g, f = nxt.pop(0); got += f * g; left -= f; stop = max(stop, e)  # after the first step the stop goes to break-even
        peak = max(peak, h)
        if not nxt: stop = max(stop, peak * (1 - trail))
    return got + left * (C[min(len(C) - 1, k0 + hold - 1)][4] / e - 1) - COST
RULES = {
  "dip-and-hold (1h -20%, 5m green, vol up)": lambda C, i: C[i][4] < C[i - 12][4] * 0.80 and C[i][4] > C[i][1] * 1.02 and C[i][5] > statistics.mean(x[5] for x in C[i - 12:i]) and C[i - 1][4] > C[i - 1][1] * 0.0,
  "deep dip -35% then 2 green 5m": lambda C, i: C[i][4] < max(x[2] for x in C[i - 24:i]) * 0.65 and C[i][4] > C[i][1] and C[i - 1][4] > C[i - 1][1],
  "momentum breakout (5m +8%, 3x volume)": lambda C, i: C[i][4] > C[i][1] * 1.08 and C[i][5] > 3 * statistics.mean(x[5] for x in C[i - 12:i]),
  "pullback in uptrend (6h +30%, 5m -6% red)": lambda C, i: C[i][4] > C[i - 72][4] * 1.3 and C[i][4] < C[i][1] * 0.94,
  "random entry": lambda C, i: random.random() < 0.02,
}
EXITS = [(0.10, 0.08), (0.15, 0.10), (0.25, 0.12), (0.40, 0.15)]
res = {(r, e): [] for r in RULES for e in EXITS}; random.seed(5); n = 0
for addr, name, liq in pools:
    C = candles(addr); time.sleep(2.1)
    if len(C) < 200: continue
    n += 1
    for r, f in RULES.items():
        i = 80
        while i < len(C) - 2:
            try: hit = f(C, i)
            except Exception: hit = False
            if hit:
                for e in EXITS:
                    x = sim(C, i, *e)
                    if x is not None: res[(r, e)].append(x)
                x = ladder(C, i)
                if x is not None: res.setdefault((r, "ladder"), []).append(x)
                i += 12  # one trade per hour per coin per rule
            else: i += 1
print(f"{n} pools, cost {COST*100:.0f}% round trip")
for r in RULES:
    x = res.get((r, "ladder"), [])
    if x: print(f"{r:45s} LADDER 10/20/40% + trail 20%, stop -10% -> break-even: {len(x):4d} trades, win {sum(1 for v in x if v>0)/len(x):4.0%}, avg {statistics.mean(x)*100:+5.1f}% net, best {max(x)*100:+.0f}%")
for r in RULES:
    for e in EXITS:
        x = res[(r, e)]
        if x: print(f"{r:45s} TP {e[0]*100:3.0f}% SL {e[1]*100:3.0f}%: {len(x):4d} trades, win {sum(1 for v in x if v>0)/len(x):4.0%}, avg {statistics.mean(x)*100:+5.1f}% net, median {statistics.median(x)*100:+5.1f}%")
