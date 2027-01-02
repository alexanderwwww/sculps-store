#!/usr/bin/env python3
"""What have map's sweep marks been worth? Honest measurement on real candles, with costs.

    python3 tools/map/stats.py <candles.json> [cost_points] [tick]

Trade tested for every mark: enter at the close of the marked candle, in the reversal direction;
stop one tick beyond the sweep's extreme; target 1R or 2R; give up after 120 candles. Costs in points per round trip.
"""
import json, sys, random, datetime as dt, zoneinfo, statistics as st
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import sim

NY = zoneinfo.ZoneInfo("America/New_York")


def outcome(rows, i, short, stop, target_r, horizon=120):
    entry = rows[i][4]
    risk = abs(stop - entry)
    target = entry - target_r * risk if short else entry + target_r * risk
    for k in range(i + 1, min(len(rows), i + 1 + horizon)):
        h, l = rows[k][2], rows[k][3]
        if (h >= stop) if short else (l <= stop):
            return -1.0
        if (l <= target) if short else (h >= target):
            return target_r
    last = rows[min(len(rows) - 1, i + horizon)][4]
    return ((entry - last) if short else (last - entry)) / risk


def hourly_trend(rows):
    """+1 / -1 for each bar: last completed hour's close vs the 20-hour average (what the panel's 1h arrow shows)."""
    closes, out, cur_hour, last_c = [], [], None, None
    for r in rows:
        hr = r[0] // 3600000
        if cur_hour is not None and hr != cur_hour:
            closes.append(last_c)
        cur_hour, last_c = hr, r[4]
        if len(closes) >= 20:
            out.append(1 if closes[-1] > sum(closes[-20:]) / 20 else -1)
        else:
            out.append(0)
    return out


def main():
    path = sys.argv[1]
    cost = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    tick = float(sys.argv[3]) if len(sys.argv) > 3 else 0.25
    back = 2
    rows = sim.cme_hours(json.load(open(path)))
    res = sim.run(rows, back_bars=back, tick=tick, keep_all=True)
    trend = hourly_trend(rows)
    ev = [dict(i=m["i"], side=m["side"], kind="named/equal") for m in res["marks"]] + [dict(i=t["i"], side=t["side"], kind="swing") for t in res["tris"]]
    days = (rows[-1][0] - rows[0][0]) / 86400000
    print(f"{path.rsplit('/', 1)[-1]}: {len(rows)} candles, {days:.1f} days, cost {cost} pt per trade")
    recs = []
    for e in ev:
        i = e["i"]
        if i + 5 >= len(rows):
            continue
        short = e["side"] == "hi"
        lo_i = max(0, i - back)
        stop = (max(r[2] for r in rows[lo_i:i + 1]) + tick) if short else (min(r[3] for r in rows[lo_i:i + 1]) - tick)
        risk = abs(stop - rows[i][4])
        if risk < 2 * tick:
            continue
        ny = dt.datetime.fromtimestamp(rows[i][0] / 1000, NY)
        m = ny.hour * 60 + ny.minute
        recs.append(dict(kind=e["kind"], risk=risk, r1=outcome(rows, i, short, stop, 1), r2=outcome(rows, i, short, stop, 2),
                         ny_am=570 <= m < 690, with_trend=(trend[i] == (-1 if short else 1)), against=(trend[i] == (1 if short else -1))))

    def line(tag, rs):
        if len(rs) < 5:
            print(f"   {tag:<34} n={len(rs):>4}  (too few)"); return
        c = [cost / r["risk"] for r in rs]
        w1 = sum(1 for r in rs if r["r1"] >= 1) / len(rs)
        g1 = st.mean(r["r1"] for r in rs); n1 = st.mean(r["r1"] - k for r, k in zip(rs, c))
        g2 = st.mean(r["r2"] for r in rs); n2 = st.mean(r["r2"] - k for r, k in zip(rs, c))
        print(f"   {tag:<34} n={len(rs):>4}  stop {st.median(r['risk'] for r in rs):6.1f} pt  hit 1R {w1 * 100:4.0f}%  1R: {g1:+.2f}R gross {n1:+.2f}R net   2R: {g2:+.2f}R gross {n2:+.2f}R net")

    line("ALL sweep marks", recs)
    line("named / equal levels", [r for r in recs if r["kind"] == "named/equal"])
    line("plain swings (tiny triangles)", [r for r in recs if r["kind"] == "swing"])
    line("New York morning 09:30-11:30", [r for r in recs if r["ny_am"]])
    line("with the 1h trend", [r for r in recs if r["with_trend"]])
    line("against the 1h trend", [r for r in recs if r["against"]])
    line("named/equal + with 1h trend", [r for r in recs if r["kind"] == "named/equal" and r["with_trend"]])
    # baseline: random candle, random side, same typical stop distance
    random.seed(7)
    med = st.median(r["risk"] for r in recs) if recs else 10
    base = []
    for _ in range(4000):
        i = random.randrange(30, len(rows) - 130)
        short = random.random() < 0.5
        stop = rows[i][4] + med if short else rows[i][4] - med
        base.append(dict(kind="b", risk=med, r1=outcome(rows, i, short, stop, 1), r2=outcome(rows, i, short, stop, 2), ny_am=False, with_trend=False, against=False))
    line("RANDOM entries (same stop size)", base)


if __name__ == "__main__":
    main()
