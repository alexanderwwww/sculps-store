# Whale tiers by LONG-TERM proof (Alex, 23 Nov 2026: "tier the whales, the best one wins and we can copy him if he proves himself
# long term"). Hyperliquid leaderboard, accounts with $1M+: a whale counts only if it made money all-time AND this month AND this
# week, with real trading volume (not a passive holder). Score = all-time profit, then consistency. Then what each one holds now.
import json, time, urllib.request
def get(u, b=None): return json.load(urllib.request.urlopen(urllib.request.Request(u, data=b, headers={"content-type": "application/json", "user-agent": "x"}), timeout=60))
rows = get("https://stats-data.hyperliquid.xyz/Mainnet/leaderboard")["leaderboardRows"]
def w(r, k):
    for n, v in r["windowPerformances"]:
        if n == k: return float(v["pnl"]), float(v["vlm"]), float(v.get("roi") or 0)
    return 0, 0, 0
P = []
for r in rows:
    acct = float(r["accountValue"]); at, av, aroi = w(r, "allTime"); m, mv, _ = w(r, "month"); wk, wv, _ = w(r, "week")
    if acct < 1e6 or av <= 0 or mv <= 0: continue
    if at > 0 and m > 0 and wk > 0: P.append((r["ethAddress"], acct, at, m, wk, aroi, mv))
P.sort(key=lambda x: -x[2])
tier = lambda at: "S" if at >= 50e6 else "A" if at >= 10e6 else "B" if at >= 2e6 else "C"
print(f"{len(P)} whales made money all-time, this month AND this week, with $1M+ accounts\n")
out = []
for a, acct, at, m, wk, roi, mv in P[:20]:
    s = get("https://api.hyperliquid.xyz/info", json.dumps({"type": "clearinghouseState", "user": a}).encode())
    pos = [(p["position"]["coin"], float(p["position"]["szi"]), float(p["position"]["positionValue"]), float(p["position"]["unrealizedPnl"])) for p in s.get("assetPositions", [])]
    pos.sort(key=lambda x: -abs(x[2])); time.sleep(0.3)
    hold = ", ".join(f"{c} {'L' if q > 0 else 'S'} ${v / 1e6:.1f}M" for c, q, v, u in pos[:4]) or "flat"
    print(f"Tier {tier(at)} {a[:10]} all-time ${at / 1e6:,.1f}M  month ${m / 1e6:+.1f}M  week ${wk / 1e6:+.1f}M  acct ${acct / 1e6:.1f}M | {hold}")
    out.append({"a": a, "tier": tier(at), "allTime": at, "month": m, "week": wk, "acct": acct, "pos": pos[:6]})
json.dump({"at": time.strftime("%Y-%m-%d %H:%M"), "whales": out}, open("tiers.json", "w"), indent=1)
btc = [(o["tier"], o["a"][:10], q, v) for o in out for c, q, v, u in o["pos"] if c == "BTC"]
L = sum(v for _, _, q, v in btc if q > 0); S = sum(v for _, _, q, v in btc if q < 0)
print(f"\nproven whales on BTC now: LONG ${L / 1e6:.1f}M vs SHORT ${S / 1e6:.1f}M")
