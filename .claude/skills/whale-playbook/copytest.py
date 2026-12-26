# ΑΠΟΛΛΩΝ
# Does copying a whale's big opens pay, after fees? (Alex 2026-11-22: "find major positions that are for sure and there
# we drop size".) For each burst of opens >= MIN_USD by a wallet on one coin within an hour, enter the same side at the
# close of the 15m candle that contains the burst's last fill, with fixed stop/target in %, taker fees both ways.
# Run: python3 -I .claude/skills/whale-playbook/copytest.py
import json, time, urllib.request
from datetime import datetime, timezone, timedelta
HL = "https://api.hyperliquid.xyz/info"
def post(b):
    r = urllib.request.Request(HL, data=json.dumps(b).encode(), headers={"content-type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))
WALLETS = {"Ninja": "0x1f250df59a777d61cb8bd043c12970f3afe4f925", "Tier S #2": "0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00", "Tier A #10": "0xfc667adba8d4837586078f4fdcdc29804337ca06"}
MIN_USD = 3e6; COST = 0.00045 * 2 + 0.0002; DAYS = 50
now = int(time.time() * 1000); start = now - DAYS * 864e5
def fills(a):
    out, t0 = [], int(start)
    while True:
        f = post({"type": "userFillsByTime", "user": a, "startTime": t0, "endTime": now, "aggregateByTime": True})
        if not f: break
        out += f
        if len(f) < 2000: break
        t0 = f[-1]["time"] + 1
    return out
CANDLES = {}
def candles(coin):
    if coin not in CANDLES:
        c = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "15m", "startTime": int(start), "endTime": now}})
        CANDLES[coin] = [(x["t"], float(x["h"]), float(x["l"]), float(x["c"])) for x in c]
    return CANDLES[coin]
def outcome(coin, at, side, stop_pct, tgt_pct):
    C = candles(coin); k = next((i for i, x in enumerate(C) if x[0] <= at < x[0] + 9e5), None)
    if k is None: return None
    e = C[k][3]; s = 1 if side == "long" else -1; stop = e * (1 - s * stop_pct); tgt = e * (1 + s * tgt_pct)
    for t, h, l, c in C[k + 1:]:
        if (s == 1 and l <= stop) or (s == -1 and h >= stop): return -1 - COST / stop_pct
        if (s == 1 and h >= tgt) or (s == -1 and l <= tgt): return tgt_pct / stop_pct - COST / stop_pct
    return None
for name, a in WALLETS.items():
    F = [f for f in fills(a) if f["dir"] in ("Open Long", "Open Short") and not f["coin"].startswith("@")]
    bursts = []  # (coin, side, usd, last_time)
    for f in sorted(F, key=lambda x: x["time"]):
        side = "long" if f["dir"] == "Open Long" else "short"; usd = float(f["sz"]) * float(f["px"])
        b = bursts[-1] if bursts else None
        if b and b[0] == f["coin"] and b[1] == side and f["time"] - b[3] < 3600e3: bursts[-1] = (b[0], side, b[2] + usd, f["time"])
        else: bursts.append((f["coin"], side, usd, f["time"]))
    big = [b for b in bursts if b[2] >= MIN_USD and b[0] in ("BTC", "ETH", "SOL", "XRP")]
    print(f"\n{name}: {len(F)} open fills in {DAYS}d, {len(big)} bursts >= ${MIN_USD/1e6:.0f}M on BTC/ETH/SOL/XRP")
    for sp, tp in [(0.005, 0.01), (0.01, 0.02), (0.01, 0.03), (0.02, 0.04)]:
        r = [outcome(c, t, s, sp, tp) for c, s, u, t in big]; r = [x for x in r if x is not None]
        if r: print(f"  stop {sp*100:.1f}% target {tp*100:.1f}%: {len(r)} trades, win {sum(1 for x in r if x > 0)/len(r):.0%}, net {sum(r)/len(r):+.2f}R per trade, total {sum(r):+.1f}R")
    for c, s, u, t in big[-6:]:
        print("   ", (datetime.fromtimestamp(t / 1000, timezone.utc) + timedelta(hours=2)).strftime("%d %b %H:%M"), c, s, f"${u/1e6:.1f}M")

# Is it Ninja, or just the trend? Same coins, same sides, same stop/target, random times in the same 50 days.
import random
random.seed(11)
F = [f for f in fills(WALLETS["Ninja"]) if f["dir"] in ("Open Long", "Open Short") and not f["coin"].startswith("@")]
sides = [("long" if f["dir"] == "Open Long" else "short", f["coin"]) for f in F if f["coin"] in ("BTC", "ETH", "SOL", "XRP")]
print("\nNinja's opens by side:", {s: sum(1 for x, _ in sides if x == s) for s in ("long", "short")})
for sp, tp in [(0.02, 0.04)]:
    for label, pick in [("random time, Ninja's side mix", lambda: random.choice(sides)), ("random time, always short", lambda: ("short", random.choice(["BTC", "ETH", "SOL", "XRP"])))]:
        res = []
        for _ in range(3000):
            s, c = pick(); C = candles(c); k = random.randrange(0, len(C) - 200); r = outcome(c, C[k][0] + 1, s, sp, tp)
            if r is not None: res.append(r)
        print(f"  {label}: stop {sp*100:.0f}% target {tp*100:.0f}%: {len(res)} trades, win {sum(1 for x in res if x > 0)/len(res):.0%}, net {sum(res)/len(res):+.2f}R")
for c in ("BTC", "ETH", "SOL", "XRP"):
    C = candles(c); print(f"  {c} over the 50 days: {C[0][3]:.4g} -> {C[-1][3]:.4g} ({(C[-1][3]/C[0][3]-1)*100:+.1f}%)")
