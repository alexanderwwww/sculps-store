# hlscalp backtest: which scalping rules survive each of Alex's venues' REAL costs, out-of-sample? Read-only, public data only
# (data.binance.vision, Hyperliquid info, Kraken Futures public API + charts, Yahoo NQ=F). Never touches an account.
#   python3 backtest.py [--months 24] [--only hyperliquid,kraken,fundednext]
# Rule families: strats.py (bnr, vwap_ema, orb_retest, orb5_dir, sweep, vwap_limit, whale_fade), ~67 variants per venue.
# Costs: read live per venue by readers.py (Hyperliquid userFees, Kraken feeschedules + instruments); what history cannot read
# (Kraken balance, the MNQ commission) comes from settings.json backtest_only and is printed at the top of the report.
# Fills: post-only limit fills only when a later bar trades THROUGH it (cancelled if price runs away first); target = resting maker
# limit; stop = market trigger + slippage; a bar touching stop and target = stop. Every trade must pass calc.plan at the real size.
# Checks: schedule.py windows, the 1h+4h (or 4h+1d) trend, not late, leaders in order, one trade at a time per account.
# IS = first 2/3 of the span, OOS = last 1/3. Per family the variant is chosen on IS only. Survives = IS > 0 (n >= 20) and OOS > 0
# (n >= 15). params.json (the live engine's rule) only for a Hyperliquid survivor with 40+ OOS trades.
import csv, io, json, os, sys, time, zipfile, urllib.request, urllib.error, datetime as dt, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rules, calc, readers, strats
DATA = os.path.join(HERE, "data"); os.makedirs(DATA, exist_ok=True)
A = sys.argv[1:]; MONTHS = int(A[A.index("--months") + 1]) if "--months" in A else 24
ONLY = A[A.index("--only") + 1].split(",") if "--only" in A else None
MIN = 60_000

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

def hl_candles(coin, iv):  # Hyperliquid's own candles (it serves the last 5000 per interval: 1m ~3.5 days, 5m ~17 days)
    now = int(time.time() * 1000); out = {}; t = now - 5000 * {"1m": 1, "5m": 5}[iv] * MIN
    while t < now:
        c = json.loads(get("https://api.hyperliquid.xyz/info", json.dumps({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": t, "endTime": now}}).encode(), {"content-type": "application/json"}))
        if not c: break
        for x in c:
            if x["T"] < now: out[x["t"]] = (x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"]))
        if c[-1]["t"] + 1 <= t: break
        t = c[-1]["t"] + 1
    return sorted(out.values())

class Prep:  # per market: base bars + aggregated signal bars + trends, computed once and shared by every variant
    def __init__(s, base, base_min, anchor, snap):
        s.base = rules.Bars(base); s.bm = base_min; s.k = {}; s.anchor = anchor; s.snap = snap; s.sig = {}
        s.trends = {k: rules.trend_for(base, base_min, k) for k in ("1h4h", "4h1d")}
    def bars(s, tf):
        if tf == s.bm: return s.base
        if tf not in s.k: s.k[tf] = rules.Bars(rules.agg(s.base, tf, s.bm))
        return s.k[tf]
    def signals(s, P):
        key = json.dumps({k: P[k] for k in sorted(P) if k not in ("trend",)}, sort_keys=True)
        if key not in s.sig: s.sig[key] = strats.FAMILIES[P["family"]](s.bars(P["tf"]), P, dict(anchor=s.anchor))
        return s.sig[key]

def simulate(venue, markets, P, market_window, S):
    if P["tf"] < min(p.bm for _, p in markets): return [], dict(sig=0, fill=0, missed=0, refused=0)
    sigs = []; F = dict(sig=0, fill=0, missed=0, refused=0, reasons={})
    for order, (name, pr) in enumerate(markets):
        for s in pr.signals(P): sigs.append(dict(s, mkt=name, pr=pr, o=order))
    sigs.sort(key=lambda s: (s["t"], s["o"]))
    T = []; busy = 0
    for s in sigs:
        if s["t"] < busy: continue
        w = rules.window(s["t"], market_window)
        if not w["on"]: continue
        if P["trend"] != "none" and not s["pr"].trends[P["trend"]].ok(s["t"], s["side"]): continue
        F["sig"] += 1; snap = s["pr"].snap
        pl = calc.plan(venue, s["side"], s["e"], s["stop"], s["tgt"], snap, S, size_factor=w["size"], now=snap["ts"])
        if not pl["ok"]:
            F["refused"] += 1; k = pl["reason"].split(" ")[0] + " " + pl["reason"].split(" ")[1]; F["reasons"][k] = F["reasons"].get(k, 0) + 1; continue
        B = s["pr"].base; bm = s["pr"].bm; i = rules.idx_after(B, s["t"])
        if i is None: continue
        ok, j = rules.alo_fill(B, i, s["side"], s["e"], max(1, int(s["wait_min"] // bm)), s["away"] if s["away"] is not None else 1e9)
        if not ok: F["missed"] += 1; busy = s["t"] + MIN; continue
        F["fill"] += 1
        px, k, kind = rules.walk1m(B, j, s["side"], s["stop"], s["tgt"], int(s["hold_min"] // bm))
        T.append(dict(t=s["t"], mkt=s["mkt"], side=s["side"], kind=kind, win=w["name"], stopf=abs(s["e"] - s["stop"]) / s["e"],
                      r=calc.exit_r(venue, s["side"], s["e"], s["stop"], px, kind, snap, S)))
        busy = B[k][0] + bm * MIN
    return T, F

def stats(T):
    if not T: return dict(n=0, win=None, avgR=None)
    rs = [t["r"] for t in T]
    return dict(n=len(T), win=round(sum(r > 0 for r in rs) / len(rs), 3), avgR=round(st.mean(rs), 3), sumR=round(sum(rs), 1))

def split(T, t0, t1):
    cut = t0 + (t1 - t0) * 2 / 3
    return stats([t for t in T if t["t"] < cut]), stats([t for t in T if t["t"] >= cut])

def snaps(S):
    """Fee/spec snapshots for the backtest, read LIVE where the venue publishes them; account balances that cannot be read for history
    come from settings.backtest_only (the live engine refuses without a fresh read)."""
    B = S["backtest_only"]; out = {}
    hl = readers.reader("hyperliquid")
    for c in ("BTC", "ETH", "SOL"): out[("hyperliquid", c)] = hl.snapshot(c)
    kr = readers.KrakenReader(equity_fn=lambda: (B["kraken_equity"], time.time()))
    for m in ("PF_XBTUSD", "PF_ETHUSD", "PF_SOLUSD", "PF_XAUUSD", "PF_XAGUSD"): out[("kraken", m)] = kr.snapshot(m)
    out[("fundednext", "MNQ")] = dict(venue="fundednext", market="MNQ", equity=B["fundednext_balance"], day_pnl=0.0, drawdown_left=1500.0,
                                      point_value=B["fundednext_point_value"], tick=B["fundednext_tick"], commission_rt=B["fundednext_commission_rt_per_contract"],
                                      ts=time.time(), source="settings.backtest_only")
    return out

def main():
    S = readers.settings(); SN = snaps(S); out = []; res = {}; table = []
    for k, v in SN.items(): out.append(f"read {k}: " + json.dumps({x: v.get(x) for x in ("equity", "maker", "taker", "sz_decimals", "venue_max_lev", "tick", "commission_rt", "fee_schedule", "source")}))
    crypto = {}
    def cp(c, venue, name):
        if c not in crypto: crypto[c] = binance_1m(c)
        return Prep(crypto[c], 1, "utc", SN[(venue, name)])
    groups = []
    if not ONLY or "hyperliquid" in ONLY:
        groups.append(("hyperliquid", "crypto", lambda: [(c, cp(c, "hyperliquid", c)) for c in ("BTC", "ETH", "SOL")], "CRYPTO", {}, "Binance USDT-M 1m"))
    if not ONLY or "kraken" in ONLY:
        km = {"BTC": "PF_XBTUSD", "ETH": "PF_ETHUSD", "SOL": "PF_SOLUSD"}
        groups.append(("kraken", "crypto", lambda: [(km[c], cp(c, "kraken", km[c])) for c in ("BTC", "ETH", "SOL")], "CRYPTO", {}, "Binance USDT-M 1m"))
        groups.append(("kraken", "metals", lambda: [(m, Prep(kraken_1m(m), 1, "utc", SN[("kraken", m)])) for m in ("PF_XAUUSD", "PF_XAGUSD")], "CRYPTO",
                       {"min_range": 0.002, "min_stop": 0.001}, "Kraken Futures 1m charts"))
    if not ONLY or "fundednext" in ONLY:
        groups.append(("fundednext", "nasdaq", lambda: [("MNQ", Prep(yahoo_nq_5m(), 5, "ny", SN[("fundednext", "MNQ")]))], "NASDAQ",
                       {"min_range": 0.002, "min_stop": 0.0005}, "Yahoo NQ=F 5m (fills/exits on 5m bars)"))
    for venue, grp, load, win, over, src in groups:
        mk = load(); t0 = min(p.base[0][0] for _, p in mk); t1 = max(p.base[-1][0] for _, p in mk)
        span = f"{dt.datetime.fromtimestamp(t0 / 1000, dt.timezone.utc):%Y-%m-%d} to {dt.datetime.fromtimestamp(t1 / 1000, dt.timezone.utc):%Y-%m-%d}"
        out.append(f"\n== {venue} {grp}: {', '.join(n for n, _ in mk)} | {src} | {span} | window {win}")
        rows = []
        for P in strats.grid(over):
            T, F = simulate(venue, mk, P, win, S)
            if not F["sig"] and not T: continue
            a, b = split(T, t0, t1); s = stats(T); rows.append((P, T, s, a, b, F))
            out.append(f"  {strats.tag(P):38s} n {s['n']:4d} win {s['win']} avgR {s['avgR']} | IS {a['avgR']} (n {a['n']}) OOS {b['avgR']} (n {b['n']}) | fills {F['fill']}/{F['sig']} refused {F['refused']} {F.get('reasons') or ''}")
        for fam in strats.FAMILIES:  # per family: the variant with the best IS (min 20 IS trades, trend 'none' never eligible), then its OOS
            cand = [r for r in rows if r[0]["family"] == fam and r[0]["trend"] != "none" and r[3]["n"] >= 20]; thin = not cand
            if thin: cand = [r for r in rows if r[0]["family"] == fam and r[0]["trend"] != "none" and r[3]["n"] >= 5]
            if not cand: continue
            P, T, s, a, b, F = max(cand, key=lambda r: r[3]["avgR"])
            surv = not thin and a["avgR"] > 0 and b["n"] >= 15 and b["avgR"] > 0
            per = {n: dict(all=stats([t for t in T if t["mkt"] == n]), halves=split([t for t in T if t["mkt"] == n], t0, t1)) for n, _ in mk}
            key = f"{venue}/{grp}/{fam}"
            res[key] = dict(rule=strats.tag(P), params=P, all=s, IS=a, OOS=b, fills=F, survives=surv, thin=thin, data=f"{src}, {span}", per_market=per,
                            by_window={w: stats([t for t in T if t["win"] == w]) for w in set(t["win"] for t in T)},
                            exits={k: sum(t["kind"] == k for t in T) for k in ("target", "stop", "time")})
            table.append((venue, grp, res[key]))
            nn = [r for r in rows if r[0]["family"] == fam and r[0]["trend"] == "none" and r[3]["n"] >= 20]
            if nn:  # the trend-free version, shown for knowledge only (reborn check 1 keeps it off real money)
                P2, T2, s2, a2, b2, F2 = max(nn, key=lambda r: r[3]["avgR"])
                res[key + "/no-trend"] = dict(rule=strats.tag(P2) + " [no trend: never live]", params=P2, all=s2, IS=a2, OOS=b2, fills=F2,
                                              survives=False, thin=False, data=f"{src}, {span}", per_market={n: dict(all=stats([t for t in T2 if t["mkt"] == n]), halves=split([t for t in T2 if t["mkt"] == n], t0, t1)) for n, _ in mk},
                                              trend_free_positive_both=a2["avgR"] > 0 and b2["avgR"] is not None and b2["avgR"] > 0 and b2["n"] >= 15)
                table.append((venue, grp, res[key + "/no-trend"]))
    out.append("\n== TABLE (per venue and rule family: the variant chosen on the first 2/3 only; OOS = last 1/3; survives = both halves > 0, IS n >= 20, OOS n >= 15) ==")
    out.append(f"{'venue':11s} {'market':12s} {'rule':38s} {'n':>4s} {'win':>5s} {'netR':>7s} {'IS':>7s} {'OOS':>7s}  verdict")
    f = lambda x: f"{x:+7.3f}" if x is not None else "    n/a"
    for venue, grp, r in table:
        out.append(f"{venue:11s} {grp:12s} {r['rule']:38s} {r['all']['n']:4d} {r['all']['win']:5.0%} {f(r['all']['avgR'])} {f(r['IS']['avgR'])} {f(r['OOS']['avgR'])}  {'SURVIVES' if r['survives'] else ('both halves > 0, law blocks it' if r.get('trend_free_positive_both') else ('no (thin)' if r['thin'] else 'no'))}")
        if len(r["per_market"]) > 1:
            for m, v in r["per_market"].items():
                a, b = v["halves"]; s_ = v["all"]
                if s_["n"]: out.append(f"{'':11s}   {m:10s} {'':38s} {s_['n']:4d} {s_['win']:5.0%} {f(s_['avgR'])} {f(a['avgR'])} {f(b['avgR'])}")
    # the live rule for the Hyperliquid engine: of the surviving Hyperliquid families, the best IS (never chosen by OOS)
    hls = [v for k, v in res.items() if k.startswith("hyperliquid/") and v["survives"] and v["OOS"]["n"] >= 40]  # live needs 40+ OOS trades (edge-lab)
    live = max(hls, key=lambda r: r["IS"]["avgR"]) if hls else None
    if live:  # the same rule on Hyperliquid's OWN candles (it serves only the last 5000 5m bars, ~17 days): a venue cross-check, not a proof
        try:
            mk = [(c, Prep(hl_candles(c, "5m"), 5, "utc", SN[("hyperliquid", c)])) for c in ("BTC", "ETH", "SOL")]
            T, F = simulate("hyperliquid", mk, live["params"], "CRYPTO", S); live["hl_native_17d"] = dict(stats(T), fills=F)
            out.append(f"\nHyperliquid's own 5m candles (last ~17 days), {live['rule']}: {stats(T)} fills {F['fill']}/{F['sig']}")
        except Exception as e: out.append(f"Hyperliquid native check failed: {e}")
    print("\n".join(out))
    json.dump(dict(res, tested=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())), open(os.path.join(HERE, "results.json"), "w"), indent=1, default=str)
    open(os.path.join(HERE, "backtest-report.txt"), "w").write("\n".join(out) + "\n")
    p = os.path.join(HERE, "params.json")
    if ONLY is None or "hyperliquid" in ONLY:
        if live: json.dump(dict(live["params"], rule=live["rule"], IS=live["IS"], OOS=live["OOS"], tested=time.strftime("%Y-%m-%d")), open(p, "w"), indent=1)
        elif os.path.exists(p): os.remove(p)
        print("LIVE RULE:", live["rule"] if live else "NONE survived on Hyperliquid -> params.json removed, --live refuses")

if __name__ == "__main__": main()
