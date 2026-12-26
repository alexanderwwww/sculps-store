# Alex's gold reversal, 12 Dec 2026 (his words): "When is the transition from the New York market to Asian hours, you will see the
# position and you will reverse it. You will wait for the validation of the 30-minute candles, and then you will play the opposite
# position, and your size will be 2 contracts, and you will put the stop loss." Stop: beyond the top/bottom of the reversal + room.
# Reading tested (sent to Alex 12 Dec):
#   1 direction: New York session 08:00-17:00 NY (15:00-00:00 Athens) closed up or down from its open
#   2 validation: in Asia 18:00-03:00 NY (01:00-10:00 Athens) a 30-min candle (NY-clock aligned) CLOSES past the last confirmed
#     30-min swing against New York's move (after an UP New York: below the last swing low = change of character) -> enter
#   3 entry at that close, the opposite way, 2 MGC; stop = the extreme since the Asia open (the top/bottom of the reversal) +/- room
#   4 exits: target = the other end of the New York range | 2R | 3R | none; flat 16:40 NY (23:40 Athens) whatever happens
# Swing = a 30-min pivot with K candles on each side, used only once its K right-hand candles have CLOSED (no look-ahead).
# Costs per oz: spread 0.25 (paid on the buy side), Lucid commission 0.16 (=$1.60 per MGC round trip), slippage 0.10 on stops.
# Money: 2 MGC = $20 a point.    python3 -I gold_reverse.py <bars.npy> <label>
import sys, json, bisect, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
NY, ATH = ZoneInfo("America/New_York"), ZoneInfo("Europe/Athens")
SPREAD, COMM, SLIP, CONTRACTS, USD_PT = 0.25, 0.16, 0.10, 2, 20.0

def load(p):
    a = np.load(p); a = a[np.argsort(a[:, 0])]
    if a[0, 0] > 1e14: a[:, 0] = a[:, 0] // 1000
    return a[:, :5]

def ny(t): return dt.datetime.fromtimestamp(t / 1000, NY)
def m_of(t): x = ny(t); return x.hour * 60 + x.minute
def tday(t): return (ny(t) + dt.timedelta(hours=6)).date()          # 18:00 NY reopen starts the next CME day
def market_open(t):
    x = ny(t); m = x.hour * 60 + x.minute; wd = x.weekday()
    return not (wd == 5 or (wd == 4 and m >= 1020) or (wd == 6 and m < 1080) or (1020 <= m < 1080))

def thirty(a):
    """30-min candles on the NY clock from 1-min rows, market hours only: list of [t, o, h, l, c]"""
    out = {}; order = []
    for t, o, h, l, c in a:
        t = int(t)
        if not market_open(t): continue
        k = t // 1800000 * 1800000
        if k not in out: out[k] = [k, o, h, l, c]; order.append(k)
        else: x = out[k]; x[2] = max(x[2], h); x[3] = min(x[3], l); x[4] = c
    return [out[k] for k in order]

def run(a, K=2, room_pts=5.0, target="nyrange", room_mode="pts", win=None):
    C = thirty(a); ct = [c[0] for c in C]; t1m = a[:, 0].astype(np.int64)
    days = sorted({tday(c[0]) for c in C}); trades = []
    for d in days[1:]:
        # the New York session of the CME day before d's Asia: 08:00-17:00 NY on the calendar day d-1 (Mon Asia -> Fri NY)
        prev = [x for x in days if x < d]
        if not prev: continue
        nd = prev[-1]                                           # trading day whose day session we read
        nys = [c for c in C if tday(c[0]) == nd and 480 <= m_of(c[0]) < 1020]
        if len(nys) < 14: continue                              # short / holiday session
        o, cl = nys[0][1], nys[-1][4]; H = max(c[2] for c in nys); L = min(c[3] for c in nys)
        if cl == o: continue
        nydir = "up" if cl > o else "down"; side = "sell" if nydir == "up" else "buy"
        asia = [i for i, c in enumerate(C) if tday(c[0]) == d and (m_of(c[0]) >= 1080 or m_of(c[0]) < 180)]
        if not asia: continue
        i0, i1 = asia[0], asia[-1]
        ext = None; sig = None
        for i in range(i0, i1 + 1):
            c = C[i]
            ext = c[2] if ext is None else (max(ext, c[2]) if side == "sell" else min(ext, c[3]))
            if side == "buy" and (ext is None or c[3] < ext): ext = c[3] if ext is None or c[3] < ext else ext
            # the last CONFIRMED swing against New York's move, found among candles that closed before this one
            sw = None
            for j in range(i - 1 - K, max(i0 - 40, K) - 1, -1):     # look back into the New York session too
                if j + K >= i: continue
                if side == "sell":                               # swing LOW: lower than K candles each side
                    if all(C[j][3] < C[j - q][3] for q in range(1, K + 1)) and all(C[j][3] <= C[j + q][3] for q in range(1, K + 1)): sw = C[j][3]; break
                else:
                    if all(C[j][2] > C[j - q][2] for q in range(1, K + 1)) and all(C[j][2] >= C[j + q][2] for q in range(1, K + 1)): sw = C[j][2]; break
            if sw is None: continue
            close_t = c[0] + 1800000
            if win and not (win[0] <= dt.datetime.fromtimestamp(close_t / 1000, ATH).hour < win[1]): continue
            if (side == "sell" and c[4] < sw) or (side == "buy" and c[4] > sw):
                sig = (i, c[4], close_t); break
        if not sig: continue
        i, px, t_in = sig
        hi_since = max(x[2] for x in C[i0:i + 1]); lo_since = min(x[3] for x in C[i0:i + 1])
        room = room_pts if room_mode == "pts" else room_pts * np.median([x[2] - x[3] for x in C[max(0, i - 14):i]])
        e = px + (SPREAD if side == "buy" else 0.0)
        stop = hi_since + room if side == "sell" else lo_since - room
        risk = abs(e - stop)
        if risk <= 0: continue
        if target == "nyrange": tgt = L if side == "sell" else H
        elif target.endswith("R"): tgt = e - float(target[:-1]) * risk if side == "sell" else e + float(target[:-1]) * risk
        else: tgt = None
        if tgt is not None and ((side == "sell" and tgt >= e) or (side == "buy" and tgt <= e)): continue   # already past the target
        cut = dt.datetime.combine(d, dt.time(16, 40), NY).timestamp() * 1000
        j0 = bisect.bisect_left(t1m, t_in); px_out = how = None
        for t, o_, h, l, c_ in a[j0:]:
            if t >= cut: px_out, how = c_ + (SPREAD if side == "sell" else 0.0), "time"; break
            if side == "sell":
                if h + SPREAD >= stop: px_out, how = max(stop, o_ + SPREAD) + SLIP, "stop"; break
                if tgt is not None and l + SPREAD <= tgt: px_out, how = tgt, "target"; break
            else:
                if l <= stop: px_out, how = min(stop, o_) - SLIP, "stop"; break
                if tgt is not None and h >= tgt: px_out, how = tgt, "target"; break
        if px_out is None: continue
        pts = (e - px_out if side == "sell" else px_out - e) - COMM
        trades.append(dict(day=str(d), side=side, nydir=nydir, entry=round(e, 2), stop=round(stop, 2), tgt=None if tgt is None else round(tgt, 2),
                           risk_pts=round(risk, 2), pts=round(pts, 2), usd=round(pts * USD_PT, 2), R=pts / (risk + COMM), how=how,
                           t_in=dt.datetime.fromtimestamp(t_in / 1000, ATH).strftime("%Y-%m-%d %H:%M")))
    return trades

def lucid(T):
    days = {}
    for t in T: days[t["day"]] = days.get(t["day"], 0) + t["usd"]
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

def summ(T):
    if not T: return "0 trades"
    u = [t["usd"] for t in T]; eq = pk = dd = 0.0; run_ = lng = 0
    for x in u: eq += x; pk = max(pk, eq); dd = min(dd, eq - pk); run_ = run_ + 1 if x < 0 else 0; lng = max(lng, run_)
    half = len(u) // 2; yrs = {}
    for t in T: yrs.setdefault(t["day"][:4], []).append(t["usd"])
    return (f"{len(T)} trades, win {sum(1 for x in u if x > 0) / len(u):.0%}, total ${sum(u):,.0f}, avg ${np.mean(u):,.0f}, "
            f"avg stop {np.mean([t['risk_pts'] for t in T]):.1f} pts (${np.mean([t['risk_pts'] for t in T]) * USD_PT:,.0f}), worst stretch ${dd:,.0f}, "
            f"losing run {lng}, halves ${sum(u[:half]):,.0f} / ${sum(u[half:]):,.0f}, by year " + ", ".join(f"{y} ${sum(v):,.0f} ({len(v)})" for y, v in sorted(yrs.items())) +
            f", Lucid 50K from each start {lucid(T)}")

if __name__ == "__main__":
    a = load(sys.argv[1]); label = sys.argv[2]; out = {}
    print(f"== {label}: {dt.datetime.fromtimestamp(a[0, 0] / 1000, ATH):%d %b %Y} - {dt.datetime.fromtimestamp(a[-1, 0] / 1000, ATH):%d %b %Y}")
    for target in ("nyrange", "2R", "3R", "none"):
        for room in (0.0, 2.5, 5.0, 10.0):
            T = run(a, room_pts=room, target=target); out[f"{target}|room{room}"] = T
            print(f"  target {target:7s} room {room:4.1f} pts: {summ(T)}")
    for target in ("nyrange", "2R"):
        T = run(a, room_pts=5.0, target=target, win=(7, 9)); out[f"{target}|room5|07-09"] = T
        print(f"  07:00-09:00 Athens entries only, target {target}, room 5: {summ(T)}")
    json.dump(out, open(f"/tmp/claude-0/s/243845055370/scratchpad/reverse/{label}.json", "w"))
