# Whales on the big BTC dips and lifts of the last 6 months (Hyperliquid, public data only).
# Whales: our named ones (Ninja, Tier S #2, Tier A #10) + the 15 biggest all-time winners on the Hyperliquid leaderboard with
# $5M+ in the account. For each: every BTC fill in 6 months (userFillsByTime, paged). Big moves: BTC days that moved 4%+ or
# 4h candles that moved 3%+. Then: what each whale did in the 24h BEFORE the move and DURING it, and who was right.
import json, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens"); OUT = "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad"
def hl(b):
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(b).encode(), {"content-type": "application/json"}), timeout=30))
        except Exception: time.sleep(2 + 3 * k)
    return []
now = int(time.time() * 1000); start = now - 183 * 86400000
lb = json.load(open(f"{OUT}/lb.json"))
W = {"0x1f250df59a777d61cb8bd043c12970f3afe4f925": "Ninja", "0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00": "Tier S #2", "0xfc667adba8d4837586078f4fdcdc29804337ca06": "Tier A #10"}
for r in sorted([r for r in lb if r["acct"] >= 5e6 and r["allTime"][1] > 0], key=lambda r: -r["allTime"][0])[:15]: W.setdefault(r["a"], f"LB {r['allTime'][0] / 1e6:.0f}M")
fills = {}
for a, name in W.items():
    F, t = [], start
    while t < now:
        part = hl({"type": "userFillsByTime", "user": a, "startTime": t, "endTime": now, "aggregateByTime": True}) or []
        part = [f for f in part if f.get("coin") == "BTC" or True]
        if not part: break
        F += [f for f in part if f["coin"] == "BTC"]; nt = max(f["time"] for f in part) + 1
        if nt <= t or len(part) < 1500: break
        t = nt; time.sleep(0.4)
    fills[a] = F; print(f"{name:12s} {a[:10]} BTC fills {len(F)}", flush=True)
json.dump({"W": W, "fills": fills}, open(f"{OUT}/whale_fills.json", "w"))
C4 = hl({"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "4h", "startTime": start, "endTime": now}})
D1 = hl({"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "1d", "startTime": start, "endTime": now}})
ev = []
for c in D1:
    r = (float(c["c"]) / float(c["o"]) - 1) * 100
    if abs(r) >= 4: ev.append((c["t"], c["T"], r, "day"))
for c in C4:
    r = (float(c["c"]) / float(c["o"]) - 1) * 100
    if abs(r) >= 3 and not any(e[0] <= c["t"] < e[1] for e in ev): ev.append((c["t"], c["T"], r, "4h"))
ev.sort()
def flow(F, a, b):  # net USD: + bought (open long / close short), - sold
    s = 0
    for f in F:
        if a <= f["time"] < b: s += (1 if f["side"] == "B" else -1) * float(f["sz"]) * float(f["px"])
    return s
print(f"\n{len(ev)} big moves in 6 months (BTC day 4%+ or 4h 3%+). Whale net flow in USD: 24h BEFORE | DURING", flush=True)
score = {a: [0, 0] for a in W}
for t0, t1, r, kind in ev:
    line = f"{dt.datetime.fromtimestamp(t0 / 1000, ATH):%Y-%m-%d %H:%M} {kind} {r:+.1f}% |"
    for a, name in W.items():
        b = flow(fills[a], t0 - 86400000, t0); d = flow(fills[a], t0, t1)
        if abs(b) >= 2e6: score[a][0] += 1; score[a][1] += (b > 0) == (r > 0)
        if abs(b) >= 5e6 or abs(d) >= 5e6: line += f" {name}: {b / 1e6:+.0f}M/{d / 1e6:+.0f}M"
    print(line)
print("\nwho was positioned RIGHT in the 24h before a big move (net flow $2M+ the same way as the move):")
for a, (n, ok) in sorted(score.items(), key=lambda x: -x[1][0]):
    if n: print(f"  {W[a]:12s} {a[:10]}: {ok}/{n} right ({100 * ok / n:.0f}%)")
# who is positioned NOW
print("\nopen BTC positions now:")
for a, name in W.items():
    s = hl({"type": "clearinghouseState", "user": a}) or {}
    for p in s.get("assetPositions", []):
        q = p["position"]
        if q["coin"] == "BTC": print(f"  {name:12s} {'LONG' if float(q['szi']) > 0 else 'SHORT'} {abs(float(q['szi'])):.1f} BTC (${abs(float(q['positionValue'])) / 1e6:.1f}M) entry {q['entryPx']} uPnL ${float(q['unrealizedPnl']) / 1e3:+.0f}K")
