# Scalping rule families, each a testable translation of what good scalpers say they do (sources and results: .claude/skills/hlscalp/SKILL.md). Every family returns
# signals in one shape so the SAME backtest simulator and the SAME live engine run all of them:
#   dict(t=signal time ms (bar close), side, e=limit price, stop, tgt, late=bool, wait_min=how long the limit may rest,
#        away=cancel if price runs this far first (None = never), hold_min=max minutes in the trade)
# Families:
#   bnr        break of the N-bar range + retest that holds (Alex's rule, reborn check 2), post-only at the retest close
#   vwap_ema   VWAP + EMA9 pullback: price above the day's VWAP, EMA9 > EMA21, a candle dips to EMA9 and closes back above it
#   orb_retest NY opening range (16:30-16:45 Athens): a close beyond it, then a retest of the edge that holds; target 2R/3R (the reel)
#   orb5_dir   Zarattini/Aziz 5m ORB: first 5m bar after 16:30 Athens sets the direction; stop at its other end; 10R or window end
#   sweep      liquidity sweep: a wick takes the prior N-bar low/high and the candle closes back inside, with the trend
#   vwap_limit the measured whale habit: a resting maker bid at the day's VWAP while price trades above it with the trend
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules
MIN = 60_000

def ema(xs, n):
    a = 2 / (n + 1); out = []; e = None
    for x in xs: e = x if e is None else e + a * (x - e); out.append(e)
    return out

def day_key(t, anchor):
    """Session id for VWAP: 'utc' = UTC day; 'ny' = the New York cash session, anchored at 16:30 Athens."""
    if anchor == "utc": return t // 86_400_000
    d = dt.datetime.fromtimestamp(t / 1000, rules.schedule.TZ)
    return (d - dt.timedelta(hours=16, minutes=30)).date()

def vwap(K, anchor):
    out = []; key = None; pv = vv = 0.0
    for b in K:
        k = day_key(b[0], anchor)
        if k != key: key = k; pv = vv = 0.0
        tp = (b[2] + b[3] + b[4]) / 3; v = max(b[5], 1e-9); pv += tp * v; vv += v; out.append(pv / vv)
    return out

def _stop_tgt(side, e, raw_stop, P):
    s = 1 if side == "long" else -1
    stop = raw_stop
    if abs(e - stop) / e < P["min_stop"]: stop = e - s * P["min_stop"] * e
    return stop, e + s * P["tgt_r"] * abs(e - stop)

def bnr(K, P, ctx):
    out = []
    for sg in rules.scan_all(K, P): sg.update(wait_min=P["alo_secs"] / 60, away=P["alo_away"], hold_min=P["max_hold_min"]); out.append(sg)
    return out

def vwap_ema(K, P, ctx):
    c = [b[4] for b in K]; e9 = ema(c, 9); e21 = ema(c, 21); vw = vwap(K, ctx["anchor"]); out = []
    for i in range(30, len(K)):
        b = K[i]
        for side, s in (("long", 1), ("short", -1)):
            if not ((b[4] - vw[i]) * s > 0 and (e9[i] - e21[i]) * s > 0): continue
            touch = (b[3] <= e9[i]) if s > 0 else (b[2] >= e9[i]); hold = ((b[4] > e9[i] and b[4] > b[1]) if s > 0 else (b[4] < e9[i] and b[4] < b[1]))
            if not (touch and hold): continue
            raw = (b[3] if s > 0 else b[2]) * (1 - s * 0.0005)
            stop, tgt = _stop_tgt(side, b[4], raw, P)
            out.append(dict(t=b[0] + P["tf"] * MIN, side=side, e=b[4], stop=stop, tgt=tgt, late=False, edge=e9[i], hi=b[2], lo=b[3],
                            wait_min=P["alo_secs"] / 60, away=P["alo_away"], hold_min=P["max_hold_min"]))
    return out

def _ny_open_bars(K, tf):
    """Group bars by NY session date; yields (date, index of the 16:30 Athens bar)."""
    for i, b in enumerate(K):
        d = dt.datetime.fromtimestamp(b[0] / 1000, rules.schedule.TZ)
        if d.hour == 16 and d.minute == 30 and d.weekday() < 5: yield d.date(), i

def orb_retest(K, P, ctx):
    out = []; n_or = 15 // P["tf"] if P["tf"] <= 15 else 1
    for day, i in _ny_open_bars(K, P["tf"]):
        if i + n_or >= len(K): continue
        W = K[i:i + n_or]; hi = max(b[2] for b in W); lo = min(b[3] for b in W); brk = None
        for k in range(i + n_or, min(len(K), i + 120 // P["tf"])):  # until 18:30 Athens
            b = K[k]
            if brk is None:
                if b[4] > hi: brk = 1
                elif b[4] < lo: brk = -1
                continue
            edge = hi if brk > 0 else lo
            if (brk > 0 and b[4] < lo) or (brk < 0 and b[4] > hi): break
            touch = (b[3] <= edge * (1 + P["retest_tol"])) if brk > 0 else (b[2] >= edge * (1 - P["retest_tol"]))
            hold = (b[4] > edge and b[4] > b[1]) if brk > 0 else (b[4] < edge and b[4] < b[1])
            if touch and hold:
                side = "long" if brk > 0 else "short"
                stop, tgt = _stop_tgt(side, b[4], edge - brk * 0.5 * (hi - lo), P)
                out.append(dict(t=b[0] + P["tf"] * MIN, side=side, e=b[4], stop=stop, tgt=tgt, edge=edge, hi=hi, lo=lo,
                                late=abs(b[4] - edge) > 0.5 * abs(tgt - edge), wait_min=P["alo_secs"] / 60, away=P["alo_away"], hold_min=P["max_hold_min"]))
                break
    return [o for o in out if not o["late"]]

def orb5_dir(K, P, ctx):
    out = []
    for day, i in _ny_open_bars(K, 5):
        b = K[i]
        if b[4] == b[1]: continue
        side = "long" if b[4] > b[1] else "short"; s = 1 if side == "long" else -1
        e = b[4]; stop = b[3] if s > 0 else b[2]
        if abs(e - stop) / e < P["min_stop"]: stop = e - s * P["min_stop"] * e
        out.append(dict(t=b[0] + 5 * MIN, side=side, e=e, stop=stop, tgt=e + s * P["tgt_r"] * abs(e - stop), late=False, edge=e, hi=b[2], lo=b[3],
                        wait_min=P["alo_secs"] / 60, away=P["alo_away"], hold_min=115))  # flat at 18:30 Athens (the window's end)
    return out

def sweep(K, P, ctx):
    out = []; N = P["range_bars"]; H, L = rules._rolling(K, N)
    for i in range(N, len(K)):
        b = K[i]
        for side, s in (("long", 1), ("short", -1)):
            lvl = L[i] if s > 0 else H[i]
            took = (b[3] < lvl and b[4] > lvl and b[4] > b[1]) if s > 0 else (b[2] > lvl and b[4] < lvl and b[4] < b[1])
            if not took: continue
            raw = (b[3] if s > 0 else b[2]) * (1 - s * 0.0005)
            stop, tgt = _stop_tgt(side, b[4], raw, P)
            out.append(dict(t=b[0] + P["tf"] * MIN, side=side, e=b[4], stop=stop, tgt=tgt, late=False, edge=lvl, hi=b[2], lo=b[3],
                            wait_min=P["alo_secs"] / 60, away=P["alo_away"], hold_min=P["max_hold_min"]))
    return out

def vwap_limit(K, P, ctx):
    vw = vwap(K, ctx["anchor"]); out = []; last = -10 ** 18
    for i in range(30, len(K)):
        b = K[i]
        if b[0] - last < 60 * MIN: continue
        for side, s in (("long", 1), ("short", -1)):
            if (b[4] - vw[i]) / vw[i] * s < P["band"]: continue  # price must sit at least `band` above (below) VWAP
            e = vw[i]; stop = e * (1 - s * P["min_stop"])
            out.append(dict(t=b[0] + P["tf"] * MIN, side=side, e=e, stop=stop, tgt=e + s * P["tgt_r"] * abs(e - stop), late=False, edge=e,
                            hi=b[2], lo=b[3], wait_min=P["wait_min"], away=None, hold_min=P["max_hold_min"]))
            last = b[0]
    return out

def whale_fade(K, P, ctx):
    """What the profitable short-term proven wallets actually did (whales.py, 30 days, 24 Nov 2026): ~87% maker entries, ~80% maker
    exits, entry a median 0.29% on the cheap side of the day's VWAP, 65% of entries AGAINST the 1h+4h trend, median hold ~12 min,
    74% winners. Rule: below VWAP rest a bid `band` under VWAP; above it rest an ask `band` over; target = VWAP (maker), stop at
    `stop_k` x the target distance beyond the entry; the order rests 15 min; out after 30 min."""
    vw = vwap(K, ctx["anchor"]); out = []; last = -10 ** 18
    for i in range(30, len(K)):
        b = K[i]
        if b[0] - last < 15 * MIN: continue
        v = vw[i]; s = 1 if b[4] < v else -1; side = "long" if s > 0 else "short"
        e = min(b[4], v * (1 - P["band"])) if s > 0 else max(b[4], v * (1 + P["band"]))
        dist = abs(v - e)
        if dist / e < P["band"] * 0.99: continue
        out.append(dict(t=b[0] + P["tf"] * MIN, side=side, e=e, stop=e - s * P["stop_k"] * dist, tgt=v, late=False, edge=v, hi=b[2], lo=b[3],
                        wait_min=15, away=None, hold_min=30))
        last = b[0]
    return out

def dip(K, P, ctx):
    """The 24/7 leveraged dip scalp (Alex, 24 Nov 2026: "the same rules on Hyperliquid ... you can scalp ... with leverage").
    Momentum with us: EMA9 beyond EMA21 and EMA21 still sloping our way (3 bars). A VALID dip, two definitions:
      ema : the bar's wick reaches the EMA20 and it closes back beyond it, a candle in our direction (the dip held);
      pull: the last 3 bars pulled back >= dip_atr x ATR14 from the prior dip_bars high (low for shorts) without closing
            beyond the EMA50 (structure intact), and this bar closes beyond the previous bar's high (momentum resuming).
    Stop: beyond the dip's extreme + 0.05% (at least min_stop, at most max_stop); target tgt_r x the stop. The 1h+4h trend
    (reborn check 1), the 3x-cost floor, the late check and the size are applied by the caller (backtest and live alike)."""
    c = [b[4] for b in K]; e9 = ema(c, 9); e21 = ema(c, 21); e20 = ema(c, 20); e50 = ema(c, 50)
    tr = [max(b[2] - b[3], abs(b[2] - K[i - 1][4]), abs(b[3] - K[i - 1][4])) if i else b[2] - b[3] for i, b in enumerate(K)]
    at = [None] * len(K); acc = 0.0
    for i, x in enumerate(tr):
        acc += x
        if i >= 14: acc -= tr[i - 14]
        if i >= 13: at[i] = acc / 14
    N = P.get("dip_bars", 12); H, L = rules._rolling(K, N) if P["dip"] == "pull" else (None, None); out = []
    for i in range(max(60, N + 4), len(K)):
        b = K[i]
        for side, s in (("long", 1), ("short", -1)):
            if not ((e9[i] - e21[i]) * s > 0 and (e21[i] - e21[i - 3]) * s > 0): continue
            if P["dip"] == "ema":
                touch = (b[3] <= e20[i]) if s > 0 else (b[2] >= e20[i])
                if not (touch and (b[4] - e20[i]) * s > 0 and (b[4] - b[1]) * s > 0): continue
                x = b[3] if s > 0 else b[2]
            else:
                w = K[i - 2:i + 1]; x = min(q[3] for q in w) if s > 0 else max(q[2] for q in w)
                ref = H[i - 2] if s > 0 else L[i - 2]
                if ref is None or at[i] is None or (ref - x) * s < P.get("dip_atr", 1.0) * at[i]: continue
                if any((q[4] - e50[i]) * s < 0 for q in w): continue
                if not ((b[4] - (K[i - 1][2] if s > 0 else K[i - 1][3])) * s > 0 and (b[4] - b[1]) * s > 0): continue
            e = b[4]; stop = x * (1 - s * 0.0005)
            if abs(e - stop) / e < P["min_stop"]: stop = e - s * P["min_stop"] * e
            if abs(e - stop) / e > P.get("max_stop", 0.012): continue
            out.append(dict(t=b[0] + P["tf"] * MIN, side=side, e=e, stop=stop, tgt=e + s * P["tgt_r"] * abs(e - stop), late=False, edge=x,
                            hi=b[2], lo=b[3], wait_min=P.get("alo_secs", 90) / 60, away=P.get("alo_away", 0.001), hold_min=P["max_hold_min"]))
    return out

FAMILIES = dict(bnr=bnr, vwap_ema=vwap_ema, orb_retest=orb_retest, orb5_dir=orb5_dir, sweep=sweep, vwap_limit=vwap_limit, whale_fade=whale_fade, dip=dip)

def grid(over=None):
    """The variants tested per family (kept small: every extra variant is one more chance of a lucky fit)."""
    o = over or {}; D = dict(rules.DEFAULT, **o); G = []
    def add(fam, **kw): G.append(dict(D, family=fam, **kw))
    for tk in ("1h4h", "4h1d"):
        for tr in (1.0, 1.5, 2.0):
            add("bnr", tf=5, range_bars=48, stop_mode="wide", tgt_r=tr, trend=tk)
            add("bnr", tf=15, range_bars=48, stop_mode="wide", tgt_r=tr, trend=tk)
            add("vwap_ema", tf=5, tgt_r=tr, trend=tk); add("vwap_ema", tf=15, tgt_r=tr, trend=tk)
            add("sweep", tf=5, range_bars=24, tgt_r=tr, trend=tk); add("sweep", tf=15, range_bars=16, tgt_r=tr, trend=tk)
        for tr in (2.0, 3.0): add("orb_retest", tf=5, tgt_r=tr, trend=tk); add("orb_retest", tf=1, tgt_r=tr, trend=tk)
        add("orb5_dir", tf=5, tgt_r=10.0, trend=tk); add("orb5_dir", tf=5, tgt_r=10.0, trend="none") if tk == "1h4h" else None
        for band in (0.002, 0.004):
            for tr in (1.0, 2.0): add("vwap_limit", tf=15, band=band, tgt_r=tr, wait_min=30, trend=tk)
        for band in (0.003, 0.006):
            for k in (1.0, 2.0): add("whale_fade", tf=5, band=band, stop_k=k, tgt_r=1 / k, trend=tk)
    for band in (0.003, 0.006):  # the wallets' own habit ignores the trend: measured, reported, never live (reborn check 1)
        for k in (1.0, 2.0): add("whale_fade", tf=5, band=band, stop_k=k, tgt_r=1 / k, trend="none")
    return G

def tag(P):
    x = P["family"] + f" {P['tf']}m {P['tgt_r']}R {P['trend']}"
    if P["family"] in ("bnr", "sweep"): x += f" r{P['range_bars']}"
    if P["family"] in ("vwap_limit", "whale_fade"): x += f" band{P['band']:.1%}"
    if P["family"] == "whale_fade": x += f" stop{P['stop_k']:g}x"
    return x

def dip_gate(side, e, stop, tgt, px, maker, taker, slip, min_stop, cost_x=3.0):
    """The checks made at the moment the dip scalp is placed (after the WHY wait), the same in the backtest and live.
    px = the price now. Returns (ok, why). Round trip = maker entry + taker exit + slippage (the worst case, a stop)."""
    s = 1 if side in ("long", 1) else -1
    if (px - stop) * s <= 0: return False, f"price {px:.6g} is already through the stop {stop:.6g}"
    if (px - e) * s > 0.5 * (tgt - e) * s: return False, f"late: price {px:.6g} ran more than half way to the target {tgt:.6g} (reborn check 3)"
    if abs(px - stop) / px < 0.6 * min_stop: return False, f"stop {abs(px - stop) / px:.3%} away: too close"
    rt = maker + taker + slip; mv = abs(tgt - px) / px
    if mv < cost_x * rt: return False, f"target move {mv:.3%} < {cost_x:g}x the {rt:.3%} round trip"
    return True, f"target move {mv:.3%} = {mv / rt:.1f}x the {rt:.3%} round trip"
