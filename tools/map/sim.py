#!/usr/bin/env python3
"""Bar-by-bar Python port of map.pine's level logic, to SEE a version on real candles before it goes to Alex.

    python3 tools/map/sim.py <candles.json> <out.png> [bars_in_view] [--len N] [--back N] [--swings N]

candles.json = [[t_ms, open, high, low, close, volume], ...] (1-minute bars work best).
This mirrors the Pine logic by hand: when map.pine changes, change this too. The real compile is tools/map/check.py.
"""
import json, sys, datetime as dt, zoneinfo

NY = zoneinfo.ZoneInfo("America/New_York")


class Level:
    def __init__(self, price, t0, name, is_high):
        self.price, self.t0, self.name, self.is_high = price, t0, name, is_high
        self.named = name != ""
        self.eq = False
        self.out = False
        self.out_bars = 0
        self.t_out = None
        self.shown = False

    def title(self):
        if self.named:
            return self.name
        if self.eq:
            return "equal highs" if self.is_high else "equal lows"
        return "liquidity"


def in_session(ny, start, end):
    m = ny.hour * 60 + ny.minute
    s = int(start[:2]) * 60 + int(start[3:])
    e = int(end[:2]) * 60 + int(end[3:])
    return (s <= m < e) if s < e else (m >= s or m < e)


def cme_hours(rows):
    """Keep only the bars a CME futures chart would have (drop 17:00-18:00 New York and the weekend)."""
    out = []
    for r in rows:
        ny = dt.datetime.fromtimestamp(r[0] / 1000, NY)
        wd, m = ny.weekday(), ny.hour * 60 + ny.minute
        if wd == 5:
            continue
        if wd == 6 and m < 18 * 60:
            continue
        if wd == 4 and m >= 17 * 60:
            continue
        if 17 * 60 <= m < 18 * 60:
            continue
        out.append(r)
    return out


def htf_events(rows, tf_ms, fvg_min):
    buckets, first_idx = [], {}
    for i, r in enumerate(rows):
        b = r[0] // tf_ms * tf_ms
        first_idx.setdefault(b, i)
        if not buckets or buckets[-1][0] != b:
            buckets.append([b, r[2], r[3], r[4]])
        else:
            x = buckets[-1]; x[1] = max(x[1], r[2]); x[2] = min(x[2], r[3]); x[3] = r[4]
    atr = None
    for k, b in enumerate(buckets):
        tr = b[1] - b[2] if k == 0 else max(b[1] - b[2], abs(b[1] - buckets[k - 1][3]), abs(b[2] - buckets[k - 1][3]))
        atr = tr if atr is None else (atr * 13 + tr) / 14
        b.append(atr)
    out = {}
    for k in range(2, len(buckets) - 1):
        A, C = buckets[k - 2], buckets[k]
        i_create = first_idx[buckets[k + 1][0]]
        up, dn = C[2] - A[1], A[2] - C[1]
        if up > 0 and up >= fvg_min * C[4]:
            out.setdefault(i_create, []).append(dict(top=C[2], bottom=A[1], bull=True, t0=A[0]))
        if dn > 0 and dn >= fvg_min * C[4]:
            out.setdefault(i_create, []).append(dict(top=A[2], bottom=C[1], bull=False, t0=A[0]))
    return out


def tf_name(ms):
    m = ms // 60000
    return f"{m}m" if m < 60 else f"{m // 60}h"


def run(rows, length=10, back_bars=2, swing_n=3, asia=("20:00", "00:00"), london=("02:00", "05:00"), ny=("09:30", "11:00"),
        show_taken=True, show_week=True, tick=0.25, gap_mult=1.5, keep_all=False, fvg_min=0.3, fvg_n=3, fvg_tfs=(5, 15)):
    n = len(rows)
    T = [r[0] for r in rows]; H = [r[2] for r in rows]; L = [r[3] for r in rows]; C = [r[4] for r in rows]
    bar_ms = T[1] - T[0]
    lv, traces, marks, tris, gaps = [], [], [], [], []
    last_sig, last_bar = "nothing yet", None
    atr = None
    d_hi = d_lo = d_thi = d_tlo = None
    w_hi = w_lo = None
    sess = {"Asia": dict(rng=asia, hi=None, lo=None, thi=None, tlo=None, was=False),
            "London": dict(rng=london, hi=None, lo=None, thi=None, tlo=None, was=False),
            "NY morning": dict(rng=ny, hi=None, lo=None, thi=None, tlo=None, was=False)}
    prev_day_key = prev_week_key = None
    tag1 = tf_name(bar_ms)
    htf = {tf_name(m * 60000): htf_events(rows, m * 60000, fvg_min) for m in fvg_tfs if m * 60000 > bar_ms}

    def add_level(price, t0, name, is_high, tol):
        named = name != ""
        skip = False
        for i in range(len(lv) - 1, -1, -1):
            o = lv[i]
            if o.is_high != is_high:
                continue
            if named and o.named and o.name == name:
                lv.pop(i)
            elif named and o.named and name in o.name:
                o.name = o.name.replace(name + " + ", "").replace(" + " + name, "")
            elif abs(o.price - price) <= tol:
                if named and o.named:
                    o.name = o.name + " + " + name
                    skip = True
                elif named:
                    lv.pop(i)
                else:
                    if not o.named and not o.eq:
                        o.eq = True
                    skip = True
        if not skip:
            n_ = Level(price, t0, name, is_high)
            n_.shown = named
            lv.append(n_)

    def trim():
        for side in (True, False):
            count = 0
            for i in range(len(lv) - 1, -1, -1):
                o = lv[i]
                if not o.named and o.is_high == side:
                    count += 1
                    if count > 30:
                        lv.pop(i)

    def refresh(gap):
        for side in (True, False):
            busy = [o.price for o in lv if o.named and o.is_high == side]
            cand = [o for o in lv if not o.named and o.is_high == side and not o.out]
            cand.sort(key=lambda o: o.price if side else -o.price)
            picked = []
            for o in cand:
                if len(picked) >= swing_n:
                    break
                if all(abs(b - o.price) >= gap for b in busy):
                    picked.append(o); busy.append(o.price)
            for o in lv:
                if not o.named and o.is_high == side:
                    o.shown = (o in picked) or (o.out and o.shown)

    for i in range(n):
        ny = dt.datetime.fromtimestamp(T[i] / 1000, NY)
        tr = H[i] - L[i] if i == 0 else max(H[i] - L[i], abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1]))
        atr = tr if atr is None else (atr * 13 + tr) / 14
        tol = max(atr * 0.1, tick)
        gap = max(atr * gap_mult, tick * 4)
        day_key = (ny + dt.timedelta(hours=6)).date()
        week_key = (ny + dt.timedelta(hours=6)).isocalendar()[:2] if (ny + dt.timedelta(hours=6)).weekday() != 6 else ((ny + dt.timedelta(days=1, hours=6)).isocalendar()[:2])
        new_day = prev_day_key is not None and day_key != prev_day_key
        new_week = prev_week_key is not None and week_key != prev_week_key
        changed = False

        if new_day and d_hi is not None:
            add_level(d_hi, d_thi, "Yesterday high", True, tol)
            add_level(d_lo, d_tlo, "Yesterday low", False, tol)
            changed = True
        if show_week and new_week and w_hi is not None:
            add_level(w_hi, T[i], "Last week high", True, tol)
            add_level(w_lo, T[i], "Last week low", False, tol)
            changed = True
        for nm, s in sess.items():
            ins = in_session(ny, *s["rng"])
            ended = (not ins) and s["was"]
            if ins and not s["was"]:
                s["hi"], s["lo"], s["thi"], s["tlo"] = H[i], L[i], T[i], T[i]
            elif ins:
                if H[i] > s["hi"]:
                    s["hi"], s["thi"] = H[i], T[i]
                if L[i] < s["lo"]:
                    s["lo"], s["tlo"] = L[i], T[i]
            if ended and s["hi"] is not None:
                add_level(s["hi"], s["thi"], nm + " high", True, tol)
                add_level(s["lo"], s["tlo"], nm + " low", False, tol)
                changed = True
            s["was"] = ins
        if i >= 2 * length:
            p = i - length
            if all(H[p] >= H[k] for k in range(p - length, p)) and all(H[p] > H[k] for k in range(p + 1, i + 1)):
                add_level(H[p], T[p], "", True, tol); changed = True
            if all(L[p] <= L[k] for k in range(p - length, p)) and all(L[p] < L[k] for k in range(p + 1, i + 1)):
                add_level(L[p], T[p], "", False, tol); changed = True

        if new_day or d_hi is None:
            d_hi, d_lo, d_thi, d_tlo = H[i], L[i], T[i], T[i]
        else:
            if H[i] > d_hi: d_hi, d_thi = H[i], T[i]
            if L[i] < d_lo: d_lo, d_tlo = L[i], T[i]
        if new_week or w_hi is None:
            w_hi, w_lo = H[i], L[i]
        else:
            w_hi, w_lo = max(w_hi, H[i]), min(w_lo, L[i])
        prev_day_key, prev_week_key = day_key, week_key

        # fair value gaps: new 3-candle gaps of this chart and of the higher timeframes, newest fvg_n per side and timeframe, filled ones go
        fresh = []
        if i >= 2:
            up, dn = L[i] - H[i - 2], L[i - 2] - H[i]
            if up > 0 and up >= fvg_min * atr:
                fresh.append(dict(top=L[i], bottom=H[i - 2], bull=True, t0=T[i - 2], tag=tag1))
            if dn > 0 and dn >= fvg_min * atr:
                fresh.append(dict(top=L[i - 2], bottom=H[i], bull=False, t0=T[i - 2], tag=tag1))
        for tag, ev in htf.items():
            for g in ev.get(i, []):
                fresh.append(dict(g, tag=tag))
        for g in fresh:
            gaps.append(g)
            mine = [x for x in gaps if x["bull"] == g["bull"] and x["tag"] == g["tag"]]
            for x in mine[:-fvg_n]:
                gaps.remove(x)
        gaps[:] = [g for g in gaps if not ((L[i] <= g["bottom"]) if g["bull"] else (H[i] >= g["top"]))]

        swept_hi, swept_lo, plain_hi, plain_lo = [], [], False, False
        for j in range(len(lv) - 1, -1, -1):
            o = lv[j]
            through = H[i] > o.price if o.is_high else L[i] < o.price
            back_in = C[i] < o.price if o.is_high else C[i] > o.price
            verdict = 0
            if not o.out:
                if through:
                    if back_in:
                        verdict = 1
                    elif back_bars == 0:
                        verdict = 2
                    else:
                        o.out, o.out_bars, o.t_out = True, 0, T[i]
            else:
                o.out_bars += 1
                if back_in:
                    verdict = 1
                elif o.out_bars >= back_bars:
                    verdict = 2
            if verdict:
                strong = o.named or o.eq
                if verdict == 1:
                    if o.is_high:
                        if strong: swept_hi.append(o.title())
                        else: plain_hi = True
                    else:
                        if strong: swept_lo.append(o.title())
                        else: plain_lo = True
                    last_sig = ("highs swept" if o.is_high else "lows swept") + (" (" + o.title() + ")" if strong else "")
                    last_bar = i
                elif strong:
                    last_sig, last_bar = o.title() + (" broken (closed above)" if o.is_high else " broken (closed below)"), i
                if o.shown and show_taken:
                    traces.append(dict(price=o.price, t0=o.t0, t1=max(T[i] if verdict == 1 else (o.t_out or T[i]), o.t0 + bar_ms), is_high=o.is_high, title=o.title(), verdict=verdict))
                    del traces[:-8]
                lv.pop(j)
                changed = True
        if swept_hi:
            marks.append(dict(i=i, t=T[i], side="hi", text="SWEEP " + " + ".join(reversed(swept_hi))))
            if not keep_all: del marks[:-40]
        if swept_lo:
            marks.append(dict(i=i, t=T[i], side="lo", text="SWEEP " + " + ".join(reversed(swept_lo))))
            if not keep_all: del marks[:-40]
        if plain_lo and not swept_lo: tris.append(dict(i=i, side="lo"))
        if plain_hi and not swept_hi: tris.append(dict(i=i, side="hi"))
        if changed:
            trim(); refresh(gap)

    return dict(levels=lv, traces=traces, marks=marks, tris=tris, gaps=gaps, last_sig=last_sig, last_bar=last_bar, n=n, bar_ms=bar_ms)


def render(rows, res, out, view=700, title="map"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    n = len(rows); a = max(0, n - view)
    fig, ax = plt.subplots(figsize=(16, 8.2), dpi=110)
    up, dn = "#26a69a", "#ef5350"
    for i in range(a, n):
        _, o, h, l, c, _v = rows[i]
        col = up if c >= o else dn
        ax.plot([i, i], [l, h], color=col, lw=0.6, zorder=2)
        ax.add_patch(Rectangle((i - 0.35, min(o, c)), 0.7, max(abs(c - o), 0.01), color=col, zorder=3))
    lo = min(r[3] for r in rows[a:]); hi = max(r[2] for r in rows[a:]); pad = (hi - lo) * 0.08
    ymin, ymax = lo - pad, hi + pad
    idx = {r[0]: k for k, r in enumerate(rows)}
    def x_of(t):
        return idx.get(t, a if t < rows[a][0] else n - 1)
    red, green, grey = "#d64545", "#1f9d55", "#8a8f98"
    right = n + 3
    for tr in res["traces"]:
        ax.plot([max(a, x_of(tr["t0"])), x_of(tr["t1"])], [tr["price"]] * 2, color=grey, lw=1, ls=":", zorder=1)
    for o in res["levels"]:
        if not o.shown:
            continue
        col = red if o.is_high else green
        ax.plot([max(a, x_of(o.t0)), n - 1], [o.price] * 2, color=col, lw=2 if o.eq else 1, ls="-" if o.named else "--", zorder=1)
        if ymin <= o.price <= ymax:
            ax.text(right, o.price, f"{'$$' if o.eq else '$'} {o.title()}  {o.price:,.2f}", color=col, fontsize=8.5, va="center", ha="left")
    for g in res["gaps"]:
        col = green if g["bull"] else red
        x0 = max(a, x_of(g["t0"]))
        ax.add_patch(Rectangle((x0, g["bottom"]), n + 25 - x0, g["top"] - g["bottom"], facecolor=col, alpha=0.16, edgecolor=col, lw=0.6, zorder=0))
        if ymin <= (g["top"] + g["bottom"]) / 2 <= ymax:
            ax.text(n + 24, (g["top"] + g["bottom"]) / 2, g["tag"] + " FVG", color=col, fontsize=7, va="center", ha="right")
    for m in res["marks"]:
        if m["i"] < a: continue
        r = rows[m["i"]]
        if m["side"] == "hi":
            ax.annotate(m["text"], (m["i"], r[2]), xytext=(0, 14), textcoords="offset points", ha="center", fontsize=7.5, color="white", bbox=dict(boxstyle="round,pad=0.25", fc=red, ec=red), arrowprops=dict(arrowstyle="-", color=red, lw=0.8))
        else:
            ax.annotate(m["text"], (m["i"], r[3]), xytext=(0, -16), textcoords="offset points", ha="center", fontsize=7.5, color="white", bbox=dict(boxstyle="round,pad=0.25", fc=green, ec=green), arrowprops=dict(arrowstyle="-", color=green, lw=0.8))
    for t in res["tris"]:
        if t["i"] < a: continue
        r = rows[t["i"]]
        if t["side"] == "hi":
            ax.plot(t["i"], r[2] + (hi - lo) * 0.012, marker="v", color=red, ms=4, zorder=5); ax.text(t["i"], r[2] + (hi - lo) * 0.022, "sweep", color=red, fontsize=6, ha="center", va="bottom")
        else:
            ax.plot(t["i"], r[3] - (hi - lo) * 0.012, marker="^", color=green, ms=4, zorder=5); ax.text(t["i"], r[3] - (hi - lo) * 0.022, "sweep", color=green, fontsize=6, ha="center", va="top")
    close = rows[-1][4]
    ups = [o for o in res["levels"] if o.is_high and o.price > close and o.shown]
    dns = [o for o in res["levels"] if (not o.is_high) and o.price < close and o.shown]
    upl = min(ups, key=lambda o: o.price) if ups else None
    dnl = max(dns, key=lambda o: o.price) if dns else None
    up2 = min([o for o in ups if o.named and upl and o.price > upl.price], key=lambda o: o.price, default=None)
    dn2 = max([o for o in dns if o.named and dnl and o.price < dnl.price], key=lambda o: o.price, default=None)
    ago = "" if res["last_bar"] is None else f", {n - 1 - res['last_bar']} candles ago"
    panel = [("LIQ. ABOVE", "none on this chart" if not upl else f"{upl.title()}  {upl.price:,.2f}  (+{upl.price - close:,.2f})" + (f"  then {up2.title()} {up2.price:,.2f}" if up2 else ""), red),
             ("LIQ. BELOW", "none on this chart" if not dnl else f"{dnl.title()}  {dnl.price:,.2f}  ({dnl.price - close:,.2f})" + (f"  then {dn2.title()} {dn2.price:,.2f}" if dn2 else ""), green),
             ("LAST", res["last_sig"] + ago, "white")]
    y0 = 0.035
    for k, (lab, val, col) in enumerate(reversed(panel)):
        ax.text(0.70, y0 + k * 0.042, f"{lab:<12}", transform=ax.transAxes, fontsize=7.5, color="#b8bcc4", family="monospace", zorder=10, bbox=dict(fc="#14161a", ec="#14161a", pad=3))
        ax.text(0.765, y0 + k * 0.042, f"{val:<62}", transform=ax.transAxes, fontsize=8.5, color=col, family="monospace", zorder=10, bbox=dict(fc="#14161a", ec="#14161a", pad=3))
    ticks = [i for i in range(a, n) if dt.datetime.fromtimestamp(rows[i][0] / 1000, NY).minute == 0]
    ax.set_xticks(ticks); ax.set_xticklabels([dt.datetime.fromtimestamp(rows[i][0] / 1000, NY).strftime("%H:%M") for i in ticks], fontsize=8)
    ax.set_xlim(a - 2, n + 95); ax.set_ylim(ymin, ymax); ax.yaxis.tick_right(); ax.grid(alpha=0.15)
    ax.set_title(title, fontsize=10, loc="left")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = {sys.argv[k]: sys.argv[k + 1] for k in range(1, len(sys.argv) - 1) if sys.argv[k].startswith("--")}
    rows = cme_hours(json.load(open(args[0])))
    view = int(args[2]) if len(args) > 2 else 700
    res = run(rows, length=int(opt.get("--len", 10)), back_bars=int(opt.get("--back", 2)), swing_n=int(opt.get("--swings", 3)))
    f = lambda t: dt.datetime.fromtimestamp(t / 1000, NY).strftime("%a %H:%M")
    print(f"bars {len(rows)}  {f(rows[0][0])} -> {f(rows[-1][0])} NY   last close {rows[-1][4]}")
    print("ACTIVE LEVELS (drawn):")
    for o in sorted([o for o in res["levels"] if o.shown], key=lambda o: -o.price):
        print(f"   {'HIGH' if o.is_high else 'LOW ':4} {o.price:>10.2f}  {o.title():28} from {f(o.t0)}{'  [out, waiting]' if o.out else ''}")
    print("in memory, not drawn:", sum(1 for o in res["levels"] if not o.shown))
    print("TRACES (last taken, grey):")
    for tr in res["traces"]:
        print(f"   {tr['price']:>10.2f}  {tr['title']:28} {f(tr['t0'])} -> {f(tr['t1'])}  {'swept' if tr['verdict'] == 1 else 'broken'}")
    print("MARKS (last 14):")
    for m in res["marks"][-14:]:
        r = rows[m["i"]]
        print(f"   {f(m['t'])}  {m['text']:40} candle h {r[2]} l {r[3]} c {r[4]}")
    print("tiny triangles:", len(res["tris"]), "  in view:", sum(1 for t in res["tris"] if t["i"] >= len(rows) - view))
    print("LAST:", res["last_sig"], "" if res["last_bar"] is None else f"({len(rows) - 1 - res['last_bar']} candles ago)")
    render(rows, res, args[1], view, title=f"map (simulation of the logic)  {f(rows[max(0, len(rows) - view)][0])} -> {f(rows[-1][0])} New York, 1-minute")
    print("saved", args[1])


if __name__ == "__main__":
    main()
