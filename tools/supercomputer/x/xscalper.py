# X Scalper (tools/supercomputer/pine/x-scalper.pine) ported line for line to Python, and its BUY/SELL flips backtested with
# real Hyperliquid fees on 2 years of BTC/ETH/SOL (Binance 1m on disk) and the gold history we have (Kraken PF_XAUUSD, months only).
# Fills are cursor-style: a maker LIMIT at the signal bar's close that fills only if a later bar trades THROUGH it within 3 bars
# (no fill at a touch); target = maker, stop = taker + 0.02% slippage. It stays a VIEW unless both halves are positive after fees.
#   python3 x/xscalper.py      -> table + x/data/xscalper-report.json
import datetime as dt, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import marketdata as M
TAKER, MAKER, SLIP = 0.00045, 0.00015, 0.0002

def rma(xs, n):
    out = []; a = None; buf = []
    for x in xs:
        if a is None:
            buf.append(x)
            if len(buf) == n: a = sum(buf) / n
            out.append(a)
        else: a = (a * (n - 1) + x) / n; out.append(a)
    return out

def signals(bars, q=0.05, atrLen=14, mult=2.0, slAtr=1.5, rr=2.0):
    """The Pine script, bar by bar. Returns [(i, side, entry, stop, target)] on each Supertrend flip of the Kalman line."""
    cl = [b[4] for b in bars]
    tr = [bars[0][2] - bars[0][3]] + [max(b[2] - b[3], abs(b[2] - bars[i - 1][4]), abs(b[3] - bars[i - 1][4])) for i, b in enumerate(bars) if i]
    atr = rma(tr, atrLen)
    k_est = None; k_err = 1.0; up = dn = None; d = 1; kal_prev = None; out = []; win = []
    for i, c in enumerate(cl):
        win.append(c); win = win[-20:]
        if len(win) < 20: r = 1.0
        else: m = sum(win) / 20; v = sum((x - m) ** 2 for x in win) / 20; r = v if v else 1.0  # ta.variance: biased
        if k_est is None: k_est = c
        else:
            p = k_err + q * r; g = p / (p + r); k_est = k_est + g * (c - k_est); k_err = (1 - g) * p
        kal = k_est; a = atr[i]
        if a is None: kal_prev = kal; continue
        up0 = kal - mult * a; dn0 = kal + mult * a; up_prev, dn_prev = up, dn
        up = up0 if up is None else (max(up0, up) if kal_prev is not None and kal_prev > up else up0)
        dn = dn0 if dn is None else (min(dn0, dn) if kal_prev is not None and kal_prev < dn else dn0)
        pd = d
        if dn_prev is not None and kal > dn_prev: d = 1
        elif up_prev is not None and kal < up_prev: d = -1
        if d == 1 and pd == -1: sl = c - slAtr * a; out.append((i, 1, c, sl, c + rr * (c - sl)))
        if d == -1 and pd == 1: sl = c + slAtr * a; out.append((i, -1, c, sl, c - rr * (sl - c)))
        kal_prev = kal
    return out

def simulate(bars, sig, wait=3, max_hold=200):
    """Net R per trade: maker limit at the close, fill only THROUGH it within `wait` bars; one trade at a time."""
    T = []; busy = -1
    for i, s, e, sl, tp in sig:
        if i <= busy: continue
        f = None
        for j in range(i + 1, min(len(bars), i + 1 + wait)):
            if (bars[j][3] < e) if s > 0 else (bars[j][2] > e): f = j; break
        if f is None: continue
        d = abs(e - sl); res = None
        for k in range(f, min(len(bars), f + max_hold)):
            b = bars[k]
            if (b[3] <= sl) if s > 0 else (b[2] >= sl): res = (sl, TAKER + SLIP, k); break
            if (b[2] > tp) if s > 0 else (b[3] < tp): res = (tp, MAKER, k); break
        if res is None: k = min(len(bars) - 1, f + max_hold - 1); res = (bars[k][4], TAKER + SLIP, k)
        x, fee, k = res
        R = ((x - e) * s - e * MAKER - x * fee) / d
        T.append((bars[i][0], R)); busy = k
    return T

def grade(T):
    if not T: return dict(n=0)
    m = len(T) // 2; h1 = sum(r for _, r in T[:m]); h2 = sum(r for _, r in T[m:])
    return dict(n=len(T), win=round(sum(r > 0 for _, r in T) / len(T), 3), avgR=round(sum(r for _, r in T) / len(T), 3),
                first_half_R=round(h1, 1), second_half_R=round(h2, 1), survives=bool(h1 > 0 and h2 > 0))

if __name__ == "__main__":
    rep = {}
    sets = {c: M.hist1m(c) for c in ("BTC", "ETH", "SOL")}
    g = os.path.join(M.HIST, "kr_PF_XAUUSD_1m_2026-11-24.json")
    if os.path.exists(g): sets["GOLD"] = [tuple(b) for b in json.load(open(g))]
    for c, m1 in sets.items():
        for tf in (5, 15, 30):
            B = M.agg(m1, tf); r = grade(simulate(B, signals(B)))
            r["from"] = str(dt.date.fromtimestamp(B[0][0] / 1000)); r["to"] = str(dt.date.fromtimestamp(B[-1][0] / 1000)); r["bars"] = len(B)
            rep[f"{c} {tf}m"] = r; print(f"{c:5} {tf:>2}m", json.dumps(r), flush=True)
    rep["verdict"] = "VIEW only" if not any(v.get("survives") for v in rep.values() if isinstance(v, dict)) else "some rows survive both halves: learn loop may paper them"
    json.dump(rep, open(os.path.join(M.DATA, "xscalper-report.json"), "w"), indent=1); print(rep["verdict"])
