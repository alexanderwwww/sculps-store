# The YouTube day-trading canon on Hyperliquid perps (28 Nov 2026). Read-only: cached Binance USDT-M 1m BTC/ETH/SOL in hlscalp/data,
# no network, no keys, no orders. Same model as backtest.py: rules.py fill math (post-only fills only when a later 1m bar trades
# THROUGH the price, cancelled if it runs 0.10% away), maker TP, taker stop/time exit + 0.02% slip, trend check (reborn 1),
# not-late (reborn 3), calc.plan gates (net R at target >= 0.5, fees <= 20% of target), one position at a time across BTC>ETH>SOL.
# Fees fixed at Hyperliquid base tier: maker 0.015%, taker 0.045%. IS = first 2/3 of the span, OOS = last 1/3; variant chosen on IS.
#   python3 chartcanon.py            -> chartcanon-results.json + printed report
# The 1m walks are numpy versions of rules.alo_fill / rules.walk1m; check_equivalence() asserts they give the same answers.
import datetime as dt, glob, json, os, sys, time, statistics as stt
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rules, calc, readers, strats
MIN = 60_000; DAY = 86_400_000; TZ = rules.schedule.TZ
FEE = dict(maker=0.00015, taker=0.00045); SLIP = 0.0002
COINS = ("BTC", "ETH", "SOL"); SZD = dict(BTC=5, ETH=4, SOL=2); MAXLEV = dict(BTC=40, ETH=25, SOL=20)
HOLD = {5: 120, 15: 360, 60: 1440, 240: 5760}; MAXSTOP = {5: 0.012, 15: 0.02, 60: 0.04, 240: 0.08}
TREND = {5: "1h4h", 15: "1h4h", 60: "4h1d", 240: "4h1d"}

# ---------------- data ----------------
def load(coin):
    fs = sorted(glob.glob(os.path.join(HERE, "data", f"bv_{coin}USDT_1m_*.json")))
    a = np.concatenate([np.asarray(json.load(open(f)), dtype=np.float64) for f in fs])
    _, ix = np.unique(a[:, 0], return_index=True); a = a[ix]
    return dict(t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], v=a[:, 5])

def agg(B, n, strict=True):
    g = B["t"] - B["t"] % (n * MIN); st = np.flatnonzero(np.r_[True, g[1:] != g[:-1]]); cnt = np.diff(np.r_[st, len(g)])
    K = dict(t=g[st], o=B["o"][st], h=np.maximum.reduceat(B["h"], st), l=np.minimum.reduceat(B["l"], st),
             c=B["c"][np.r_[st[1:], len(g)] - 1], v=np.add.reduceat(B["v"], st))
    if strict:
        k = cnt == n; K = {x: y[k] for x, y in K.items()}
    return K

class Trend:  # == rules.Trend: last closed 20 bars of two higher frames, last close > avg -> long ok, else short ok
    def __init__(s, B, kind):
        s.f = []
        for m in {"1h4h": (60, 240), "4h1d": (240, 1440), "1d": (1440,)}[kind]:
            K = agg(B, m, strict=False); c = K["c"]; cs = np.cumsum(np.r_[0, c]); avg = np.full(len(c), np.nan)
            avg[19:] = (cs[20:] - cs[:-20]) / 20
            s.f.append((K["t"] + m * MIN, c > avg, np.arange(len(c)) >= 19))
    def ok(s, t, side):
        for ends, up, valid in s.f:
            j = np.searchsorted(ends, t, "right") - 1
            if j < 0 or not valid[j] or bool(up[j]) != (side > 0): return False
        return True

# ---------------- numpy rules.alo_fill / rules.walk1m ----------------
def alo_fill(B, i, side, px, nbars, away):
    e = min(len(B["t"]), i + nbars)
    if i >= e: return False, None
    o, h, l = B["o"][i:e], B["h"][i:e], B["l"][i:e]
    if side > 0: co, cf, ca = o > px * (1 + away), l < px, h > px * (1 + away)
    else: co, cf, ca = o < px * (1 - away), h > px, l < px * (1 - away)
    any_ = co | cf | ca; k = int(np.argmax(any_))
    if not any_[k]: return False, None
    return (False, i + k) if co[k] else ((True, i + k) if cf[k] else (False, i + k))

def walk(B, j, side, stop, tgt, maxbars):
    N = len(B["t"])
    if (B["l"][j] <= stop) if side > 0 else (B["h"][j] >= stop): return stop, j, "stop"
    end = min(N - 1, j + maxbars); a = j + 1; step = 512
    while a <= end:
        b = min(end + 1, a + step); h, l = B["h"][a:b], B["l"][a:b]
        sh = (l <= stop) if side > 0 else (h >= stop); th = (h > tgt) if side > 0 else (l < tgt); x = sh | th
        if x.any():
            k = int(np.argmax(x)); kk = a + k
            if sh[k]:
                o = B["o"][kk]; return ((o if o <= stop else stop) if side > 0 else (o if o >= stop else stop)), kk, "stop"
            return tgt, kk, "target"
        a = b; step *= 4
    return B["c"][end], end, "time"

def check_equivalence(B, n=3000, seed=7):
    rs = np.random.default_rng(seed); m1 = [tuple(x) for x in zip(B["t"][:400000].tolist(), B["o"][:400000].tolist(), B["h"][:400000].tolist(), B["l"][:400000].tolist(), B["c"][:400000].tolist(), B["v"][:400000].tolist())]
    for _ in range(n):
        i = int(rs.integers(100, 390000)); s = 1 if rs.random() < .5 else -1; px = B["c"][i - 1] * (1 - s * rs.random() * 0.002)
        assert alo_fill(B, i, s, px, 3, 0.001) == rules.alo_fill(m1, i, "long" if s > 0 else "short", px, 3, 0.001)
        d = px * (0.002 + rs.random() * 0.01); st, tg = px - s * d, px + s * 2 * d
        a = walk(B, i, s, st, tg, 2000); b = rules.walk1m(m1, i, "long" if s > 0 else "short", st, tg, 2000)
        assert a[1:] == b[1:] and abs(a[0] - b[0]) < 1e-9, (a, b)
    return n

# ---------------- indicators ----------------
def atr(K, n=14):
    c = K["c"]; pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(K["h"] - K["l"], np.maximum(abs(K["h"] - pc), abs(K["l"] - pc))); out = np.full(len(c), np.nan); cs = np.cumsum(np.r_[0, tr])
    out[n - 1:] = (cs[n:] - cs[:-n]) / n; return out

def rsi(c, n=14):
    d = np.diff(c, prepend=c[0]); up = np.maximum(d, 0); dn = np.maximum(-d, 0); out = np.full(len(c), np.nan)
    au = up[1:n + 1].mean(); ad = dn[1:n + 1].mean()
    for i in range(n + 1, len(c)):
        au = (au * (n - 1) + up[i]) / n; ad = (ad * (n - 1) + dn[i]) / n; out[i] = 100 - 100 / (1 + au / ad) if ad > 0 else 100
    return out

def vwap_utc(K):
    tp = (K["h"] + K["l"] + K["c"]) / 3; v = np.maximum(K["v"], 1e-9); d = K["t"] // DAY
    st = np.flatnonzero(np.r_[True, d[1:] != d[:-1]]); gid = np.cumsum(np.r_[True, d[1:] != d[:-1]]) - 1
    pv = np.cumsum(tp * v); vv = np.cumsum(v); base_pv = np.r_[0, pv][st]; base_vv = np.r_[0, vv][st]
    nth = np.arange(len(d)) - st[gid]
    return (pv - base_pv[gid]) / (vv - base_vv[gid]), nth

def pivots(x, L, R, kind):
    """bar p is a pivot (strict extreme of p-L..p+R); known at bar p+R."""
    from numpy.lib.stride_tricks import sliding_window_view as sw
    w = sw(x, L + R + 1); mid = w[:, L]
    ok = (mid == (w.max(1) if kind == "hi" else w.min(1))) & ((w == mid[:, None]).sum(1) == 1)
    return np.flatnonzero(ok) + L

# ---------------- the 8 families (signal = dict t, side, e, stop, edge, rest, wait) ----------------
B5 = 0.0005
def S(t, side, e, stop, edge=None, rest=False, wait=2): return dict(t=int(t), side=side, e=float(e), stop=float(stop), edge=edge, rest=rest, wait=wait)

def f_vwap(K, tf, mode=None):
    vw, nth = vwap_utc(K); c, o, h, l, t = K["c"], K["o"], K["h"], K["l"], K["t"]; out = []
    for i in range(3, len(c)):
        if nth[i] < 2: continue
        for s in (1, -1):
            rec = (c[i - 1] - vw[i - 1]) * s < 0 and (c[i] - vw[i]) * s > 0
            rej = (c[i - 1] - vw[i - 1]) * s > 0 and ((l[i] <= vw[i]) if s > 0 else (h[i] >= vw[i])) and (c[i] - vw[i]) * s > 0
            if (rec or rej) and (c[i] - o[i]) * s > 0:
                x = l[i - 2:i + 1].min() * (1 - B5) if s > 0 else h[i - 2:i + 1].max() * (1 + B5)
                out.append(S(t[i] + tf * MIN, s, c[i], x))
    return out

def f_fvg(K, tf, mode=None):
    c, o, h, l, t = K["c"], K["o"], K["h"], K["l"], K["t"]; A = atr(K); out = []
    for i in range(16, len(c)):
        body = abs(c[i - 1] - o[i - 1])
        if not (body >= A[i - 1]): continue
        if c[i - 1] > o[i - 1] and l[i] > h[i - 2] and (l[i] - h[i - 2]) / c[i] >= B5:
            out.append(S(t[i] + tf * MIN, 1, (l[i] + h[i - 2]) / 2, l[i - 1] * (1 - B5), rest=True, wait=10 * tf))
        if c[i - 1] < o[i - 1] and h[i] < l[i - 2] and (l[i - 2] - h[i]) / c[i] >= B5:
            out.append(S(t[i] + tf * MIN, -1, (h[i] + l[i - 2]) / 2, h[i - 1] * (1 + B5), rest=True, wait=10 * tf))
    return out

def f_structure(K, tf, mode="bos"):
    c, h, l, t = K["c"], K["h"], K["l"], K["t"]; PH = set(pivots(h, 3, 3, "hi").tolist()); PL = set(pivots(l, 3, 3, "lo").tolist())
    SH = SL = None; shb = slb = True; d = 0; out = []
    for i in range(7, len(c)):
        p = i - 3
        if p in PH: SH = h[p]; shb = False
        if p in PL: SL = l[p]; slb = False
        if SH is not None and not shb and c[i] > SH and SL is not None:
            kind = "bos" if d > 0 else "choch"; d = 1; shb = True
            if kind == mode: out.append(S(t[i] + tf * MIN, 1, c[i], SL * (1 - B5), edge=SH))
        if SL is not None and not slb and c[i] < SL and SH is not None:
            kind = "bos" if d < 0 else "choch"; d = -1; slb = True
            if kind == mode: out.append(S(t[i] + tf * MIN, -1, c[i], SH * (1 + B5), edge=SL))
    return out

def f_pdhl(K, tf, mode=None):
    if tf >= 1440: return []
    c, o, h, l, t = K["c"], K["o"], K["h"], K["l"], K["t"]; d = t // DAY; out = []
    days = np.unique(d); dh = {x: None for x in days}
    st = np.flatnonzero(np.r_[True, d[1:] != d[:-1]]); hi = np.maximum.reduceat(h, st); lo = np.minimum.reduceat(l, st); dd = d[st]
    prev = {dd[k]: (hi[k - 1], lo[k - 1]) for k in range(1, len(dd)) if dd[k] - dd[k - 1] == 1}
    used = set()
    for i in range(len(c)):
        pv = prev.get(d[i])
        if pv is None: continue
        PDH, PDL = pv
        if (d[i], 1) not in used and l[i] < PDL and c[i] > PDL and c[i] > o[i]:
            used.add((d[i], 1)); out.append(S(t[i] + tf * MIN, 1, c[i], l[i] * (1 - B5)))
        if (d[i], -1) not in used and h[i] > PDH and c[i] < PDH and c[i] < o[i]:
            used.add((d[i], -1)); out.append(S(t[i] + tf * MIN, -1, c[i], h[i] * (1 + B5)))
    return out

def f_asia(K, tf, mode=None):
    c, h, l, t = K["c"], K["h"], K["l"], K["t"]; d = t // DAY; hr = (t % DAY) / 3_600_000; out = []; i = 0; N = len(c)
    while i < N:
        j = i
        while j < N and d[j] == d[i]: j += 1
        a = [k for k in range(i, j) if hr[k] < 7]; b = [k for k in range(i, j) if hr[k] >= 7 and hr[k] + tf / 60 <= 20]
        if len(a) >= max(1, 7 * 60 // tf - 1) and b:
            HI = h[a].max(); LO = l[a].min(); ht = (HI - LO) / LO
            if 0.003 <= ht <= 0.04:
                for k in b:
                    if c[k] > HI: out.append(S(t[k] + tf * MIN, 1, c[k], (HI + LO) / 2, edge=HI)); break
                    if c[k] < LO: out.append(S(t[k] + tf * MIN, -1, c[k], (HI + LO) / 2, edge=LO)); break
        i = j
    return out

def f_rsidiv(K, tf, mode=None):
    c, h, l, t = K["c"], K["h"], K["l"], K["t"]; R = rsi(c); out = []
    for arr, s, kind in ((l, 1, "lo"), (h, -1, "hi")):
        P = pivots(arr, 3, 2, kind); prev = []
        for p in P.tolist():
            i = p + 2
            for q in reversed(prev):
                if q < p - 40: break
                if q > p - 5: continue
                if s > 0 and l[p] < l[q] and R[p] > R[q] and R[q] < 35:
                    out.append(S(t[i] + tf * MIN, 1, c[i], l[p] * (1 - B5))); break
                if s < 0 and h[p] > h[q] and R[p] < R[q] and R[q] > 65:
                    out.append(S(t[i] + tf * MIN, -1, c[i], h[p] * (1 + B5))); break
            prev.append(p)
    return sorted(out, key=lambda x: x["t"])

def f_bb(K, tf, mode=None):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    c, t = K["c"], K["t"]; n = 20; w = sw(c, n); sma = np.full(len(c), np.nan); sd = np.full(len(c), np.nan)
    sma[n - 1:] = w.mean(1); sd[n - 1:] = w.std(1); bw = 4 * sd / sma; up = sma + 2 * sd; dn = sma - 2 * sd
    q = np.full(len(c), np.nan); W = sw(bw[n - 1:], 120); q[n - 1 + 119:] = np.percentile(W, 20, axis=1); out = []
    for i in range(n + 121, len(c)):
        if not (bw[i - 1] <= q[i - 1]): continue
        if c[i] > up[i]: out.append(S(t[i] + tf * MIN, 1, c[i], sma[i], edge=up[i]))
        elif c[i] < dn[i]: out.append(S(t[i] + tf * MIN, -1, c[i], sma[i], edge=dn[i]))
    return out

def f_vol(K, tf, mode=None):
    c, o, h, l, v, t = K["c"], K["o"], K["h"], K["l"], K["v"], K["t"]; cs = np.cumsum(np.r_[0, v]); out = []
    for i in range(21, len(c)):
        m = (cs[i] - cs[i - 20]) / 20; rg = h[i] - l[i]
        if m <= 0 or v[i] < 3 * m or rg <= 0 or abs(c[i] - o[i]) < 0.6 * rg: continue
        if c[i] > o[i] and c[i] >= l[i] + 0.75 * rg: out.append(S(t[i] + tf * MIN, 1, c[i], l[i] * (1 - B5)))
        if c[i] < o[i] and c[i] <= h[i] - 0.75 * rg: out.append(S(t[i] + tf * MIN, -1, c[i], h[i] * (1 + B5)))
    return out

FAM = dict(vwap_reclaim=(f_vwap, [None]), fvg_retest=(f_fvg, [None]), bos_choch=(f_structure, ["bos", "choch"]), pdhl_sweep=(f_pdhl, [None]),
           asia_orb=(f_asia, [None]), rsi_div=(f_rsidiv, [None]), bb_squeeze=(f_bb, [None]), vol_spike=(f_vol, [None]))

# ---------------- the simulator (mirror of backtest.simulate) ----------------
_wc = {}
def win(t):
    k = t // MIN
    if k not in _wc:
        w = rules.window(int(t)); d = dt.datetime.fromtimestamp(t / 1000, TZ)
        sd = d.date() - dt.timedelta(days=1) if (w["on"] and d.hour < 12 and w["name"].endswith("NIGHT")) else d.date()
        _wc[k] = (w["on"], w["size"], (sd, w["name"]))
    return _wc[k]

def snap(coin): return dict(equity=1000.0, maker=FEE["maker"], taker=FEE["taker"], sz_decimals=SZD[coin], venue_max_lev=MAXLEV[coin], min_notional=10.0, ts=1.0)

def simulate(M, sigs, tf, R, entry, mode, S_, cooldown=None):
    """sigs: merged list sorted (t, coin order). mode: '24/7' or 'alex'. cooldown: None, minutes (int) or 'session'."""
    T = []; busy = 0; cd_until = 0; cd_sid = None; LIM = dict(max_leverage=3, risk_pct_per_stop=0.015)
    for g in sigs:
        if g["t"] < busy or g["t"] < cd_until: continue
        on, size, sid = win(g["t"]) if mode == "alex" else (True, 1.0, (dt.datetime.fromtimestamp(g["t"] / 1000, TZ).date(), "day"))
        if not on or (cd_sid is not None and sid == cd_sid): continue
        D = M[g["coin"]]; s = g["side"]
        if not D["trend"][TREND[tf]].ok(g["t"], s): continue
        B = D["B"]; i = int(np.searchsorted(B["t"], g["t"]))
        if i >= len(B["t"]): continue
        e, stop = g["e"], g["stop"]
        if entry == "taker":
            if g["rest"]: continue
            e = B["o"][i]
        if (e - stop) * s <= 0: continue
        if abs(e - stop) / e < rules.DEFAULT["min_stop"]: stop = e - s * rules.DEFAULT["min_stop"] * e
        if abs(e - stop) / e > MAXSTOP[tf]: continue
        tgt = e + s * R * abs(e - stop)
        if g["edge"] is not None and abs(e - g["edge"]) > 0.5 * abs(tgt - g["edge"]): continue  # reborn check 3
        pl = calc.plan("hyperliquid", "long" if s > 0 else "short", e, stop, tgt, snap(g["coin"]), S_, size_factor=size, now=1.0, limits=LIM, entry_maker=entry == "maker")
        if not pl["ok"]: continue
        if entry == "maker":
            away = abs(tgt - e) / e if g["rest"] else 0.001
            ok, j = alo_fill(B, i, s, e, max(1, int(g["wait"] if g["rest"] else 2)), away)
            if not ok: busy = g["t"] + MIN; continue
        else: j = i
        px, k, kind = walk(B, j, s, stop, tgt, HOLD[tf])
        r = calc.exit_r("hyperliquid", "long" if s > 0 else "short", e, stop, px, kind, snap(g["coin"]), S_, entry_maker=entry == "maker")
        T.append(dict(t=g["t"], x=int(B["t"][k]), coin=g["coin"], side=s, kind=kind, r=float(r), stopf=abs(e - stop) / e, size=size))
        busy = int(B["t"][k]) + MIN
        if kind == "stop" and cooldown:
            if cooldown == "session":
                cd_sid = win(int(B["t"][k]))[2] if mode == "alex" else (dt.datetime.fromtimestamp(B["t"][k] / 1000, TZ).date(), "day")
            else: cd_until = int(B["t"][k]) + cooldown * MIN
    return T

def st(T):
    if not T: return dict(n=0, win=None, avgR=None, sumR=0)
    r = [x["r"] for x in T]; return dict(n=len(r), win=round(sum(x > 0 for x in r) / len(r), 3), avgR=round(stt.mean(r), 3), sumR=round(sum(r), 1))

def compound(T, t0, t1, risk=0.015, lev=3.0, floor=0.06):
    """1.5% of equity at risk per stop, notional <= 3x equity, -6% Athens-day floor. Returns curve stats."""
    eq = 1.0; peak = 1.0; dd = 0.0; day = None; d0 = 1.0; months = {}; curve = []
    for x in T:
        dk = dt.datetime.fromtimestamp(x["t"] / 1000, TZ).date()
        if dk != day: day = dk; d0 = eq
        if eq <= d0 * (1 - floor): continue
        rf = min(risk, lev * x["stopf"]); eq *= 1 + x["r"] * rf; eq = max(eq, 0.0)
        peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
        m = dk.strftime("%Y-%m"); months.setdefault(m, [None, None]); months[m][1] = eq
        curve.append((x["t"], eq))
    prev = 1.0; mret = {}
    for m in sorted(months):
        mret[m] = round((months[m][1] / prev - 1) * 100, 2); prev = months[m][1]
    return dict(final=round(eq, 4), maxdd_pct=round(dd * 100, 1), monthly=mret, days=round((t1 - t0) / DAY))

# ---------------- Alex's $1 / 5 min scalp ----------------
def dollar_scalp(M, coin, tf, acct, lev, stopk, S_):
    """Dip-pull signal (the best-scoring trend/pullback signal of dipscalp.py, IS -0.158R), 1h+4h trend, post-only at the signal close
    (fill-through, 2 min, 0.1% away). Notional = lev x equity. TP = the move that nets +$1 after maker in + maker out. Stop = stopk x the
    TP distance (taker + 0.02% slip) or None = held to TP or liquidation (cross margin, HL maintenance = 1/(2 x max lev)).
    Lives: start at acct, a life ends at 2x (doubled) or liquidation / -50% (bust); then restart at acct."""
    D = M[coin]; B = D["B"]; sigs = D["dip"][tf]; mmr = 1 / (2 * MAXLEV[coin]); dliq = 1 / lev - mmr
    eq = acct; busy = 0; life0 = None; lives = []; n = wins = 0; pnl = 0.0; first = last = None
    for g in sigs:
        if g["t"] < busy: continue
        s = g["side"]
        if not D["trend"]["1h4h"].ok(g["t"], s): continue
        i = int(np.searchsorted(B["t"], g["t"]))
        if i >= len(B["t"]): break
        e = g["e"]; ok, j = alo_fill(B, i, s, e, 2, 0.001)
        if not ok: busy = g["t"] + MIN; continue
        if life0 is None: life0 = g["t"]
        N = lev * eq; q = N / e; dtp = (1.0 + N * 2 * FEE["maker"]) / q / (1 - FEE["maker"])
        tgt = e + s * dtp; stop = e - s * (stopk * dtp if stopk else dliq * e)
        px, k, kind = walk(B, j, s, stop, tgt, 10 ** 9)
        if kind == "target": p = q * (tgt - e) * s - q * e * FEE["maker"] - q * tgt * FEE["maker"]
        elif kind == "stop" and stopk: p = q * (px - e) * s - q * e * FEE["maker"] - q * px * (FEE["taker"] + SLIP)
        elif kind == "stop": p = -eq  # liquidated: the margin is gone
        else: p = q * (px - e) * s - q * e * FEE["maker"] - q * px * (FEE["taker"] + SLIP)
        eq += p; n += 1; wins += p > 0; pnl += p; first = first or g["t"]; last = int(B["t"][k]); busy = last + MIN
        end = "liquidated" if (kind == "stop" and not stopk) else ("bust" if eq <= 0.5 * acct else ("doubled" if eq >= 2 * acct else None))
        if end: lives.append((end, (last - life0) / DAY)); eq = acct; life0 = None
    days = (last - first) / DAY if n else 1
    dbl = [d for e_, d in lives if e_ == "doubled"]; bad = [d for e_, d in lives if e_ != "doubled"]
    return dict(coin=coin, tf=tf, acct=acct, lev=lev, stop=f"{stopk:g}R" if stopk else "none (liq)", n=n, per_day=round(n / max(days, 1), 1),
                win=round(wins / n, 3) if n else None, avg_usd=round(pnl / n, 3) if n else None, liq_dist_pct=round(dliq * 100, 2),
                tp_move_pct=round((1.0 + lev * acct * 2 * FEE["maker"]) / (lev * acct) * 100, 4),
                doubled=len(dbl), busted=len(bad), kinds=sorted(set(e_ for e_, _ in lives)),
                med_days_double=round(stt.median(dbl), 1) if dbl else None, med_days_bust=round(stt.median(bad), 1) if bad else None)

def main():
    t_start = time.time(); S_ = readers.settings(); M = {}
    for c in COINS:
        B = load(c); M[c] = dict(B=B, trend={k: Trend(B, k) for k in ("1h4h", "4h1d")}, K={tf: agg(B, tf) for tf in (5, 15, 60, 240)})
        print(c, len(B["t"]), "1m bars", flush=True)
    print("numpy fills == rules.py fills on", check_equivalence(M["BTC"]["B"]), "random cases", flush=True)
    t0 = int(min(M[c]["B"]["t"][0] for c in COINS)); t1 = int(max(M[c]["B"]["t"][-1] for c in COINS)); cut = t0 + (t1 - t0) * 2 / 3
    f = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
    out = dict(span=[f(t0), f(t1)], cut=f(cut), rows=[], chosen={}, cooldown={}, compound={}, dollar=[])
    sigcache = {}
    for fam, (fn, modes) in FAM.items():
        for tf in (5, 15, 60, 240):
            for md in modes:
                L = []
                for o, c in enumerate(COINS):
                    for g in fn(M[c]["K"][tf], tf, md) if md else fn(M[c]["K"][tf], tf): L.append(dict(g, coin=c, o=o))
                L.sort(key=lambda x: (x["t"], x["o"])); sigcache[(fam, tf, md)] = L
                for R in (1.5, 2.0, 3.0):
                    for entry in ("maker", "taker"):
                        if entry == "taker" and fam == "fvg_retest": continue
                        for mode in ("24/7", "alex"):
                            T = simulate(M, L, tf, R, entry, mode, S_)
                            a = st([x for x in T if x["t"] < cut]); b = st([x for x in T if x["t"] >= cut])
                            row = dict(fam=fam, tf=tf, sub=md, R=R, entry=entry, mode=mode, all=st(T), IS=a, OOS=b, per_day=round(len(T) / ((t1 - t0) / DAY), 2))
                            out["rows"].append(row)
            print(f"{fam} {tf}m done {time.time() - t_start:.0f}s", flush=True)
    for fam in FAM:
        for mode in ("24/7", "alex"):
            cand = [r for r in out["rows"] if r["fam"] == fam and r["mode"] == mode and r["IS"]["n"] >= 20]
            if not cand: continue
            r = max(cand, key=lambda r: r["IS"]["avgR"]); surv = r["IS"]["avgR"] > 0 and r["OOS"]["n"] >= 40 and r["OOS"]["avgR"] > 0
            r = dict(r, survives=surv); out["chosen"][f"{fam}|{mode}"] = r
            L = sigcache[(fam, r["tf"], r["sub"])]; cdres = {}
            for cd in (None, 60, 240, "session"):
                T = simulate(M, L, r["tf"], r["R"], r["entry"], mode, S_, cooldown=cd)
                cdres[str(cd)] = dict(all=st(T), IS=st([x for x in T if x["t"] < cut]), OOS=st([x for x in T if x["t"] >= cut]))
                if surv and cd is None:
                    out["compound"][f"{fam}|{mode}"] = dict(full=compound(T, t0, t1), oos=compound([x for x in T if x["t"] >= cut], int(cut), t1),
                                                            oos_per_day=round(len([x for x in T if x["t"] >= cut]) / ((t1 - cut) / DAY), 2))
            out["cooldown"][f"{fam}|{mode}"] = cdres
            print("chosen", fam, mode, r["tf"], r["sub"], r["R"], r["entry"], r["IS"], r["OOS"], "SURVIVES" if surv else "no", flush=True)
    # Alex's $1 / 5 min scalp
    DP = dict(rules.DEFAULT, family="dip", trend="1h4h", min_stop=0.0015, max_stop=0.012, alo_secs=90, alo_away=0.001, dip_bars=12, dip_atr=1.0, dip="pull", tgt_r=1.0)
    for c in COINS:
        B = M[c]["B"]; M[c]["dip"] = {}
        for tf in (1, 5):
            K = B if tf == 1 else M[c]["K"][5]
            tup = list(zip(K["t"].tolist(), K["o"].tolist(), K["h"].tolist(), K["l"].tolist(), K["c"].tolist(), K["v"].tolist()))
            sg = strats.dip(tup, dict(DP, tf=tf, max_hold_min=30 if tf == 1 else 90), {})
            M[c]["dip"][tf] = [dict(t=x["t"], side=1 if x["side"] == "long" else -1, e=x["e"]) for x in sg]; del tup
        for tf in (1, 5):
            for acct in (100, 1000):
                for lev in (MAXLEV[c], 10):
                    for sk in (1.0, 2.0, None):
                        r = dollar_scalp(M, c, tf, acct, lev, sk, S_); out["dollar"].append(r); print("$1", r, flush=True)
    out["tested"] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()); out["runtime_s"] = round(time.time() - t_start)
    json.dump(out, open(os.path.join(HERE, "chartcanon-results.json"), "w"), indent=1, default=str)

if __name__ == "__main__": main()
