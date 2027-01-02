# Alex's two-trade gold method, version 2 (12 Dec 2026, after the independent audit of v1 the same day).
#   His words (markup on the 24 Nov chart): "First, you reverse the position from New York and you put the 2 contract stop on a similar
#   direction, on a similar distance, like you see on the examples that was working. And then you wait for the validation and you
#   reverse the position up. For example, you long it. First you short it and then you long it, so it's 2 trades." Then: "try it
#   without stop loss. And try another 6 months with stop loss."
# What runs:
#   NY session 08:00-17:00 NY (15:00-00:00 Athens most of the year). Last leg DOWN if the session high came after the low (price fell
#   from the high into the close), UP if the low came after the high. Trade 1 goes with that last leg, i.e. against New York's main
#   move ("reverse the position from New York"). Liquidity = the last 30-min swing of the NY session in the leg's direction (a swing
#   low for a down leg). Swings: 30-min pivots, 1 candle each side, used only once the candle after them has closed, so the NY level
#   is confirmed by 17:00 NY at the latest.
#   Trade 1: at the Asia open (18:00 NY, + t1_delay minutes) with the leg. Target = the liquidity. Stop = entry x pct (none in the
#            no-stop versions). Skipped if the open is already past the liquidity. Ends at its target, its stop, when trade 2 starts,
#            or the flat time 16:40 NY.
#   Trade 2: once Asia has traded past the liquidity, the first 30-min candle that CLOSES past the last confirmed swing the other way
#            (above the last swing high for a BUY), closing by 03:00 NY = the validation -> reverse. Stop = entry x pct,
#            target = rr x that stop distance (the target stays in the no-stop versions). Flat 16:40 NY.
#   Stop sizes from the reel he copied (bard.fx, Jan 2025 gold): a short with a 0.10% stop and a 4.74x target, a long with a 0.17% stop
#   and a 2.26x target. "his stops" = every short gets the short's numbers and every long the long's.
#   Time exits: at the open of the first 1-min bar at or after the flat time; if the market closed before it (a gap longer than
#   max_gap_min starting before it, e.g. a holiday early close), at the close of the last bar before the closure.
# Costs per oz: spread 0.25 (buy side), commission 0.16 (=$1.60 per MGC round trip), slippage 0.10 on stops. 2 MGC = $20 a point.
# Fixed vs v1 (gold_two.py): the NY level could be the 16:30 swing, confirmed only by the 18:00 Asia candle (lookahead); the
#   02:30-03:00 NY validation candle was excluded; time exits used the 16:41 price and could carry through holiday closures; the header
#   described stops and targets the code did not use.
#   python3 -I gold_two_v2.py <kraken.npy | dukascopy folder> <from YYYY-MM-DD> <to YYYY-MM-DD> <label>
import sys, os, glob, json, bisect, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
NY, ATH = ZoneInfo("America/New_York"), ZoneInfo("Europe/Athens")
SPREAD, COMM, SLIP, USD_PT = 0.25, 0.16, 0.10, 20.0
HIS = {"sell": (0.0010, 4.74), "buy": (0.0017, 2.26)}          # the reel's short and long: (stop as a share of the entry, target in stops)

def _ms(p):
    if len(p) and p[0, 0] > 1e14: p = p.copy(); p[:, 0] = p[:, 0] // 1000
    return p

def load(src):
    if os.path.isdir(src):
        parts = [_ms(np.load(f, allow_pickle=False)[:, :5]) for f in sorted(glob.glob(os.path.join(src, "*.npy")))]
        a = np.concatenate([p for p in parts if len(p)])
    else: a = _ms(np.load(src, allow_pickle=False)[:, :5])
    return a[np.argsort(a[:, 0])]

def ny(t): return dt.datetime.fromtimestamp(t / 1000, NY)
def m_of(t): x = ny(t); return x.hour * 60 + x.minute
def tday(t): return (ny(t) + dt.timedelta(hours=6)).date()
def market_open(t):
    x = ny(t); m = x.hour * 60 + x.minute; wd = x.weekday()
    return not (wd == 5 or (wd == 4 and m >= 1020) or (wd == 6 and m < 1080) or (1020 <= m < 1080))
def ath(t): return dt.datetime.fromtimestamp(t / 1000, ATH)

def thirty(a):
    out = {}; order = []
    for t, o, h, l, c in a:
        t = int(t)
        if not market_open(t): continue
        k = t // 1800000 * 1800000
        if k not in out: out[k] = [k, o, h, l, c]; order.append(k)
        else: x = out[k]; x[2] = max(x[2], h); x[3] = min(x[3], l); x[4] = c
    return [out[k] for k in order]

def pivots(C, i_from, i_to, kind):
    """indices j in [i_from, i_to) that are 1-candle pivots (high above both neighbours / low below both), needing C[j+1]"""
    js = []
    for j in range(max(1, i_from), min(i_to, len(C) - 1)):
        if kind == "high" and C[j][2] > C[j - 1][2] and C[j][2] >= C[j + 1][2]: js.append(j)
        if kind == "low" and C[j][3] < C[j - 1][3] and C[j][3] <= C[j + 1][3]: js.append(j)
    return js

def walk(a, t1m, t_from, side, stop, tgt, cut_ms, until_ms=None, max_gap_min=10):
    """1-min walk -> (t_exit, px_exit, how). Stop first if one minute touches both. until_ms: closed at that minute's open (trade 2
    started). Time exit at the open of the first bar at or after cut_ms, or at the close of the last bar before a market closure
    (a gap longer than max_gap_min) that starts before cut_ms."""
    prev = None
    for t, o, h, l, c in a[bisect.bisect_left(t1m, t_from):]:
        if until_ms is not None and t >= until_ms: return int(t), float(o) + (SPREAD if side == "sell" else 0.0), "reversed"
        if t >= cut_ms:
            if prev is not None and t - prev[0] > max_gap_min * 60000:
                return int(prev[0]), float(prev[1]) + (SPREAD if side == "sell" else 0.0), "time"
            return int(t), float(o) + (SPREAD if side == "sell" else 0.0), "time"
        if side == "sell":
            if stop is not None and h + SPREAD >= stop: return int(t), max(stop, o + SPREAD) + SLIP, "stop"
            if tgt is not None and l + SPREAD <= tgt: return int(t), tgt, "target"
        else:
            if stop is not None and l <= stop: return int(t), min(stop, o) - SLIP, "stop"
            if tgt is not None and h >= tgt: return int(t), tgt, "target"
        prev = (t, c)
    return None

def pnl(side, e, x): return (e - x if side == "sell" else x - e) - COMM

def run(a, d0, d1, stops=True, stop_pct=0.0017, rr2=2.26, side_cfg=None, t1_delay=0, stop_mode="pct", room=2.0):
    """stop_mode 'structure': trade 1's stop goes `room` points past New York's extreme (below the NY low for a BUY), trade 2's past
    the Asia extreme it reversed from (below the sweep low for a BUY); targets stay as in cfg (rr x entry x pct)."""
    cfg = side_cfg or {"sell": (stop_pct, rr2), "buy": (stop_pct, rr2)}
    C = thirty(a); t1m = a[:, 0].astype(np.int64); days = sorted({tday(c[0]) for c in C}); out = []
    idx_day = {}
    for i, c in enumerate(C): idx_day.setdefault(tday(c[0]), []).append(i)
    for n, d in enumerate(days):
        if not (d0 <= d <= d1) or n == 0: continue
        nd = days[n - 1]
        nyi = [i for i in idx_day[nd] if 480 <= m_of(C[i][0]) < 1020]
        asia = [i for i in idx_day[d] if m_of(C[i][0]) >= 1080 or m_of(C[i][0]) < 180]
        if len(nyi) < 14 or not asia: continue
        H = max(C[i][2] for i in nyi); L = min(C[i][3] for i in nyi)
        tH = max(C[i][0] for i in nyi if C[i][2] == H); tL = max(C[i][0] for i in nyi if C[i][3] == L)
        leg = "down" if tH > tL else "up"; s1 = "sell" if leg == "down" else "buy"; s2 = "buy" if s1 == "sell" else "sell"
        pl = pivots(C, nyi[0], nyi[-1], "low" if leg == "down" else "high")       # confirmed by the last NY candle (closes 17:00 NY)
        if not pl: continue
        liq = C[pl[-1]][3] if leg == "down" else C[pl[-1]][2]
        start = H if leg == "down" else L                       # where New York's last leg started (recorded, not traded)
        cut = dt.datetime.combine(d, dt.time(16, 40), NY).timestamp() * 1000
        i0 = asia[0]
        # trade 2 trigger: Asia trades past the liquidity, then a 30-min close past the last swing the other way, closing by 03:00 NY
        swept = False; trig = None; ext = None
        for i in asia:
            c = C[i]
            ext = (c[3] if ext is None else min(ext, c[3])) if s1 == "sell" else (c[2] if ext is None else max(ext, c[2]))
            if not swept and ((s1 == "sell" and c[3] < liq) or (s1 == "buy" and c[2] > liq)): swept = True
            if not swept: continue
            close_t = c[0] + 1800000
            if not (m_of(c[0]) >= 1080 or m_of(c[0]) < 180): break        # the 02:30 candle is the last (closes 03:00 NY)
            pv = [j for j in pivots(C, i - 40, i, "high" if s2 == "buy" else "low") if j + 1 < i]
            if not pv: continue
            lvl = C[pv[-1]][2] if s2 == "buy" else C[pv[-1]][3]
            if (s2 == "buy" and c[4] > lvl) or (s2 == "sell" and c[4] < lvl):
                trig = (i, close_t, c[4], lvl, ext); break
        rec = dict(day=str(d), leg=leg, liq=round(float(liq), 2), start=round(float(start), 2), ny_high=round(float(H), 2), ny_low=round(float(L), 2))
        # trade 1
        if t1_delay == 0: t_in1, o1 = int(C[i0][0]), float(C[i0][1])
        else:
            k = bisect.bisect_left(t1m, int(C[i0][0]) + t1_delay * 60000)
            t_in1, o1 = (int(t1m[k]), float(a[k, 1])) if k < len(t1m) else (None, None)
        if t_in1 is not None and (trig is None or t_in1 < trig[1]) and ((s1 == "sell" and o1 > liq) or (s1 == "buy" and o1 < liq)):
            e1 = o1 + (SPREAD if s1 == "buy" else 0.0); dist = e1 * cfg[s1][0]
            st1 = (e1 + dist if s1 == "sell" else e1 - dist) if stops else None
            if stops and stop_mode == "structure": st1 = H + room if s1 == "sell" else L - room
            w = walk(a, t1m, t_in1, s1, st1, liq, cut, until_ms=trig[1] if trig else None)
            if w:
                p = pnl(s1, e1, w[1]); rec["t1"] = dict(side=s1, t_in=t_in1, e=round(float(e1), 2), stop=None if st1 is None else round(float(st1), 2), tgt=round(float(liq), 2),
                                                        t_out=w[0], x=round(float(w[1]), 2), how=w[2], pts=round(float(p), 2), usd=round(float(p * USD_PT), 2))
        # trade 2
        if trig:
            i, t_in, px, lvl, ext = trig
            pct2, rr = cfg[s2]
            e2 = px + (SPREAD if s2 == "buy" else 0.0)
            dist = e2 * pct2
            st2 = ((e2 - dist) if s2 == "buy" else (e2 + dist)) if stops else None
            if stops and stop_mode == "structure": st2 = ext - room if s2 == "buy" else ext + room
            tg2 = e2 + rr * dist if s2 == "buy" else e2 - rr * dist
            w = walk(a, t1m, t_in, s2, st2, tg2, cut)
            if w:
                p = pnl(s2, e2, w[1]); rec["t2"] = dict(side=s2, t_in=int(t_in), e=round(float(e2), 2), stop=None if st2 is None else round(float(st2), 2), tgt=None if tg2 is None else round(float(tg2), 2),
                                                        lvl=round(float(lvl), 2), ext=round(float(ext), 2), t_out=w[0], x=round(float(w[1]), 2), how=w[2], pts=round(float(p), 2), usd=round(float(p * USD_PT), 2))
        if "t1" in rec or "t2" in rec: out.append(rec)
    return out

def close_beyond(C, i_from, t_until, side, level, after_ms=0):
    """first 30-min candle (index >= i_from, opening at/after after_ms) whose CLOSE is beyond `level` against a `side` position and that
    closes by t_until -> close time (ms), or None"""
    for i in range(i_from, len(C)):
        c = C[i]
        if c[0] < after_ms: continue
        if c[0] + 1800000 > t_until: return None
        if (side == "buy" and c[4] < level) or (side == "sell" and c[4] > level): return int(c[0] + 1800000)
    return None

def run_watch(a, d0, d1, action="reverse", direction="reverse_ny", side_cfg=None, t1_delay=0):
    """Alex, 12 Dec: the no-stop version, but "be there and observe the trades ... if it goes super wrong, take the money out or reverse
    the position". Super wrong = a 30-min candle CLOSES past the level the trade leans on: trade 1 BUY -> New York's low (SELL -> its high);
    trade 2 -> the Asia extreme it reversed from. action 'close': out at that close. action 'reverse': out, and the opposite side opens
    there (no stop), closed by the same watch if a 30-min candle closes back past the level, by trade 2 starting, or at 16:40 NY.
    direction 'reverse_ny': trade 1 as before (against New York's main move, by which extreme came last). direction 'follow_close':
    trade 1 follows how New York closed after 15:00 NY (close below the 15:00 NY price -> SELL), and leans on the high/low made since
    15:00 NY. Targets as in side_cfg (trade 1: the liquidity; trade 2: rr x entry x pct)."""
    cfg = side_cfg or HIS
    C = thirty(a); t1m = a[:, 0].astype(np.int64); days = sorted({tday(c[0]) for c in C}); out = []
    idx_day = {}
    for i, c in enumerate(C): idx_day.setdefault(tday(c[0]), []).append(i)
    def leg_trade(side, t_in, e, tgt, level, cut, i_from, until_ms):
        """one watched position -> list of (side, t_in, e, t_out, x, how)"""
        brk = close_beyond(C, i_from, min(cut, until_ms or cut), side, level, after_ms=t_in - 1799999)
        w = walk(a, t1m, t_in, side, None, tgt, brk or cut, until_ms=until_ms)
        if not w: return []
        if not (brk and w[2] == "time" and w[0] >= brk - 60000): return [(side, t_in, e, w[0], w[1], w[2])]
        legs = [(side, t_in, e, w[0], w[1], "watched: out")]
        if action == "reverse":
            k = bisect.bisect_left(t1m, w[0]); s2_ = "sell" if side == "buy" else "buy"
            if k < len(t1m):
                e2 = float(a[k, 1]) + (SPREAD if s2_ == "buy" else 0.0)
                back = close_beyond(C, i_from, min(cut, until_ms or cut), s2_, level, after_ms=int(t1m[k]))
                w2 = walk(a, t1m, int(t1m[k]), s2_, None, None, back or cut, until_ms=until_ms)
                if w2: legs.append((s2_, int(t1m[k]), e2, w2[0], w2[1], "watched: reversed, " + ("level taken back" if back and w2[0] >= back - 60000 and w2[2] == "time" else w2[2])))
        return legs
    for n, d in enumerate(days):
        if not (d0 <= d <= d1) or n == 0: continue
        nd = days[n - 1]
        nyi = [i for i in idx_day[nd] if 480 <= m_of(C[i][0]) < 1020]
        asia = [i for i in idx_day[d] if m_of(C[i][0]) >= 1080 or m_of(C[i][0]) < 180]
        if len(nyi) < 14 or not asia: continue
        H = max(C[i][2] for i in nyi); L = min(C[i][3] for i in nyi)
        if direction == "reverse_ny":
            tH = max(C[i][0] for i in nyi if C[i][2] == H); tL = max(C[i][0] for i in nyi if C[i][3] == L)
            s1 = "sell" if tH > tL else "buy"; lvl1 = H if s1 == "sell" else L
        else:
            late = [i for i in nyi if m_of(C[i][0]) >= 900]
            if not late: continue
            c_close, p15 = C[nyi[-1]][4], C[late[0]][1]
            if c_close == p15: continue
            s1 = "sell" if c_close < p15 else "buy"
            lvl1 = max(C[i][2] for i in late) if s1 == "sell" else min(C[i][3] for i in late)
        s2 = "buy" if s1 == "sell" else "sell"
        pl = pivots(C, nyi[0], nyi[-1], "low" if s1 == "sell" else "high")
        if not pl: continue
        liq = C[pl[-1]][3] if s1 == "sell" else C[pl[-1]][2]
        cut = dt.datetime.combine(d, dt.time(16, 40), NY).timestamp() * 1000
        i0 = asia[0]
        swept = False; trig = None; ext = None
        for i in asia:
            c = C[i]
            ext = (c[3] if ext is None else min(ext, c[3])) if s1 == "sell" else (c[2] if ext is None else max(ext, c[2]))
            if not swept and ((s1 == "sell" and c[3] < liq) or (s1 == "buy" and c[2] > liq)): swept = True
            if not swept: continue
            if not (m_of(c[0]) >= 1080 or m_of(c[0]) < 180): break
            pv = [j for j in pivots(C, i - 40, i, "high" if s2 == "buy" else "low") if j + 1 < i]
            if not pv: continue
            lvl = C[pv[-1]][2] if s2 == "buy" else C[pv[-1]][3]
            if (s2 == "buy" and c[4] > lvl) or (s2 == "sell" and c[4] < lvl):
                trig = (i, c[0] + 1800000, c[4], lvl, ext); break
        rec = dict(day=str(d), s1=s1, liq=round(float(liq), 2), lvl1=round(float(lvl1), 2), legs=[])
        t_in1, o1 = int(C[i0][0]), float(C[i0][1])
        if t1_delay:
            k = bisect.bisect_left(t1m, t_in1 + t1_delay * 60000)
            if k >= len(t1m): continue
            t_in1, o1 = int(t1m[k]), float(a[k, 1])
        if (trig is None or t_in1 < trig[1]) and ((s1 == "sell" and o1 > liq) or (s1 == "buy" and o1 < liq)):
            e1 = o1 + (SPREAD if s1 == "buy" else 0.0)
            rec["legs"] += [("t1",) + x for x in leg_trade(s1, t_in1, e1, liq, lvl1, cut, i0, trig[1] if trig else None)]
        if trig:
            i, t_in, px, lvl, ext_ = trig
            pct2, rr = cfg[s2]; e2 = px + (SPREAD if s2 == "buy" else 0.0)
            tg2 = e2 + rr * e2 * pct2 if s2 == "buy" else e2 - rr * e2 * pct2
            rec["legs"] += [("t2",) + x for x in leg_trade(s2, int(t_in), e2, tg2, ext_, cut, i + 1, None)]
        rec["legs"] = [dict(trade=x[0], side=x[1], t_in=int(x[2]), e=round(float(x[3]), 2), t_out=int(x[4]), x=round(float(x[5]), 2), how=x[6],
                            usd=round(float(pnl(x[1], x[3], x[5]) * USD_PT), 2)) for x in rec["legs"]]
        if rec["legs"]: out.append(rec)
    return out

def lucid(days):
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

def summ(R, which):
    T = [r[k] for r in R for k in which if k in r]
    if not T: return "0 trades"
    u = [t["usd"] for t in T]; days = {}
    for r in R:
        v = sum(r[k]["usd"] for k in which if k in r)
        if any(k in r for k in which): days[r["day"]] = v
    eq = pk = dd = 0.0; run_ = lng = 0
    for d in sorted(days): eq += days[d]; pk = max(pk, eq); dd = min(dd, eq - pk)
    for x in u: run_ = run_ + 1 if x < 0 else 0; lng = max(lng, run_)
    how = {}
    for t in T: how[t["how"]] = how.get(t["how"], 0) + 1
    return (f"{len(T)} trades, win {sum(1 for x in u if x > 0) / len(u):.0%}, total ${sum(u):,.2f}, worst trade ${min(u):,.0f}, worst day ${min(days.values()):,.0f}, "
            f"worst stretch ${dd:,.0f}, losing run {lng}, exits {how}, Lucid 50K from each start {lucid(days)}")

VARIANTS = (("his stops: short 0.10% & 4.74x, long 0.17% & 2.26x", True, HIS, 0),
            ("his targets, no stop", False, HIS, 0),
            ("his stops, trade 1 entered 5 min after the Asia open", True, HIS, 5),
            ("his targets, no stop, trade 1 entered 5 min after the Asia open", False, HIS, 5),
            ("0.17% both sides, target 2.26x", True, {"sell": (0.0017, 2.26), "buy": (0.0017, 2.26)}, 0),
            ("0.10% both sides, target 4.74x", True, {"sell": (0.0010, 4.74), "buy": (0.0010, 4.74)}, 0),
            ("no stop, target 2.26x of 0.17%", False, {"sell": (0.0017, 2.26), "buy": (0.0017, 2.26)}, 0))

if __name__ == "__main__":
    src, d0, d1, label = sys.argv[1], dt.date.fromisoformat(sys.argv[2]), dt.date.fromisoformat(sys.argv[3]), sys.argv[4]
    a = load(src); res = {}
    print(f"== {label}: {d0} to {d1}  (data {ath(a[0, 0]):%d %b %Y} - {ath(a[-1, 0]):%d %b %Y})")
    for name, stops, cfg, delay in VARIANTS:
        R = run(a, d0, d1, stops=stops, side_cfg=cfg, t1_delay=delay); res[name] = R
        print(f"  {name}: both trades: {summ(R, ('t1', 't2'))}")
        print(f"      trade 1 (reverse New York into Asia): {summ(R, ('t1',))}")
        print(f"      trade 2 (the reversal):               {summ(R, ('t2',))}")
    json.dump(res, open(os.path.join(os.environ.get("OUT", "."), f"v2_{label}.json"), "w"))
