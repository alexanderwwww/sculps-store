# How do the proven Hyperliquid wallets actually trade BTC/ETH/SOL short-term? Read-only (public userFillsByTime + candleSnapshot).
#   python3 whales.py [--days 45]
# For every wallet in btc-whales/proven.json: rebuild round trips on BTC/ETH/SOL from fills (flat -> position -> flat), then measure
# hold time, maker share at entry and exit, where the entry sat versus the day's VWAP (15m candles, UTC day anchor), whether the entry was
# with the 1h+4h trend, the Athens hour, and the round trip's net P&L. Writes whales-behaviour.json.
import json, os, sys, time, statistics as st, datetime as dt, bisect
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rules
from readers import _post
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
A = sys.argv[1:]; DAYS = int(A[A.index("--days") + 1]) if "--days" in A else 45
info = lambda b: _post("https://api.hyperliquid.xyz/info", b)
COINS = ("BTC", "ETH", "SOL")

def fills(addr, t0):
    out = []; t = t0
    while True:
        f = info({"type": "userFillsByTime", "user": addr, "startTime": t, "aggregateByTime": True})
        if not f: break
        out += f
        if len(f) < 2000: break
        t = f[-1]["time"] + 1
        time.sleep(0.3)
    return [x for x in out if x["coin"] in COINS]

def candles(coin, iv, t0):
    out = {}; t = t0; now = int(time.time() * 1000)
    while t < now:
        c = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": t, "endTime": now}})
        if not c: break
        for x in c: out[x["t"]] = (x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"]))
        if c[-1]["t"] + 1 <= t: break
        t = c[-1]["t"] + 1
    return sorted(out.values())

def vwap_series(K):  # (t_end, vwap) per 15m bar, anchored at the UTC day
    out = []; day = None; pv = vv = 0
    for b in K:
        d = b[0] // 86_400_000
        if d != day: day = d; pv = vv = 0
        tp = (b[2] + b[3] + b[4]) / 3; pv += tp * b[5]; vv += b[5]
        out.append((b[0] + 900_000, pv / vv if vv else b[4]))
    return out

def trips(F):
    T = []; pos = {}; cur = {}
    for x in sorted(F, key=lambda x: x["time"]):
        c = x["coin"]; sz = float(x["sz"]) * (1 if x["side"] == "B" else -1); p0 = pos.get(c, 0.0); p1 = round(p0 + sz, 10)
        if p0 == 0 and p1 != 0: cur[c] = dict(coin=c, t=x["time"], side="long" if p1 > 0 else "short", px=float(x["px"]), maker_in=not x["crossed"], pnl=0.0, fees=0.0, peak=abs(p1))
        if c in cur:
            k = cur[c]; k["pnl"] += float(x.get("closedPnl") or 0); k["fees"] += float(x.get("fee") or 0); k["peak"] = max(k["peak"], abs(p1))
            if p1 == 0 or (p0 != 0 and (p0 > 0) != (p1 > 0)):
                k.update(t_out=x["time"], maker_out=not x["crossed"], px_out=float(x["px"])); T.append(k); cur.pop(c)
                if p1 != 0: cur[c] = dict(coin=c, t=x["time"], side="long" if p1 > 0 else "short", px=float(x["px"]), maker_in=not x["crossed"], pnl=0.0, fees=0.0, peak=abs(p1))
        pos[c] = p1
    return T

def main():
    P = json.load(open(os.path.join(ROOT, ".claude", "skills", "btc-whales", "proven.json")))["wallets"]
    t0 = int((time.time() - DAYS * 86400) * 1000)
    K = {c: candles(c, "15m", t0 - 30 * 86_400_000) for c in COINS}
    VW = {c: vwap_series(K[c]) for c in COINS}
    TR = {c: rules.Trend(candles(c, "1h", t0 - 10 * 86_400_000), candles(c, "4h", t0 - 20 * 86_400_000)) for c in COINS}
    res = []
    for w in P:
        if not w.get("fills", {}).get("fills"): continue
        try: F = fills(w["a"], t0)
        except Exception as e: print(w["a"][:10], "fills", e); continue
        T = [t for t in trips(F) if t["t"] >= t0]
        if len(T) < 5: continue
        rows = []
        for t in T:
            vs = VW[t["coin"]]; i = bisect.bisect_right([v[0] for v in vs], t["t"]) - 1
            vw = vs[i][1] if i >= 0 else None
            s = 1 if t["side"] == "long" else -1
            rows.append(dict(hold_min=(t["t_out"] - t["t"]) / 60000, maker_in=t["maker_in"], maker_out=t["maker_out"],
                             vs_vwap=(t["px"] - vw) / vw * s * 100 if vw else None, with_trend=TR[t["coin"]].ok(t["t"], t["side"]),
                             hour=dt.datetime.fromtimestamp(t["t"] / 1000, rules.schedule.TZ).hour, net=t["pnl"] - t["fees"], win=t["pnl"] - t["fees"] > 0))
        short = [r for r in rows if r["hold_min"] <= 240]
        def summ(R):
            if not R: return None
            v = [r["vs_vwap"] for r in R if r["vs_vwap"] is not None]
            return dict(n=len(R), win=round(sum(r["win"] for r in R) / len(R), 2), net_usd=round(sum(r["net"] for r in R)),
                        hold_med_min=round(st.median(r["hold_min"] for r in R), 1), maker_in=round(sum(r["maker_in"] for r in R) / len(R), 2),
                        maker_out=round(sum(r["maker_out"] for r in R) / len(R), 2), entry_vs_vwap_med_pct=round(st.median(v), 3) if v else None,
                        entry_below_vwap_share=round(sum(x < 0 for x in v) / len(v), 2) if v else None,
                        with_trend=round(sum(r["with_trend"] for r in R) / len(R), 2),
                        in_windows=round(sum(15 <= r["hour"] < 19 or r["hour"] >= 22 or r["hour"] < 1 for r in R) / len(R), 2))
        res.append(dict(a=w["a"], style=w.get("style"), copyable=w.get("copyable"), all=summ(rows), short_le_4h=summ(short)))
        print(w["a"][:10], w.get("style"), "all", summ(rows), "\n           <=4h", summ(short), flush=True)
    win = [r for r in res if r["short_le_4h"] and r["short_le_4h"]["net_usd"] > 0 and r["short_le_4h"]["n"] >= 10]
    agg = {}
    if win:
        for k in ("hold_med_min", "maker_in", "maker_out", "entry_vs_vwap_med_pct", "entry_below_vwap_share", "with_trend", "in_windows", "win"):
            vals = [r["short_le_4h"][k] for r in win if r["short_le_4h"][k] is not None]
            agg[k] = round(st.median(vals), 3) if vals else None
    out = dict(at=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), days=DAYS, wallets=res, profitable_short_term=len(win), median_of_profitable=agg)
    json.dump(out, open(os.path.join(HERE, "whales-behaviour.json"), "w"), indent=1)
    print("PROFITABLE SHORT-TERM WALLETS:", len(win), "median behaviour:", agg)

if __name__ == "__main__": main()
