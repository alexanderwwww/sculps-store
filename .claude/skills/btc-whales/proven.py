#!/usr/bin/env python3
"""proven.py - which Hyperliquid whales are worth copying on LONG-TERM proof.

Read-only. Public endpoints only, no keys, no orders.
Wallets: the 20 in tiers.json + every leaderboard row with allTime pnl >= $20M,
month pnl > 0, week pnl > 0, allTime volume > 0.

Per wallet:
  portfolio (allTime pnlHistory, ~weekly samples since the account's first trade):
    months, losing months, share of weeks positive, max drawdown of account value
    (raw, includes deposits/withdrawals) and max drawdown of the pnl curve
    (peak-to-trough of cumulative pnl, $ and % of account value at the peak).
  fills (userFillsByTime, aggregateByTime, the last <=10,000 fills the API keeps):
    BTC/ETH/SOL perp round trips rebuilt from startPosition (flat -> flat or flip):
    win rate, median/mean hold time; fills per day, maker share.
  style: MM/HFT (not copyable) vs directional.
Writes proven.json beside this file.
"""
import json, time, statistics, urllib.request, datetime, os
from zoneinfo import ZoneInfo

API = "https://api.hyperliquid.xyz/info"
LB = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
HERE = os.path.dirname(os.path.abspath(__file__))
ATH = ZoneInfo("Europe/Athens")
SLEEP = 0.3
DEADLINE = time.time() + 7 * 60          # whole run must finish under 8 min
MAX_PAGES = 5                            # 5 x 2000 = the API's 10,000-fill history
MAJORS = ("BTC", "ETH", "SOL")


def post(body, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(API, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            out = json.load(urllib.request.urlopen(req, timeout=60))
            time.sleep(SLEEP)
            return out
        except Exception as e:
            time.sleep(2 + 2 * i)
            err = e
    raise err


def athens(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, ATH).strftime("%Y-%m-%d %H:%M")


# ---------- portfolio metrics ----------
def portfolio_metrics(p):
    w = dict(p).get("allTime") or {}
    pnl = [(t, float(v)) for t, v in w.get("pnlHistory", [])]
    av = [(t, float(v)) for t, v in w.get("accountValueHistory", [])]
    if len(pnl) < 3:
        return {"error": "no history"}
    # weekly: last pnl per ISO week, diff
    def bucket(key):
        b = {}
        for t, v in pnl:
            b[key(datetime.datetime.utcfromtimestamp(t / 1000))] = v
        ks = sorted(b)
        vals = [b[k] for k in ks]
        diffs = [vals[0]] + [vals[i] - vals[i - 1] for i in range(1, len(vals))]
        return ks, diffs
    _, wk = bucket(lambda d: d.isocalendar()[:2])
    mk, mo = bucket(lambda d: (d.year, d.month))
    wk_nz = [x for x in wk if abs(x) > 1]           # ignore dead (flat) weeks
    # pnl-curve drawdown
    peak, peak_i, dd, dd_pct = -1e18, 0, 0.0, 0.0
    avd = dict(av)
    for t, v in pnl:
        if v > peak:
            peak, peak_t = v, t
        d = peak - v
        if d > dd:
            dd = d
            base = max(avd.get(peak_t, 0.0), 1.0)
            dd_pct = d / base
    # raw account value drawdown
    pk, rawdd = 0.0, 0.0
    for _, v in av:
        pk = max(pk, v)
        if pk > 0:
            rawdd = max(rawdd, (pk - v) / pk)
    return {
        "first": athens(pnl[0][0]),
        "months": len(mo),
        "losing_months": sum(1 for x in mo if x < 0),
        "monthly_pnl": {f"{y}-{m:02d}": round(x) for (y, m), x in zip(mk, mo)},
        "weeks": len(wk_nz),
        "weeks_pos_share": round(sum(1 for x in wk_nz if x > 0) / len(wk_nz), 3) if wk_nz else None,
        "allTime_pnl": round(pnl[-1][1]),
        "pnl_max_dd_usd": round(dd),
        "pnl_max_dd_pct_of_acct": round(dd_pct, 3),
        "acct_value_max_dd_raw": round(rawdd, 3),   # includes withdrawals, so overstates
        "pnl_to_dd": round(pnl[-1][1] / dd, 2) if dd > 0 else None,
        "allTime_vlm": round(float(w.get("vlm", 0))),
        "acct_now": round(av[-1][1]) if av else None,
    }


# ---------- fills ----------
def get_fills(a):
    now = int(time.time() * 1000)
    start, out = now - 400 * 86400000, []
    for _ in range(MAX_PAGES):
        if time.time() > DEADLINE:
            break
        f = post({"type": "userFillsByTime", "user": a, "startTime": start,
                  "endTime": now, "aggregateByTime": True})
        if not f:
            break
        out += f
        if len(f) < 2000:
            break
        start = f[-1]["time"] + 1
    return out


def fill_metrics(fills):
    if not fills:
        return {"fills": 0}
    fills.sort(key=lambda x: x["time"])
    span_d = max((fills[-1]["time"] - fills[0]["time"]) / 86400000, 1 / 24)
    maker = sum(1 for f in fills if not f.get("crossed")) / len(fills)
    gaps = [(fills[i]["time"] - fills[i - 1]["time"]) / 1000 for i in range(1, len(fills))]
    coins = {}
    for f in fills:
        coins[f["coin"]] = coins.get(f["coin"], 0) + 1
    # round trips on BTC/ETH/SOL perps
    trades = []
    for c in MAJORS:
        open_t, acc, live = None, 0.0, False
        for f in (x for x in fills if x["coin"] == c):
            s0 = float(f["startPosition"])
            dz = float(f["sz"]) * (1 if f["side"] == "B" else -1)
            s1 = s0 + dz
            eps = 1e-9 * max(abs(s0), abs(s1), 1)
            if not live:
                if abs(s0) <= eps and abs(s1) > eps:     # opened from flat inside window
                    open_t, acc, live = f["time"], -float(f["fee"]), True
                continue
            acc += float(f["closedPnl"]) - float(f["fee"])
            if abs(s1) <= eps or (s0 > 0) != (s1 > 0):  # flat or flipped
                trades.append((c, acc, (f["time"] - open_t) / 3600))
                if abs(s1) > eps:                        # flip opens a new one
                    open_t, acc = f["time"], 0.0
                else:
                    live = False
    closes = [float(f["closedPnl"]) for f in fills
              if f["coin"] in MAJORS and float(f["closedPnl"]) != 0]
    holds = [h for _, _, h in trades]
    return {
        "fills": len(fills),
        "window": f"{athens(fills[0]['time'])} -> {athens(fills[-1]['time'])}",
        "window_days": round(span_d, 2),
        "fills_per_day": round(len(fills) / span_d),
        "maker_share": round(maker, 3),
        "median_gap_s": round(statistics.median(gaps), 1) if gaps else None,
        "top_coins": sorted(coins.items(), key=lambda x: -x[1])[:5],
        "major_trades": len(trades),
        "major_win_rate": round(sum(1 for t in trades if t[1] > 0) / len(trades), 3) if trades else None,
        "major_trade_pnl": round(sum(t[1] for t in trades)),
        "hold_h_median": round(statistics.median(holds), 2) if holds else None,
        "hold_h_mean": round(statistics.mean(holds), 2) if holds else None,
        "major_closing_fill_win_rate": round(sum(1 for x in closes if x > 0) / len(closes), 3) if closes else None,
    }


def style(fm, pm):
    if not fm.get("fills"):
        return "unknown (no fills)"
    fpd, mk = fm["fills_per_day"], fm["maker_share"]
    hold = fm.get("hold_h_median")
    turnover = pm.get("allTime_vlm", 0) / max(pm.get("acct_now") or 1, 1)
    if fpd >= 2000 or (fpd >= 300 and mk >= 0.7):
        return "MM/HFT"
    if hold is not None and fm["major_trades"] >= 30 and hold < 0.25:
        return "HFT/scalper"
    if mk >= 0.85 and fpd >= 100:
        return "MM-like"
    if turnover > 5000 and fpd >= 300:
        return "MM/HFT"
    return "directional"


def main():
    t0 = time.time()
    tiers = json.load(open(os.path.join(HERE, "tiers.json")))
    wallets = {w["a"].lower(): {"src": "tiers", "tier": w.get("tier")} for w in tiers["whales"]}
    lb = json.load(urllib.request.urlopen(LB, timeout=120))["leaderboardRows"]
    for r in lb:
        wp = {k: v for k, v in r["windowPerformances"]}
        at, mo, wk = (float(wp[k]["pnl"]) for k in ("allTime", "month", "week"))
        if at >= 20e6 and mo > 0 and wk > 0 and float(wp["allTime"]["vlm"]) > 0:
            a = r["ethAddress"].lower()
            wallets.setdefault(a, {"src": "leaderboard"})
            wallets[a]["name"] = r.get("displayName")
    print(f"{len(wallets)} wallets")
    rows = []
    for i, (a, meta) in enumerate(wallets.items()):
        row = {"a": a, **meta}
        try:
            row["portfolio"] = pm = portfolio_metrics(post({"type": "portfolio", "user": a}))
            cs = post({"type": "clearinghouseState", "user": a})
            row["open_positions"] = [[p["position"]["coin"], p["position"]["szi"],
                                      round(float(p["position"]["positionValue"]))]
                                     for p in cs.get("assetPositions", [])][:8]
            row["fills"] = fm = fill_metrics(get_fills(a)) if time.time() < DEADLINE else {"fills": 0, "skipped": "deadline"}
            row["style"] = style(fm, pm)
        except Exception as e:
            row["error"] = str(e)
        rows.append(row)
        print(i + 1, a[:10], row.get("style"), round(time.time() - t0), "s", flush=True)

    def score(r):
        pm, fm = r.get("portfolio", {}), r.get("fills", {})
        if not pm.get("months"):
            return -1
        lm = pm["losing_months"] / pm["months"]
        wp = pm.get("weeks_pos_share") or 0
        cal = min((pm.get("pnl_to_dd") or 0) / 10, 1)
        age = min(pm["months"] / 12, 1)
        return round(age * (0.35 * wp + 0.35 * (1 - lm) + 0.3 * cal), 4)

    for r in rows:
        r["score"] = score(r)
        r["copyable"] = r.get("style") == "directional" and (r.get("portfolio", {}).get("months") or 0) >= 6
    rows.sort(key=lambda r: (r["copyable"], r["score"]), reverse=True)
    out = {"at": datetime.datetime.now(ATH).strftime("%Y-%m-%d %H:%M Athens"),
           "note": "score = history-age weight x (0.35 share of weeks positive + 0.35 share of months not losing + 0.3 min(pnl/maxDD/10,1)); "
                   "copyable = directional style and >= 6 months of history. pnl curve DD excludes deposits/withdrawals; raw acct DD does not.",
           "runtime_s": round(time.time() - t0),
           "wallets": rows}
    json.dump(out, open(os.path.join(HERE, "proven.json"), "w"), indent=1)
    print("runtime", out["runtime_s"], "s")


if __name__ == "__main__":
    main()
