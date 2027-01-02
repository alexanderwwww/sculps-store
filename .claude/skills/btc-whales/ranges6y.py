# BTC consolidations (6 years of Binance 5m): when price sits in a tight range for 12h, which way does it break, how far does it go,
# and does the break follow the trend that came before (the 7 days) or the whales? Uses the 5m files hours6y.py downloads.
import csv, glob, statistics as st
F = sorted(glob.glob("/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad/binance/BTCUSDT-5m-*.csv"))
R = []
for f in F:
    for r in csv.reader(open(f)):
        try: t = int(r[0])
        except ValueError: continue
        R.append((t // 1000 if t > 1e14 else t, float(r[2]), float(r[3]), float(r[4])))
R.sort(); H = []  # 1h bars
for i in range(0, len(R) - 11, 12): g = R[i:i + 12]; H.append((g[0][0], max(x[1] for x in g), min(x[2] for x in g), g[-1][3]))
out = []; i = 200
while i < len(H) - 48:
    w = H[i - 12:i]; hi, lo = max(x[1] for x in w), min(x[2] for x in w); mid = (hi + lo) / 2
    if (hi - lo) / mid <= 0.015:  # 12 hours inside 1.5%
        trend = H[i - 1][3] / H[i - 168][3] - 1
        for k in range(i, i + 48):
            if H[k][1] > hi or H[k][2] < lo:
                up = H[k][3] > mid; br = hi if up else lo; after = H[min(k + 12, len(H) - 1)][3]
                run = (max(x[1] for x in H[k:k + 24]) / br - 1) if up else (1 - min(x[2] for x in H[k:k + 24]) / br)
                back = (H[k + 12][3] < hi) if up else (H[k + 12][3] > lo)  # back inside 12h later = fake break
                out.append((up, trend, run * 100, back, (hi - lo) / mid * 100)); break
        i += 24
    else: i += 1
n = len(out); ups = sum(1 for o in out if o[0])
print(f"{n} tight 12h ranges (inside 1.5%) in 6 years")
print(f"break up {100 * ups / n:.0f}% / down {100 - 100 * ups / n:.0f}%")
wt = sum(1 for o in out if (o[0] and o[1] > 0) or (not o[0] and o[1] < 0)); print(f"the break went WITH the 7-day trend {100 * wt / n:.0f}% of the time")
dn = [o for o in out if o[1] < -0.05]; print(f"when the 7-day trend was down 5%+ ({len(dn)} ranges): broke DOWN {100 * sum(1 for o in dn if not o[0]) / len(dn):.0f}%")
print(f"fake breaks (back inside 12h later): {100 * sum(1 for o in out if o[3]) / n:.0f}%")
print(f"run in the 24h after the break: median {st.median(o[2] for o in out):.2f}%, top quarter {sorted(o[2] for o in out)[3 * n // 4]:.2f}%")
real = [o for o in out if not o[3]]; print(f"real breaks only: median run {st.median(o[2] for o in real):.2f}%")
