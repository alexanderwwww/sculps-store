# Edge tests on the "majors" research rules (Nov 2026 research worker). Read-only: it downloads public candles and funding,
# simulates, and prints a table. It never places, closes or changes an order and imports nothing that can.
#
#   python3 majors.py [--cache DIR] [--rules 1,1x,2,3,4,5,7] [--days1 150] [--days2 730]
#
# Data, and why:
#   Hyperliquid candleSnapshot only keeps the last 5000 bars per interval (1m = 3.5 days, 5m = 17 days, 15m = 52 days,
#   1h = 208 days, 1d = since 2020). Rules 3, 4, 5, 7 run on Hyperliquid's own 15m / 1d candles and funding.
#   Rules 1 and 2 need 1m / 5m history far longer than Hyperliquid keeps, so their price path comes from Binance SPOT
#   (data-api.binance.vision, same coins, each mapping checked against the Hyperliquid mid within 3%); the costs charged
#   are still Hyperliquid's. Rule 1 is also run on ES / NQ futures (Yahoo 5m, 60 days, regular session) with MES / MNQ costs.
# Costs: crypto 0.045% taker each side + 0.02% slippage = 0.11% of entry per round trip. Index: 1 tick slippage each side
#   + $1.50 per contract round trip (MES $5/pt, MNQ $2/pt, tick 0.25).
# Grading: whichever of stop / target a candle touches first; both in the same candle = stop.
# Survives = positive avg R after costs in BOTH the first 2/3 (in-sample) and last 1/3 (out-of-sample) by time, >= 40 trades.
import argparse, json, math, os, pickle, sys, tempfile, time, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
import numpy as np

AP = argparse.ArgumentParser()
AP.add_argument("--cache", default=os.path.join(tempfile.gettempdir(), "edgetests-cache"))
AP.add_argument("--rules", default="1,1x,2,3,4,5,7")
AP.add_argument("--days1", type=int, default=150)   # rule 1: days of 1m history (14 are warm-up)
AP.add_argument("--days2", type=int, default=730)   # rule 2: days of 5m history
AP.add_argument("--coins", type=int, default=15)
ARGS = AP.parse_args(); RULES = set(ARGS.rules.split(",")); os.makedirs(ARGS.cache, exist_ok=True)
COST = 0.0011
ATH, UTC = ZoneInfo("Europe/Athens"), dt.timezone.utc
NOW = int(time.time() // 3600 * 3600 * 1000)  # whole hour, so reruns within the hour hit the cache
DAY = 86400000

# ---------------------------------------------------------------- data
def http(url, body=None, ua="Mozilla/5.0"):
    for i in range(6):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                         headers={"content-type": "application/json", "user-agent": ua})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 418, 500, 502, 503): raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(3 * (i + 1))
    raise RuntimeError("http failed " + url)
def info(body): return http("https://api.hyperliquid.xyz/info", body)
def cached(name, fn):
    f = os.path.join(ARGS.cache, f"{name}-{NOW // DAY}.pkl")
    if os.path.exists(f): return pickle.load(open(f, "rb"))
    x = fn(); pickle.dump(x, open(f, "wb")); return x
def arr(rows): return np.array(rows, dtype=float).reshape(-1, 6)  # t, o, h, l, c, v

def hl_candles(coin, iv):
    def get():
        c = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": 1500000000000, "endTime": NOW}})
        return arr([(x["t"], x["o"], x["h"], x["l"], x["c"], x["v"]) for x in c if x["T"] < NOW])
    return cached(f"hl-{coin}-{iv}", get)
def hl_funding(coin, days):
    def get():
        out, st = [], NOW - days * DAY
        while st < NOW:
            f = info({"type": "fundingHistory", "coin": coin, "startTime": st, "endTime": NOW})
            if not f: break
            out += [(x["time"], float(x["fundingRate"])) for x in f]; st = f[-1]["time"] + 1
            if len(f) < 500: break
        return np.array(out).reshape(-1, 2)
    return cached(f"hlf-{coin}-{days}", get)
def bn_klines(sym, iv, days):
    ms = {"1m": 60000, "5m": 300000, "15m": 900000}[iv]
    def get():
        starts = list(range(NOW - days * DAY, NOW, 1000 * ms))
        def page(st):
            return http(f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval={iv}&startTime={st}&endTime={min(NOW, st + 1000 * ms) - 1}&limit=1000")
        with ThreadPoolExecutor(6) as ex: pages = list(ex.map(page, starts))
        rows = [(r[0], r[1], r[2], r[3], r[4], r[5]) for p in pages for r in p if r[6] < NOW]
        return arr(rows)
    return cached(f"bn-{sym}-{iv}-{days}", get)
def yahoo(sym):
    def get():
        j = http(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=5m&range=60d")["chart"]["result"][0]
        q = j["indicators"]["quote"][0]
        rows = [(t * 1000, o, h, l, c, v or 0) for t, o, h, l, c, v in zip(j["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]) if None not in (o, h, l, c)]
        return arr(rows)
    return cached(f"yh-{sym}", get)

def top_coins(n):  # live: busiest Hyperliquid perps by 24h notional volume, never a fixed list
    m, ctx = info({"type": "metaAndAssetCtxs"})
    v = sorted(((float(c["dayNtlVlm"]), u["name"], float(c["midPx"] or c["markPx"])) for u, c in zip(m["universe"], ctx) if not u.get("isDelisted")), reverse=True)
    return v[:n + 15]
def binance_map(cands, n):  # HL coin -> Binance spot symbol, only if the prices agree (same token, not a namesake)
    listed = {x["symbol"] for x in http("https://data-api.binance.vision/api/v3/exchangeInfo?permissions=SPOT")["symbols"] if x["status"] == "TRADING"}
    out = []
    for _, coin, mid in cands:
        base, k = (coin[1:], 1000) if coin.startswith("k") and coin[1:].isupper() else (coin, 1)
        sym = base + "USDT"
        if sym not in listed: continue
        p = float(http(f"https://data-api.binance.vision/api/v3/ticker/price?symbol={sym}")["price"]) * k
        if abs(p / mid - 1) < 0.03: out.append((coin, sym))
        if len(out) == n: break
    return out

def grid(a, step):  # put bars on a gap-free time grid; a missing bar = flat at the previous close, zero volume
    t0 = int(a[0, 0]); N = int((a[-1, 0] - t0) // step) + 1; g = np.full((N, 6), np.nan)
    g[((a[:, 0] - t0) // step).astype(int)] = a; g[:, 0] = t0 + np.arange(N) * step
    for i in range(1, N):
        if np.isnan(g[i, 4]): g[i, 1:5] = g[i - 1, 4]; g[i, 5] = 0
    return g

# ---------------------------------------------------------------- reporting
ROWS = []
def stats(T, key="r"):
    if not T: return None
    n = len(T); net = np.array([x[key] - x["fee"] for x in T]); gross = np.array([x[key] for x in T])
    return dict(n=n, win=float((net > 0).mean()), net=float(net.mean()), gross=float(gross.mean()))
def report(rule, variant, T, unit="R"):
    if not T: ROWS.append(dict(rule=rule, variant=variant, n=0)); return
    ts = sorted(x["t"] for x in T); cut = ts[0] + (ts[-1] - ts[0]) * 2 / 3
    a, i, o = stats(T), stats([x for x in T if x["t"] <= cut]), stats([x for x in T if x["t"] > cut])
    by = {}
    for x in T: by.setdefault(x["coin"], []).append(x["r"] - x["fee"])
    rk = sorted(((np.mean(v), c, len(v)) for c, v in by.items() if len(v) >= 5))
    surv = bool(i and o and i["net"] > 0 and o["net"] > 0 and a["n"] >= 40)
    ROWS.append(dict(rule=rule, variant=variant, unit=unit, n=a["n"], win=a["win"], net=a["net"], gross=a["gross"],
                     is_n=i["n"] if i else 0, is_net=i["net"] if i else None, oos_n=o["n"] if o else 0, oos_net=o["net"] if o else None,
                     best=f"{rk[-1][1]} {rk[-1][0]:+.2f}" if rk else "-", worst=f"{rk[0][1]} {rk[0][0]:+.2f}" if rk else "-", survives=surv))
def athens_busy(ms):
    h = dt.datetime.fromtimestamp(ms / 1000, ATH).hour; return 15 <= h < 19 or h >= 22 or h < 1
def filters_report(rule, base, T):
    report(rule, base, T)
    report(rule, base + " +trend24h", [x for x in T if x["trend"]])
    report(rule, base + " +vol>=1.3x", [x for x in T if x["push"]])
    report(rule, base + " +busy hrs", [x for x in T if x["busy"]])
    report(rule, base + " +all three", [x for x in T if x["trend"] and x["push"] and x["busy"]])

# ---------------------------------------------------------------- rule 1: noise area + VWAP trail
def noise(g, coin, starts, M, K, cost_fn, bars_day, look=14, tz_busy=True):
    """g: gridded bars; starts: grid index of each session's first bar; M bars per session; K bars per 30 minutes."""
    C = np.stack([g[s:s + M, 4] for s in starts]); O = np.array([g[s, 1] for s in starts])
    TP = np.stack([(g[s:s + M, 2] + g[s:s + M, 3] + g[s:s + M, 4]) / 3 for s in starts]); V = np.stack([g[s:s + M, 5] for s in starts])
    VW = np.cumsum(TP * V, 1) / np.maximum(np.cumsum(V, 1), 1e-12); VW = np.where(np.cumsum(V, 1) > 0, VW, C)
    mv = np.abs(C / O[:, None] - 1); dret = C[:, -1] / O - 1
    cs = np.cumsum(g[:, 4]); vs = np.cumsum(g[:, 5]); T = []; daily = {}
    for s in range(look, len(starts)):
        sig = mv[s - look:s].mean(0); sd = float(np.std(dret[s - look:s])) or 1e-9; lev = min(4.0, 0.02 / sd)
        pos, stop, e, te, tag = 0, 0.0, 0.0, 0, None; pnl = 0.0
        def close(px, m):
            nonlocal pos, pnl
            r = pos * (px / e - 1); fee = cost_fn(e) / e
            T.append(dict(coin=coin, t=te, r=r / sd, fee=fee / sd, ret=r, **tag)); pnl += (r - fee) * lev; pos = 0
        for m in range(M):
            px = C[s, m]
            if pos and ((pos > 0 and px < stop) or (pos < 0 and px > stop)): close(px, m)
            if (m + 1) % K == 0 and m < M - 1:
                ub, lb, vw = O[s] * (1 + sig[m]), O[s] * (1 - sig[m]), VW[s, m]
                if pos > 0:
                    stop = max(ub, vw)
                    if px < stop: close(px, m)
                elif pos < 0:
                    stop = min(lb, vw)
                    if px > stop: close(px, m)
                if not pos:
                    # entry: outside the band AND on the right side of the stop (else the stop would fire on the same close)
                    if px > ub and px > vw: pos, stop = 1, max(ub, vw)
                    elif px < lb and px < vw: pos, stop = -1, min(lb, vw)
                    if pos:
                        gi = starts[s] + m; e, te = px, int(g[gi, 0])
                        sma = (cs[gi] - cs[gi - bars_day]) / bars_day if gi >= bars_day else px
                        h1 = bars_day // 24; vday = (vs[gi] - vs[gi - bars_day]) / 24 if gi >= bars_day else 0
                        push = vday > 0 and (vs[gi] - vs[gi - h1]) >= 1.3 * vday
                        tag = dict(side=pos, trend=(px > sma) if pos > 0 else (px < sma), push=bool(push), busy=athens_busy(te + K * 0))
        if pos: close(C[s, M - 1], M - 1)
        daily[int(g[starts[s], 0])] = pnl
    return T, daily
def sharpe(dailies, ann):
    days = sorted(set(k for d in dailies for k in d)); p = np.array([np.mean([d[k] for d in dailies if k in d]) for k in days])
    if len(p) < 5: return None, None, None
    cut = len(p) * 2 // 3; f = lambda x: float(x.mean() / x.std() * math.sqrt(ann)) if x.std() > 0 else 0.0
    return f(p), f(p[:cut]), f(p[cut:])
def rule1(bmap):
    for anchor, label in ((0, "00:00 UTC anchor"), (13 * 60 + 30, "13:30 UTC anchor, flat 21:00")):
        allT, dailies = [], []
        for coin, sym in bmap:
            a = bn_klines(sym, "1m", ARGS.days1)
            if len(a) < 20 * 1440: print("  rule1 skip", coin, "short history", flush=True); continue
            g = grid(a, 60000); t0 = int(g[0, 0])
            first = ((t0 // DAY) + 1) * DAY + anchor * 60000; M = 1440 if anchor == 0 else 450
            starts = [int((d - t0) // 60000) for d in range(first, int(g[-1, 0]) - M * 60000, DAY)]
            T, daily = noise(g, coin, starts, M, 30, lambda e: COST * e, 1440); allT += T; dailies.append(daily)
        filters_report("1 noise-area VWAP", label, allT)
        sh = sharpe(dailies, 365); ROWS[-5]["sharpe"] = sh
def rule1_index():
    NY = ZoneInfo("America/New_York")
    for sym, mult in (("ES=F", 5.0), ("NQ=F", 2.0)):
        a = yahoo(sym); g = grid(a, 300000); t0 = int(g[0, 0]); starts = []
        dates = sorted({dt.datetime.fromtimestamp(t / 1000, NY).date() for t in a[:, 0]})
        have = set(a[:, 0].astype(np.int64).tolist())
        for d in dates:
            s = int(dt.datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY).timestamp() * 1000)
            if d.weekday() < 5 and sum((s + k * 300000) in have for k in range(78)) >= 74: starts.append(int((s - t0) // 300000))
        cost = lambda e, m=mult: 2 * 0.25 + 1.5 / m  # points per round trip
        T, daily = noise(g, sym, starts, 78, 6, cost, 288)
        for x in T: x["busy"] = True; x["push"] = x["push"]  # busy hours are a crypto filter; the cash session is the window
        report("1 noise-area VWAP (index)", f"{sym} 09:30 ET, 5m, MES/MNQ costs", T)
        ROWS[-1]["sharpe"] = sharpe([daily], 252)

# ---------------------------------------------------------------- rule 2: first half hour predicts last half hour
def rule2(bmap):
    NY = ZoneInfo("America/New_York")
    for mode in ("UTC 13:30-20:00 (as written)", "NY 09:30-16:00 (moves with DST)"):
        allT = []
        for coin, sym in bmap:
            a = bn_klines(sym, "5m", ARGS.days2)
            if len(a) < 40 * 288: continue
            g = grid(a, 300000); t0 = int(g[0, 0]); idx = lambda ms: int((ms - t0) // 300000)
            cs = np.cumsum(g[:, 4]); vs = np.cumsum(g[:, 5]); recs = []
            for d0 in range((t0 // DAY + 1) * DAY, int(g[-1, 0]) - DAY, DAY):
                day = dt.datetime.fromtimestamp(d0 / 1000, UTC).date()
                if mode.startswith("UTC"): op = d0 + (13 * 60 + 30) * 60000
                else: op = int(dt.datetime(day.year, day.month, day.day, 9, 30, tzinfo=NY).timestamp() * 1000)
                i0 = idx(op); i1 = i0 + 6; ie = i0 + 72; ix = i0 + 78  # 30 min, 6 h, 6.5 h
                if ix >= len(g): break
                recs.append(dict(t=op + 72 * 300000, r1=g[i1 - 1, 4] / g[i0, 1] - 1, rmid=g[ie - 1, 4] / g[i1 - 1, 4] - 1,
                                 v1=g[i0:i1, 5].sum(), e=g[ie - 1, 4], ie=ie, last=abs(g[ix - 1, 4] / g[ie - 1, 4] - 1)))
            for k in range(20, len(recs)):
                r = recs[k]; s = 1 if r["r1"] > 0 else -1 if r["r1"] < 0 else 0
                if not s: continue
                sd = np.mean([x["last"] for x in recs[k - 20:k]]); vavg = np.mean([x["v1"] for x in recs[k - 20:k]])
                e = r["e"]; stop = e * (1 - s * sd); out = None
                for j in range(r["ie"], r["ie"] + 6):
                    if (s > 0 and g[j, 3] <= stop) or (s < 0 and g[j, 2] >= stop): out = stop; break
                if out is None: out = g[r["ie"] + 5, 4]
                ret = s * (out / e - 1); gi = r["ie"] - 1
                sma = (cs[gi] - cs[gi - 288]) / 288; vday = (vs[gi] - vs[gi - 288]) / 24
                allT.append(dict(coin=coin, t=r["t"], r=ret / sd, fee=COST / sd, maker=0.0003 / sd, agree=(np.sign(r["rmid"]) == s),
                                 vol=r["v1"] >= 1.3 * vavg, trend=(e > sma) if s > 0 else (e < sma),
                                 push=(vs[gi] - vs[gi - 12]) >= 1.3 * vday, busy=athens_busy(r["t"])))
        report("2 first->last half hour", mode, allT)
        report("2 first->last half hour", mode + " +sign(R1)=sign(Rmid)", [x for x in allT if x["agree"]])
        report("2 first->last half hour", mode + " +open vol>=1.3x", [x for x in allT if x["vol"]])
        report("2 first->last half hour", mode + " +agree +open vol", [x for x in allT if x["agree"] and x["vol"]])
        mk = [dict(x, fee=x["maker"]) for x in allT if x["agree"]]
        report("2 first->last half hour", mode + " +agree, MAKER fills 0.03% rt", mk)
        filters_report("2 first->last half hour", mode + " +agree", [x for x in allT if x["agree"]])

# ---------------------------------------------------------------- break + retest signals (hlauto), for rules 3/4/5
def retest(K):  # copied verbatim from krakenscan.py (what hlauto trades)
    for i in range(max(48, len(K) - 25), len(K) - 1):
        w = K[i - 48:i]; hi, lo = max(x[2] for x in w), min(x[3] for x in w)
        if (hi - lo) / lo > 0.04 or not (K[i][4] > hi or K[i][4] < lo): continue
        s = 1 if K[i][4] > hi else -1; edge = hi if s > 0 else lo
        for k in range(i + 1, len(K)):
            x = K[k]
            if (s > 0 and x[4] < lo) or (s < 0 and x[4] > hi): break
            if ((x[3] <= edge * 1.0015) if s > 0 else (x[2] >= edge * 0.9985)) and ((x[4] > edge and x[4] > x[1]) if s > 0 else (x[4] < edge and x[4] < x[1])):
                if k == len(K) - 1: return ("long" if s > 0 else "short", x[4], edge - s * 0.5 * (hi - lo), edge + s * (hi - lo), hi, lo)
                break
    return None
SIGS = None
def signals(coins):
    global SIGS
    if SIGS is not None: return SIGS
    out = []
    for coin in coins:
        a = hl_candles(coin, "15m"); K = [tuple(r) for r in a]
        for n in range(150, len(K) - 1):
            sig = retest(K[n - 80:n + 1])
            if not sig: continue
            side, e, stop, tgt, hi, lo = sig; L = side == "long"; risk = abs(e - stop)
            res, r = None, None
            for x in K[n + 1:n + 49]:
                hs = x[3] <= stop if L else x[2] >= stop; ht = x[2] >= tgt if L else x[3] <= tgt
                if hs: res, r = "stop", -1.0; break
                if ht: res, r = "target", abs(tgt - e) / risk; break
            if res is None:
                if n + 48 >= len(K): continue  # not finished by the end of the data
                res, r = "time", (K[n + 48][4] - e) / risk * (1 if L else -1)
            sma = sum(x[4] for x in K[n - 95:n + 1]) / 96
            vol = sum(x[5] for x in K[n - 3:n + 1]) / 4 / max(1e-9, sum(x[5] for x in K[n - 95:n + 1]) / 96)
            tc = int(K[n][0]) + 900000  # the moment the retest candle closed = when hlauto would act
            out.append(dict(coin=coin, t=tc, n=n, side=1 if L else -1, r=r, res=res, fee=COST * e / risk,
                            trend=(e > sma) if L else (e < sma), push=vol >= 1.3, busy=athens_busy(tc)))
    SIGS = out; return out

# ---------------------------------------------------------------- rule 3: exchange-open windows
WINDOWS = [("Tokyo", ZoneInfo("Asia/Tokyo"), (8, 0), (10, 0)), ("London", ZoneInfo("Europe/London"), (8, 0), (10, 0)),
           ("NewYork", ZoneInfo("America/New_York"), (9, 30), (12, 0))]
def window_of(ms):
    for name, tz, a, b in WINDOWS:
        l = dt.datetime.fromtimestamp(ms / 1000, tz); hm = (l.hour, l.minute)
        if a <= hm < b: return name, tz, a, l.date()
    return None
def rule3(coins):
    S = signals(coins); bars = {c: hl_candles(c, "15m") for c in coins}
    VS = {c: np.concatenate([[0], np.cumsum(a[:, 5])]) for c, a in bars.items()}; IX = {c: {int(t): i for i, t in enumerate(a[:, 0])} for c, a in bars.items()}
    for x in S:
        w = window_of(x["t"] - 1)  # the retest candle lies inside the window
        x["win"] = bool(w); x["active"] = False
        if not w: continue
        name, tz, (hh, mm), d = w; vs, idx = VS[x["coin"]], IX[x["coin"]]
        def wstart(day): return int(dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz).timestamp() * 1000)
        s0 = wstart(d); k = x["n"] - idx.get(s0, 10 ** 9)
        if k < 0: continue
        now_v = vs[x["n"] + 1] - vs[idx[s0]]; hist = []
        for j in range(1, 21):
            sj = idx.get(wstart(d - dt.timedelta(days=j)))
            if sj is not None and sj + k + 1 < len(vs): hist.append(vs[sj + k + 1] - vs[sj])
        x["active"] = len(hist) >= 10 and now_v >= 1.3 * np.mean(hist)
    report("3 break+retest windows", "baseline: all break+retest", S)
    report("3 break+retest windows", "current hours 15-19/22-01 Athens", [x for x in S if x["busy"]])
    report("3 break+retest windows", "outside current hours", [x for x in S if not x["busy"]])
    report("3 break+retest windows", "exchange-open windows (no vol)", [x for x in S if x["win"]])
    report("3 break+retest windows", "exchange-open windows ACTIVE (vol>=1.3x)", [x for x in S if x["active"]])
    report("3 break+retest windows", "outside exchange-open windows", [x for x in S if not x["win"]])
    report("3 break+retest windows", "ACTIVE windows +trend24h", [x for x in S if x["active"] and x["trend"]])
    report("3 break+retest windows", "current hours +trend24h +vol (hlauto 'sure')", [x for x in S if x["busy"] and x["trend"] and x["push"]])

# ---------------------------------------------------------------- rule 4: Donchian ensemble
NS = (10, 20, 30, 60, 90, 150, 250)
def donchian_scores(coin):
    a = hl_candles(coin, "1d"); H, L, C = a[:, 2], a[:, 3], a[:, 4]; sc = {}
    st = {N: 0 for N in NS}
    for i in range(len(a)):
        vals = []
        for N in NS:
            if i < N: continue
            hi, lo = H[i - N:i].max(), L[i - N:i].min()
            if C[i] > hi: st[N] = 1
            elif C[i] < (hi + lo) / 2: st[N] = 0
            vals.append(st[N])
        if vals: sc[int(a[i, 0]) + DAY] = float(np.mean(vals))  # known from the next UTC midnight on
    return sc, a
def score_at(sc, ms): return sc.get(ms // DAY * DAY)
def rule4(coins):
    S = signals(coins); SC = {c: donchian_scores(c)[0] for c in set(coins) | {"BTC"}}
    for x in S:
        s = score_at(SC[x["coin"]], x["t"]); b = score_at(SC["BTC"], x["t"]); x["score"], x["btc"] = s, b
        x["r4"] = s is not None and ((x["side"] > 0 and s >= 0.5) or (x["side"] < 0 and s == 0 and b is not None and b <= 0.3))
    report("4 Donchian ensemble filter", "baseline: all break+retest", S)
    report("4 Donchian ensemble filter", "Donchian filter", [x for x in S if x["r4"]])
    report("4 Donchian ensemble filter", "blocked by Donchian filter", [x for x in S if not x["r4"]])
    report("4 Donchian ensemble filter", "existing 24h-trend filter (compare)", [x for x in S if x["trend"]])
    report("4 Donchian ensemble filter", "Donchian +trend24h +vol +busy", [x for x in S if x["r4"] and x["trend"] and x["push"] and x["busy"]])
    # standalone: the published use, long-only daily, weight = score, costs on every change of weight
    rets, trades = {}, []
    for c in coins:
        sc, a = donchian_scores(c); ep = None
        for i in range(1, len(a)):
            w = sc.get(int(a[i, 0]), None)
            if w is None: continue
            r = a[i, 4] / a[i - 1, 4] - 1; wp = sc.get(int(a[i - 1, 0]), 0.0) or 0.0
            rets.setdefault(int(a[i, 0]), []).append(w * r - COST * abs(w - wp))
            if w > 0 and ep is None: ep = (int(a[i, 0]), a[i - 1, 4])
            if w == 0 and ep is not None:
                trades.append(dict(coin=c, t=ep[0], r=(a[i - 1, 4] / ep[1] - 1) * 100, fee=COST * 100)); ep = None
    report("4 Donchian ensemble filter", "STANDALONE daily long-only, per episode (unit = %)", trades, unit="%")
    days = sorted(rets); p = np.array([np.mean(rets[d]) for d in days]); cut = len(p) * 2 // 3
    f = lambda x: float(x.mean() / x.std() * math.sqrt(365))
    ROWS[-1]["sharpe"] = (f(p), f(p[:cut]), f(p[cut:])); ROWS[-1]["span"] = f"{dt.date.fromtimestamp(days[0] / 1000)}..{dt.date.fromtimestamp(days[-1] / 1000)}"

# ---------------------------------------------------------------- rule 5: funding crowding gate
def rule5(coins):
    S = signals(coins); span = int((NOW - min(x["t"] for x in S)) / DAY) + 95
    for c in coins:
        f = hl_funding(c, span)
        if len(f) < 48: continue
        t, r = f[:, 0], f[:, 1]; F = np.convolve(r, np.ones(24) / 24, "valid") * 24 * 365; tF = t[23:]
        for x in S:
            if x["coin"] != c: continue
            j = np.searchsorted(tF, x["t"], "right") - 1
            if j < 24 * 30: continue  # need at least 30 days of trailing funding
            h = F[max(0, j - 2160):j + 1]; P = (h <= F[j]).mean() * 100
            x["xlong"] = P >= 90 and F[j] >= 0.30; x["xshort"] = P <= 10 and F[j] <= -0.10; x["fund"] = True
    if "4" not in RULES: rule4(coins)
    G = [x for x in S if x.get("fund")]
    blocked = lambda x: (x["side"] > 0 and x["xlong"]) or (x["side"] < 0 and x["xshort"])
    report("5 funding crowding gate", "baseline (signals with 30d+ funding)", G)
    report("5 funding crowding gate", "gate on", [x for x in G if not blocked(x)])
    report("5 funding crowding gate", "blocked by gate (want negative)", [x for x in G if blocked(x)])
    report("5 funding crowding gate", "shorts while longs crowded", [x for x in G if x["side"] < 0 and x["xlong"]])
    def r45(x):
        if blocked(x) or x.get("score") is None: return False
        if x["side"] > 0: return x["score"] >= 0.5
        return (x["score"] == 0 and x["btc"] is not None and x["btc"] <= 0.3) or (x["xlong"] and x["score"] <= 0.5)
    report("5 funding crowding gate", "Donchian + funding gate", [x for x in G if r45(x)])

# ---------------------------------------------------------------- rule 7: 15m one-candle reversal
def rule7(coins):
    T = []
    for c in coins:
        a = hl_candles(c, "15m"); r = a[:, 4] / a[:, 1] - 1
        for n in range(96, len(a) - 1):
            if r[n] == 0: continue
            s = -1 if r[n] > 0 else 1; ret = s * (a[n + 1, 4] / a[n, 4] - 1); tc = int(a[n, 0]) + 900000
            sma = a[n - 95:n + 1, 4].mean(); vol = a[n - 3:n + 1, 5].mean() / max(1e-9, a[n - 95:n + 1, 5].mean())
            T.append(dict(coin=c, t=tc, r=ret * 1e4, fee=COST * 1e4, trend=(a[n, 4] > sma) if s > 0 else (a[n, 4] < sma), push=vol >= 1.3, busy=athens_busy(tc)))
    report("7 15m one-candle reversal", "fade last 15m candle, hold 1 (unit = bp)", T, unit="bp")
    report("7 15m one-candle reversal", "... only after big candles (|r| top 10%)", big7(T, coins), unit="bp")
def big7(T, coins):
    out = []
    for c in coins:
        a = hl_candles(c, "15m"); r = np.abs(a[:, 4] / a[:, 1] - 1); q = np.quantile(r, 0.9)
        big = {int(a[n, 0]) + 900000 for n in range(len(a)) if r[n] >= q}
        out += [x for x in T if x["coin"] == c and x["t"] in big]
    return out

# ---------------------------------------------------------------- main
if __name__ == "__main__":
    t0 = time.time(); cands = top_coins(ARGS.coins); coins = [c for _, c, _ in cands][:ARGS.coins]
    print("Hyperliquid top by 24h volume:", coins, flush=True)
    if RULES & {"1", "2"}:
        bmap = binance_map(cands, ARGS.coins); print("Binance spot price path for rules 1-2:", [c for c, _ in bmap], flush=True)
    if "1" in RULES: rule1(bmap); print(f"  rule 1 done {time.time() - t0:.0f}s", flush=True)
    if "1x" in RULES: rule1_index()
    if "2" in RULES: rule2(bmap); print(f"  rule 2 done {time.time() - t0:.0f}s", flush=True)
    if "3" in RULES: rule3(coins)
    if "4" in RULES: rule4(coins)
    if "5" in RULES: rule5(coins)
    if "7" in RULES: rule7(coins)
    fmt = lambda v: "   -  " if v is None else f"{v:+.3f}"
    print(f"\n{'rule / variant':74s} {'unit':4s} {'n':>6s} {'win':>5s} {'net':>7s} {'gross':>7s} {'IS n/net':>13s} {'OOS n/net':>13s}  best | worst  SURV")
    for r in ROWS:
        if not r["n"]: print(f"{(r['rule'] + ' | ' + r['variant'])[:74]:74s}      0"); continue
        ex = "" if "sharpe" not in r or not r["sharpe"] or r["sharpe"][0] is None else "  sharpe all/IS/OOS " + "/".join(f"{v:.2f}" for v in r["sharpe"])
        print(f"{(r['rule'] + ' | ' + r['variant'])[:74]:74s} {r['unit']:4s} {r['n']:6d} {r['win']:5.0%} {r['net']:+7.3f} {r['gross']:+7.3f} "
              f"{r['is_n']:5d} {fmt(r['is_net'])} {r['oos_n']:5d} {fmt(r['oos_net'])}  {r['best']} | {r['worst']}  {'YES' if r['survives'] else 'no'}{ex}{'  ' + r['span'] if 'span' in r else ''}")
    json.dump(ROWS, open(os.path.join(ARGS.cache, "majors-results.json"), "w"), indent=1, default=str)
    print(f"\n{time.time() - t0:.0f}s; results also in {os.path.join(ARGS.cache, 'majors-results.json')}")
