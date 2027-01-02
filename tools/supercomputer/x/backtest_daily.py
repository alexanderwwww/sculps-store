# The daily-trend re-test (council verdict, 24 Nov 2026): side = daily close vs its 20-day average, flip on the cross.
# Re-run with what the quant left out: Hyperliquid's real hourly FUNDING, leverage 1x and 2x, real fees (Alex's own tier read
# live: taker 0.045%, maker 0.015%) + 0.02% slippage on every taker fill, 2 years, reported YEAR BY YEAR.
# Two versions:
#   pure   enter/exit at the daily close (taker), notional = lev x equity at each flip, held until the next flip.
#   x      what X actually trades: on a flip the old side closes at the daily close (taker); the new side enters on a 15m
#          pullback (bar dips to the 15m EMA20 and closes back on the trend side) inside Alex's windows, as a maker LIMIT at that
#          bar's close that fills only if a later bar trades THROUGH it within 90 min (no fill at a touch, missed = wait for the
#          next pullback); stop 2 x daily ATR14 and target on the order; size = 1.5% risk (half in 15:00-19:00), max 3x.
#   python3 x/backtest_daily.py            -> prints the tables and writes x/data/daily-trend-report.json
import datetime as dt, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
import marketdata as M
import schedule
TAKER, MAKER, SLIP = 0.00045, 0.00015, 0.0002
COINS = ["BTC", "ETH", "SOL"]
H = 3_600_000

def year(t): return dt.datetime.utcfromtimestamp(t / 1000).year

def fund_cost(qty, t0, t1, F, hp):
    """Funding paid by a position of signed qty between t0 and t1 (ms): sum(rate x qty x price) over the hourly prints."""
    if not F: return 0.0
    c = 0.0; h = t0 - t0 % H + H
    while h <= t1:
        r = F.get(h)
        if r: c += r * qty * hp.get(h, hp.get(h - H, 0.0))
        h += H
    return c

def pure(D, F, hp, lev):
    cl = [b[4] for b in D]; ma = M.sma(cl, 20); eq = 1.0; qty = 0.0; ent = 0.0; t_in = None; curve = []; flips = 0; fsum = 0.0
    for i, b in enumerate(D):
        tclose = b[0] + M.DAY
        if qty:  # mark to market + funding over this day
            fc = fund_cost(qty, b[0], tclose, F, hp); fsum += fc
            eq_live = eq + qty * (b[4] - ent) - fc; eq, ent = eq_live, b[4]  # settle daily (same P&L, simpler bookkeeping)
        curve.append((tclose, eq))
        if ma[i] is None: continue
        side = 1 if b[4] > ma[i] else -1
        if qty == 0 or (side > 0) != (qty > 0):
            if qty: eq -= abs(qty) * b[4] * (TAKER + SLIP)
            qty = side * lev * eq / b[4]; ent = b[4]; eq -= abs(qty) * b[4] * (TAKER + SLIP); flips += 1
            curve[-1] = (tclose, eq)
    return curve, flips, fsum

def in_window(t):
    w = schedule.now(dt.datetime.fromtimestamp(t / 1000, schedule.TZ)); return w["size"] if w["on"] else 0.0

def xversion(D, B15, F, hp, risk=0.015, maxx=3.0, k_stop=2.0, tgt_r=5.0, wait_bars=6):
    cl = [b[4] for b in D]; ma = M.sma(cl, 20); at = M.atr(D, 14)
    side_by_day = {}
    for i, b in enumerate(D):
        if ma[i] is not None and at[i] is not None: side_by_day[b[0] + M.DAY] = (1 if b[4] > ma[i] else -1, at[i])
    e15 = M.ema([b[4] for b in B15], 20)
    eq = 1.0; pos = None; side = 0; atrv = None; order = None; trades = []; curve = []; day_next = None
    days = sorted(side_by_day); di = 0
    for j, b in enumerate(B15):
        t = b[0]
        while di < len(days) and days[di] <= t:  # a daily close happened: new side?
            s, atrv = side_by_day[days[di]]
            if s != side:
                if pos:  # flip: close at that close (taker)
                    px = D_close[days[di]]; fc = fund_cost(pos["q"], pos["ft"], days[di], F, hp)
                    pnl = pos["q"] * (px - pos["e"]) - abs(pos["q"]) * px * (TAKER + SLIP) - fc; eq += pnl
                    trades.append(dict(t=days[di], kind="flip", R=pnl / pos["risk"], pnl=pnl, fund=fc)); pos = None
                order = None; side = s
            di += 1
        if not side: continue
        if pos:  # stop first, then target, on this 15m bar
            hit = None
            if (b[3] <= pos["sl"]) if pos["q"] > 0 else (b[2] >= pos["sl"]): hit = ("stop", pos["sl"], TAKER + SLIP)
            elif (b[2] > pos["tp"]) if pos["q"] > 0 else (b[3] < pos["tp"]): hit = ("target", pos["tp"], MAKER)
            if hit:
                fc = fund_cost(pos["q"], pos["ft"], t + 15 * M.MIN, F, hp)
                pnl = pos["q"] * (hit[1] - pos["e"]) - abs(pos["q"]) * hit[1] * hit[2] - fc; eq += pnl
                trades.append(dict(t=t, kind=hit[0], R=pnl / pos["risk"], pnl=pnl, fund=fc)); pos = None
            elif t % H == 0:
                fc = fund_cost(pos["q"], pos["ft"], t, F, hp); eq -= fc; pos["ft"] = t; pos["fund"] += fc
        if order and not pos:
            if j - order["j"] > wait_bars: order = None
            elif (b[3] < order["px"]) if side > 0 else (b[2] > order["px"]):
                px = order["px"]; d = k_stop * atrv; f = order["f"]
                q = min(risk * f * eq / d, maxx * eq / px) * side
                eq -= abs(q) * px * MAKER
                pos = dict(q=q, e=px, sl=px - side * d, tp=px + side * tgt_r * d, risk=abs(q) * d, ft=t, fund=0.0); order = None
        if not pos and not order and j and e15[j - 1] is not None:
            f = in_window(t + 15 * M.MIN)
            if f and ((b[3] <= e15[j] and b[4] > e15[j]) if side > 0 else (b[2] >= e15[j] and b[4] < e15[j])):
                order = dict(px=b[4], j=j, f=f)
        if t % M.DAY == 0:
            curve.append((t, eq + (pos["q"] * (b[1] - pos["e"]) if pos else 0)))
    return curve, trades

def yearly(curve):
    out = {}; prev = curve[0][1]
    for y in sorted({year(t) for t, _ in curve}):
        pts = [e for t, e in curve if year(t) == y]
        out[y] = round((pts[-1] / prev - 1) * 100, 1); prev = pts[-1]
    return out

def maxdd(curve):
    pk = -1e18; dd = 0
    for _, e in curve: pk = max(pk, e); dd = max(dd, 1 - e / pk)
    return round(dd * 100, 1)

def halves(curve):
    m = len(curve) // 2; return round((curve[m][1] / curve[0][1] - 1) * 100, 1), round((curve[-1][1] / curve[m][1] - 1) * 100, 1)

if __name__ == "__main__":
    rep = {"fees": dict(taker=TAKER, maker=MAKER, slip=SLIP), "coins": {}}
    for c in COINS:
        m1 = M.hist1m(c); D = M.agg(m1, 1440); B15 = M.agg(m1, 15); hp = {b[0]: b[4] for b in M.agg(m1, 60)}
        D_close = {b[0] + M.DAY: b[4] for b in D}
        F = {t - t % H: r for t, r in M.funding(c, D[0][0])}; r = rep["coins"][c] = {"from": str(dt.date.fromtimestamp(D[0][0] / 1000)), "to": str(dt.date.fromtimestamp(D[-1][0] / 1000))}
        for lev in (1, 2):
            cv, n, fs = pure(D, F, hp, lev)
            nf_cv, _, _ = pure(D, {}, hp, lev)
            r[f"pure_{lev}x"] = dict(total=round((cv[-1][1] - 1) * 100, 1), no_funding_total=round((nf_cv[-1][1] - 1) * 100, 1), years=yearly(cv), halves=halves(cv), maxdd=maxdd(cv), flips=n, funding_paid_pct=round(fs * 100, 1))
        for tr in (3.0, 5.0, 10.0):
            cv, T = xversion(D, B15, F, hp, tgt_r=tr)
            r[f"x_{tr:g}R"] = dict(total=round((cv[-1][1] - 1) * 100, 1), years=yearly(cv), halves=halves(cv), maxdd=maxdd(cv), trades=len(T),
                                  avgR=round(sum(x["R"] for x in T) / max(1, len(T)), 3), win=round(sum(x["R"] > 0 for x in T) / max(1, len(T)), 2),
                                  kinds={k: sum(x["kind"] == k for x in T) for k in ("flip", "stop", "target")})
        print(c, json.dumps(r), flush=True)
    json.dump(rep, open(os.path.join(M.DATA, "daily-trend-report.json"), "w"), indent=1)
