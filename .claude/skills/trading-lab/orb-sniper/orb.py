# TradeX ORB Sniper v3.6 (reel DgI6OW-S4oR, bennnytrades, 24 Nov 2026), rebuilt from what the reel and the TradingView listing say,
# tested on NQ with costs, next to our CRT 16:45 rule on the SAME 60 days.
#   python3 .claude/skills/trading-lab/orb-sniper/orb.py [--chart out.png]
# What is pinned down (listing + transcript): the range is one of {pre-market session, 5-min opening range, 15-min opening range,
# volume-adaptive}; a candle CLOSE above/below the range = signal (the yellow "Get Ready" candle); a risk box (stop) and a reward box
# (target) are drawn; V2/V3 are "scalping" (small target, ~96% win), V1/V4 "intraday" (positive reward:risk, ~46% win).
# NOT published (closed source, invite-only): which V is which range, the exact stop and target sizes, what the wick filter does.
# So every plausible reading is a grid: range x signal timeframe x stop x target multiple x wick filter. The rule is CHOSEN on the
# first half of the days and CONFIRMED once on the second half. Volume-adaptive is left out: no definition exists to test.
# Fills: entry at the open of the bar after the signal close (market), stop = market, target = limit. Same bar touches both -> stop.
# Out at 15:55 New York if neither hit. Cost 1.0 NQ point per round trip (as crt-945/examples.py). One trade a day.
import json, sys, urllib.request, datetime as dt, itertools
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
COST = 1.0

def bars():
    u = "https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval=5m&range=60d"
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"user-agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
    q = j["indicators"]["quote"][0]; out = []
    for i, t in enumerate(j["timestamp"]):
        if None in (q["open"][i], q["high"][i], q["low"][i], q["close"][i]): continue
        out.append((dt.datetime.fromtimestamp(t, NY), q["open"][i], q["high"][i], q["low"][i], q["close"][i]))
    return out

def hm(b): return b[0].hour * 60 + b[0].minute
RANGES = {"PM": (4 * 60, 9 * 60 + 30), "O5": (9 * 60 + 30, 9 * 60 + 35), "O15": (9 * 60 + 30, 9 * 60 + 45)}

def agg(D, tf):  # 5m -> tf-minute candles aligned to the hour (15m: :30, :45 ...)
    if tf == 5: return D
    out = []
    for b in D:
        k = b[0].replace(minute=b[0].minute - b[0].minute % tf)
        if out and out[-1][0] == k: o = out[-1]; out[-1] = (k, o[1], max(o[2], b[2]), min(o[3], b[3]), b[4], o[5] + [b])
        else: out.append((k, b[1], b[2], b[3], b[4], [b]))
    return out

def day_trade(D, rng, tf, stopm, k, wick, last_entry=11 * 60 + 30):
    a, z = RANGES[rng]
    R = [b for b in D if a <= hm(b) < z]
    if len(R) < (z - a) // 5 * 0.8: return None
    H, L = max(b[2] for b in R), min(b[3] for b in R); size = H - L
    if size <= 0: return None
    S = agg([b for b in D if z <= hm(b) < 16 * 60], tf)
    for i, c in enumerate(S):
        end = hm(c) + tf
        if end > last_entry: return None
        side = 1 if c[4] > H else -1 if c[4] < L else 0
        if not side: continue
        rngc = c[2] - c[3]
        if wick and rngc > 0 and ((c[4] - c[3]) / rngc if side > 0 else (c[2] - c[4]) / rngc) < 0.5: return None  # rejection wick: skip the day
        after = [b for b in D if hm(b) >= end and hm(b) < 16 * 60 - 5]
        if not after: return None
        e = after[0][1]
        stop = {"range": L if side > 0 else H, "mid": (H + L) / 2, "candle": c[3] if side > 0 else c[2]}[stopm]
        risk = (e - stop) * side
        if risk <= 2: return None
        tgt = e + side * k * risk
        for b in after:
            if (b[3] <= stop if side > 0 else b[2] >= stop): xp, xt = stop, b[0]; break
            if (b[2] >= tgt if side > 0 else b[3] <= tgt): xp, xt = tgt, b[0]; break
        else: xp, xt = after[-1][4], after[-1][0]
        pts = (xp - e) * side - COST
        return dict(d=D[0][0].date(), side=side, H=H, L=L, e=e, stop=stop, tgt=tgt, xp=xp, xt=xt, et=after[0][0], pts=pts, R=pts / risk, risk=risk)
    return None

def crt_trade(D):  # crt-945/examples.py, Alex's rule (16:45 Athens candle closes back inside the 02-06 NY 4H range)
    p4 = [b for b in D if 2 <= b[0].hour < 6]; pre = [b for b in D if 6 <= b[0].hour and (b[0].hour, b[0].minute) < (9, 45)]
    c945 = [b for b in D if (b[0].hour, b[0].minute) == (9, 40)]; post = [b for b in D if (b[0].hour, b[0].minute) >= (9, 45) and b[0].hour < 16]
    if len(p4) < 40 or len(pre) < 40 or not post or not c945: return None
    H, L = max(b[2] for b in p4), min(b[3] for b in p4); ph, pl = max(b[2] for b in pre + c945), min(b[3] for b in pre + c945)
    if (pl < L) == (ph > H) or not (L < c945[0][4] < H): return None
    side = 1 if pl < L else -1; stop = pl if side > 0 else ph; tgt = H if side > 0 else L; e = post[0][1]; risk = (e - stop) * side
    if risk <= 0 or (tgt - e) * side <= 0: return None
    for b in post:
        if (b[3] <= stop if side > 0 else b[2] >= stop): xp = stop; break
        if (b[2] >= tgt if side > 0 else b[3] <= tgt): xp = tgt; break
    else: xp = post[-1][4]
    pts = (xp - e) * side - COST
    return dict(d=D[0][0].date(), pts=pts, R=pts / risk)

def stats(T):
    n = len(T)
    if not n: return dict(n=0, win=0, avgR=0, totR=0, pts=0, ptsd=0)
    w = sum(1 for t in T if t["pts"] > 0)
    return dict(n=n, win=round(100 * w / n), avgR=round(sum(t["R"] for t in T) / n, 3), totR=round(sum(t["R"] for t in T), 2),
                pts=round(sum(t["pts"] for t in T), 1), ptsd=round(sum(t["pts"] for t in T) / n, 1))

def main():
    B = bars()
    days = sorted({b[0].date() for b in B if b[0].weekday() < 5})
    byday = {d: [b for b in B if b[0].date() == d] for d in days}
    days = [d for d in days if sum(1 for b in byday[d] if 570 <= hm(b) < 960) >= 70]  # full RTH sessions only
    half = len(days) // 2; A, Bd = days[:half], days[half:]
    print(f"NQ=F 5m, {len(days)} full sessions {days[0]} .. {days[-1]}; choose on {A[0]}..{A[-1]} ({len(A)}), confirm on {Bd[0]}..{Bd[-1]} ({len(Bd)})")
    grid = list(itertools.product(RANGES, (5, 15), ("range", "mid", "candle"), (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0), (0, 1)))
    rows = []
    for g in grid:
        TA = [t for d in A if (t := day_trade(byday[d], *g))]; TB = [t for d in Bd if (t := day_trade(byday[d], *g))]
        rows.append((g, stats(TA), stats(TB)))
    ok = [r for r in rows if r[1]["n"] >= 8]
    ok.sort(key=lambda r: -r[1]["avgR"])
    print("\nTop 8 by first-half avg R (rule = range, signal tf, stop, target xRisk, wick filter):")
    for g, a, b in ok[:8]:
        print(f"  {g}: 1st n{a['n']} win{a['win']}% {a['avgR']:+.3f}R {a['pts']:+.0f}pts | 2nd n{b['n']} win{b['win']}% {b['avgR']:+.3f}R {b['pts']:+.0f}pts")
    # the reel's two families, each chosen on the first half
    fam = {"scalp (V2/V3: target <1x risk)": [r for r in ok if r[0][3] < 1], "intraday (V1/V4: target >=1x risk)": [r for r in ok if r[0][3] >= 1]}
    best = {}
    for name, rs in fam.items():
        g, a, b = rs[0]; best[name] = g
        print(f"\nBEST {name}: {g}\n  first half  {a}\n  second half {b}")
        hi = max(rs, key=lambda r: r[1]["win"])
        print(f"  highest win-rate version {hi[0]}: 1st {hi[1]['win']}% {hi[1]['avgR']:+.3f}R, 2nd {hi[2]['win']}% {hi[2]['avgR']:+.3f}R")
    pos2 = sum(1 for r in ok if r[2]["avgR"] > 0); print(f"\nAll {len(ok)} versions with n>=8: {pos2} positive on the second half; "
          f"median 2nd-half avgR {sorted(r[2]['avgR'] for r in ok)[len(ok)//2]:+.3f}")
    CA = [t for d in A if (t := crt_trade(byday[d]))]; CB = [t for d in Bd if (t := crt_trade(byday[d]))]
    print(f"\nCRT 16:45 (crt-945, Alex's close-inside rule) same days:\n  first half  {stats(CA)}\n  second half {stats(CB)}\n  all {stats(CA + CB)}")
    if "--chart" in sys.argv:
        out = sys.argv[sys.argv.index("--chart") + 1]
        g = ok[0][0]  # the rule chosen on the first half
        T = [t for d in days if (t := day_trade(byday[d], *g))]
        chart(T, byday, g, out, stats([t for t in T if t["d"] in Bd]), stats(T))

def chart(T, byday, g, out, sB, sAll):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    E = T[-10:]
    fig, axs = plt.subplots(5, 2, figsize=(10, 17), dpi=110); fig.patch.set_facecolor("#0b0d14")
    a, z = RANGES[g[0]]
    for ax, x in zip(axs.flat, E):
        ax.set_facecolor("#0b0d14"); D = [b for b in byday[x["d"]] if min(a, 9 * 60) <= hm(b) < 13 * 60]; t0 = D[0][0]
        ix = lambda t: (t - t0).total_seconds() / 300
        for b in D:
            i = ix(b[0]); o, h, l, c = b[1:]; col = "#2ee07a" if c >= o else "#ff4d5e"
            ax.plot([i, i], [l, h], color=col, lw=.6); ax.add_patch(Rectangle((i - .35, min(o, c)), .7, max(abs(c - o), .5), color=col))
        ra, rz = ix(t0.replace(hour=a // 60, minute=a % 60)), ix(t0.replace(hour=z // 60, minute=z % 60))
        ax.add_patch(Rectangle((ra, x["L"]), rz - ra, x["H"] - x["L"], color="#ffcc4d", alpha=.18))
        ie, iq = ix(x["et"]), ix(x["xt"]) + 1
        ax.add_patch(Rectangle((ie, min(x["e"], x["stop"])), iq - ie, abs(x["e"] - x["stop"]), color="#ff4d5e", alpha=.3))
        ax.add_patch(Rectangle((ie, min(x["e"], x["tgt"])), iq - ie, abs(x["tgt"] - x["e"]), color="#2ee07a", alpha=.3))
        ax.scatter([ie], [x["e"]], color="#2ee07a" if x["side"] > 0 else "#ff4d5e", s=40, zorder=5, marker="^" if x["side"] > 0 else "v")
        win = x["pts"] > 0; col = "#2ee07a" if win else "#ff4d5e"
        ax.set_title(f"{x['d'].strftime('%a %d %b')} · {'LONG' if x['side'] > 0 else 'SHORT'} {x['et'].astimezone(ZoneInfo('Europe/Athens')).strftime('%H:%M')} Athens · "
                     f"{'WIN' if win else 'LOSS'} {x['pts']:+.0f} pts ({x['R']:+.2f}R)", color=col, fontsize=9.5, weight="bold", loc="left")
        lo = min(b[3] for b in D); hi = max(b[2] for b in D); ax.set_ylim(lo - (hi - lo) * .05, hi + (hi - lo) * .05); ax.set_xlim(-1, len(D))
        ax.set_xticks([]); ax.tick_params(colors="#666", labelsize=7); [s.set_color("#222") for s in ax.spines.values()]
    for ax in list(axs.flat)[len(E):]: ax.axis("off")
    fig.suptitle(f"Nasdaq futures (NQ) · ORB Sniper rebuilt ({g[0]} range, {g[1]}m close, stop {g[2]}, target {g[3]}x) · last {len(E)} real trades\n"
                 f"60 days: {sAll['n']} trades, {sAll['win']}% wins, avg {sAll['avgR']:+.2f}R after costs · unseen 2nd half: {sB['n']} trades, {sB['win']}% wins, {sB['avgR']:+.2f}R",
                 color="white", fontsize=11, weight="bold", x=.02, ha="left")
    fig.text(.02, .005, "yellow = opening range · arrow = entry (bar after the close outside the range) · red box = risk to stop · green box = reward to target",
             color="#aaa", fontsize=8)
    plt.tight_layout(rect=(0, .015, 1, .95)); plt.savefig(out, facecolor=fig.get_facecolor()); print("chart:", out)

if __name__ == "__main__":
    main()
