# hlscalp backtest: does a break + retest scalp with maker (ALO / post-only) entries survive each of Alex's venues' REAL costs?
# Read-only: public data only (data.binance.vision, Hyperliquid info candleSnapshot, Kraken Futures charts, Yahoo NQ=F). No account call.
#   python3 backtest.py [--months 24] [--only hyperliquid,kraken,fundednext]
# Writes results.json, backtest-report.txt, and params.json (what the live Hyperliquid engine trades) ONLY when the Hyperliquid rule
# chosen on the first 2/3 of the data is also positive on the last 1/3 with at least 40 trades.
#
# Model (conservative):
#   costs per venue from calc.py (Hyperliquid maker 0.015% / taker 0.045%; Kraken maker 0.02% / taker 0.05%; +0.02% slip on every taker
#   fill; MNQ $1.90 round turn + 1 tick slip on stops). Every trade must also pass calc.plan (net R at target >= 0.5, fees <= 20% of target,
#   Hyperliquid $10 minimum, Kraken death line) at the real account size.
#   entry: post-only limit at the retest close, resting 2 minutes; fills only if a bar trades THROUGH the price; cancelled if price runs
#   0.10% away first. target: resting maker limit, needs a trade through it. stop: market trigger. A bar touching both = stop.
#   checks in code (rules.py, the same code the engine runs): schedule.py windows, 1h+4h trend, break + retest, not late, leaders in
#   order, one open trade at a time per account. Whale check 5 has no history and is applied live only.
#   IS = first 2/3 of the time span, OOS = last 1/3. The variant is chosen on IS only; OOS is reported, never used to choose.
import csv, io, json, os, sys, time, zipfile, urllib.request, urllib.error, datetime as dt, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rules, calc
DATA = os.path.join(HERE, "data"); os.makedirs(DATA, exist_ok=True)
A = sys.argv[1:]; MONTHS = int(A[A.index("--months") + 1]) if "--months" in A else 24
ONLY = A[A.index("--only") + 1].split(",") if "--only" in A else None
MIN = 60_000
EQUITY = {"hyperliquid": 43.43, "kraken": 4985.0, "fundednext": 50000.0}  # HL: spotClearinghouseState USDC 24 Nov; Kraken: Alex's figure

def get(url, body=None, hdr=None):
    r = urllib.request.Request(url, data=body, headers=dict({"user-agent": "Mozilla/5.0"}, **(hdr or {})))
    return urllib.request.urlopen(r, timeout=90).read()

def cached(name, fn):
    p = os.path.join(DATA, name + ".json")
    if os.path.exists(p): return json.load(open(p))
    v = fn()
    if v is not None: json.dump(v, open(p, "w"))
    return v

def zipcsv(url):
    try: b = get(url)
    except urllib.error.HTTPError: return None
    z = zipfile.ZipFile(io.BytesIO(b)); out = []
    for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
        if r and r[0].isdigit(): out.append((int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])))
    return out

def binance_1m(coin):
    sym = coin + "USDT"; today = dt.datetime.now(dt.timezone.utc).date()
    d = (today.replace(day=1) - dt.timedelta(days=31 * MONTHS)).replace(day=1); out = []
    while d <= today:
        ym = f"{d.year}-{d.month:02d}"
        if (d.year, d.month) < (today.year, today.month):
            out += cached(f"bv_{sym}_1m_{ym}", lambda: zipcsv(f"https://data.binance.vision/data/futures/um/monthly/klines/{sym}/1m/{sym}-1m-{ym}.zip")) or []
        else:
            for day in range(1, today.day):
                ds = f"{ym}-{day:02d}"
                out += cached(f"bv_{sym}_1m_{ds}", lambda: zipcsv(f"https://data.binance.vision/data/futures/um/daily/klines/{sym}/1m/{sym}-1m-{ds}.zip")) or []
        d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return sorted({x[0]: tuple(x) for x in out}.values())

def kraken_1m(sym):  # Kraken Futures public charts, 2000 candles a page, from the market's first candle
    day = time.strftime("%Y-%m-%d")
    def fetch():
        out = {}; t = int(time.time()) - 400 * 86400; now = int(time.time())
        while t < now:
            c = json.loads(get(f"https://futures.kraken.com/api/charts/v1/trade/{sym}/1m?from={t}&to={now}"))
            k = c.get("candles") or []
            if not k: break
            for x in k: out[x["time"]] = (x["time"], float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"]), float(x["volume"]))
            nt = k[-1]["time"] // 1000 + 60
            if nt <= t or not c.get("more_candles"): break
            t = nt
        return sorted(v for v in out.values() if v[0] // 1000 + 60 <= now)
    return [tuple(x) for x in cached(f"kr_{sym}_1m_{day}", fetch)]

def yahoo_nq_5m():
    day = time.strftime("%Y-%m-%d")
    def fetch():
        r = json.loads(get("https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval=5m&range=60d"))["chart"]["result"][0]
        q = r["indicators"]["quote"][0]; now = time.time(); out = []
        for i, t in enumerate(r["timestamp"]):
            if None in (q["open"][i], q["high"][i], q["low"][i], q["close"][i]) or t + 300 > now: continue
            out.append((t * 1000, q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i] or 0))
        return out
    return [tuple(x) for x in cached(f"yh_NQ_5m_{day}", fetch)]

def hl_1m(coin):  # Hyperliquid's own 1m candles (it serves the last 5000 only, ~3.5 days)
    now = int(time.time() * 1000); out = {}; t = now - 5000 * MIN
    while t < now:
        c = json.loads(get("https://api.hyperliquid.xyz/info", json.dumps({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1m", "startTime": t, "endTime": now}}).encode(), {"content-type": "application/json"}))
        if not c: break
        for x in c:
            if x["T"] < now: out[x["t"]] = (x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"]))
        if c[-1]["t"] + 1 <= t: break
        t = c[-1]["t"] + 1
    return sorted(out.values())

class Prep:  # per market: base bars + aggregated signal bars + trend, computed once and shared by every variant
    def __init__(s, base, base_min):
        s.base = rules.Bars(base); s.bm = base_min; s.k = {}
        s.trends = {k: rules.trend_for(base, base_min, k) for k in ("1h4h", "4h1d")}
    def bars(s, tf):
        if tf not in s.k: s.k[tf] = rules.Bars(rules.agg(s.base, tf, s.bm))
        return s.k[tf]

def simulate(venue, markets, P, market_window, eq):
    sigs = []; F = dict(sig=0, fill=0, missed=0, refused=0)
    for order, (name, pr) in enumerate(markets):
        for s in rules.scan_all(pr.bars(P["tf"]), P): s["mkt"] = name; s["pr"] = pr; s["o"] = order; sigs.append(s)
    sigs.sort(key=lambda s: (s["t"], s["o"]))
    T = []; busy = 0
    for s in sigs:
        if s["t"] < busy: continue
        w = rules.window(s["t"], market_window)
        if not w["on"] or not s["pr"].trends[P["trend"]].ok(s["t"], s["side"]): continue
        F["sig"] += 1
        pl = calc.plan(venue, s["side"], s["e"], s["stop"], s["tgt"], equity=eq, size_factor=w["size"],
                       sz_decimals=calc.KRAKEN_PREC.get(s["mkt"]) if venue == "kraken" else 5)
        if not pl["ok"]: F["refused"] += 1; continue
        B = s["pr"].base; bm = s["pr"].bm; i = rules.idx_after(B, s["t"])
        if i is None: continue
        ok, j = rules.alo_fill(B, i, s["side"], s["e"], max(1, P["alo_secs"] // (60 * bm)), P["alo_away"])
        if not ok: F["missed"] += 1; busy = s["t"] + MIN; continue
        F["fill"] += 1
        px, k, kind = rules.walk1m(B, j, s["side"], s["stop"], s["tgt"], P["max_hold_min"] // bm)
        T.append(dict(t=s["t"], mkt=s["mkt"], side=s["side"], kind=kind, win=w["name"], stopf=abs(s["e"] - s["stop"]) / s["e"],
                      r=calc.exit_r(venue, s["side"], s["e"], s["stop"], px, kind)))
        busy = B[k][0] + bm * MIN
    return T, F

def stats(T):
    if not T: return dict(n=0, win=None, avgR=None)
    rs = [t["r"] for t in T]
    return dict(n=len(T), win=round(sum(r > 0 for r in rs) / len(rs), 3), avgR=round(st.mean(rs), 3), sumR=round(sum(rs), 1))

def split(T, t0, t1):
    cut = t0 + (t1 - t0) * 2 / 3
    return stats([t for t in T if t["t"] < cut]), stats([t for t in T if t["t"] >= cut])

def grid(over):
    G = []
    for tf, rbs in ((5, (24, 48)), (15, (48,))):
        for rb in rbs:
            for sm in ("wide", "tight"):
                for tr in (1.0, 1.5, 2.0):
                    for tk in ("1h4h", "4h1d"): G.append(dict(rules.DEFAULT, **over, tf=tf, range_bars=rb, stop_mode=sm, tgt_r=tr, trend=tk))
    return G

def tag(P): return f"{P['tf']}m r{P['range_bars']} {P['stop_mode']} {P['tgt_r']}R {P['trend']}"

def main():
    out = []; res = {}; table = []
    crypto = None
    def crypto_prep():
        nonlocal crypto
        if crypto is None: crypto = {c: Prep(binance_1m(c), 1) for c in ("BTC", "ETH", "SOL")}
        return crypto
    groups = []
    if not ONLY or "hyperliquid" in ONLY:
        groups.append(("hyperliquid", "crypto", lambda: [(c, p) for c, p in crypto_prep().items()], "CRYPTO", {}, "Binance USDT-M 1m"))
    if not ONLY or "kraken" in ONLY:
        groups.append(("kraken", "crypto", lambda: [("PF_" + {"BTC": "XBT"}.get(c, c) + "USD", p) for c, p in crypto_prep().items()], "CRYPTO", {}, "Binance USDT-M 1m"))
        groups.append(("kraken", "metals", lambda: [(m, Prep(kraken_1m(m), 1)) for m in ("PF_XAUUSD", "PF_XAGUSD")], "CRYPTO",
                       {"min_range": 0.002, "min_stop": 0.001}, "Kraken Futures 1m charts"))
    if not ONLY or "fundednext" in ONLY:
        groups.append(("fundednext", "nasdaq", lambda: [("MNQ", Prep(yahoo_nq_5m(), 5))], "NASDAQ",
                       {"min_range": 0.002, "min_stop": 0.0005}, "Yahoo NQ=F 5m (fills/exits on 5m bars)"))
    for venue, grp, load, win, over, src in groups:
        mk = load(); t0 = min(p.base[0][0] for _, p in mk); t1 = max(p.base[-1][0] for _, p in mk)
        span = f"{dt.datetime.fromtimestamp(t0 / 1000, dt.timezone.utc):%Y-%m-%d} to {dt.datetime.fromtimestamp(t1 / 1000, dt.timezone.utc):%Y-%m-%d}"
        out.append(f"\n== {venue} {grp}: {', '.join(n for n, _ in mk)} | {src} | {span} | window {win}")
        rows = []
        for P in grid(over):
            T, F = simulate(venue, mk, P, win, EQUITY[venue]); a, b = split(T, t0, t1); s = stats(T)
            rows.append((P, T, s, a, b, F))
            out.append(f"  {tag(P):34s} n {s['n']:4d} win {s['win']} avgR {s['avgR']} | IS {a['avgR']} (n {a['n']}) OOS {b['avgR']} (n {b['n']}) | fills {F['fill']}/{F['sig']} refused {F['refused']}")
        for tf in (5, 15):  # per timeframe, the variant with the best IS (min 20 IS trades), then its OOS
            cand = [r for r in rows if r[0]["tf"] == tf and r[3]["n"] >= 20]; thin = not cand
            if thin: cand = [r for r in rows if r[0]["tf"] == tf and r[3]["n"] >= 5]  # too few trades to prove anything: shown, never "survives"
            if not cand: table.append((venue, grp, tf, None)); continue
            P, T, s, a, b, F = max(cand, key=lambda r: r[3]["avgR"])
            surv = not thin and a["avgR"] > 0 and b["n"] >= 15 and b["avgR"] > 0
            per = {n: dict(all=stats([t for t in T if t["mkt"] == n]), halves=split([t for t in T if t["mkt"] == n], t0, t1)) for n, _ in mk}
            res[f"{venue}/{grp}/{tf}m"] = dict(rule=tag(P), params=P, all=s, IS=a, OOS=b, fills=F, survives=surv, data=f"{src}, {span}",
                                               per_market=per, by_window={w: stats([t for t in T if t["win"] == w]) for w in set(t["win"] for t in T)},
                                               exits={k: sum(t["kind"] == k for t in T) for k in ("target", "stop", "time")})
            table.append((venue, grp, tf, res[f"{venue}/{grp}/{tf}m"]))
    out.append("\n== TABLE (variant chosen on the first 2/3 only; OOS = last 1/3; survives = both halves > 0, OOS n >= 15) ==")
    out.append(f"{'venue':11s} {'market':22s} {'tf':4s} {'rule':34s} {'n':>4s} {'win':>5s} {'netR':>6s} {'IS':>7s} {'OOS':>7s}  verdict")
    for venue, grp, tf, r in table:
        if r is None: out.append(f"{venue:11s} {grp:22s} {tf}m   (fewer than 5 in-sample trades)"); continue
        out.append(f"{venue:11s} {grp + ' (all)':22s} {tf}m  {r['rule']:34s} {r['all']['n']:4d} {r['all']['win']:5.0%} {r['all']['avgR']:+6.3f} {r['IS']['avgR']:+7.3f} {r['OOS']['avgR'] if r['OOS']['avgR'] is not None else float('nan'):+7.3f}  {'SURVIVES' if r['survives'] else ('no (thin data)' if r['IS']['n'] < 20 else 'no')}")
        for m, v in r["per_market"].items():
            a, b = v["halves"]; s = v["all"]
            if s["n"]: out.append(f"{'':11s} {m:22s} {tf}m  {'':34s} {s['n']:4d} {s['win']:5.0%} {s['avgR']:+6.3f} {a['avgR'] if a['avgR'] is not None else float('nan'):+7.3f} {b['avgR'] if b['avgR'] is not None else float('nan'):+7.3f}")
    # the live rule: of the Hyperliquid timeframes that survive, the one with the better IS (never picked by OOS)
    hls = [res[k] for k in ("hyperliquid/crypto/5m", "hyperliquid/crypto/15m") if k in res]
    hl = max([r for r in hls if r["survives"]] or hls or [None], key=lambda r: r["IS"]["avgR"] if r else 0)
    if hl:
        try:
            mk = [(c, Prep(hl_1m(c), 1)) for c in ("BTC", "ETH", "SOL")]; T, F = simulate("hyperliquid", mk, hl["params"], "CRYPTO", EQUITY["hyperliquid"])
            hl["hl_native_3d"] = dict(stats(T), fills=F); out.append(f"\nHyperliquid's own 1m candles (last ~3.5 days), {hl['rule']}: {stats(T)} {F}")
        except Exception as e: out.append(f"Hyperliquid native check failed: {e}")
    print("\n".join(out))
    json.dump(dict(res, tested=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), costs=calc.VENUES), open(os.path.join(HERE, "results.json"), "w"), indent=1, default=str)
    open(os.path.join(HERE, "backtest-report.txt"), "w").write("\n".join(out) + "\n")
    p = os.path.join(HERE, "params.json")
    if ONLY is None or "hyperliquid" in ONLY:
        if hl and hl["survives"] and hl["OOS"]["n"] >= 40: json.dump(dict(hl["params"], rule=hl["rule"], IS=hl["IS"], OOS=hl["OOS"], tested=res and time.strftime("%Y-%m-%d")), open(p, "w"), indent=1)
        elif os.path.exists(p): os.remove(p)

if __name__ == "__main__": main()
