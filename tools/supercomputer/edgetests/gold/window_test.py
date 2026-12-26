# Alex, 12 Dec 2026: "This happens around when it's 7 in the morning in Greece. So 7 to 9 in the morning in Greece."
# Tests the gold_asia rule with the sweep window in ATHENS time, against the rule as it is (01:00-10:00 Athens).
#   A  rule as it is: sweep and entry 18:00-03:00 New York (01:00-10:00 Athens)
#   B  Alex's window: sweep AND entry 07:00-09:00 Athens
#   C  rule as it is, but only the trades whose entry lands 07:00-09:00 Athens
# Exits as the bot: stop first if one bar touches both, target = the other New York level, flat 16:40 New York.
# Costs per oz: spread 0.25, Lucid commission $1.60 per MGC round trip = 0.16/oz, slippage 0.10. Money at $150 risk a trade.
#   python3 -I window_test.py <bars.npy> <label>
import sys, json, bisect, numpy as np, datetime as dt
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/x")
import goldasia as G
from zoneinfo import ZoneInfo
NY, ATH = ZoneInfo("America/New_York"), ZoneInfo("Europe/Athens")
SPREAD, COMM, SLIP = 0.25, 0.16, 0.10
ORIG_WIN = G.in_window
def ath_h(t_ms): x = dt.datetime.fromtimestamp(t_ms / 1000, ATH); return x.hour + x.minute / 60
def alex_win(t_ms): return 7 <= ath_h(t_ms) < 9

def load(path):
    a = np.load(path); a = a[np.argsort(a[:, 0])]
    if a[0, 0] > 1e14: a[:, 0] = a[:, 0] // 1000
    return [(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in a]

def trades(bars, win):
    G.in_window = win
    ts = [b[0] for b in bars]; out = []
    days = sorted({G.tday(b[0]) for b in bars if G.market_open(b[0])})
    for d in days[2:]:
        start = dt.datetime.combine(d - dt.timedelta(days=1), dt.time(18, 0), NY).timestamp() * 1000
        end = dt.datetime.combine(d, dt.time(3, 0), NY).timestamp() * 1000
        i0 = bisect.bisect_left(ts, start - 100 * 3600 * 1000); i1 = bisect.bisect_right(ts, end + 3 * 3600 * 1000)
        w = bars[i0:i1]; wts = [b[0] for b in w]
        lv = G.levels(w, d)
        if lv is None: continue
        cs = G.candles(w, d)
        k = next((i for i, c in enumerate(cs) if c[2] > lv["high"] or c[3] < lv["low"]), None)
        if k is None: continue
        sig = None
        for c in cs[k:]:
            now = c[0] + 300000
            sig = G.signal(w[:bisect.bisect_right(wts, now - 60000)], now)
            if sig: break
        if not sig: continue
        e = sig["entry"] + (SPREAD if sig["side"] == "buy" else 0.0); stop, tgt = sig["stop"], sig["target"]
        cut = dt.datetime.combine(d, dt.time(16, 40), NY).timestamp() * 1000
        j = bisect.bisect_left(ts, sig["t_ms"]); px = how = None
        for (t, o, h, l, c) in bars[j:]:
            if t >= cut: px, how = c + (SPREAD if sig["side"] == "sell" else 0.0), "time"; break
            if sig["side"] == "sell":
                if h + SPREAD >= stop: px, how = max(stop, o + SPREAD), "SL"; break
                if l + SPREAD <= tgt: px, how = tgt, "TP"; break
            else:
                if l <= stop: px, how = min(stop, o), "SL"; break
                if h >= tgt: px, how = tgt, "TP"; break
        if px is None: continue
        pts = (e - px if sig["side"] == "sell" else px - e) - COMM - SLIP
        risk = abs(e - stop) + COMM + SLIP
        c150 = int(150 // (risk * 10))
        out.append(dict(day=str(d), side=sig["side"], R=pts / risk, how=how, entry_ath=dt.datetime.fromtimestamp(sig["t_ms"] / 1000, ATH).strftime("%H:%M"),
                        risk_pts=round(risk, 2), c=c150, usd=round(pts * 10 * c150, 2)))
    G.in_window = ORIG_WIN
    return out

def evals(T):
    days = {}
    for t in T:
        if t["c"]: days[t["day"]] = days.get(t["day"], 0) + t["usd"]
    D = sorted(days); res = {"PASS": 0, "FAIL": 0, "open": 0}
    for i0 in range(len(D)):
        bal = eodhi = 50000.0; best = 0.0; r = "open"
        for d in D[i0:]:
            bal += days[d]; prof = bal - 50000; best = max(best, days[d])
            floor = 50100 if eodhi >= 52100 else eodhi - 2000
            if bal <= floor: r = "FAIL"; break
            eodhi = max(eodhi, bal)
            if prof >= 3000 and best <= 0.40 * prof: r = "PASS"; break
        res[r] += 1
    return res

def summ(T, name):
    if not T: return f"  {name}: 0 trades"
    R = [t["R"] for t in T]; taken = [t for t in T if t["c"]]
    usd = sum(t["usd"] for t in taken); eq = pk = dd = 0.0; run = lng = 0
    for t in taken:
        eq += t["usd"]; pk = max(pk, eq); dd = min(dd, eq - pk); run = run + 1 if t["usd"] < 0 else 0; lng = max(lng, run)
    yrs = {}
    for t in T: yrs.setdefault(t["day"][:4], []).append(t["R"])
    half = len(R) // 2
    return (f"  {name}: {len(R)} trades, win {sum(1 for r in R if r > 0) / len(R):.0%}, avg {np.mean(R):+.2f}R, total {sum(R):+.1f}R | "
            f"halves {np.mean(R[:half]) if half else 0:+.2f} / {np.mean(R[half:]):+.2f}R | by year " +
            ", ".join(f"{y}: {len(v)} tr {np.mean(v):+.2f}R" for y, v in sorted(yrs.items())) +
            f"\n      at $150 a trade: {len(taken)} taken, ${usd:,.0f}, worst stretch ${dd:,.0f}, longest losing run {lng}, Lucid 50K test from each start day {evals(T)}")

bars = load(sys.argv[1]); label = sys.argv[2]
A = trades(bars, ORIG_WIN); B = trades(bars, alex_win); C = [t for t in A if "07:00" <= t["entry_ath"] < "09:00"]
print(f"== {label}: {dt.datetime.fromtimestamp(bars[0][0] / 1000, ATH):%d %b %Y} to {dt.datetime.fromtimestamp(bars[-1][0] / 1000, ATH):%d %b %Y}")
print(summ(A, "A rule as it is (01:00-10:00 Athens)"))
print(summ(B, "B Alex 07:00-09:00 Athens (sweep and entry)"))
print(summ(C, "C rule as it is, entry 07:00-09:00 only"))
hours = {}
for t in A: hours.setdefault(t["entry_ath"][:2], []).append(t["R"])
print("  A by entry hour (Athens): " + ", ".join(f"{h}: {len(v)} tr {np.mean(v):+.2f}R" for h, v in sorted(hours.items())))
json.dump({"A": A, "B": B, "C": C}, open(f"/tmp/claude-0/s/243845055370/scratchpad/wintest/{label}.json", "w"))
