# Candle-rule edge tests: six candidate rules from the trading research, backtested on REAL candles with REAL costs.
# Read-only: it only reads public candle data (Hyperliquid info API, Yahoo chart API). It never places, closes or modifies an order.
#   python3 edgetests/candles.py [--coins 15] [--cache DIR] [--refresh]
# Data limits (Hyperliquid keeps only the last 5000 candles per interval): 15m ~52 days, 1h ~208 days. Index: Yahoo ES=F/NQ=F 5m, 60 days.
# Costs: Hyperliquid taker 0.045%/side + 0.02%/side slippage = 0.13% round trip. Index: 1 tick slippage each side + $1.5 RT on MES/MNQ.
# Grading: walk the bars after entry; stop and target in the same candle = stop; a gap through the stop exits at the open.
# Split: first 2/3 of each market's time span = in-sample, last 1/3 = out-of-sample. A variant "survives" only if net avg R > 0
# in BOTH halves and it has >= 40 trades in total.
import json, os, sys, time, urllib.request, statistics as st, datetime as dt
from zoneinfo import ZoneInfo
ATH, NY = ZoneInfo("Europe/Athens"), ZoneInfo("America/New_York")
A = sys.argv[1:]
NCOIN = int(A[A.index("--coins") + 1]) if "--coins" in A else 15
CACHE = A[A.index("--cache") + 1] if "--cache" in A else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache")
REFRESH = "--refresh" in A
os.makedirs(CACHE, exist_ok=True)
HL_RT = 0.00045 * 2 + 0.0002 * 2          # fraction of price, round trip
HL_SKIP = 0.009                            # rule text: stop must be >= 10 x 0.09% taker RT
IDX = {"ES": dict(tick=0.25, pv=5.0), "NQ": dict(tick=0.25, pv=2.0)}  # MES $5/pt, MNQ $2/pt
for k, v in IDX.items(): v["cost"] = 2 * v["tick"] + 1.5 / v["pv"]    # points per round trip

# ---------------- data ----------------
def info(body):
    for i in range(6):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=json.dumps(body).encode(), headers={"content-type": "application/json"}), timeout=20))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(3 * (i + 1))
    raise RuntimeError("hyperliquid 429")

def cached(name, fn):
    p = os.path.join(CACHE, name + ".json")
    if os.path.exists(p) and not REFRESH and time.time() - os.path.getmtime(p) < 6 * 3600: return json.load(open(p))
    d = fn(); json.dump(d, open(p, "w")); return d

def top_coins(n):  # busiest perps right now by 24h notional volume, read live
    m, ctx = info({"type": "metaAndAssetCtxs"})
    v = sorted(((float(c["dayNtlVlm"]), u["name"]) for u, c in zip(m["universe"], ctx) if not u.get("isDelisted")), reverse=True)
    return [c for _, c in v][:n]

def hl(coin, iv):  # all candles Hyperliquid still has, paged by time; closed bars only. (t, o, h, l, c, v)
    def get():
        now = int(time.time() * 1000); K = []; stt = now - 400 * 86400 * 1000
        while stt < now:
            c = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": stt, "endTime": now}})
            if not c: break
            K += [(x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"])) for x in c if x["T"] < now and (not K or x["t"] > K[-1][0])]
            if len(c) < 5000: break
            stt = c[-1]["T"] + 1
        return K
    return [tuple(x) for x in cached(f"hl_{coin}_{iv}", get)]

def yahoo(sym):  # 5m, 60 days, includes Globex hours
    def get():
        r = urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}=F?interval=5m&range=60d", headers={"user-agent": "Mozilla/5.0"})
        d = json.load(urllib.request.urlopen(r, timeout=30))["chart"]["result"][0]; q = d["indicators"]["quote"][0]
        now = time.time(); out = []
        for i, t in enumerate(d["timestamp"]):
            o, h, l, c, v = (q[k][i] for k in ("open", "high", "low", "close", "volume"))
            if None in (o, h, l, c) or t + 300 > now: continue
            out.append((t * 1000, o, h, l, c, v or 0.0))
        return out
    return [tuple(x) for x in cached(f"yh_{sym}_5m", get)]

def resample(K, minutes):
    ms = minutes * 60000; out = []
    for x in K:
        b = x[0] // ms * ms
        if out and out[-1][0] == b:
            t, o, h, l, c, v = out[-1]; out[-1] = (t, o, max(h, x[2]), min(l, x[3]), x[4], v + x[5])
        else: out.append((b, x[1], x[2], x[3], x[4], x[5]))
    return out

# ---------------- helpers ----------------
def atrs(K, n=14):
    tr = [K[0][2] - K[0][3]] + [max(K[i][2], K[i - 1][4]) - min(K[i][3], K[i - 1][4]) for i in range(1, len(K))]
    a = [None] * len(K); s = 0
    for i in range(len(K)):
        s += tr[i]
        if i >= n: s -= tr[i - n]
        if i >= n - 1: a[i] = s / n
    return a

def smas(K, n):
    a = [None] * len(K); s = 0
    for i in range(len(K)):
        s += K[i][4]
        if i >= n: s -= K[i - n][4]
        if i >= n - 1: a[i] = s / n
    return a

def ath_hour(t): return dt.datetime.fromtimestamp(t / 1000, ATH).hour
def busy_crypto(t): h = ath_hour(t); return 15 <= h < 19 or h >= 22 or h < 1
def busy_index(t):  # US cash session 09:30-16:00 New York (= 16:30-23:00 Athens now)
    d = dt.datetime.fromtimestamp(t / 1000, NY); m = d.hour * 60 + d.minute; return d.weekday() < 5 and 570 <= m < 960

def hourvol(K, i, per_hour):  # current hlauto definition: last-hour volume vs the 24h hourly mean
    n24 = 24 * per_hour
    if i < n24: return 0
    last = sum(x[5] for x in K[i - per_hour + 1:i + 1]); mean = sum(x[5] for x in K[i - n24 + 1:i + 1]) / 24
    return last / mean if mean else 0

def walk(K, j, side, e, stop, tgt, maxbars, entry_bar_checks_stop=False):
    """Bars after j (and optionally j itself for stop only). Returns (exit_price, exit_index)."""
    L = side > 0
    if entry_bar_checks_stop and ((K[j][3] <= stop) if L else (K[j][2] >= stop)): return stop, j
    end = min(len(K) - 1, j + maxbars)
    for k in range(j + 1, end + 1):
        o, h, l = K[k][1], K[k][2], K[k][3]
        if (o <= stop) if L else (o >= stop): return o, k
        hs = (l <= stop) if L else (h >= stop)
        ht = tgt is not None and ((h >= tgt) if L else (l <= tgt))
        if hs: return stop, k
        if ht: return tgt, k
    return K[end][4], end

class Book:  # one list of trades per variant
    def __init__(s): s.v = {}
    def add(s, var, mkt, t, side, e, stop, x, cost_frac):
        risk = abs(e - stop)
        if risk <= 0: return
        g = (x - e) / risk * side; s.v.setdefault(var, []).append(dict(m=mkt, t=t, g=g, n=g - cost_frac * e / risk))

SPLIT = {}  # market -> split time
def report(title, book, out):
    out.append(f"\n## {title}")
    out.append(f"{'variant':44s} {'n':>5s} {'win':>4s} {'netR':>6s} {'grossR':>6s} | {'IS n':>5s} {'IS R':>6s} | {'OOS n':>5s} {'OOS R':>6s} | best / worst  | survives")
    res = {}
    for var, T in book.v.items():
        if not T: continue
        n = len(T); w = sum(x["n"] > 0 for x in T) / n; net = st.mean(x["n"] for x in T); gr = st.mean(x["g"] for x in T)
        IS = [x for x in T if x["t"] < SPLIT[x["m"]]]; OS = [x for x in T if x["t"] >= SPLIT[x["m"]]]
        ri = st.mean(x["n"] for x in IS) if IS else float("nan"); ro = st.mean(x["n"] for x in OS) if OS else float("nan")
        by = {}
        for x in T: by.setdefault(x["m"], []).append(x["n"])
        rk = sorted(((sum(v) / len(v), m) for m, v in by.items() if len(v) >= 3))
        best = f"{rk[-1][1]} {rk[-1][0]:+.2f}" if rk else "-"; worst = f"{rk[0][1]} {rk[0][0]:+.2f}" if rk else "-"
        surv = n >= 40 and IS and OS and ri > 0 and ro > 0
        res[var] = dict(n=n, win=w, net=net, gross=gr, is_n=len(IS), is_r=ri, oos_n=len(OS), oos_r=ro, best=best, worst=worst, survives=bool(surv))
        out.append(f"{var:44s} {n:5d} {w:4.0%} {net:+6.2f} {gr:+6.2f} | {len(IS):5d} {ri:+6.2f} | {len(OS):5d} {ro:+6.2f} | {best} / {worst} | {'YES' if surv else 'no'}")
    return res

# ---------------- markets ----------------
def markets():
    M = []
    for c in top_coins(NCOIN):
        k15 = hl(c, "15m"); k1h = hl(c, "1h")
        M.append(dict(name=c, kind="hl", k15=k15, k1h=k1h, k4h=resample(k1h, 240), k5=None,
                      cost=lambda e: HL_RT, okstop=lambda e, r: r / e >= HL_SKIP, busy=busy_crypto, tick=lambda p: p * 1e-5))
        time.sleep(0.3)
    for s in IDX:
        k5 = yahoo(s); c = IDX[s]["cost"]
        M.append(dict(name=s, kind="idx", k5=k5, k15=resample(k5, 15), k1h=resample(k5, 60), k4h=resample(k5, 240),
                      cost=lambda e, c=c: c / e, okstop=lambda e, r, c=c: r >= 10 * c, busy=busy_index, tick=lambda p, t=IDX[s]["tick"]: t))
    return M

# ---------------- rule 1: range break + retest ----------------
def rule1(M):
    B = Book()
    for m in M:
        K = m["k15"]; a = atrs(K); s96 = smas(K, 96); per_day = 96
        # NR7 / inside-bar flags for the rule-3 "as a filter" variant
        rng = [x[2] - x[3] for x in K]
        nr7ib = [i >= 7 and rng[i] == min(rng[i - 6:i + 1]) and K[i][2] <= K[i - 1][2] and K[i][3] >= K[i - 1][3] for i in range(len(K))]
        slotmean = {}
        i = 14 * per_day; nxt = i
        while i < len(K) - 1:
            if i < nxt: i += 1; continue
            hi = max(x[2] for x in K[i - 48:i]); lo = min(x[3] for x in K[i - 48:i]); c = K[i][4]
            side = 1 if c > hi + 0.25 * a[i] else -1 if c < lo - 0.25 * a[i] else 0
            if not side: i += 1; continue
            edge = hi if side > 0 else lo
            prior = [K[i - d * per_day][5] for d in range(1, 15)]  # same 15m slot, prior 14 days
            rv = K[i][5] / (sum(prior) / 14) if sum(prior) else 0
            f = dict(trend=(c > s96[i]) if side > 0 else (c < s96[i]), rvol=rv >= 1.3, hvol=hourvol(K, i, 4) >= 1.3,
                     busy=m["busy"](K[i][0]), nr7=any(nr7ib[i - 4:i]))
            done = i + 8
            for j in range(i + 1, min(i + 9, len(K) - 1)):
                x = K[j]
                touch = (x[3] <= edge * 1.001) if side > 0 else (x[2] >= edge * 0.999)
                hold = (x[4] > edge) if side > 0 else (x[4] < edge)
                if not (touch and hold): continue
                e = x[4]
                stop = min(x[3], edge - a[i]) if side > 0 else max(x[2], edge + a[i]); R = abs(e - stop)
                if not m["okstop"](e, R): done = j; break
                proj = edge + side * (hi - lo); t15 = e + side * 1.5 * R
                tgt = min(proj, t15) if side > 0 else max(proj, t15)
                if (tgt - e) * side < 0.5 * R: done = j; break
                px, k = walk(K, j, side, e, stop, tgt, 16); done = k
                cf = m["cost"](e); mk = m["name"]
                B.add("raw (break+retest, no filters)", mk, x[0], side, e, stop, px, cf)
                if f["trend"]: B.add("+24h trend", mk, x[0], side, e, stop, px, cf)
                if f["rvol"]: B.add("+slot relvol>=1.3 (Zarattini)", mk, x[0], side, e, stop, px, cf)
                if f["hvol"]: B.add("+hour vol>=1.3 (hlauto)", mk, x[0], side, e, stop, px, cf)
                if f["busy"]: B.add("+busy hours", mk, x[0], side, e, stop, px, cf)
                if f["trend"] and f["busy"] and f["rvol"]: B.add("FULL: trend+slot relvol+busy", mk, x[0], side, e, stop, px, cf)
                if f["trend"] and f["busy"] and f["hvol"]: B.add("FULL: trend+hour vol+busy", mk, x[0], side, e, stop, px, cf)
                if f["trend"] and f["busy"] and (f["hvol"] or f["rvol"]): B.add("FULL: trend+(either vol)+busy", mk, x[0], side, e, stop, px, cf)
                if f["nr7"] and f["trend"] and f["busy"] and (f["hvol"] or f["rvol"]): B.add("FULL + NR7-IB in last 4 bars (rule 3 filter)", mk, x[0], side, e, stop, px, cf)
                if f["nr7"]: B.add("raw + NR7-IB in last 4 bars", mk, x[0], side, e, stop, px, cf)
                break
            nxt = done + 1; i += 1
    return B

# ---------------- rule 2: first half-hour predicts last half-hour ----------------
def rule2(M):
    B = Book()
    for m in M:
        K = m["k5"] if m["k5"] else m["k15"]; a = atrs(K); bar = (K[1][0] - K[0][0]) // 60000
        days = {}
        for i, x in enumerate(K):
            d = dt.datetime.fromtimestamp(x[0] / 1000, NY)
            if d.weekday() >= 5: continue
            mm = d.hour * 60 + d.minute; days.setdefault(d.date(), {})[mm] = i
        hist = []
        for day in sorted(days):
            D = days[day]
            need = [570, 600 - bar, 900, 930 - bar, 930, 960 - bar]
            if any(n not in D for n in need): continue
            r1 = K[D[600 - bar]][4] / K[D[570]][1] - 1
            r9 = K[D[930 - bar]][4] / K[D[900]][1] - 1
            med = st.median(hist[-20:]) if len(hist) >= 20 else None; hist.append(abs(r1))
            if med is None or r1 == 0: continue
            side = 1 if r1 > 0 else -1
            j = D[930]; e = K[j][1]; atr = a[j - 1]
            stop = e - side * 1.5 * atr
            # entry at the 15:30 NY open; walk from that bar (stop checked inside it, ambiguous = stop), time exit at 16:00
            n_bars = D[960 - bar] - j
            if (K[j][3] <= stop) if side > 0 else (K[j][2] >= stop): px = stop
            else: px, _ = walk(K, j, side, e, stop, None, n_bars)
            cf = m["cost"](e); mk = m["name"]; t = K[j][0]
            B.add("raw sign(r1), no noise filter", mk, t, side, e, stop, px, cf)
            if abs(r1) >= 0.5 * med:
                B.add("RULE: |r1|>=0.5x20d median", mk, t, side, e, stop, px, cf)
                if (r9 > 0) == (side > 0): B.add("RULE + 15:00-15:30 NY same sign", mk, t, side, e, stop, px, cf)
                if hourvol(K, D[600 - bar], 60 // bar) >= 1.3: B.add("RULE + vol>=1.3 at 10:00 NY", mk, t, side, e, stop, px, cf)
    return B

# ---------------- rule 3: NR7 inside bar, 1h ----------------
def rule3(M):
    B = Book()
    for m in M:
        K = m["k1h"]; a = atrs(K); s24 = smas(K, 24); rng = [x[2] - x[3] for x in K]; i = 720; nxt = 0
        while i < len(K) - 2:
            if i < nxt or not (rng[i] == min(rng[i - 6:i + 1]) and K[i][2] <= K[i - 1][2] and K[i][3] >= K[i - 1][3]): i += 1; continue
            win = [x for x in a[i - 719:i + 1] if x]; lowatr = sorted(win).index(a[i]) / len(win) < 0.3 if a[i] in win else False
            bs = K[i][2] + m["tick"](K[i][2]); ss = K[i][3] - m["tick"](K[i][3])
            trend_side = 1 if K[i][4] > s24[i] else -1
            for want in ("oco", "trend"):
                for j in range(i + 1, min(i + 4, len(K))):
                    up = K[j][2] >= bs; dn = K[j][3] <= ss
                    if want == "trend": up, dn = (up, False) if trend_side > 0 else (False, dn)
                    if not (up or dn): continue
                    if up and dn: side = 1; e = bs; stop = ss; px = ss  # both stops in one bar: unknown order, count as a loss
                    else:
                        side = 1 if up else -1; e = max(K[j][1], bs) if up else min(K[j][1], ss); stop = ss if up else bs
                        px, _ = walk(K, j, side, e, stop, e + side * 2 * (bs - ss), 6, entry_bar_checks_stop=True)
                    R = abs(e - stop)
                    if not m["okstop"](e, R): break
                    cf = m["cost"](e); mk = m["name"]; t = K[j][0]; busy = m["busy"](K[i][0])
                    if want == "oco":
                        B.add("raw OCO both sides", mk, t, side, e, stop, px, cf)
                        if lowatr: B.add("OCO + ATR bottom 30%", mk, t, side, e, stop, px, cf)
                    else:
                        B.add("trend side only", mk, t, side, e, stop, px, cf)
                        if busy: B.add("RULE: trend side + busy hours", mk, t, side, e, stop, px, cf)
                        if busy and lowatr: B.add("RULE + ATR bottom 30%", mk, t, side, e, stop, px, cf)
                        if busy and hourvol(K, i, 1) >= 1.3: B.add("RULE + vol>=1.3", mk, t, side, e, stop, px, cf)
                    nxt = j + 6; break
            i += 1
    return B

# ---------------- rule 4: three-bar reversals with a defined prior trend ----------------
def patterns(K, t, a):  # bar1=t-2, bar2=t-1, bar3=t ; returns list of (name, side)
    b1, b2, b3 = K[t - 2], K[t - 1], K[t]; A = a[t - 3]
    if A is None: return []
    out = []
    body = lambda x: abs(x[4] - x[1]); bull = lambda x: x[4] > x[1]; bear = lambda x: x[4] < x[1]
    for side in (1, -1):
        up = bull if side > 0 else bear; dn = bear if side > 0 else bull
        def wick_ok(x):
            r = x[2] - x[3]
            return r > 0 and ((x[2] - max(x[1], x[4])) if side > 0 else (min(x[1], x[4]) - x[3])) <= 0.3 * r
        inside = lambda o, p: min(p[1], p[4]) <= o <= max(p[1], p[4])
        if all(up(x) and body(x) >= 0.5 * A and wick_ok(x) for x in (b1, b2, b3)) and inside(b2[1], b1) and inside(b3[1], b2) \
           and (b2[4] - b1[4]) * side > 0 and (b3[4] - b2[4]) * side > 0: out.append(("three soldiers/crows", side))
        if dn(b1) and body(b1) >= A and up(b2) and min(b2[1], b2[4]) >= min(b1[1], b1[4]) and max(b2[1], b2[4]) <= max(b1[1], b1[4]) \
           and (b3[4] - b1[1]) * side > 0: out.append(("three inside", side))
        if dn(b1) and up(b2) and min(b2[1], b2[4]) <= min(b1[1], b1[4]) and max(b2[1], b2[4]) >= max(b1[1], b1[4]) and body(b2) > body(b1) \
           and (b3[4] - b2[4]) * side > 0: out.append(("three outside", side))
        if dn(b1) and body(b1) >= A and body(b2) <= 0.3 * body(b1) and up(b3) and (b3[4] - (b1[1] + b1[4]) / 2) * side > 0: out.append(("morning/evening star", side))
    return out

def rule4(M):
    B = Book()
    for m in M:
        for tf, K, n24 in (("1h", m["k1h"], 24), ("4h", m["k4h"], 6)):
            a = atrs(K); s10 = smas(K, 10); s24 = smas(K, n24); nxt = {"time": 0, "R": 0}
            for t in range(30, len(K) - 1):
                p = t - 3
                if s10[p - 5] is None: continue
                for name, side in patterns(K, t, a):
                    trend_ok = (K[p][4] < s10[p] and s10[p] < s10[p - 5]) if side > 0 else (K[p][4] > s10[p] and s10[p] > s10[p - 5])
                    if not trend_ok: continue
                    e = K[t][4]; stop = min(x[3] for x in K[t - 2:t + 1]) if side > 0 else max(x[2] for x in K[t - 2:t + 1]); R = abs(e - stop)
                    if not m["okstop"](e, R): continue
                    cf = m["cost"](e); mk = m["name"]; busy = m["busy"](K[t][0]); tr = (e > s24[t]) if side > 0 else (e < s24[t])
                    for ex in ("time", "R"):
                        if t < nxt[ex]: continue
                        px, k = walk(K, t, side, e, stop, e + side * 1.5 * R if ex == "R" else None, 10); nxt[ex] = k
                        lab = f"{tf} {'10-bar time exit' if ex == 'time' else '1.5R or 10 bars'}"
                        B.add(f"{lab}: all patterns", mk, K[t][0], side, e, stop, px, cf)
                        B.add(f"{lab}: {name}", mk, K[t][0], side, e, stop, px, cf)
                        if tr: B.add(f"{lab}: +24h trend", mk, K[t][0], side, e, stop, px, cf)
                        if busy: B.add(f"{lab}: +busy", mk, K[t][0], side, e, stop, px, cf)
                        vol = hourvol(K, t, 1) >= 1.3 if tf == "1h" else K[t][5] >= 1.3 * st.mean(x[5] for x in K[t - 6:t])
                        if vol: B.add(f"{lab}: +vol>=1.3", mk, K[t][0], side, e, stop, px, cf)
                    break
    return B

# ---------------- rule 5: liquidity sweep at round numbers / equal highs-lows, 1h ----------------
ROUND = {"BTC": 1000, "ETH": 100, "NQ": 100}
def rule5(M):
    B = Book()
    for m in M:
        K = m["k1h"]; s24 = smas(K, 24); step = ROUND.get(m["name"]); nxt = 0
        piv_h = [i for i in range(2, len(K) - 2) if K[i][2] > max(K[i - 1][2], K[i - 2][2], K[i + 1][2], K[i + 2][2])]
        piv_l = [i for i in range(2, len(K) - 2) if K[i][3] < min(K[i - 1][3], K[i - 2][3], K[i + 1][3], K[i + 2][3])]
        def eq_levels(piv, i, col):
            P = [K[p][col] for p in piv if i - 48 <= p <= i - 3]; out = []
            for a_ in range(len(P)):
                for b_ in range(a_ + 1, len(P)):
                    if abs(P[a_] - P[b_]) / P[a_] <= 0.0005: out.append((P[a_] + P[b_]) / 2)
            return out
        for i in range(60, len(K) - 1):
            if i < nxt: continue
            o, h, l, c = K[i][1:5]; r = h - l
            if r <= 0: continue
            lows = eq_levels(piv_l, i, 3); highs = eq_levels(piv_h, i, 2)
            if step:
                lows.append((l // step + 1) * step if (l // step + 1) * step < c else l // step * step); highs.append(h // step * step)
            got = None
            for L_ in lows:
                if l < L_ * (1 - 0.0005) and c > L_ and (c - l) >= 0.6 * r: got = (1, L_); break
            if not got:
                for L_ in highs:
                    if h > L_ * (1 + 0.0005) and c < L_ and (h - c) >= 0.6 * r: got = (-1, L_); break
            if not got: continue
            side = got[0]; e = c; stop = l * (1 - 0.001) if side > 0 else h * (1 + 0.001); R = abs(e - stop)
            if m["kind"] == "hl" and R / e < 0.004: continue
            if m["kind"] == "idx" and not m["okstop"](e, R): continue
            opp = [x for x in (eq_levels(piv_h, i, 2) if side > 0 else eq_levels(piv_l, i, 3)) if (x - e) * side > 0]
            if step: opp.append((e // step + 1) * step if side > 0 else (e // step) * step if e % step else e - step)
            opp = [x for x in opp if (x - e) * side > 0]
            lvl = min(opp, key=lambda x: abs(x - e)) if opp else None
            tgt = e + side * 1.5 * R
            if lvl is not None and abs(lvl - e) > 1.5 * R: tgt = lvl
            px, k = walk(K, i, side, e, stop, tgt, 48); nxt = k
            cf = m["cost"](e); mk = m["name"]; tr = (e > s24[i]) if side > 0 else (e < s24[i])
            B.add("standalone sweep (1h)", mk, K[i][0], side, e, stop, px, cf)
            if tr: B.add("+24h trend on reversal side (proxy for 'side already on')", mk, K[i][0], side, e, stop, px, cf)
            if tr and m["busy"](K[i][0]): B.add("+trend +busy", mk, K[i][0], side, e, stop, px, cf)
            if tr and m["busy"](K[i][0]) and hourvol(K, i, 1) >= 1.3: B.add("+trend +busy +vol>=1.3", mk, K[i][0], side, e, stop, px, cf)
    return B

# ---------------- rule 6: engulfing after a measured trend ----------------
def rule6(M):
    B = Book()
    for m in M:
        for tf, K, n24 in (("1h", m["k1h"], 24), ("4h", m["k4h"], 6)):
            a = atrs(K); s20 = smas(K, 20); s24 = smas(K, n24); nxt = 0
            for t in range(30, len(K) - 1):
                if t < nxt or a[t] is None: continue
                p, x = K[t - 1], K[t]; bp, bx = abs(p[4] - p[1]), abs(x[4] - x[1])
                for side in (1, -1):
                    prev_ok = (p[4] < p[1]) if side > 0 else (p[4] > p[1]); cur_ok = (x[4] > x[1]) if side > 0 else (x[4] < x[1])
                    eng = (x[1] <= p[4] and x[4] >= p[1]) if side > 0 else (x[1] >= p[4] and x[4] <= p[1])
                    falls = sum((K[k][4] < K[k - 1][4]) if side > 0 else (K[k][4] > K[k - 1][4]) for k in range(t - 5, t))
                    below = (p[4] < s20[t - 1]) if side > 0 else (p[4] > s20[t - 1])
                    if not (prev_ok and cur_ok and eng and bx >= a[t] and bx >= 1.5 * bp and falls >= 4 and below): continue
                    e = x[4]; stop = x[3] - 0.1 * a[t] if side > 0 else x[2] + 0.1 * a[t]; R = abs(e - stop)
                    if not m["okstop"](e, R): continue
                    px, k = walk(K, t, side, e, stop, e + side * 1.5 * R, 10); nxt = k
                    cf = m["cost"](e); mk = m["name"]; tr = (e > s24[t]) if side > 0 else (e < s24[t])
                    B.add(f"{tf} standalone", mk, x[0], side, e, stop, px, cf)
                    if tr: B.add(f"{tf} +24h trend", mk, x[0], side, e, stop, px, cf)
                    if m["busy"](x[0]): B.add(f"{tf} +busy", mk, x[0], side, e, stop, px, cf)
                    vol = (hourvol(K, t, 1) if tf == "1h" else x[5] / max(1e-9, st.mean(y[5] for y in K[t - 6:t]))) >= 1.3
                    if vol: B.add(f"{tf} +vol>=1.3", mk, x[0], side, e, stop, px, cf)
                    break
    return B

if __name__ == "__main__":
    M = markets()
    out = [f"# Candle edge tests  run {dt.datetime.now(ATH):%Y-%m-%d %H:%M} Athens",
           "markets: " + ", ".join(m["name"] for m in M),
           f"crypto cost {HL_RT:.2%} RT (taker+slip); index cost ES {IDX['ES']['cost']:.2f} pt, NQ {IDX['NQ']['cost']:.2f} pt RT",
           "R after costs = R before - cost/stop distance. IS = first 2/3 of each market's data span, OOS = last 1/3."]
    def setsplit(key):
        for m in M:
            K = m[key]; SPLIT[m["name"]] = K[0][0] + (K[-1][0] - K[0][0]) * 2 / 3
    allres = {}
    for title, fn, key in (("1. range break + retest (15m, crypto ~52d, ES/NQ 60d)", rule1, "k15"),
                           ("2. first half-hour -> last half-hour (crypto 15m ~52d, ES/NQ 5m 60d)", rule2, "k15"),
                           ("3. NR7 inside bar (1h, crypto ~208d, ES/NQ 60d)", rule3, "k1h"),
                           ("4. three-bar reversals (1h/4h, crypto ~208d, ES/NQ 60d)", rule4, "k1h"),
                           ("5. liquidity sweep standalone (1h)", rule5, "k1h"),
                           ("6. engulfing (1h/4h)", rule6, "k1h")):
        setsplit(key); allres[title] = report(title, fn(M), out)
    print("\n".join(out))
    json.dump(allres, open(os.path.join(CACHE, "results.json"), "w"), indent=1)
