# Draw real gold_asia trades on 5-minute candles, Athens time: the New York levels, the Asia sweep, the candle that closes back
# inside (entry), stop, target and where it ended. Data: Kraken gold index 1m (the backtest's data).
import sys, json, bisect, numpy as np, datetime as dt
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/x")
import goldasia as G
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from zoneinfo import ZoneInfo
NY, ATH = ZoneInfo("America/New_York"), ZoneInfo("Europe/Athens")
a = np.load("/tmp/claude-0/s/243845055370/scratchpad/gold-asia/kr_spot_1m.npy"); a = a[np.argsort(a[:, 0])]
bars = [(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in a]; ts = [b[0] for b in bars]
INK, MUTED, GRID, SURF = "#1f2328", "#6b7280", "#e5e7eb", "#ffffff"
UP, DN, RED, GREEN, BLUE = "#16a34a", "#dc2626", "#dc2626", "#16a34a", "#2563eb"

def find(day):
    d = dt.date.fromisoformat(day)
    start = dt.datetime.combine(d - dt.timedelta(days=1), dt.time(18, 0), NY).timestamp() * 1000
    end = dt.datetime.combine(d, dt.time(3, 0), NY).timestamp() * 1000
    w = bars[bisect.bisect_left(ts, start - 100 * 3600 * 1000):bisect.bisect_right(ts, end + 60000)]; wts = [b[0] for b in w]
    lv = G.levels(w, d); cs = G.candles(w, d)
    k = next(i for i, c in enumerate(cs) if c[2] > lv["high"] or c[3] < lv["low"])
    for c in cs[k:]:
        now = c[0] + 300000; sig = G.signal(w[:bisect.bisect_right(wts, now - 60000)], now)
        if sig: return d, lv, cs[k], sig
    return d, lv, cs[k], None

def exit_of(sig, d):
    cut = dt.datetime.combine(d, dt.time(16, 40), NY).timestamp() * 1000
    for (t, o, h, l, c) in bars[bisect.bisect_left(ts, sig["t_ms"]):]:
        if t >= cut: return t, c, "flat at 23:40"
        if sig["side"] == "sell":
            if h + 0.25 >= sig["stop"]: return t, sig["stop"], "stop hit"
            if l + 0.25 <= sig["target"]: return t, sig["target"], "target hit"
        else:
            if l <= sig["stop"]: return t, sig["stop"], "stop hit"
            if h >= sig["target"]: return t, sig["target"], "target hit"

def candles5(t0, t1):
    out = {}
    for b in bars[bisect.bisect_left(ts, t0):bisect.bisect_right(ts, t1)]:
        k = b[0] // 300000 * 300000
        if k not in out: out[k] = [k, b[1], b[2], b[3], b[4]]
        else: c = out[k]; c[2] = max(c[2], b[2]); c[3] = min(c[3], b[3]); c[4] = b[4]
    return [v for _, v in sorted(out.items())]

def hm(t_ms): return dt.datetime.fromtimestamp(t_ms / 1000, ATH).strftime("%H:%M")

def draw(day, path):
    d, lv, sweep, sig = find(day); xt, xp, how = exit_of(sig, d)
    t0 = dt.datetime.combine(d - dt.timedelta(days=1), dt.time(8, 0), NY).timestamp() * 1000
    t1 = max(xt + 45 * 60000, sig["t_ms"] + 3 * 3600 * 1000)
    K = candles5(t0, t1)
    fig, ax = plt.subplots(figsize=(10.8, 7.2), dpi=150); fig.patch.set_facecolor(SURF); ax.set_facecolor(SURF)
    xs = lambda t: (t - t0) / 300000
    for (t, o, h, l, c) in K:
        x = xs(t); col = UP if c >= o else DN
        ax.plot([x + 0.4, x + 0.4], [l, h], color=col, lw=0.8, zorder=2)
        ax.add_patch(Rectangle((x + 0.1, min(o, c)), 0.6, max(abs(c - o), 0.05), color=col, zorder=3))
    # the New York session and the Asia window
    ny_end = dt.datetime.combine(d - dt.timedelta(days=1), dt.time(17, 0), NY).timestamp() * 1000
    a0 = dt.datetime.combine(d - dt.timedelta(days=1), dt.time(18, 0), NY).timestamp() * 1000
    a1 = dt.datetime.combine(d, dt.time(3, 0), NY).timestamp() * 1000
    ax.axvspan(xs(t0), xs(ny_end), color="#f3f4f6", zorder=0); ax.axvspan(xs(a0), xs(min(a1, t1)), color="#eff6ff", zorder=0)
    lo_y, hi_y = min(k[3] for k in K), max(k[2] for k in K); pad = (hi_y - lo_y) * 0.06
    ax.text(xs(t0) + 2, hi_y + pad * 0.6, "New York session (15:00-00:00 Athens)", color=MUTED, fontsize=9)
    ax.text(xs(a0) + 2, hi_y + pad * 0.6, "Asia window (01:00-10:00 Athens)", color=BLUE, fontsize=9)
    X1 = xs(t1)
    B = dict(facecolor=SURF, edgecolor="none", pad=1.5)
    ax.plot([xs(t0), X1], [lv["high"]] * 2, color=INK, lw=1, ls="--", zorder=1); ax.text(X1 + 1, lv["high"], f"NY high {lv['high']:.2f}", va="center", fontsize=9, color=INK, bbox=B)
    ax.plot([xs(t0), X1], [lv["low"]] * 2, color=INK, lw=1, ls="--", zorder=1); ax.text(X1 + 1, lv["low"], f"NY low {lv['low']:.2f}", va="center", fontsize=9, color=INK, bbox=B)
    ex0 = xs(sig["t_ms"])
    ax.plot([ex0, xs(xt)], [sig["entry"]] * 2, color=BLUE, lw=1.6, zorder=4)
    ax.plot([ex0, xs(xt)], [sig["stop"]] * 2, color=RED, lw=1.6, zorder=4); ax.text(xs(xt) + 4, sig["stop"], f"stop {sig['stop']:.2f}", va="center", fontsize=9, color=RED, bbox=B)
    ax.plot([ex0, xs(xt)], [sig["target"]] * 2, color=GREEN, lw=1.6, zorder=4)
    sx = xs(sweep[0]) + 0.4; sy = sweep[2] if sig["side"] == "sell" else sweep[3]
    pts = (sig["entry"] - xp) if sig["side"] == "sell" else (xp - sig["entry"])
    for n, (x, y, col) in enumerate([(sx, sy, INK), (ex0, sig["entry"], BLUE), (xs(xt), xp, RED if pts < 0 else GREEN)], 1):
        ax.scatter([x], [y], s=210, color=SURF, edgecolor=col, linewidths=1.8, zorder=6)
        ax.text(x, y, str(n), ha="center", va="center", fontsize=9, color=col, fontweight="bold", zorder=7)
    lvl = "high" if sig["side"] == "sell" else "low"
    box = (f"1  {hm(sweep[0])}  takes the New York {lvl} ({lv[lvl]:.2f})\n"
           f"2  {hm(sig['t_ms'])}  a 5-min candle closes back inside: {sig['side'].upper()} at {sig['entry']:.2f}\n"
           f"    stop {sig['stop']:.2f}, target {sig['target']:.2f} (the New York {'low' if lvl == 'high' else 'high'})\n"
           f"3  {hm(xt)}  {how}: {pts:+.2f} pts = {"-" if pts < 0 else "+"}${abs(pts) * 10:,.0f} per MGC contract")
    ax.text(0.01, 0.02, box, transform=ax.transAxes, fontsize=10, color=INK, va="bottom", ha="left", linespacing=1.5,
            bbox=dict(facecolor=SURF, edgecolor=GRID, boxstyle="round,pad=0.5"), zorder=8)
    # x axis in Athens time, every 2 hours
    ticks = [t for t in range(int(t0), int(t1), 300000) if dt.datetime.fromtimestamp(t / 1000, ATH).minute == 0 and dt.datetime.fromtimestamp(t / 1000, ATH).hour % 2 == 0]
    ax.set_xticks([xs(t) for t in ticks]); ax.set_xticklabels([hm(t) for t in ticks], fontsize=9, color=MUTED)
    ax.set_xlim(-2, X1 + 26); ax.set_ylim(lo_y - pad * 4, hi_y + pad * 4)
    ax.tick_params(axis="y", labelsize=9, colors=MUTED); ax.grid(axis="y", color=GRID, lw=0.6)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color(GRID)
    day_ath = dt.datetime.fromtimestamp(sig["t_ms"] / 1000, ATH).strftime("%a %d %b %Y")
    ax.set_title(f"Gold, 5-minute candles, Athens time: {day_ath}\n{sig['side'].upper()} {sig['entry']:.2f}, stop {sig['stop_dist']:.2f} away, target {sig['target_dist']:.2f} away: {how}",
                 loc="left", fontsize=12, color=INK)
    fig.tight_layout(); fig.savefig(path, facecolor=SURF); plt.close(fig)
    return dict(day=day, side=sig["side"], entry=round(sig["entry"], 2), entry_time=hm(sig["t_ms"]), sweep_time=hm(sweep[0]), stop=round(sig["stop"], 2),
                target=round(sig["target"], 2), exit=hm(xt), how=how, pts=round(pts, 2), ny_high=lv["high"], ny_low=lv["low"])

for day, name in (("2026-12-08", "loss"), ("2026-11-27", "win")):
    print(draw(day, f"/tmp/claude-0/s/243845055370/scratchpad/examples/gold-trade-{name}-{day}.png"))
