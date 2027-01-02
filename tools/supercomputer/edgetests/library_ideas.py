# Ideas pulled from the third-party GitHub skill library (tools/supercomputer/library/, read as DATA only) and backtested on REAL
# candles with REAL costs, the same way edge-lab did. Read-only: Hyperliquid info API (candleSnapshot, metaAndAssetCtxs) and the
# Yahoo chart API. It never places, closes or modifies an order and never imports hltrade / memetrade / papertrade.
#   python3 tools/supercomputer/edgetests/library_ideas.py [--coins 15] [--refresh] [--only 1,2,3,4,5]
# Costs: Hyperliquid 0.09% taker round trip + 0.02% slippage = 0.11% of price per trade. ES/NQ: max(edge-lab tick cost, 1.2 bp).
# Grading: stop and target inside the same candle = stop; a gap through the stop exits at the open.
# Split: per market, first 2/3 of its time span = in-sample (IS), last 1/3 = out-of-sample (OOS).
# Survives = net > 0 in BOTH halves and >= 40 trades.
#  1. Z-score mean reversion (agiprolabs mean-reversion/SKILL.md: |z|>=2 in, z crosses 0 out, |z|>=3 stop, max hold 3x half-life)
#     with the ADX regime gate (agiprolabs regime-detection/SKILL.md: ADX<20 = range, >25 = trend). HL 1h (~208 d) and 15m (~52 d).
#  2. Regime gate on edge-lab rule A (busy-hours break+retest): ADX(14) and ATR(14) percentile over 100 bars (regime-detection).
#  3. Exits on rule A (agiprolabs exit-strategies/SKILL.md): chandelier 22-bar high - 2.5 ATR(22); 25/25/25/25 ladder at 2R/3R/5R + trail.
#  4. Stockbee momentum burst on crypto daily (tradermonty stockbee-momentum-burst-screener): close/prev >= 1.04, volume > prev day,
#     stop = trigger-day low, review after 3-5 sessions. HL daily since listing.
#  5. Z-score mean reversion on ES/NQ 5m regular session (same rule as 1), flat at 16:00 New York.
import os, sys, json, time, math, statistics as st, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import machine as MC          # data + rule A signal, unchanged (no orders anywhere in it)
import candles as CD          # yahoo() + IDX costs
from zoneinfo import ZoneInfo
ATH, NY = ZoneInfo("Europe/Athens"), ZoneInfo("America/New_York")
A = sys.argv[1:]
NCOIN = int(A[A.index("--coins") + 1]) if "--coins" in A else 15
ONLY = set(A[A.index("--only") + 1].split(",")) if "--only" in A else set("12345")
COST = 0.0011
D = 86400000; MIN = 60000

# ---------------- indicators ----------------
def adx(K, n=14):  # Wilder ADX
    out = [None] * len(K); tr = pdm = mdm = 0.0; dxs = []; a = None
    for i in range(1, len(K)):
        h, l, pc, ph, pl = K[i][2], K[i][3], K[i - 1][4], K[i - 1][2], K[i - 1][3]
        t = max(h, pc) - min(l, pc); up, dn = h - ph, pl - l
        p = up if up > dn and up > 0 else 0.0; m = dn if dn > up and dn > 0 else 0.0
        if i <= n: tr += t; pdm += p; mdm += m
        else: tr = tr - tr / n + t; pdm = pdm - pdm / n + p; mdm = mdm - mdm / n + m
        if i < n or tr <= 0: continue
        pdi, mdi = 100 * pdm / tr, 100 * mdm / tr
        dx = 100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0.0
        if a is None:
            dxs.append(dx)
            if len(dxs) == n: a = sum(dxs) / n
        else: a = (a * (n - 1) + dx) / n
        out[i] = a
    return out

def atr_pct(K, n=14, look=100):  # percentile rank of ATR(n) within its last `look` values
    at = MC.atrs(K, n); out = [None] * len(K)
    for i in range(len(K)):
        w = [x for x in at[max(0, i - look + 1):i + 1] if x is not None]
        if len(w) >= look // 2 and at[i] is not None: out[i] = 100 * sum(x <= at[i] for x in w) / len(w)
    return out

def zscores(K, W):
    out = [None] * len(K)
    for i in range(W - 1, len(K)):
        c = [x[4] for x in K[i - W + 1:i + 1]]; m = sum(c) / W; sd = st.pstdev(c)
        if sd > 0: out[i] = (K[i][4] - m, sd, m)
    return out

# ---------------- book ----------------
SPLIT = {}
class Book:
    def __init__(s): s.v = {}
    def add(s, var, mkt, t, side, e, risk, x, cost_frac):
        if risk <= 0: return
        g = (x - e) * side; nb = (g / e - cost_frac) * 1e4; nr = g / risk - cost_frac * e / risk
        s.v.setdefault(var, []).append(dict(m=mkt, t=t, nb=nb, nr=nr))
    def addw(s, var, mkt, t, nb, nr): s.v.setdefault(var, []).append(dict(m=mkt, t=t, nb=nb, nr=nr))

def report(title, B, out, key="nr"):
    out.append(f"\n## {title}   (survival judged on {'net R' if key == 'nr' else 'net bp/trade'})")
    out.append(f"{'variant':46s} {'n':>5s} {'win':>4s} {'netR':>7s} {'netbp':>7s} | {'ISn':>5s} {'IS':>7s} | {'OOSn':>5s} {'OOS':>7s} | {'pos':>5s} | best / worst | surv")
    res = {}
    for var, T in B.v.items():
        n = len(T); w = sum(x["nb"] > 0 for x in T) / n; nr = st.mean(x["nr"] for x in T); nb = st.mean(x["nb"] for x in T)
        IS = [x[key] for x in T if x["t"] < SPLIT[x["m"]]]; OS = [x[key] for x in T if x["t"] >= SPLIT[x["m"]]]
        ri = st.mean(IS) if IS else float("nan"); ro = st.mean(OS) if OS else float("nan")
        by = {}
        for x in T: by.setdefault(x["m"], []).append(x[key])
        rk = sorted((sum(v) / len(v), m) for m, v in by.items() if len(v) >= 3)
        best = f"{rk[-1][1]} {rk[-1][0]:+.2f}" if rk else "-"; worst = f"{rk[0][1]} {rk[0][0]:+.2f}" if rk else "-"
        pos = f"{sum(v > 0 for v, _ in rk)}/{len(rk)}"                     # markets with a positive average (breadth)
        surv = bool(n >= 40 and IS and OS and ri > 0 and ro > 0)
        res[var] = dict(n=n, win=round(w, 3), net_r=round(nr, 4), net_bp=round(nb, 2), is_n=len(IS), is_=round(ri, 4), oos_n=len(OS), oos=round(ro, 4), pos=pos, survives=surv)
        out.append(f"{var:46s} {n:5d} {w:4.0%} {nr:+7.3f} {nb:+7.1f} | {len(IS):5d} {ri:+7.3f} | {len(OS):5d} {ro:+7.3f} | {pos:>5s} | {best} / {worst} | {'YES' if surv else 'no'}")
    return res

# ---------------- 1 / 5: z-score mean reversion ----------------
def zrev(B, name, K, W, label, cost_fn, ad, sess_end=None, busy_fn=None, maxhold=None):
    Z = zscores(K, W); i = W; maxhold = maxhold or 3 * W // 2
    while i < len(K) - 1:
        z = Z[i]
        if z is None or (sess_end and sess_end(i) is None): i += 1; continue
        d, sd, m = z; zz = d / sd
        if abs(zz) < 2 or abs(zz) >= 3: i += 1; continue
        side = -1 if zz > 0 else 1; e = K[i][4]; risk = sd   # R = 1 sigma = distance from z=2 to z=3
        x = None; k = i
        last = min(len(K) - 1, i + maxhold)
        if sess_end: last = min(last, sess_end(i))
        for k in range(i + 1, last + 1):
            zk = Z[k]
            if zk is None: continue
            zc = zk[0] / zk[1]
            if (zc >= 0) if side > 0 else (zc <= 0): x = K[k][4]; break          # back to the mean
            if (zc <= -3) if side > 0 else (zc >= 3): x = K[k][4]; break         # reversion failed
        if x is None: k = last; x = K[k][4]
        cf = cost_fn(e)
        tags = {}
        if ad is not None: a = ad[i]; tags["ADX<20"] = a is not None and a < 20; tags["ADX>25"] = a is not None and a > 25
        if busy_fn: tags["busy"] = busy_fn(K[i][0])
        B.add(label, name, K[i][0], side, e, risk, x, cf)
        for t, ok in tags.items():
            if ok: B.add(f"{label} +{t}", name, K[i][0], side, e, risk, x, cf)
        if tags.get("ADX<20") and tags.get("busy"): B.add(f"{label} +ADX<20+busy", name, K[i][0], side, e, risk, x, cf)
        i = k + 1

def test1(coins, out):
    B = Book()
    for c in coins:
        for iv, step in (("1h", 60), ("15m", 15)):
            K = MC.hl(c, iv)
            if len(K) < 500: continue
            SPLIT[c + iv] = K[0][0] + (K[-1][0] - K[0][0]) * 2 / 3
            ad = adx(K)
            for W in (20, 48):
                zrev(B, c + iv, K, W, f"1. z-rev {iv} W{W}", lambda e: COST, ad, busy_fn=lambda t, s=step: MC.busy(t + s * MIN))
    return report("1. Z-score mean reversion, HL perps (agiprolabs mean-reversion + regime-detection)", B, out, key="nb")

def test5(out):
    B = Book()
    for s in ("NQ", "ES"):
        K = CD.yahoo(s)
        if len(K) < 500: out.append(f"{s}: no data"); continue
        SPLIT[s] = K[0][0] + (K[-1][0] - K[0][0]) * 2 / 3
        day = {}; mins = {}; end = {}
        for i, x in enumerate(K):
            d = dt.datetime.fromtimestamp(x[0] / 1000, NY); m = d.hour * 60 + d.minute
            if d.weekday() < 5 and 570 <= m < 960: day[i] = d.date(); mins[i] = m; end[d.date()] = i   # last RTH bar of that date
        def sess_end(i):  # entries only on bars that open 10:00-15:50 NY; returns the last RTH bar of that day (exit at its close)
            if i not in day or not 600 <= mins[i] <= 950 or end[day[i]] <= i: return None
            return end[day[i]]
        ad = adx(K); cpt = CD.IDX[s]["cost"]
        for W in (20, 48):
            zrev(B, s, K, W, f"5. z-rev 5m W{W}", lambda e: max(cpt / e, 0.00012), ad, sess_end=sess_end, maxhold=3 * W // 2)
    return report("5. Z-score mean reversion ES/NQ 5m, 10:00-16:00 NY entries, flat at the close", B, out, key="nb")

# ---------------- 2 / 3: rule A with regime gates and new exits ----------------
def walk_ex(K, j, side, e, stop0, maxbars, mode):
    """mode 'chand': stop = max(stop0, HH since entry - 2.5*ATR22) (min/LL for shorts), no target.
       mode 'ladder': 25% at 2R (stop -> entry), 25% at 3R, 25% at 5R, last 25% on the chandelier. Returns R gross (weighted)."""
    R = abs(e - stop0); at = ATR22[id(K)]; stop = stop0; ext = e; left = 1.0; got = 0.0; steps = [(2, .25), (3, .25), (5, .25)]
    end = min(len(K) - 1, j + maxbars); L = side > 0
    for k in range(j, end + 1):
        o, h, l, c = K[k][1], K[k][2], K[k][3], K[k][4]
        if k > j and ((o <= stop) if L else (o >= stop)): return got + left * (o - e) * side / R
        if (l <= stop) if L else (h >= stop): return got + left * (stop - e) * side / R
        if mode == "ladder":
            while steps and ((h >= e + side * steps[0][0] * R) if L else (l <= e + side * steps[0][0] * R)):
                m, f = steps.pop(0); got += f * m; left -= f
                if m == 2: stop = e
        ext = max(ext, h) if L else min(ext, l)
        if at[k]: cs = ext - side * 2.5 * at[k]; stop = max(stop, cs) if L else min(stop, cs)
    return got + left * (K[end][4] - e) * side / R

ATR22 = {}
def test23(coins, out):
    B2, B3 = Book(), Book()
    for c in coins:
        K = MC.hl(c, "15m")
        if len(K) < 300: continue
        SPLIT[c] = K[0][0] + (K[-1][0] - K[0][0]) * 2 / 3
        ad = adx(K); ap = atr_pct(K); ATR22[id(K)] = MC.atrs(K, 22)
        for s in MC.base_signals(c, K):
            if not s["f"]["busy"]: continue                     # rule A = busy-hours retests only
            n, side, e, stop = s["n"], s["side"], s["e"], s["stop"]; R = abs(e - stop); cf = COST * e / R
            B2.add("2. A baseline (busy)", c, s["t"], side, e, R, s["x"], COST)
            a, p = ad[n], ap[n]
            if a is not None and a >= 25: B2.add("2. A +ADX>=25 (trend)", c, s["t"], side, e, R, s["x"], COST)
            if a is not None and a < 20: B2.add("2. A +ADX<20 (range)", c, s["t"], side, e, R, s["x"], COST)
            if p is not None and p > 75: B2.add("2. A +ATR pct>75 (high vol)", c, s["t"], side, e, R, s["x"], COST)
            if p is not None and p < 25: B2.add("2. A +ATR pct<25 (low vol)", c, s["t"], side, e, R, s["x"], COST)
            if p is not None and 25 <= p <= 75: B2.add("2. A +ATR pct 25-75", c, s["t"], side, e, R, s["x"], COST)
            B3.add("3. A exit: existing (stop/range target/48 bars)", c, s["t"], side, e, R, s["x"], COST)
            for mode in ("chand", "ladder"):
                for mb in (48, 96):
                    g = walk_ex(K, n + 1, side, e, stop, mb, mode); nr = g - cf
                    B3.addw(f"3. A exit: {mode} max {mb} bars", c, s["t"], nr * R / e * 1e4, nr)
    return report("2. Rule A + regime gate (agiprolabs regime-detection)", B2, out), report("3. Rule A + exits (agiprolabs exit-strategies)", B3, out)

# ---------------- 4: Stockbee momentum burst, crypto daily ----------------
def hl_daily(c):
    def get():
        now = int(time.time() * 1000)
        r = MC.info({"type": "candleSnapshot", "req": {"coin": c, "interval": "1d", "startTime": 0, "endTime": now}})
        return [(x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"])) for x in r if x["T"] < now]
    return [tuple(x) for x in MC.cached(f"hl_{c}_1d_all", get)]

def test4(coins, out):
    B = Book()
    for c in coins:
        K = hl_daily(c)
        if len(K) < 120: continue
        SPLIT[c + "1d"] = K[0][0] + (K[-1][0] - K[0][0]) * 2 / 3
        for i in range(25, len(K) - 1):
            p, x = K[i - 1], K[i]; rng = x[2] - x[3]
            if i + 1 < len(K) and K[i + 1][1] > x[3]:                         # control: EVERY day, long next open, stop = that day's low
                for hold in (3, 5):
                    px, k, kind = MC.walk(K, i + 1, 1, x[3], None, hold - 1, check_first=True)
                    B.add(f"4. control: every day long hold {hold}d", c + "1d", x[0], 1, K[i + 1][1], K[i + 1][1] - x[3], px, COST)
            for side in (1, -1):
                thr = 1.04
                mv = x[4] / p[4] if side > 0 else p[4] / x[4]
                if mv < thr or x[5] <= p[5] or rng <= 0: continue
                loc = (x[4] - x[3]) / rng if side > 0 else (x[2] - x[4]) / rng
                runup = (p[4] / K[i - 4][4] - 1) * side                    # move over the 3 days before the trigger
                brk = any(((K[j][4] / K[j - 1][4] <= 0.96) if side > 0 else (K[j][4] / K[j - 1][4] >= 1.04)) for j in range(i - 5, i))
                quiet = (p[2] - p[3]) < st.mean(K[j][2] - K[j][3] for j in range(i - 20, i - 1))   # prior day narrower than 20-day mean
                e = K[i + 1][1]; stop = x[3] if side > 0 else x[2]
                if (e - stop) * side <= 0: continue
                R = abs(e - stop); lab = "4. burst long" if side > 0 else "4. burst short (mirror)"
                for hold in (3, 5):
                    px, k, kind = MC.walk(K, i + 1, side, stop, None, hold - 1, check_first=True)
                    B.add(f"{lab} hold {hold}d", c + "1d", x[0], side, e, R, px, COST)
                    if loc >= 0.7 and runup < 0.10 and not brk and quiet:
                        B.add(f"{lab} hold {hold}d +quality", c + "1d", x[0], side, e, R, px, COST)
    return report("4. Stockbee momentum burst on HL daily (tradermonty stockbee-momentum-burst-screener)", B, out)

if __name__ == "__main__":
    out = [f"# library_ideas.py run {dt.datetime.now(ATH):%Y-%m-%d %H:%M} Athens"]; RES = {}
    coins = MC.top_coins(NCOIN); out.append("coins (busiest HL perps, read live): " + ", ".join(coins))
    for r, fn in (("1", lambda: test1(coins, out)), ("2", lambda: test23(coins, out)), ("4", lambda: test4(coins, out)), ("5", lambda: test5(out))):
        if r in ONLY:
            try: RES["test" + r] = fn()
            except Exception as ex:
                import traceback; out.append(f"\n## Test {r} FAILED: {ex!r}\n" + traceback.format_exc()[-1200:])
        print("\n".join(out), flush=True); out.clear()
    json.dump(RES, open(os.path.join(MC.CACHE, "library_ideas_results.json"), "w"), indent=1, default=str)
