# When people actually trade Bitcoin: 6 years of Binance BTCUSDT 5m candles (Nov 2020 -> last month), also folded into 15m.
# Per Athens hour and weekday: volume share, average 5m/15m range, average return (direction bias), how often the day's high and
# low are made in that hour, and whether a big 15m candle tends to continue or reverse in the next hour.
import csv, io, os, urllib.request, zipfile, datetime as dt, statistics as st
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens"); C = "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad/binance"
os.makedirs(C, exist_ok=True)
def month(y, m):
    f = f"{C}/BTCUSDT-5m-{y}-{m:02d}.csv"
    if not os.path.exists(f):
        try: z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(f"https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/5m/BTCUSDT-5m-{y}-{m:02d}.zip", timeout=60).read()))
        except Exception: return []
        open(f, "wb").write(z.read(z.namelist()[0]))
    out = []
    for r in csv.reader(open(f)):
        try: t = int(r[0])
        except ValueError: continue
        if t > 1e14: t //= 1000
        out.append((t, float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[7])))  # quote volume in USDT
    return out
T = dt.date.today(); rows = []
for y in range(T.year - 6, T.year + 1):
    for m in range(1, 13):
        if (y, m) < (T.year - 6, T.month) or (y, m) >= (T.year, T.month): continue
        rows += month(y, m)
print(f"{len(rows):,} five-minute candles, {dt.datetime.fromtimestamp(rows[0][0]/1000, ATH):%Y-%m-%d} to {dt.datetime.fromtimestamp(rows[-1][0]/1000, ATH):%Y-%m-%d}")
H = {h: {"vol": [], "r5": [], "ret": []} for h in range(24)}; W = {d: [] for d in range(7)}
days = {}
for t, o, h, l, c, v in rows:
    d = dt.datetime.fromtimestamp(t / 1000, ATH); H[d.hour]["vol"].append(v); H[d.hour]["r5"].append((h - l) / o * 100); W[d.weekday()].append(v)
    days.setdefault(d.date(), []).append((d, o, h, l, c, v))
hi_h, lo_h, hret = [0] * 24, [0] * 24, {h: [] for h in range(24)}
f15 = []  # 15m candles
for day, B in days.items():
    if len(B) < 280: continue
    hh = max(B, key=lambda x: x[2])[0].hour; ll = min(B, key=lambda x: x[3])[0].hour; hi_h[hh] += 1; lo_h[ll] += 1
    byh = {}
    for x in B: byh.setdefault(x[0].hour, []).append(x)
    for h, X in byh.items(): hret[h].append((X[-1][4] / X[0][1] - 1) * 100)
    for i in range(0, len(B) - 2, 3):
        g = B[i:i + 3]; f15.append((g[0][0], g[0][1], max(x[2] for x in g), min(x[3] for x in g), g[-1][4], sum(x[5] for x in g)))
tv = sum(sum(H[h]["vol"]) for h in H); nd = sum(hi_h)
print("\nAthens hour | volume share | avg 5m range | avg 1h return | day's HIGH made here | day's LOW made here")
for h in range(24):
    print(f"   {h:02d}:00   |   {100 * sum(H[h]['vol']) / tv:5.2f}%    |   {st.mean(H[h]['r5']):.3f}%    |  {st.mean(hret[h]):+.3f}%      |   {100 * hi_h[h] / nd:4.1f}%   |   {100 * lo_h[h] / nd:4.1f}%")
names = "Mon Tue Wed Thu Fri Sat Sun".split(); wv = sum(sum(v) for v in W.values())
print("\nweekday volume share: " + "  ".join(f"{names[d]} {100 * sum(W[d]) / wv:.1f}%" for d in range(7)))
# big 15m candles: continuation or reversal over the next hour
bodies = [abs(x[4] - x[1]) / x[1] for x in f15]; cut = sorted(bodies)[int(len(bodies) * 0.98)]
cont = rev = 0; nxt = []
for i in range(len(f15) - 4):
    x = f15[i]; b = (x[4] - x[1]) / x[1]
    if abs(b) >= cut:
        m = (f15[i + 4][4] / x[4] - 1) * (1 if b > 0 else -1) * 100; nxt.append(m); cont += m > 0; rev += m < 0
print(f"\nbig 15m candles (top 2%, body >= {cut * 100:.2f}%): {len(nxt)}; next hour continued {100 * cont / len(nxt):.0f}%, reversed {100 * rev / len(nxt):.0f}%, avg follow {st.mean(nxt):+.3f}%")
# volume spikes on 5m: does a 5m candle with 5x the 24h average volume mark a turn?
vs = []; win = []
for i, x in enumerate(rows):
    win.append(x[5]); 
    if len(win) > 288: win.pop(0)
    if i > 300 and x[5] >= 5 * (sum(win) / len(win)) and i + 12 < len(rows):
        d = 1 if x[4] > x[1] else -1; vs.append((rows[i + 12][4] / x[4] - 1) * 100 * d)
print(f"5m volume spikes (5x the 24h average): {len(vs)}; next hour in the candle's direction {100 * sum(1 for v in vs if v > 0) / len(vs):.0f}% of the time, avg {st.mean(vs):+.3f}%")
