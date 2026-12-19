# "Topic machine" edge tests: six execution / positioning rules from the research worker, backtested on REAL data with REAL costs.
# Read-only. It reads public data only (Hyperliquid info API, data.binance.vision archives). It never places, closes or modifies
# an order and never imports hltrade / memetrade / papertrade.
#   python3 edgetests/machine.py [--coins 15] [--refresh] [--only 1,2,...]
# Costs (fraction of price): taker 0.045%/side, maker 0.015%/side, slippage 0.02% on every taker fill (none on a resting maker fill).
# Grading: walk the bars after the fill; stop and target in the same candle = stop; a gap through the stop exits at the open.
# Split: per market, first 2/3 of its time span = in-sample (IS), last 1/3 = out-of-sample (OOS). A variant "survives" only
# with net avg R > 0 in BOTH halves and >= 40 trades in total.
# Data limits: Hyperliquid keeps the last 5000 candles per interval (1m ~3.5 d, 5m ~17 d, 15m ~52 d, 1h ~208 d).
# Binance REST is geo-blocked here (451); Binance USDT-M 1m klines (with taker-buy volume) come from data.binance.vision.
import csv, io, json, os, sys, time, urllib.request, zipfile, statistics as st, datetime as dt
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens")
A = sys.argv[1:]
NCOIN = int(A[A.index("--coins") + 1]) if "--coins" in A else 15
ONLY = set(A[A.index("--only") + 1].split(",")) if "--only" in A else set("123456")
REFRESH = "--refresh" in A
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".cache"); os.makedirs(CACHE, exist_ok=True)
TK, MK, SL = 0.00045, 0.00015, 0.0002
TAKER_RT = 2 * (TK + SL)            # 0.13% : the existing rule, market in, market/stop out
MIN = 60000; H = 3600000; D = 86400000

# ---------------- data ----------------
def info(body):
    for i in range(6):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=json.dumps(body).encode(), headers={"content-type": "application/json"}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(3 * (i + 1))
    raise RuntimeError("hyperliquid 429")

def cached(name, fn, ttl=6 * 3600):
    p = os.path.join(CACHE, name + ".json")
    if os.path.exists(p) and not REFRESH and time.time() - os.path.getmtime(p) < ttl: return json.load(open(p))
    d = fn(); json.dump(d, open(p, "w")); return d

def top_coins(n):
    m, ctx = info({"type": "metaAndAssetCtxs"})
    v = sorted(((float(c["dayNtlVlm"]), u["name"]) for u, c in zip(m["universe"], ctx) if not u.get("isDelisted")), reverse=True)
    return [c for _, c in v][:n]

def hl(coin, iv):  # every candle Hyperliquid still has, closed bars only: (t, o, h, l, c, v)
    def get():
        now = int(time.time() * 1000); K = []; s = now - 400 * D
        while s < now:
            c = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": s, "endTime": now}})
            if not c: break
            K += [(x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"])) for x in c if x["T"] < now and (not K or x["t"] > K[-1][0])]
            if len(c) < 5000: break
            s = c[-1]["T"] + 1
        return K
    return [tuple(x) for x in cached(f"hl_{coin}_{iv}", get)]

def funding(coin, full=False):  # hourly funding rates: last 60 days, or (full) as far back as the API serves: [(t, rate)]
    def get():
        now = int(time.time() * 1000); out = []; s = 0 if full else now - 60 * D
        while s < now:
            f = info({"type": "fundingHistory", "coin": coin, "startTime": s})
            if not f: break
            out += [(x["time"], float(x["fundingRate"])) for x in f if not out or x["time"] > out[-1][0]]
            if len(f) < 500: break
            s = f[-1]["time"] + 1; time.sleep(0.15)
        return out
    return [tuple(x) for x in cached(f"fund_{coin}_{'all' if full else '60d'}", get)]

def fills(addr):  # all fills Hyperliquid still serves for a wallet (most recent 10000)
    def get():
        now = int(time.time() * 1000); out = []; s = 0
        while s < now:
            f = info({"type": "userFillsByTime", "user": addr, "startTime": s, "aggregateByTime": True})
            if not f: break
            out += [x for x in f if not out or x["time"] >= out[-1]["time"] and x["tid"] != out[-1]["tid"]]
            if len(f) < 2000: break
            s = f[-1]["time"] + 1; time.sleep(0.2)
        return out
    return cached(f"fills_{addr[:10]}", get)

def bvision(sym, iv, start_ms):  # Binance USDT-M klines from the public archive: (t, o, h, l, c, quoteVol, takerBuyQuote)
    def zipcsv(url):
        try: b = urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0"}), timeout=60).read()
        except urllib.error.HTTPError: return None
        z = zipfile.ZipFile(io.BytesIO(b)); rows = []
        for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
            if not r or not r[0].isdigit(): continue
            rows.append((int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[7]), float(r[10])))
        return rows
    out = []; d0 = dt.datetime.fromtimestamp(start_ms / 1000, dt.timezone.utc).date().replace(day=1); today = dt.datetime.now(dt.timezone.utc).date()
    d = d0
    while d <= today:
        ym = f"{d.year}-{d.month:02d}"
        if (d.year, d.month) < (today.year, today.month):
            part = cached(f"bv_{sym}_{iv}_{ym}", lambda: zipcsv(f"https://data.binance.vision/data/futures/um/monthly/klines/{sym}/{iv}/{sym}-{iv}-{ym}.zip"), ttl=10 ** 9)
            if part is None: return None
            out += part
        else:
            for day in range(1, today.day):
                ds = f"{ym}-{day:02d}"
                part = cached(f"bv_{sym}_{iv}_{ds}", lambda: zipcsv(f"https://data.binance.vision/data/futures/um/daily/klines/{sym}/{iv}/{sym}-{iv}-{ds}.zip"), ttl=10 ** 9)
                if part: out += part
        d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    out.sort(); return [tuple(x) for x in out if x[0] >= start_ms]

def bsym(coin):  # Hyperliquid coin -> Binance USDT-M symbol (k-prefixed coins are 1000x on both venues)
    return ("1000" + coin[1:] if coin.startswith("k") else coin) + "USDT"

# ---------------- helpers ----------------
def smas(K, n, f=lambda x: x[4]):
    a = [None] * len(K); s = 0
    for i in range(len(K)):
        s += f(K[i])
        if i >= n: s -= f(K[i - n])
        if i >= n - 1: a[i] = s / n
    return a
def atrs(K, n=14):
    tr = [K[0][2] - K[0][3]] + [max(K[i][2], K[i - 1][4]) - min(K[i][3], K[i - 1][4]) for i in range(1, len(K))]
    return smas([(0, 0, 0, 0, x) for x in tr], n)
def busy(t): h = dt.datetime.fromtimestamp(t / 1000, ATH).hour; return 15 <= h < 19 or h >= 22 or h < 1
def idx_at(K, t):  # index of the last bar that opened at or before t
    lo, hi = 0, len(K) - 1
    if not K or K[0][0] > t: return -1
    while lo < hi:
        m = (lo + hi + 1) // 2
        if K[m][0] <= t: lo = m
        else: hi = m - 1
    return lo

def walk(K, j, side, stop, tgt, maxbars, check_first=True):
    """From bar j (stop-only check on j when check_first), walk forward. Returns (exit_px, exit_idx, kind)."""
    L = side > 0
    if check_first and ((K[j][3] <= stop) if L else (K[j][2] >= stop)): return stop, j, "stop"
    end = min(len(K) - 1, j + maxbars)
    for k in range(j + 1, end + 1):
        o, h, l = K[k][1], K[k][2], K[k][3]
        if (o <= stop) if L else (o >= stop): return o, k, "stop"
        if (l <= stop) if L else (h >= stop): return stop, k, "stop"
        if tgt is not None and ((h >= tgt) if L else (l <= tgt)): return tgt, k, "target"
    return K[end][4], end, "time"

def retest(K):  # the existing break-and-retest signal (krakenscan.py / hlauto.py), unchanged
    for i in range(max(48, len(K) - 25), len(K) - 1):
        w = K[i - 48:i]; hi, lo = max(x[2] for x in w), min(x[3] for x in w)
        if (hi - lo) / lo > 0.04 or not (K[i][4] > hi or K[i][4] < lo): continue
        s = 1 if K[i][4] > hi else -1; edge = hi if s > 0 else lo
        for k in range(i + 1, len(K)):
            x = K[k]
            if (s > 0 and x[4] < lo) or (s < 0 and x[4] > hi): break
            if ((x[3] <= edge * 1.0015) if s > 0 else (x[2] >= edge * 0.9985)) and ((x[4] > edge and x[4] > x[1]) if s > 0 else (x[4] < edge and x[4] < x[1])):
                if k == len(K) - 1: return (s, x[4], edge - s * 0.5 * (hi - lo), edge + s * (hi - lo), hi, lo, edge)
                break
    return None

def filters(K, n, side, e, s96):  # the existing hlbacktest.py filters: 24h trend, last-hour volume >= 1.3x 24h mean, busy hours
    trend = (e > s96[n]) if side > 0 else (e < s96[n])
    vol = sum(x[5] for x in K[n - 3:n + 1]) / 4 / max(1e-12, sum(x[5] for x in K[n - 95:n + 1]) / 96)
    return dict(trend=trend, vol=vol >= 1.3, busy=busy(K[n][0]))

class Book:
    def __init__(s): s.v = {}
    def add(s, var, mkt, t, side, e, stop, x, cost):  # cost = fraction of price paid in total
        r = abs(e - stop)
        if r <= 0: return
        g = (x - e) / r * side; s.v.setdefault(var, []).append(dict(m=mkt, t=t, g=g, n=g - cost * e / r))
    def addf(s, var, f, *a):  # base + each filter + all three
        s.add(var, *a)
        for k in ("trend", "vol", "busy"):
            if f[k]: s.add(f"{var} +{k}", *a)
        if f["trend"] and f["vol"] and f["busy"]: s.add(f"{var} +ALL3", *a)

SPLIT = {}
def report(title, book, out, unit="R"):
    out.append(f"\n## {title}")
    out.append(f"{'variant':52s} {'n':>5s} {'win':>4s} {'net'+unit:>7s} {'gross':>7s} | {'IS n':>5s} {'IS':>7s} | {'OOS n':>5s} {'OOS':>7s} | best / worst | survives")
    res = {}
    for var, T in book.v.items():
        if not T: continue
        n = len(T); w = sum(x["n"] > 0 for x in T) / n; net = st.mean(x["n"] for x in T); gr = st.mean(x["g"] for x in T)
        IS = [x for x in T if x["t"] < SPLIT[x["m"]]]; OS = [x for x in T if x["t"] >= SPLIT[x["m"]]]
        ri = st.mean(x["n"] for x in IS) if IS else float("nan"); ro = st.mean(x["n"] for x in OS) if OS else float("nan")
        by = {}
        for x in T: by.setdefault(x["m"], []).append(x["n"])
        rk = sorted((sum(v) / len(v), m) for m, v in by.items() if len(v) >= 3)
        best = f"{rk[-1][1]} {rk[-1][0]:+.2f}" if rk else "-"; worst = f"{rk[0][1]} {rk[0][0]:+.2f}" if rk else "-"
        surv = bool(n >= 40 and IS and OS and ri > 0 and ro > 0)
        res[var] = dict(n=n, win=round(w, 3), net=round(net, 4), gross=round(gr, 4), is_n=len(IS), is_r=round(ri, 4), oos_n=len(OS), oos_r=round(ro, 4), best=best, worst=worst, survives=surv)
        out.append(f"{var:52s} {n:5d} {w:4.0%} {net:+7.3f} {gr:+7.3f} | {len(IS):5d} {ri:+7.3f} | {len(OS):5d} {ro:+7.3f} | {best} / {worst} | {'YES' if surv else 'no'}")
    return res

# ---------------- base signal on 15m, one open trade per coin ----------------
def base_signals(coin, K):
    s96 = smas(K, 96); out = []; busy_until = -1
    for n in range(150, len(K) - 1):
        if n <= busy_until: continue
        sig = retest(K[max(0, n - 80):n + 1])   # retest() only looks back 25 + 48 bars
        if not sig: continue
        side, e, stop, tgt, hi, lo, edge = sig
        if (e - stop) * side <= 0: continue
        px, k, kind = walk(K, n, side, stop, tgt, 48, check_first=False)  # market entry at the signal close (the existing rule)
        out.append(dict(n=n, t=K[n][0] + 15 * MIN, side=side, e=e, stop=stop, tgt=tgt, edge=edge, x=px, k=k, kind=kind, f=filters(K, n, side, e, s96)))
        busy_until = k
    return out

# ---------------- rule 1: maker-only execution ----------------
def fine_window(F, t0, secs):  # bars of the finest series that cover [t0, t0+secs)
    out = []
    for name, K, ms in F:
        if not K or K[0][0] > t0 or K[-1][0] < t0: continue
        i = idx_at(K, t0)
        if K[i][0] < t0: i += 1
        j = i
        while j < len(K) and K[j][0] < t0 + secs * 1000: out.append(K[j]); j += 1
        if not out and i < len(K): out = [K[i]]
        return name, out
    return None, []

def maker_fill(bars, side, lim):  # ALO resting at lim: cancel if the market moves > 0.10% away before it trades THROUGH lim
    for b in bars:
        if (b[1] > lim * 1.001) if side > 0 else (b[1] < lim * 0.999): return False
        if (b[3] < lim) if side > 0 else (b[2] > lim): return True
        if (b[2] > lim * 1.001) if side > 0 else (b[3] < lim * 0.999): return False  # ran away inside the bar without filling
    return False

def rule1(data, out):
    B = Book(); stats = {}
    for coin, d in data.items():
        K = d["k15"]; F = [("1m", d["k1"], MIN), ("5m", d["k5"], 5 * MIN), ("15m", K, 15 * MIN)]
        for s in d["sig"]:
            side, e, stop, tgt = s["side"], s["e"], s["stop"], s["tgt"]
            B.addf("1. taker baseline (existing rule, all signals)", s["f"], coin, s["t"], side, e, stop, s["x"], TAKER_RT)
            for lbl, lim in (("1a. ALO at retest level/bid nearer stop", min(e, s["edge"]) if side > 0 else max(e, s["edge"])), ("1b. ALO at best bid/ask (signal close)", e)):
                if abs(e - lim) / lim > 0.001: filled = False; res = "away"   # already > 0.10% from mid: the cancel rule fires at once
                else:
                    res, bars = fine_window(F, s["t"], 90); filled = maker_fill(bars, side, lim)
                st_ = stats.setdefault(lbl, dict(sig=0, fill=0, res={}, filled_base=[], missed_base=[]))
                st_["sig"] += 1; st_["res"][res] = st_["res"].get(res, 0) + 1
                if filled: st_.setdefault("fby", {})[res] = st_.setdefault("fby", {}).get(res, 0) + 1
                base_r = (s["x"] - e) / abs(e - stop) * side - TAKER_RT * e / abs(e - stop)
                if not filled: st_["missed_base"].append(base_r); continue
                st_["fill"] += 1; st_["filled_base"].append(base_r)
                if (lim - stop) * side <= 0: continue
                j = s["n"] + 1
                px, k, kind = walk(K, j, side, stop, tgt, 48, check_first=True)
                cost = MK + (MK if kind == "target" else TK + SL)
                B.addf(lbl, s["f"], coin, s["t"], side, lim, stop, px, cost)
    res = report("Rule 1: maker-only (ALO) entry + resting ALO take-profit, stop = taker trigger", B, out)
    for lbl, s in stats.items():
        fb, mb = s["filled_base"], s["missed_base"]
        out.append(f"  {lbl}: fill rate {s['fill']}/{s['sig']} = {s['fill'] / max(1, s['sig']):.0%} (fill window graded on {s['res']}; fills by candle size {s.get('fby')}: the 1m count is the honest 90-s fill rate, 5m/15m overstate it); "
                   f"taker-R of the SAME signals: filled {st.mean(fb) if fb else float('nan'):+.3f} vs missed {st.mean(mb) if mb else float('nan'):+.3f} (adverse selection if filled < missed)")
        res[lbl + " fill"] = dict(fill_rate=round(s["fill"] / max(1, s["sig"]), 3), filled_taker_r=round(st.mean(fb), 4) if fb else None, missed_taker_r=round(st.mean(mb), 4) if mb else None)
    return res

# ---------------- rule 2: funding-extreme filter ----------------
def avg24(Fd, t):  # mean of the last 24 hourly rates paid at or before t
    i = idx_at([(x[0],) for x in Fd], t)
    if i < 23: return None
    return sum(x[1] for x in Fd[i - 23:i + 1]) / 24

def rule2(data, out):
    B = Book(); blocked = []
    for coin, d in data.items():
        Fd = d["fund"]; sig = d["sig"]
        # re-fit on Hyperliquid's own history: per-coin 90th / 10th percentile of the 24h average, from the in-sample part only
        a_is = [avg24(Fd, s["t"]) for s in sig if s["t"] < SPLIT[coin]]; a_is = sorted(x for x in a_is if x is not None)
        p90 = a_is[int(0.9 * (len(a_is) - 1))] if a_is else 1; p10 = a_is[int(0.1 * (len(a_is) - 1))] if a_is else -1
        for s in sig:
            a = avg24(Fd, s["t"])
            if a is None: continue
            args = (coin, s["t"], s["side"], s["e"], s["stop"], s["x"], TAKER_RT)
            B.addf("2. base (taker), funding known", s["f"], *args)
            blk = (s["side"] > 0 and a >= 0.000100) or (s["side"] < 0 and a <= -0.000050)
            if blk: blocked.append((coin, s["side"], a, (s["x"] - s["e"]) / abs(s["e"] - s["stop"]) * s["side"] - TAKER_RT * s["e"] / abs(s["e"] - s["stop"])))
            else: B.addf("2a. fixed thresholds (+0.0100%/h, -0.0050%/h)", s["f"], *args)
            blk2 = (s["side"] > 0 and a >= p90) or (s["side"] < 0 and a <= p10)
            if not blk2: B.addf("2b. re-fit: IS p90 / p10 per coin", s["f"], *args)
            else: B.add("2b. the trades it BLOCKS", *args)
    res = report("Rule 2: funding filter on the base signal (blocks longs into rich funding, shorts into negative)", B, out)
    out.append(f"  fixed thresholds blocked {len(blocked)} trades; their net R {st.mean(x[3] for x in blocked) if blocked else float('nan'):+.3f} "
               f"(the filter helps only if this is negative). Highest 24h avg funding seen at a signal: "
               f"{max((avg24(d['fund'], s['t']) or -1) for d in data.values() for s in d['sig']) * 100:.4f}%/h")
    res["2a blocked"] = dict(n=len(blocked), net=round(st.mean(x[3] for x in blocked), 4) if blocked else None)
    return res

# ---------------- rule 3: funding carry harvest ----------------
def rule3(coins, out):
    sm = info({"type": "spotMeta"}); tok = {t["index"]: t["name"] for t in sm["tokens"]}
    pairs = {}
    for u in sm["universe"]:
        b, q = tok[u["tokens"][0]], tok[u["tokens"][1]]
        if q == "USDC": pairs.setdefault(b, u["name"])
    B = Book(); Bb = Book(); lines = []
    COST = 2 * (0.0004 + MK)   # spot maker 0.04% + perp maker 0.015%, in and out (the rule's ~0.11%)
    for coin in coins:
        sp = pairs.get(coin) or pairs.get("U" + coin)
        if not sp: continue
        Fd = funding(coin, full=True); P = hl(coin, "1h"); S = hl(sp, "1h"); time.sleep(0.3)
        if len(Fd) < 48: continue
        SPLIT[coin + "-carry"] = Fd[0][0] + (Fd[-1][0] - Fd[0][0]) * 2 // 3
        Pi = {x[0] // H: x[4] for x in P}; Si = {x[0] // H: x[4] for x in S}
        inpos = False; low_run = 0; tr = []
        for i in range(24, len(Fd)):
            w = [x[1] for x in Fd[i - 23:i + 1]]; a = sum(w) / 24; t = Fd[i][0]
            if not inpos:
                if a >= 0.000023 and min(w) > 0: inpos = True; t0 = t; got = 0.0; low_run = 0; h0 = t // H
            else:
                got += Fd[i][1]
                low_run = low_run + 1 if a < 0.000010 else 0
                if low_run >= 6 or i == len(Fd) - 1:
                    inpos = False; h1 = t // H; days = (t - t0) / D
                    basis = None
                    if h0 in Pi and h1 in Pi and h0 in Si and h1 in Si:
                        basis = (Si[h1] / Si[h0] - 1) - (Pi[h1] / Pi[h0] - 1)
                        mx = max((x[2] for x in P if t0 <= x[0] <= t), default=Pi[h0]) / Pi[h0] - 1
                    tr.append((t0, days, got, basis))
                    # unit = % of notional: entry 1, "stop" 0, so R == return and cost*e/risk == cost
                    B.add("3. carry, funding only (full funding history)", coin + "-carry", t0, 1, 1.0, 0.0, 1.0 + got, COST)
                    if basis is not None:
                        Bb.add("3b. carry incl. spot-perp basis (spot candles exist)", coin + "-carry", t0, 1, 1.0, 0.0, 1.0 + got + basis, COST)
                        if mx > 0.40: lines.append(f"  {coin}: perp rose {mx:.0%} during a hold from {dt.datetime.fromtimestamp(t0 / 1000, ATH):%Y-%m-%d}: a 2x short would be near liquidation")
        if tr:
            yrs = (Fd[-1][0] - Fd[0][0]) / D / 365; inmkt = sum(x[1] for x in tr) / 365
            net = sum(x[2] - COST for x in tr)
            lines.append(f"  {coin} ({sp}): {len(tr)} carry trades over {yrs:.1f} y, {inmkt / yrs:.0%} of the time in market, avg hold {st.mean(x[1] for x in tr):.1f} d, "
                         f"funding-only net {net:+.2%} of notional total = {net / yrs:+.1%}/y on notional (~{net / yrs / 2:+.1%}/y on capital at 1x)")
    for b in (B, Bb):
        for v in b.v.values():
            for x in v: x["g"] *= 100; x["n"] *= 100
    res = report("Rule 3: cash-and-carry (spot long + perp short), unit = % of notional per trade", B, out, unit="%")
    res.update(report("Rule 3b: same, including the spot-perp basis change (needs both 1h series)", Bb, out, unit="%"))
    out += lines
    return res

# ---------------- rule 4: copy directional whales with a maker entry ----------------
def rule4(out):
    P = json.load(open(os.path.join(HERE, "..", "..", "..", ".claude", "skills", "btc-whales", "proven.json")))["wallets"]
    sets = {"4. two named wallets (0x15a4f009, 0x8e096995)": [w["a"] for w in P if w["a"].startswith(("0x15a4f009", "0x8e096995"))],
            "4c. every copyable directional wallet in proven.json": [w["a"] for w in P if w.get("copyable")]}
    B = Book(); stat = {}; candles = {}
    for c in ("BTC", "ETH", "SOL"):
        candles[c] = [("1m", hl(c, "1m"), MIN), ("5m", hl(c, "5m"), 5 * MIN), ("15m", hl(c, "15m"), 15 * MIN), ("1h", hl(c, "1h"), H)]
        k1h = candles[c][3][1]; candles[c + "atr"] = atrs(k1h); candles[c + "s24"] = smas(k1h, 24)
        SPLIT[c + "-whale"] = k1h[0][0] + (k1h[-1][0] - k1h[0][0]) * 2 // 3
    for var, addrs in sets.items():
        for a in addrs:
            Fl = [f for f in fills(a) if f["coin"] in ("BTC", "ETH", "SOL")]
            if not Fl: continue
            days = max(1, (Fl[-1]["time"] - Fl[0]["time"]) / D)
            allf = fills(a); fpd = len(allf) / max(1, (allf[-1]["time"] - allf[0]["time"]) / D) if allf else 0
            if fpd > 500: stat.setdefault(var, {}).setdefault("excluded MM", []).append(a[:10]); continue
            # group fills into events (same coin, same direction word, within 60 s)
            ev = []
            for f in Fl:
                sz = float(f["sz"]) * (1 if f["side"] == "B" else -1); sp = float(f["startPosition"])
                if ev and ev[-1]["coin"] == f["coin"] and f["time"] - ev[-1]["t1"] < 60000 and (sz > 0) == (ev[-1]["d"] > 0):
                    e = ev[-1]; e["d"] += sz; e["ntl"] += abs(sz) * float(f["px"]); e["t1"] = f["time"]; e["end"] = sp + sz; e["vw"] += abs(sz) * float(f["px"])
                else: ev.append(dict(coin=f["coin"], t0=f["time"], t1=f["time"], d=sz, start=sp, end=sp + sz, ntl=abs(sz) * float(f["px"]), vw=abs(sz) * float(f["px"])))
            for i, e in enumerate(ev):
                side = 1 if e["end"] > 0 else -1 if e["end"] < 0 else 0
                grows = side and (e["d"] > 0) == (side > 0)   # an open, an add, or a flip into the new side
                if not grows or e["ntl"] < 1e6: continue
                c = e["coin"]; wpx = e["vw"] / abs(e["d"])   # the whale's average fill price for this event
                pos0 = e["end"]
                # whale exit: first later event on this coin that leaves |position| <= 50% of pos0 or flips sign
                ex = next((x for x in ev[i + 1:] if x["coin"] == c and (abs(x["end"]) <= 0.5 * abs(pos0) or (x["end"] > 0) != (pos0 > 0))), None)
                tex = ex["t1"] if ex else None; pex = (ex["vw"] / abs(ex["d"])) if ex and ex["d"] else None
                gname, bars = fine_window([x for x in candles[c] if x[0] != "1h"] + [candles[c][3]], e["t1"] + 1, 300)
                if not bars: continue
                k1h = candles[c][3][1]; hi = idx_at(k1h, e["t1"])
                if hi < 24: continue
                lim = bars[0][1]  # best bid/ask at the whale's fill ~ the open of the next bar
                st_ = stat.setdefault(var, {}); st_["sig"] = st_.get("sig", 0) + 1; st_.setdefault("gran", {}); st_["gran"][gname] = st_["gran"].get(gname, 0) + 1
                filled = False
                for b in bars:  # cancel once price is 0.5% past the whale's fill in his direction (same-bar ambiguity = cancel)
                    if (b[2] > wpx * 1.005) if side > 0 else (b[3] < wpx * 0.995): break
                    if (b[3] < lim) if side > 0 else (b[2] > lim): filled = True; break
                if not filled: continue
                st_["fill"] = st_.get("fill", 0) + 1
                rng = k1h[hi - 12:hi]; far = min(x[3] for x in rng) if side > 0 else max(x[2] for x in rng)
                a14 = candles[c + "atr"][hi - 1]; s_atr = lim - side * 1.5 * a14
                stop = max(far, s_atr) if side > 0 else min(far, s_atr)   # whichever is nearer
                if (lim - stop) * side <= 0: continue
                tgt = lim + 2 * (lim - stop)
                # walk on the finest series that covers the fill, stop/target vs whale exit (whichever first)
                j = -1
                for nm, K, ms in [x for x in candles[c] if x[0] in ("15m", "1h")]:
                    j = idx_at(K, e["t1"])
                    if j >= 0 and K[j][0] + ms > e["t1"] and j < len(K) - 1: break
                    j = -1
                if j < 0: continue
                ex_in = tex is not None and tex < K[-1][0] + ms
                end_j = idx_at(K, tex) if ex_in else len(K) - 1
                px, k, kind = walk(K, j, side, stop, tgt, max(1, min(end_j - j, 30 * D // ms)), check_first=True)
                if ex_in and k >= end_j and kind == "time": px = pex; kind = "whale-exit"
                cost = MK + (MK if kind == "target" else TK + SL)
                f = dict(trend=(lim > candles[c + "s24"][hi - 1]) if side > 0 else (lim < candles[c + "s24"][hi - 1]),
                         vol=k1h[hi - 1][5] >= 1.3 * sum(x[5] for x in k1h[hi - 24:hi]) / 24, busy=busy(e["t1"]))
                B.addf(var, f, c + "-whale", e["t1"], side, lim, stop, px, cost)
    res = report("Rule 4: copy directional whale adds >= $1M (BTC/ETH/SOL) with an ALO entry; stop nearer of 12h far side / 1.5 ATR(1h); 2R or whale exit", B, out)
    for v, s in stat.items(): out.append(f"  {v}: signals {s.get('sig', 0)}, ALO filled {s.get('fill', 0)}, fill-window candles {s.get('gran')}, excluded as MM {s.get('excluded MM', [])}")
    return res

# ---------------- rule 5: quarter-hour opening imbalance as a filter ----------------
def rule5(data, out):
    B = Book(); ctx = []; done = []
    for coin, d in data.items():
        K = d["k15"]; t0 = K[0][0] - 31 * D
        try: Bk = bvision(bsym(coin), "1m", t0)
        except Exception as ex: Bk = None
        if not Bk: continue
        done.append(coin)
        bd = [x for x in Bk if (x[0] // MIN) % 15 == 0]  # the first minute after each :00/:15/:30/:45 boundary
        bt = [x[0] for x in bd]; imb = {}
        for i, x in enumerate(bd):
            if i < 96 * 7: continue   # at least 7 days of trailing boundaries; 30 days (2880) once available
            med = st.median(y[5] for y in bd[max(0, i - 2880):i])
            if med: imb[x[0]] = ((2 * x[6] - x[5]) / med, x[4] / x[1] - 1)
        # standalone context (what the paper measured): signed 8h and 12h return after |imbalance| > 1, before/after taker costs
        cm = {x[0]: x[4] for x in Bk}
        for tb, (v, _) in imb.items():
            if abs(v) <= 1: continue
            p0 = cm.get(tb + MIN); p8 = cm.get(tb + 8 * H); p12 = cm.get(tb + 12 * H)
            if p0 and p8 and p12: ctx.append((1 if v > 0 else -1) * (p12 / p0 - 1))
        for s in d["sig"]:
            v = imb.get(s["t"])
            if v is None: continue
            side = s["side"]; e = s["e"] * (1 + v[1])  # entry after the 60-s window: HL close moved by Binance's first-minute return
            args = (coin, s["t"], side, e, s["stop"], s["x"], TAKER_RT)
            if (e - s["stop"]) * side <= 0: continue
            B.addf("5. base, entered 60 s after the boundary", s["f"], *args)
            if (v[0] > 1 and side > 0) or (v[0] < -1 and side < 0) or abs(v[0]) <= 1: B.addf("5a. imbalance filter (blocks the opposite side when |x|>1)", s["f"], *args)
            if (v[0] > 1 and side > 0) or (v[0] < -1 and side < 0): B.add("5b. only when imbalance AGREES (|x|>1)", *args)
    res = report("Rule 5: quarter-hour opening order imbalance (Binance USDT-M first-minute taker flow) as a direction filter", B, out)
    if ctx: out.append(f"  standalone (paper's own test, 12h hold, {len(ctx)} boundaries over {', '.join(done)}): mean {st.mean(ctx) * 1e4:+.1f} bp gross, {(st.mean(ctx) - TAKER_RT) * 1e4:+.1f} bp after a 13 bp taker round trip, {(st.mean(ctx) - 2 * MK) * 1e4:+.1f} bp after a 3 bp maker round trip")
    res["5 standalone"] = dict(n=len(ctx), gross_bp=round(st.mean(ctx) * 1e4, 2) if ctx else None)
    return res

# ---------------- rule 6: cascade-candle fade (candle leg only) ----------------
def rule6(data, out):
    B = Book(); notes = []
    for coin, d in data.items():
        for src, K, sym in (("hl", d["k5"], coin), ("bn", None, bsym(coin))):
            if src == "bn":
                try: Bk = bvision(sym, "5m", int(time.time() * 1000) - 180 * D)
                except Exception: Bk = None
                if not Bk: continue
                K = [(x[0], x[1], x[2], x[3], x[4], x[5]) for x in Bk]
            mk = f"{coin}-{src}6"; SPLIT[mk] = K[0][0] + (K[-1][0] - K[0][0]) * 2 // 3
            rng = [x[2] - x[3] for x in K]; s288 = smas(K, 288); nxt = 0; vmean = smas(K, 288, lambda x: x[5]); med = None
            var = "6. HL 5m (17 d): range >= 4x median, ALO fade" if src == "hl" else "6b. Binance 5m prices (180 d), HL costs"
            for i in range(864, len(K) - 1):
                if i < nxt: continue
                if med is None or i % 288 == 0: med = st.median(rng[max(0, i - 8640):i])   # trailing 30-day median, refreshed daily
                if not med or rng[i] < 4 * med: continue
                o, h, l, c = K[i][1:5]
                side = -1 if c > o else 1     # counter to the move
                lvl = (h + l) / 2
                lim = min(lvl, c) if side > 0 else max(lvl, c)   # would cross -> re-posted at best bid/ask (rule 1 mechanics)
                stop = l * (1 - 0.003) if side > 0 else h * (1 + 0.003); tgt = o
                if (tgt - lim) * side <= 0 or (lim - stop) * side <= 0: continue
                j = next((k for k in range(i + 1, min(i + 7, len(K))) if ((K[k][3] < lim) if side > 0 else (K[k][2] > lim))), None)
                if j is None: nxt = i + 6; continue
                px, k, kind = walk(K, j, side, stop, tgt, 288, check_first=True)
                cost = MK + (MK if kind == "target" else TK + SL)
                f = dict(trend=(c > s288[i]) if side > 0 else (c < s288[i]), vol=K[i][5] >= 1.3 * (vmean[i] or 1e18), busy=busy(K[i][0]))
                B.addf(var, f, mk, K[i][0], side, lim, stop, px, cost); nxt = k + 1
    res = report("Rule 6: cascade-candle fade (liquidation leg NOT testable: no historical liquidation-flagged fills in the free API)", B, out)
    return res

# ---------------- main ----------------
if __name__ == "__main__":
    out = [f"# machine.py run {dt.datetime.now(ATH):%Y-%m-%d %H:%M} Athens"]; RES = {}
    coins = top_coins(NCOIN); out.append("coins (busiest Hyperliquid perps by 24h notional, read live): " + ", ".join(coins))
    data = {}
    if ONLY & set("1256"):
        for c in coins:
            K = hl(c, "15m")
            if len(K) < 300: continue
            SPLIT[c] = K[0][0] + (K[-1][0] - K[0][0]) * 2 // 3
            data[c] = dict(k15=K, k5=hl(c, "5m"), k1=hl(c, "1m") if "1" in ONLY else [], fund=funding(c) if "2" in ONLY else [], sig=base_signals(c, K))
            out.append(f"  {c}: 15m {dt.datetime.fromtimestamp(K[0][0] / 1000, ATH):%m-%d} -> {dt.datetime.fromtimestamp(K[-1][0] / 1000, ATH):%m-%d}, {len(data[c]['sig'])} base signals")
            time.sleep(0.2)
    for r, fn in (("1", lambda: rule1(data, out)), ("2", lambda: rule2(data, out)), ("3", lambda: rule3(coins, out)), ("4", lambda: rule4(out)), ("5", lambda: rule5(data, out)), ("6", lambda: rule6(data, out))):
        if r in ONLY:
            try: RES["rule" + r] = fn()
            except Exception as ex:
                import traceback; out.append(f"\n## Rule {r} FAILED: {ex!r}\n" + traceback.format_exc()[-800:])
        print("\n".join(out), flush=True); out.clear()
    json.dump(RES, open(os.path.join(CACHE, "machine_results.json"), "w"), indent=1)
