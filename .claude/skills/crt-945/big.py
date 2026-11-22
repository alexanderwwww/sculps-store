# CRT 9:45 on years of 5m candles (Binance public archive, data.binance.vision): BTC, ETH, SOL, Jan 2022 to last month.
# Rule (Alex's): previous 4H = 02:00-06:00 New York; 06:00-09:45 sweeps exactly one side; the 09:45 close (the 09:40 5m
# candle's close) is back inside -> trade at the 09:45 open, target far side, stop beyond the sweep extreme (+buffer).
# Variants are scored so the rule is LEARNED, not assumed. Cost = taker fee both ways (Kraken 0.05% x2) + slippage 0.02%.
import csv, io, json, os, sys, urllib.request, zipfile, datetime as dt
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); CACHE = "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad/binance"
os.makedirs(CACHE, exist_ok=True)
def month(sym, y, m):
    f = f"{CACHE}/{sym}-5m-{y}-{m:02d}.csv"
    if not os.path.exists(f):
        u = f"https://data.binance.vision/data/spot/monthly/klines/{sym}/5m/{sym}-5m-{y}-{m:02d}.zip"
        try: z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(u, timeout=60).read()))
        except Exception: return []
        open(f, "wb").write(z.read(z.namelist()[0]))
    out = []
    for r in csv.reader(open(f)):
        try: t = int(r[0])
        except ValueError: continue
        if t > 1e14: t //= 1000  # 2025+ archives are in microseconds
        out.append((t, float(r[1]), float(r[2]), float(r[3]), float(r[4])))
    return out
def load(sym):
    rows = []; today = dt.date.today()
    for y in range(2022, today.year + 1):
        for m in range(1, 13):
            if (y, m) >= (today.year, today.month): break
            rows += month(sym, y, m)
    days = {}
    for t, o, h, l, c in rows:
        d = dt.datetime.fromtimestamp(t / 1000, NY); days.setdefault(d.date(), []).append((d.hour * 60 + d.minute, o, h, l, c))
    return days
COST = 0.0012
def trades(days, buf=0.0, cap=None, inside=True, weekdays=True):
    R = []
    for d, B in days.items():
        if weekdays and d.weekday() >= 5: continue
        p4 = [b for b in B if 120 <= b[0] < 360]; pre = [b for b in B if 360 <= b[0] < 585]; post = [b for b in B if 585 <= b[0] < 960]
        if len(p4) < 40 or len(pre) < 40 or not post: continue
        H, L = max(b[2] for b in p4), min(b[3] for b in p4); ph, pl = max(b[2] for b in pre), min(b[3] for b in pre); last = pre[-1][4]
        if (pl < L) == (ph > H): continue
        if inside and not (L < last < H): continue
        side = 1 if pl < L else -1; e = post[0][1]
        stop = (pl - buf * (H - L)) if side > 0 else (ph + buf * (H - L)); tgt = H if side > 0 else L
        risk = (e - stop) * side
        if risk <= 0 or (tgt - e) * side <= 0: continue
        if cap: tgt = e + side * min((tgt - e) * side, cap * risk)
        out = None
        for b in post:
            if (b[3] <= stop if side > 0 else b[2] >= stop): out = -1.0; break
            if (b[2] >= tgt if side > 0 else b[3] <= tgt): out = (tgt - e) * side / risk; break
        if out is None: out = (post[-1][4] - e) * side / risk
        R.append((d, out - COST * e / risk))
    return R
def score(R):
    if not R: return "0 trades"
    n = len(R); s = sum(r for _, r in R); w = sum(1 for _, r in R if r > 0)
    half = sorted(R)[: n // 2]; a = sum(r for _, r in half) / len(half); b = sum(r for _, r in sorted(R)[n // 2:]) / (n - len(half))
    yrs = {}
    for d, r in R: yrs.setdefault(d.year, []).append(r)
    return f"{n} trades, win {100 * w / n:.0f}%, avg {s / n:+.3f}R, total {s:+.0f}R | by year " + " ".join(f"{y}:{sum(v) / len(v):+.2f}({len(v)})" for y, v in sorted(yrs.items()))
if __name__ == "__main__":
    ALL = {s: load(s) for s in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]}
    print({s: len(v) for s, v in ALL.items()}, "days")
    for name, kw in [("reel (no inside rule)", dict(inside=False)), ("Alex: close back inside", dict()), ("inside, stop +5% buffer", dict(buf=0.05)),
                     ("inside, stop +10% buffer", dict(buf=0.10)), ("inside, target 1R", dict(cap=1)), ("inside, target 1.5R", dict(cap=1.5)),
                     ("inside, target 2R", dict(cap=2)), ("inside, +10% buffer, 1.5R", dict(buf=0.10, cap=1.5))]:
        allR = []
        print(f"\n== {name}")
        for s, D in ALL.items():
            R = trades(D, **kw); allR += R; print(f"  {s[:3]}: {score(R)}")
        print(f"  ALL: {score(allR)}")
