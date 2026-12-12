# Alex's entry rule on 6 years of BTC (Binance 5m): range = high/low of the last 12h when it was inside 3%; break = a 15m candle
# CLOSES outside; retest = price comes back to the edge (within 0.15%) within 6h and a 15m candle closes back on the break side.
# Enter at that close. Stop beyond the retest extreme (+0.1%); target = 1x the range height from the edge (also tested 2R cap).
# Cost: 0.12% round trip (Kraken taker both ways + slippage).
import csv, glob, statistics as st, sys
F = sorted(glob.glob("/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad/binance/BTCUSDT-5m-*.csv"))
R = []
for f in F:
    for r in csv.reader(open(f)):
        try: t = int(r[0])
        except ValueError: continue
        R.append((t // 1000 if t > 1e14 else t, float(r[1]), float(r[2]), float(r[3]), float(r[4])))
R.sort(); Q = [(R[i][0], R[i][1], max(x[2] for x in R[i:i + 3]), min(x[3] for x in R[i:i + 3]), R[i + 2][4]) for i in range(0, len(R) - 2, 3)]
def run(width=0.03, tol=0.0015, cap=None, look=48):
    out = []; i = look
    while i < len(Q) - 200:
        w = Q[i - look:i]; hi, lo = max(x[2] for x in w), min(x[3] for x in w)
        if (hi - lo) / lo > width: i += 1; continue
        c = Q[i]
        if c[4] > hi or c[4] < lo:
            s = 1 if c[4] > hi else -1; edge = hi if s > 0 else lo; ext = None; entry = None
            for k in range(i + 1, i + 25):  # retest within 6h
                x = Q[k]
                if s > 0 and x[3] <= edge * (1 + tol):
                    ext = min(ext or x[3], x[3])
                    if x[4] > edge and x[4] > x[1]: entry = (k, x[4]); break
                    if x[4] < lo: break
                if s < 0 and x[2] >= edge * (1 - tol):
                    ext = max(ext or x[2], x[2])
                    if x[4] < edge and x[4] < x[1]: entry = (k, x[4]); break
                    if x[4] > hi: break
            if entry:
                k, e = entry; stop = ext * (1 - 0.001) if s > 0 else ext * (1 + 0.001); risk = (e - stop) * s
                tgt = edge + s * (hi - lo)
                if cap: tgt = e + s * min((tgt - e) * s, cap * risk)
                if risk > 0 and (tgt - e) * s > 0:
                    res = None
                    for x in Q[k + 1:k + 97]:  # 24h max
                        if (x[3] <= stop) if s > 0 else (x[2] >= stop): res = -1; break
                        if (x[2] >= tgt) if s > 0 else (x[3] <= tgt): res = (tgt - e) * s / risk; break
                    if res is None: res = (Q[min(k + 96, len(Q) - 1)][4] - e) * s / risk
                    out.append((Q[k][0], res - 0.0012 * e / risk))
                i = k + 1; continue
            i += 25; continue
        i += 1
    return out
for name, kw in [("range 3%, target = range height", {}), ("range 2%", dict(width=0.02)), ("range 3%, target capped 2R", dict(cap=2)), ("range 3%, capped 1.5R", dict(cap=1.5)), ("range 1.5%, target range", dict(width=0.015))]:
    o = run(**kw); n = len(o); s = sum(r for _, r in o); w = sum(1 for _, r in o if r > 0)
    yrs = {}
    import datetime as dt
    for t, r in o: yrs.setdefault(dt.datetime.utcfromtimestamp(t / 1000).year, []).append(r)
    print(f"{name}: {n} trades, win {100 * w / n:.0f}%, avg {s / n:+.3f}R, total {s:+.0f}R | " + " ".join(f"{y}:{sum(v) / len(v):+.2f}({len(v)})" for y, v in sorted(yrs.items())), flush=True)
