# Candles for the simulation's stand-in exchange: deterministic bars shaped so that each of X's rules fires (or must not) at the
# simulated Athens clock. Printed as JSON {coin: {interval: [[t,o,h,l,c,v], ...]}, "NQ": [...5m...], "book": {coin: [bid, ask]}}.
#   python3 scenario.py <trend|orb|orbtiny|mnq|learn> "<YYYY-MM-DD HH:MM Athens>"
import datetime as dt, json, math, random, sys
from zoneinfo import ZoneInfo
TZ = ZoneInfo("Europe/Athens"); MIN = 60_000; DAY = 86_400_000
def ema(xs, n):
    a = 2 / (n + 1); e = None; out = []
    for x in xs: e = x if e is None else e + a * (x - e); out.append(e)
    return out
def agg(B, mins):
    out = []; span = mins * MIN
    for b in B:
        k = b[0] - b[0] % span
        if out and out[-1][0] == k: o = out[-1]; out[-1] = [k, o[1], max(o[2], b[2]), min(o[3], b[3]), b[4], o[5] + b[5]]
        else: out.append([k, *b[1:]])
    return out
def series(now, start_px, slope, days=4):
    """5m bars rising by `slope` (fraction) per bar up to the last closed 5m bar before `now`."""
    end = now - now % (5 * MIN); n = days * 288; B = []; p = start_px
    for i in range(n):
        t = end - (n - i) * 5 * MIN; o = p; p = p * (1 + slope); B.append([t, o, max(o, p) * 1.00002, min(o, p) * 0.99998, p, 10.0])
    return B
def daily(now, last_close, up=True, days=60):
    D = []; t_last = now - now % DAY - DAY  # the last CLOSED day
    for i in range(days):
        c = last_close * (1 - (days - 1 - i) * (0.004 if up else -0.004)); o = c * (0.998 if up else 1.002)
        D.append([t_last - (days - 1 - i) * DAY, o, max(o, c) * 1.01, min(o, c) * 0.99, c, 1000.0])
    return D
def pullback(B5):
    """Reshape the last closed 15m bar: its low dips under the 15m EMA20 and it closes back above (a long pullback)."""
    B15 = agg(B5, 15); e = ema([b[4] for b in B15], 20)[-1]
    for b in B5[-3:]: b[3] = min(b[3], e * 0.9995)
    return B5
def pack(B5, D):
    return {"5m": B5, "1m": [[b[0] + k * MIN, b[1], b[2], b[3], b[4], 2.0] for b in B5[-60:] for k in range(5)], "15m": agg(B5, 15), "1h": agg(B5, 60), "4h": agg(B5, 240), "1d": D}
def main(name, clock):
    now = int(dt.datetime.strptime(clock, "%Y-%m-%d %H:%M").replace(tzinfo=TZ).timestamp() * 1000); out = {"book": {}}
    px = {"BTC": 90000.0, "ETH": 3000.0, "SOL": 140.0}
    for c, p0 in px.items():
        B5 = series(now, p0 * 0.97, 0.00003)
        if name == "trend" and c == "ETH": B5 = pullback(B5)
        if name in ("orb", "orbtiny") and c == "BTC":
            o_ms = int(dt.datetime.fromtimestamp(now / 1000, TZ).replace(hour=16, minute=30, second=0, microsecond=0).timestamp() * 1000)
            for b in B5:
                if b[0] == o_ms:
                    if name == "orb": b[1] = b[4] * 0.9989; b[3] = b[1] * 0.9998; b[2] = b[4] * 1.0001
                    else: b[1] = b[4] - 1.0; b[3] = b[1] - 0.5; b[2] = b[4] + 0.2
        out[c] = pack(B5, daily(now, B5[-1][4]))
        last = B5[-1][4]; out["book"][c] = [round(last * 0.9999, 1 if c != "SOL" else 3), round(last * 1.0001, 1 if c != "SOL" else 3)]
    # Nasdaq: 5m bars from 08:00 NY; the 09:30 NY bar green, 30 points tall
    ny = ZoneInfo("America/New_York"); d = dt.datetime.fromtimestamp(now / 1000, ny)
    t0 = int(d.replace(hour=8, minute=0, second=0, microsecond=0).timestamp() * 1000); o930 = int(d.replace(hour=9, minute=30, second=0, microsecond=0).timestamp() * 1000)
    NQ = []; p = 25800.0; t = t0
    while t + 5 * MIN <= now:
        o = p; p = p + 2
        if t == o930: o = 25850.0; p = 25875.0; NQ.append([t, o, 25880.0, 25845.0, p, 900]); t += 5 * MIN; continue
        NQ.append([t, o, max(o, p) + 1, min(o, p) - 1, p, 500]); t += 5 * MIN
    out["NQ"] = NQ
    return out
def scalpbars(now, p0, tf, dip=True):
    """tf-minute bars for 5 days rising slowly (1h AND 4h trend up, EMA9 > EMA21 rising); with dip=True the LAST closed bar wicks
    0.4% under its EMA20 and closes back above it, green (a valid dip with momentum resuming: both strats.dip definitions fire)."""
    end = now - now % (tf * MIN); n = 5 * 1440 // tf; B = []; p = p0
    for i in range(n):
        t = end - (n - i) * tf * MIN; o = p; p = p * (1 + 0.00003 * tf); B.append([t, o, max(o, p) * 1.00002, min(o, p) * 0.99998, p, 10.0])
    if dip:
        e = ema([b[4] for b in B[:-1]], 20)[-1]; b = B[-1]; b[1] = B[-2][4]; b[4] = b[1] * 1.0002; b[2] = b[4] * 1.00002; b[3] = e * 0.996
    return B
def scalp(now, dip_coin="ETH"):
    import os
    P = json.load(open(os.environ.get("X_SETTINGS") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "settings.json")))["strategies"]["hl_scalp"]
    tf = P["tf"]; out = {"book": {}}
    for c, p0 in {"BTC": 90000.0, "ETH": 3000.0, "SOL": 140.0}.items():
        B = scalpbars(now, p0 * 0.97, tf, dip=c == dip_coin)
        one = [[b[0] + k * MIN, b[1], b[2], b[3], b[4], 2.0] for b in B[-120:] for k in range(tf)] if tf > 1 else B
        out[c] = {f"{tf}m": B, "1m": one, "1h": agg(B, 60), "4h": agg(B, 240), "1d": agg(B, 1440)}
        last = B[-1][4]; out["book"][c] = [round(last * 0.9999, 1 if c != "SOL" else 3), round(last * 1.0001, 1 if c != "SOL" else 3)]
    out["NQ"] = []
    return out
def learnbars(seed=7):
    """2 years of synthetic BTC: long trending legs with shallow pullbacks (a daily trend follower wins, fading big candles loses)."""
    random.seed(seed); t = 1730419200000; p = 60000.0; B15 = []; drift = 0.0006
    for i in range(96 * 730):
        if i % (96 * 45) == 0: drift = -drift
        o = p; p = p * (1 + drift + random.gauss(0, 0.0012)); h = max(o, p) * (1 + abs(random.gauss(0, 0.0006))); l = min(o, p) * (1 - abs(random.gauss(0, 0.0006)))
        v = 100 + abs(random.gauss(0, 30))
        if random.random() < 0.004: m = 1 if drift > 0 else -1; p = o * (1 + m * 0.012); h = max(o, p) * 1.001; l = min(o, p) * 0.999; v *= 8
        B15.append([t, o, h, l, p, v]); t += 15 * MIN
    D = agg(B15, 1440)
    return {"BTC": {"15m": B15, "1d": D, "funding": {}}}
if __name__ == "__main__":
    if sys.argv[1] == "learn": print(json.dumps(learnbars()))
    elif sys.argv[1] in ("scalp", "scalpflat"):
        now = int(dt.datetime.strptime(sys.argv[2], "%Y-%m-%d %H:%M").replace(tzinfo=TZ).timestamp() * 1000)
        print(json.dumps(scalp(now, "ETH" if sys.argv[1] == "scalp" else None)))
    else: print(json.dumps(main(sys.argv[1], sys.argv[2])))
