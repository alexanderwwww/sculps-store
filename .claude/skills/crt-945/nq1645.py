#!/usr/bin/env python3
"""The daily NASDAQ 16:45 candle call (scheduled task). Read-only: Hyperliquid public candles of xyz:XYZ100.

    python3 .claude/skills/crt-945/nq1645.py [out.png] [--wait]

Range = the UTC-aligned 4h candle 08:00-12:00 UTC (10:00-14:00 Athens in winter). After it closes: which side was swept,
is price back inside. Setup only when exactly one side was swept and price is back inside: trade toward the other side,
stop beyond the sweep wick (3% of the range past it). --wait holds until the 16:45 Athens candle has closed. Never places an order.
"""
import json, sys, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
ATH, UTC = ZoneInfo("Europe/Athens"), dt.timezone.utc
COIN = "xyz:XYZ100"


def candles(iv, start_ms, end_ms):
    body = json.dumps({"type": "candleSnapshot", "req": {"coin": COIN, "interval": iv, "startTime": start_ms, "endTime": end_ms}}).encode()
    for attempt in range(7):
        try:
            req = urllib.request.Request("https://api.hyperliquid.xyz/info", data=body, headers={"Content-Type": "application/json"})
            return [(c["t"], float(c["o"]), float(c["h"]), float(c["l"]), float(c["c"])) for c in json.loads(urllib.request.urlopen(req, timeout=30).read())]
        except Exception:
            time.sleep(2 + attempt * 2)
    raise SystemExit("could not read candles")


def main():
    out = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
    now = dt.datetime.now(UTC)
    day = now.astimezone(ATH).date()
    r0 = dt.datetime.combine(day, dt.time(10, 0), ATH).astimezone(UTC)      # range opens 10:00 Athens
    r0 = r0.replace(hour=(r0.hour // 4) * 4)                                   # keep it on the UTC 4h grid
    r1 = r0 + dt.timedelta(hours=4)
    call_t = dt.datetime.combine(day, dt.time(16, 45), ATH).astimezone(UTC)
    if "--wait" in sys.argv:
        gap = (call_t - now).total_seconds() + 6
        if 0 < gap <= 300:
            time.sleep(gap); now = dt.datetime.now(UTC)
    ms = lambda d: int(d.timestamp() * 1000)
    B = candles("5m", ms(r0 - dt.timedelta(hours=2)), ms(now))
    rng = [b for b in B if ms(r0) <= b[0] < ms(r1)]
    after = [b for b in B if b[0] >= ms(r1)]
    f = lambda t: dt.datetime.fromtimestamp(t / 1000, ATH).strftime("%H:%M")
    res = {"asOf": now.astimezone(ATH).strftime("%H:%M Athens"), "rangeWindow": f"{r0.astimezone(ATH):%H:%M}-{r1.astimezone(ATH):%H:%M} Athens"}
    if len(rng) < 40 or not after:
        res.update(call=None, why=f"range candle not complete ({len(rng)} of 48 five-minute bars, {len(after)} after)"); print(json.dumps(res)); return
    H, L = max(b[2] for b in rng), min(b[3] for b in rng)
    hi_bar, lo_bar = max(after, key=lambda b: b[2]), min(after, key=lambda b: b[3])
    px = after[-1][4]
    swept_hi, swept_lo = hi_bar[2] > H, lo_bar[3] < L
    res.update(high=H, low=L, price=px, sweptHigh=swept_hi, sweptLow=swept_lo, sweepHighAt=f(hi_bar[0]) if swept_hi else None, sweepLowAt=f(lo_bar[0]) if swept_lo else None,
               extremeHigh=hi_bar[2], extremeLow=lo_bar[3], inside=L < px < H)
    stop = tgt = None
    if swept_hi == swept_lo:
        res.update(call=None, why="swept both sides" if swept_hi else "no sweep yet: price never left the range")
    elif not (L < px < H):
        res.update(call=None, why="swept one side but price is still outside the range")
    else:
        s = 1 if swept_lo else -1
        stop = (lo_bar[3] if s > 0 else hi_bar[2]) - s * 0.03 * (H - L); tgt = H if s > 0 else L
        if (tgt - px) * s <= 0:
            res.update(call=None, why="price is already at the target")
        else:
            res.update(call="long" if s > 0 else "short", stop=round(stop, 1), target=tgt, R=round(abs(tgt - px) / abs(px - stop), 2))
    print(json.dumps(res))
    if out:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
        fig, ax = plt.subplots(figsize=(9.6, 5.2), dpi=120)
        for i, (t, o, h, l, c) in enumerate(B):
            col = "#26a69a" if c >= o else "#ef5350"
            ax.plot([i, i], [l, h], color=col, lw=0.8, zorder=2)
            ax.add_patch(Rectangle((i - 0.33, min(o, c)), 0.66, max(abs(c - o), 0.01), color=col, zorder=3))
        i0 = next(i for i, b in enumerate(B) if b[0] >= ms(r0)); i1 = next(i for i, b in enumerate(B) if b[0] >= ms(r1))
        ax.axvspan(i0 - 0.5, i1 - 0.5, color="#7b61ff", alpha=0.08)
        ax.plot([i0, len(B) + 6], [H, H], color="#333", lw=1.1); ax.plot([i0, len(B) + 6], [L, L], color="#333", lw=1.1)
        ax.text(len(B) + 6.5, H, f"range high {H:,.0f}", va="center", fontsize=8.5); ax.text(len(B) + 6.5, L, f"range low {L:,.0f}", va="center", fontsize=8.5)
        if stop is not None and res.get("call"):
            ax.plot([i1, len(B) + 6], [stop, stop], color="#d64545", lw=1.2, ls="--"); ax.text(len(B) + 6.5, stop, f"stop {stop:,.0f}", va="center", fontsize=8.5, color="#d64545")
            ax.text(len(B) + 6.5, tgt, f"\n\ntarget", va="center", fontsize=8.5, color="#1f9d55")
        ticks = [i for i, b in enumerate(B) if dt.datetime.fromtimestamp(b[0] / 1000, ATH).minute == 0]
        ax.set_xticks(ticks); ax.set_xticklabels([f(B[i][0]) for i in ticks], fontsize=8)
        ax.set_xlim(-1, len(B) + 30); ax.yaxis.tick_right(); ax.grid(alpha=0.15)
        verdict = (res["call"].upper() + f"  stop {res['stop']:,.0f}  target {res['target']:,.0f}") if res.get("call") else "NO SETUP: " + res["why"]
        ax.set_title(f"Nasdaq (XYZ100) 5-minute, Athens time, {res['asOf']}   range {res['rangeWindow']}   {verdict}", fontsize=9, loc="left")
        fig.tight_layout(); fig.savefig(out); print("saved", out)


if __name__ == "__main__":
    main()
