# Today's bear regime for BTC from LIVE Hyperliquid public candles (read-only, no keys, no orders): the five regimes of bearshorts.py,
# the key levels (prior UTC day high/low, weekly open, daily SMA20/50, 4h EMA50, today's VWAP), and the proven whales' BTC net
# (tiers.json addresses, positions re-read live from Hyperliquid clearinghouseState).
#   python3 bearnow.py        -> printed + bearnow.json
import datetime as dt, json, os, sys, time, urllib.request
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bearshorts as bs, chartcanon as cc
DAY = 86_400_000; MIN = 60_000; TZ = bs.TZ
TIERS = os.path.join(HERE, "..", "..", "..", ".claude", "skills", "btc-whales", "tiers.json")

def post(b): return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=json.dumps(b).encode(),
                                                                         headers={"content-type": "application/json"}), timeout=30))
def candles(iv, start):
    out = []; s = start
    while True:
        r = post({"type": "candleSnapshot", "req": {"coin": "BTC", "interval": iv, "startTime": s}})
        if not r: break
        out += r; last = r[-1]["t"]
        if len(r) < 500 or last <= s: break
        s = last + 1
    d = {x["t"]: x for x in out}; ks = sorted(d)
    return dict(t=np.array(ks, np.int64), o=np.array([float(d[k]["o"]) for k in ks]), h=np.array([float(d[k]["h"]) for k in ks]),
                l=np.array([float(d[k]["l"]) for k in ks]), c=np.array([float(d[k]["c"]) for k in ks]), v=np.array([float(d[k]["v"]) for k in ks]))

def main():
    now = int(time.time() * 1000)
    D = candles("1d", now - 120 * DAY); H4 = candles("4h", now - 60 * DAY); M1 = candles("1m", now - 8 * 60 * MIN)
    today = now // DAY; closed = D["t"] // DAY < today  # closed daily bars only
    c = D["c"][closed]; h = D["h"][closed]; l = D["l"][closed]; dts = D["t"][closed]
    s20 = c[-20:].mean(); s50 = c[-50:].mean(); s20p = c[-21:-1].mean()
    a = c[-1] < s20; b = c[-1] < s50 and s20 < s50
    ph = cc.pivots(h, 2, 2, "hi"); pl = cc.pivots(l, 2, 2, "lo"); ph = ph[ph + 2 <= len(c) - 1]; pl = pl[pl + 2 <= len(c) - 1]
    lh = h[ph[-1]] < h[ph[-2]]; ll = l[pl[-1]] < l[pl[-2]]; cc_ = lh and ll and c[-1] < h[ph[-1]]
    k4 = H4["t"] + 240 * MIN <= now; e50 = bs.ema(H4["c"][k4], 50); d_ = H4["c"][k4][-1] < e50[-1] and a
    wk = (today - ((today - 4) % 7)) * DAY; wopen = float(D["o"][D["t"] == wk][0]) if (D["t"] == wk).any() else None
    last = float(M1["c"][-1]); e_ = wopen is not None and last < wopen and a
    M1d = candles("1m", today * DAY); m = M1d["t"] >= today * DAY; M1 = dict(M1); tp = (M1d["h"][m] + M1d["l"][m] + M1d["c"][m]) / 3; vw = float((tp * M1d["v"][m]).sum() / M1d["v"][m].sum())
    f = lambda ms: dt.datetime.fromtimestamp(ms / 1000, TZ).strftime("%a %d %b %H:%M Athens")
    out = dict(read_at=f(now), btc=last, regimes=dict(a=bool(a), b=bool(b), c=bool(cc_), d=bool(d_), e=bool(e_)),
               levels=dict(prior_day=dt.datetime.fromtimestamp(dts[-1] / 1000, dt.timezone.utc).strftime("%Y-%m-%d"), prior_day_high=float(h[-1]),
                           prior_day_low=float(l[-1]), prior_day_close=float(c[-1]), today_high=float(M1d["h"][m].max()), today_low=float(M1d["l"][m].min()),
                           weekly_open=wopen, sma20=round(s20, 1), sma20_yesterday=round(s20p, 1), sma50=round(s50, 1), ema50_4h=round(float(e50[-1]), 1),
                           last_4h_close=float(H4["c"][k4][-1]), vwap_today_utc=round(vw, 1),
                           swing_highs=[float(h[ph[-2]]), float(h[ph[-1]])], swing_lows=[float(l[pl[-2]]), float(l[pl[-1]])],
                           low_120d=float(l.min()), high_120d=float(h.max())))
    K15 = cc.agg(M1, 15); k = K15["t"] + 15 * MIN <= now; hi15 = float(K15["h"][k][-16:].max()); lo15 = float(K15["l"][k][-16:].min())
    out["rule1_15m_range_last4h"] = dict(high=hi15, low=lo15, height_pct=round((hi15 - lo15) / lo15 * 100, 2), valid_height=0.4 <= (hi15 - lo15) / lo15 * 100 <= 3.0,
                                         short_trigger=f"15m close below {lo15:g}, then a red 15m retest candle that tags {lo15 * (1 - 0.0015):.0f}-{lo15:g}+ and closes below {lo15:g}")
    T = json.load(open(TIERS)); L = S = 0.0; rows = []
    for w in T["whales"]:
        try:
            st = post({"type": "clearinghouseState", "user": w["a"]}); time.sleep(0.25)
            for p in st.get("assetPositions", []):
                if p["position"]["coin"] == "BTC":
                    q = float(p["position"]["szi"]); v = float(p["position"]["positionValue"]); rows.append((w["tier"], w["a"][:10], q, v, float(p["position"]["entryPx"])))
                    if q > 0: L += v
                    else: S += v
        except Exception as ex: rows.append((w["tier"], w["a"][:10], None, str(ex), None))
    Lf = sum(p[2] for w in T["whales"] for p in w["pos"] if p[0] == "BTC" and p[1] > 0); Sf = sum(p[2] for w in T["whales"] for p in w["pos"] if p[0] == "BTC" and p[1] < 0)
    out["whales"] = dict(tiers_file_at=T["at"], file_btc_long_usd=round(Lf), file_btc_short_usd=round(Sf), live_btc_long_usd=round(L), live_btc_short_usd=round(S),
                         live_rows=[dict(tier=r[0], a=r[1], btc=r[2], usd=r[3], entry=r[4]) for r in sorted(rows, key=lambda r: -(r[3] if isinstance(r[3], float) else 0))])
    json.dump(out, open(os.path.join(HERE, "bearnow.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))

if __name__ == "__main__": main()
