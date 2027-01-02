# Alex's idea, tested exactly (28 Nov 2026): "BTC is in a bearish market; it will drop before it goes to 70K. Scalp WITH that:
# short only, while the market is bearish."  -> SHORT ONLY scalps, taken ONLY on days/hours a BTC bear regime is on.
# Read-only: cached Binance USDT-M 1m BTC/ETH/SOL in hlscalp/data. No network, no keys, no orders.
# Fill model = chartcanon.py (numpy copies of rules.alo_fill / rules.walk1m, asserted equal on 3,000 random cases at start):
# post-only entries fill only when a later 1m bar trades THROUGH the price (2 min, cancelled if it runs 0.10% away), taker
# entries at the next 1m open; TP = resting maker; stop / trail / time exits taker + 0.02% slip. Fees maker 0.015%, taker 0.045%.
# Gates as calc.plan: net R at target >= 0.5, fees <= 20% of target; stop min 0.25%, max 0.8/1.2/2/4% (1m/5m/15m/1h).
# IS / OOS: for each regime, its bear days in time order; IS = the first 2/3 of them, OOS = the last 1/3. Variant chosen on IS only.
#   python3 bearshorts.py          -> bearshorts-results.json + printed report
import datetime as dt, json, os, sys, time, statistics as stt
from multiprocessing import Pool
import numpy as np
from scipy.signal import lfilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chartcanon as cc, rules
MIN = 60_000; DAY = 86_400_000; TZ = rules.schedule.TZ
MAKER, TAKER, SLIP = 0.00015, 0.00045, 0.0002
COINS = ("BTC", "ETH", "SOL")
HOLD = {1: 30, 5: 120, 15: 360, 60: 1440}
MAXSTOP = {1: 0.008, 5: 0.012, 15: 0.02, 60: 0.04}
MINSTOP = 0.0025
EXITS = (0.75, 1.0, 1.5, 2.0, 3.0, "trail", "time")
ENTRIES = ("maker", "taker")
REGIMES = ("none", "a", "b", "c", "d", "e")
RNAME = dict(none="no filter (all days)", a="daily close < SMA20", b="daily < SMA50 and SMA20 < SMA50", c="daily lower highs + lower lows",
             d="4h close < 4h EMA50 and (a)", e="price < weekly open and (a)")
SESSIONS = ("24/7", "alex")
B5 = 0.0005

# ---------------- indicators ----------------
def ema(x, n):
    a = 2 / (n + 1); y, _ = lfilter([a], [1, -(1 - a)], x[1:], zi=[(1 - a) * x[0]]); return np.r_[x[0], y]

def sma(x, n):
    cs = np.cumsum(np.r_[0, x]); out = np.full(len(x), np.nan); out[n - 1:] = (cs[n:] - cs[:-n]) / n; return out

# ---------------- regimes (closed bars only) ----------------
class Regime:
    """Bear regime flags from one coin's 1m history (BTC by default). Daily = UTC days; the state for day d uses closes up to d-1."""
    def __init__(s, B):
        s.B = B; D = cc.agg(B, 1440, strict=False); c, h, l = D["c"], D["h"], D["l"]; n = len(c)
        s.days = D["t"] // DAY; s20, s50 = sma(c, 20), sma(c, 50); s.D = D; s.s20, s.s50 = s20, s50
        A = c < s20; Bb = (c < s50) & (s20 < s50)
        A[np.isnan(s20)] = False; Bb[np.isnan(s50)] = False
        # (c) structure: 2/2 fractal pivots on daily highs/lows, a pivot at p is known at the close of p+2.
        ph = cc.pivots(h, 2, 2, "hi"); pl = cc.pivots(l, 2, 2, "lo"); Cs = np.zeros(n, bool); s.struct = [None] * n
        PH = []; PL = []; ih = il = 0
        for d in range(n):
            while ih < len(ph) and ph[ih] + 2 <= d: PH.append(ph[ih]); ih += 1
            while il < len(pl) and pl[il] + 2 <= d: PL.append(pl[il]); il += 1
            if len(PH) >= 2 and len(PL) >= 2:
                lh = h[PH[-1]] < h[PH[-2]]; ll = l[PL[-1]] < l[PL[-2]]
                Cs[d] = lh and ll and c[d] < h[PH[-1]]
                s.struct[d] = (float(h[PH[-2]]), float(h[PH[-1]]), float(l[PL[-2]]), float(l[PL[-1]]))
        s.daily = dict(a=A, b=Bb, c=Cs)
        K4 = cc.agg(B, 240, strict=False); s.k4end = K4["t"] + 240 * MIN; s.k4below = K4["c"] < ema(K4["c"], 50)
        s.k4below[:49] = False
        # weekly open (Monday 00:00 UTC; 1970-01-01 was a Thursday)
        s.t1 = B["t"]
    def daystate(s, t):
        d = t // DAY - 1; j = np.searchsorted(s.days, d); j = np.minimum(j, len(s.days) - 1); ok = s.days[j] == d
        return {k: v[j] & ok for k, v in s.daily.items()}
    def flags(s, t):
        """t: array of ms (signal times = bar closes). Returns dict regime -> bool array."""
        t = np.asarray(t, np.int64); F = s.daystate(t); F["none"] = np.ones(len(t), bool)
        j = np.searchsorted(s.k4end, t, "right") - 1; F["d"] = np.where(j >= 0, s.k4below[np.maximum(j, 0)], False) & F["a"]
        day = t // DAY; wk = (day - ((day - 4) % 7)) * DAY; iw = np.minimum(np.searchsorted(s.t1, wk), len(s.t1) - 1)
        wopen = s.B["o"][iw]; ip = np.maximum(np.searchsorted(s.t1, t) - 1, 0); px = s.B["c"][ip]
        F["e"] = (px < wopen) & F["a"]
        return F

# ---------------- short-only signal families (signal = t (bar close), e (close), stop, edge or nan) ----------------
def out_(t, e, stop, edge=None):
    t = np.asarray(t, np.int64); e = np.asarray(e, float); stop = np.asarray(stop, float)
    edge = np.full(len(t), np.nan) if edge is None else np.asarray(edge, float)
    o = np.argsort(t, kind="stable"); return dict(t=t[o], e=e[o], stop=stop[o], edge=edge[o])

def last3hi(h):
    return np.maximum(h, np.maximum(np.r_[h[0], h[:-1]], np.r_[h[0], h[0], h[:-2]]))

def f_bounce(K, tf, sub):
    """Sell the bounce into EMA20 / VWAP: below the line, the bar's high tags it, closes back below as a red candle."""
    c, o, h, t = K["c"], K["o"], K["h"], K["t"]
    if sub == "ema20": L = ema(c, 20); ok = np.arange(len(c)) >= 40
    else: L, nth = cc.vwap_utc(K); ok = nth >= 2
    prev = np.r_[np.inf, c[:-1] - L[:-1]] < 0
    m = ok & prev & (h >= L) & (c < L) & (c < o)
    i = np.flatnonzero(m); return out_(t[i] + tf * MIN, c[i], last3hi(h)[i] * (1 + B5), L[i])

def f_reject(K, tf, sub, B):
    """Sell the rejection at the prior hour's / prior UTC day's high: wick above it, close back below, red candle. First per period."""
    c, o, h, t = K["c"], K["o"], K["h"], K["t"]; span = 60 * MIN if sub == "ph" else DAY
    P = cc.agg(B, span // MIN, strict=False); pid = P["t"]; ph = P["h"]
    g = t - t % span; j = np.searchsorted(pid, g) - 1; okj = (j >= 0) & (pid[np.maximum(j, 0)] == g - span)
    lvl = np.where(okj, ph[np.maximum(j, 0)], np.nan)
    m = okj & (h > lvl) & (c < lvl) & (c < o); i = np.flatnonzero(m)
    _, first = np.unique(g[i], return_index=True); i = i[first]
    return out_(t[i] + tf * MIN, c[i], h[i] * (1 + B5), lvl[i])

RANGE = {5: 48, 15: 16, 60: 24}
def f_breakdown(K, tf, sub):
    """Range breakdown + retest: close below the N-bar low (range 0.4-3%), then within 6 bars a bar tags the broken low
    (within 0.15%) and closes back below it as a red candle. Stop: tight = above the retest bar; wide = edge + half the range."""
    c, o, h, l, t = K["c"], K["o"], K["h"], K["l"], K["t"]; n = RANGE[tf]
    tup = [(0, 0, h[k], l[k], 0, 0) for k in range(len(c))]; H, L = rules._rolling(tup, n); del tup
    T, E, S, G = [], [], [], []; used = set()
    for i in range(n, len(c) - 1):
        hi, lo = H[i], L[i]
        if hi is None or not (0.004 <= (hi - lo) / lo <= 0.03) or not (c[i] < lo): continue
        for k in range(i + 1, min(len(c), i + 7)):
            if c[k] > hi: break
            if h[k] >= lo * (1 - 0.0015) and c[k] < lo and c[k] < o[k]:
                if k not in used:
                    used.add(k); T.append(t[k] + tf * MIN); E.append(c[k]); G.append(lo)
                    S.append(max(h[k], lo) * (1 + B5) if sub == "tight" else lo + 0.5 * (hi - lo))
                break
    return out_(T, E, S, G)

def f_lowerhigh(K, tf, sub):
    """Short the lower high after a bounce: a 3/2 pivot high below the previous pivot high, with a pivot low between them
    (the bounce); signal at the confirming bar (p+2) if it is red; 'lh_break' also needs the close below the pivot bar's low."""
    c, o, h, l, t = K["c"], K["o"], K["h"], K["l"], K["t"]
    PH = cc.pivots(h, 3, 2, "hi"); PLs = cc.pivots(l, 3, 2, "lo"); T, E, S = [], [], []
    for a, p in zip(PH[:-1], PH[1:]):
        i = p + 2
        if i >= len(c) or not (h[p] < h[a]): continue
        k = np.searchsorted(PLs, a, "right")
        if not (k < len(PLs) and PLs[k] < p): continue  # a swing low between the two highs = a bounce happened
        if not (c[i] < o[i] and c[i] < h[p]): continue
        if sub == "lh_break" and not (c[i] < l[p]): continue
        T.append(t[i] + tf * MIN); E.append(c[i]); S.append(h[p] * (1 + B5))
    return out_(T, E, S)

def f_session(B, K, tf, sub, hhmm):
    """Session opens (Athens, Mon-Fri): open_mkt = short the open, stop above the last hour's high; first_red = the first tf candle
    is red -> short its close, stop above it; first_low = after the first tf candle, the first 1m close below its low within 60 min."""
    t1 = B["t"]; T, E, S, G = [], [], [], []
    d0 = dt.datetime.fromtimestamp(t1[0] / 1000, TZ).date(); d1 = dt.datetime.fromtimestamp(t1[-1] / 1000, TZ).date(); d = d0
    hh, mm = map(int, hhmm.split(":"))
    while d <= d1:
        if d.weekday() < 5:
            T0 = int(dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=TZ).timestamp() * 1000); i0 = np.searchsorted(t1, T0)
            if 60 <= i0 < len(t1) - 120 and t1[i0] == T0:
                if sub == "open_mkt":
                    T.append(T0); E.append(B["o"][i0]); S.append(B["h"][i0 - 60:i0].max() * (1 + B5))
                else:
                    j = np.searchsorted(K["t"], T0)
                    if j < len(K["t"]) and K["t"][j] == T0:
                        o, h, l, c = K["o"][j], K["h"][j], K["l"][j], K["c"][j]
                        if sub == "first_red" and c < o: T.append(T0 + tf * MIN); E.append(c); S.append(h * (1 + B5))
                        if sub == "first_low":
                            a = np.searchsorted(t1, T0 + tf * MIN); w = B["c"][a:a + 60]; x = np.flatnonzero(w < l)
                            if len(x): k = a + x[0]; T.append(int(t1[k]) + MIN); E.append(B["c"][k]); S.append(h * (1 + B5)); G.append(l)
        d += dt.timedelta(days=1)
    return out_(T, E, S, G if sub == "first_low" else None)

def f_failvwap(K, tf, sub=None):
    """Failed VWAP reclaim: below VWAP, a bar closes above it (reclaim), then within 3 bars a red bar closes back below it."""
    c, o, h, t = K["c"], K["o"], K["h"], K["t"]; vw, nth = cc.vwap_utc(K); T, E, S, G = [], [], [], []
    above = c > vw; rec = np.flatnonzero((nth >= 2) & above & np.r_[False, ~above[:-1]])
    nxt = -1
    for j in rec:
        if j <= nxt: continue
        for i in range(j + 1, min(len(c), j + 4)):
            if nth[i] < nth[j]: break  # new UTC day, VWAP reset
            if c[i] < vw[i] and c[i] < o[i]:
                T.append(t[i] + tf * MIN); E.append(c[i]); S.append(h[j:i + 1].max() * (1 + B5)); G.append(vw[i]); nxt = i; break
    return out_(T, E, S, G)

def families(B):
    K = {1: B, 5: cc.agg(B, 5), 15: cc.agg(B, 15), 60: cc.agg(B, 60)}; F = {}
    for tf in (1, 5, 15, 60):
        for sub in ("ema20", "vwap"): F[("bounce", sub, tf)] = f_bounce(K[tf], tf, sub)
    for tf in (1, 5, 15): F[("reject", "ph", tf)] = f_reject(K[tf], tf, "ph", B)
    for tf in (5, 15, 60): F[("reject", "pdh", tf)] = f_reject(K[tf], tf, "pdh", B)
    for tf in (5, 15, 60):
        for sub in ("tight", "wide"): F[("breakdown", sub, tf)] = f_breakdown(K[tf], tf, sub)
    for tf in (1, 5, 15):
        for sub in ("lh", "lh_break"): F[("lowerhigh", sub, tf)] = f_lowerhigh(K[tf], tf, sub)
    for hhmm in ("16:30", "10:00"):
        F[("session", "open_mkt@" + hhmm, 5)] = f_session(B, K[5], 5, "open_mkt", hhmm)
        for tf in (5, 15):
            for sub in ("first_red", "first_low"): F[("session", sub + "@" + hhmm, tf)] = f_session(B, K[tf], tf, sub, hhmm)
    for tf in (1, 5, 15): F[("failvwap", "-", tf)] = f_failvwap(K[tf], tf)
    return F

# ---------------- exits ----------------
def walk_trail(B, j, stop0, d, maxbars):
    """SHORT, after a fill on bar j: 1R chandelier. Stop for bar k = lowest low of bars j..k-1 (entry price for k=j) + d, never above
    the initial stop. Exit taker at the stop (or the open if it gapped through). Time-out at maxbars."""
    N = len(B["t"]); end = min(N - 1, j + maxbars); h, l, o = B["h"][j:end + 1], B["l"][j:end + 1], B["o"][j:end + 1]
    ll = np.minimum.accumulate(np.r_[stop0 - d, l[:-1]]); st = np.minimum(ll + d, stop0)
    hit = h >= st
    if hit.any():
        k = int(np.argmax(hit)); px = o[k] if (k > 0 and o[k] >= st[k]) else st[k]; return float(px), j + k, "stop"
    return float(B["c"][end]), end, "time"

def walk_trail_ref(B, j, stop0, d, maxbars):  # plain loop, used once to check walk_trail
    N = len(B["t"]); end = min(N - 1, j + maxbars); LL = stop0 - d
    for k in range(j, end + 1):
        st = min(LL + d, stop0)
        if B["h"][k] >= st: return float(B["o"][k] if (k > j and B["o"][k] >= st) else st), k, "stop"
        LL = min(LL, B["l"][k])
    return float(B["c"][end]), end, "time"

def net_r(e, stop, px, kind, entry):
    d = abs(stop - e); fin = MAKER if entry == "maker" else TAKER + SLIP; fout = MAKER if kind == "target" else TAKER + SLIP
    return ((e - px) - e * fin - px * fout) / d  # short

def outcome(B, tf, sig, k, entry, ex):
    """One signal -> None (refused / not filled) or (exit_ms, net R, stop fraction)."""
    t = int(sig["t"][k]); e = float(sig["e"][k]); stop = float(sig["stop"][k]); edge = sig["edge"][k]
    i = int(np.searchsorted(B["t"], t))
    if i >= len(B["t"]) - 2: return None
    if entry == "taker": e = float(B["o"][i])
    if stop <= e: return None
    if (stop - e) / e < MINSTOP: stop = e * (1 + MINSTOP)
    if (stop - e) / e > MAXSTOP[tf]: return None
    d = stop - e; Rr = ex if isinstance(ex, float) else 1.0; tgt = e - Rr * d
    if not np.isnan(edge) and abs(e - edge) > 0.5 * abs(tgt - edge): return None  # reborn check 3: not late
    fin = MAKER if entry == "maker" else TAKER + SLIP; fees_t = e * fin + tgt * MAKER
    if (Rr * d - fees_t) / d < 0.5 or fees_t / (Rr * d) > 0.2: return None  # calc.plan gates
    if entry == "maker":
        ok, j = cc.alo_fill(B, i, -1, e, 2, 0.001)
        if not ok: return None
    else: j = i
    if isinstance(ex, float): px, kk, kind = cc.walk(B, j, -1, stop, tgt, HOLD[tf])
    elif ex == "trail": px, kk, kind = walk_trail(B, j, stop, d, HOLD[tf])
    else: px, kk, kind = cc.walk(B, j, -1, stop, -1.0, HOLD[tf])  # time: stop only, out at the hold limit
    return (int(B["t"][kk]), float(net_r(e, stop, px, kind, entry)), d / e, kind)

# ---------------- worker: one signal set, all coins, every entry/exit/regime/session ----------------
G = {}
def init():
    for c in COINS: G[c] = cc.load(c)
    G["REG"] = {c: Regime(G[c]) for c in COINS}

def win_flags(t):
    on = np.zeros(len(t), bool); sz = np.zeros(len(t))
    for k, x in enumerate(t.tolist()):
        w = rules.window(int(x)); on[k] = w["on"]; sz[k] = w["size"]
    return on, sz

def run_set(args):
    key, sigs, cuts = args; fam, sub, tf = key; res = []
    flags = {}; wins = {}
    for c in COINS:
        S = sigs[c]; flags[(c, "BTC")] = G["REG"]["BTC"].flags(S["t"]); flags[(c, "own")] = G["REG"][c].flags(S["t"]); wins[c] = win_flags(S["t"])
    # joint book order (time, then BTC > ETH > SOL), built once
    Jt = np.concatenate([sigs[c]["t"] for c in COINS]); Jc = np.concatenate([np.full(len(sigs[c]["t"]), i) for i, c in enumerate(COINS)])
    Jk = np.concatenate([np.arange(len(sigs[c]["t"])) for c in COINS]); o = np.lexsort((Jc, Jt)); Jt, Jc, Jk = Jt[o], Jc[o], Jk[o]
    Jflag = {rg: np.concatenate([flags[(c, "BTC")][rg] for c in COINS])[o] for rg in REGIMES}
    Jon = np.concatenate([wins[c][0] for c in COINS])[o]; Jsz = np.concatenate([wins[c][1] for c in COINS])[o]
    KIND = dict(target=0, stop=1, time=2)
    for entry in ENTRIES:
        for ex in EXITS:
            memo = {}
            def get(c, k):
                if (c, k) not in memo: memo[(c, k)] = outcome(G[c], tf, sigs[c], k, entry, ex)
                return memo[(c, k)]
            def walk_list(order, coin_of, size_of):
                busy = 0; T = []
                for c, k, t, sz in order:
                    if t < busy: continue
                    o_ = get(c, k)
                    if o_ is None: continue
                    T.append((t, o_[0], o_[1], o_[2], sz, COINS.index(c), KIND[o_[3]])); busy = o_[0] + MIN
                return np.array(T, dtype=np.float64).reshape(-1, 7)
            for src in ("BTC", "own"):
                for rg in REGIMES:
                    if src == "own" and rg == "none": continue
                    for ses in SESSIONS:
                        per = {}
                        for c in COINS:
                            if src == "own" and c == "BTC": continue
                            S = sigs[c]; F = flags[(c, src)][rg]; on, sz = wins[c]
                            ks = np.flatnonzero(F & on) if ses == "alex" else np.flatnonzero(F)
                            per[c] = walk_list(((c, k, int(S["t"][k]), float(sz[k]) if ses == "alex" else 1.0) for k in ks.tolist()), None, None)
                        if src == "BTC":
                            m = Jflag[rg] & Jon if ses == "alex" else Jflag[rg]; ix = np.flatnonzero(m)
                            per["ALL"] = walk_list(((COINS[int(Jc[q])], int(Jk[q]), int(Jt[q]), float(Jsz[q]) if ses == "alex" else 1.0) for q in ix.tolist()), None, None)
                        for scope, T in per.items():
                            cut = cuts[rg]; ti = T[:, 0] < cut
                            row = dict(fam=fam, sub=sub, tf=tf, entry=entry, exit=str(ex), src=src, regime=rg, session=ses, scope=scope,
                                       all=stats(T), IS=stats(T[ti]), OOS=stats(T[~ti]))
                            res.append((row, T if src == "BTC" else None))
    return key, res

def stats(T):
    if len(T) == 0: return dict(n=0, win=None, avgR=None, sumR=0.0)
    r = T[:, 2]; return dict(n=int(len(r)), win=round(float((r > 0).mean()), 3), avgR=round(float(r.mean()), 4), sumR=round(float(r.sum()), 1))

def compound(T, risk=0.015, lev=3.0, floor=0.06):
    """1.5% of equity at risk per stop (x Alex-window size factor), notional <= lev x equity, -6% Athens-day floor."""
    eq = 1.0; peak = 1.0; dd = 0.0; day = None; d0 = 1.0; taken = 0
    for x in T.tolist():
        dk = dt.datetime.fromtimestamp(x[0] / 1000, TZ).date()
        if dk != day: day = dk; d0 = eq
        if eq <= d0 * (1 - floor): continue
        rf = min(risk * x[4], lev * x[3]); eq *= 1 + x[2] * rf; eq = max(eq, 0.0); taken += 1
        peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
    return dict(final=round(eq, 4), maxdd_pct=round(dd * 100, 1), taken=taken)

def main():
    t_start = time.time(); init(); B = G["BTC"]
    print("numpy fills == rules.py fills on", cc.check_equivalence(B), "random cases", flush=True)
    rs = np.random.default_rng(3)
    for _ in range(3000):
        j = int(rs.integers(100, len(B["t"]) - 3000)); e = float(B["c"][j - 1]); d = e * (0.0025 + rs.random() * 0.008)
        assert walk_trail(B, j, e + d, d, 1440) == walk_trail_ref(B, j, e + d, d, 1440)
    print("trail walk == plain loop on 3000 random cases", flush=True)
    REG = G["REG"]["BTC"]
    t0 = int(min(G[c]["t"][0] for c in COINS)); t1 = int(max(G[c]["t"][-1] for c in COINS))
    f = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
    # ---- 1. regime days and drift ----
    days = np.arange(t0 // DAY + 50, t1 // DAY + 1)  # from day 50 (SMA50 needs 50 closes)
    hours = np.arange((t0 // DAY + 50) * 24, (t1 // 3_600_000)) * 3_600_000  # hourly marks
    regdays = {}; cuts = {}; out = dict(span=[f(t0), f(t1)], regimes={})
    Hf = {c: G["REG"]["BTC"].flags(hours) for c in ("BTC",)}["BTC"]
    for c in COINS:
        Cc = G[c]; ih = np.searchsorted(Cc["t"], hours); ok = ih + 60 < len(Cc["t"])
        o1 = Cc["o"][np.minimum(ih, len(Cc["t"]) - 1)]; c1 = Cc["o"][np.minimum(ih + 60, len(Cc["t"]) - 1)]
        G[c + "_hret"] = np.where(ok, np.log(c1 / o1), 0.0)
    for rg in REGIMES:
        on = Hf[rg]; dset = np.unique(hours[on] // DAY); regdays[rg] = dset
        cuts[rg] = int(dset[int(len(dset) * 2 / 3)]) * DAY if len(dset) else t1
        dr = {}
        for c in COINS:
            hr = G[c + "_hret"][on]; dr[c] = dict(drift_pct_per_day=round((np.exp(hr.mean() * 24) - 1) * 100, 3) if len(hr) else None,
                                                  total_pct=round((np.exp(hr.sum()) - 1) * 100, 1), down_hours=round(float((hr < 0).mean()), 3) if len(hr) else None)
        out["regimes"][rg] = dict(name=RNAME[rg], days=int(len(dset)), hours=int(on.sum()), share_of_hours=round(float(on.mean()), 3),
                                  cut=f(cuts[rg]), drift=dr)
        print(rg, out["regimes"][rg], flush=True)
    # bear legs: runs of regime (a) days, gaps <= 5 days merged, >= 20 days long
    A = regdays["a"]; legs = []; s = A[0]; p = A[0]
    for x in A[1:]:
        if x - p > 5: legs.append((s, p)); s = x
        p = x
    legs.append((s, p)); legs = [(a, b) for a, b in legs if b - a + 1 >= 20]
    out["legs"] = []
    for a, b in legs:
        ia = np.searchsorted(B["t"], a * DAY); ib = min(np.searchsorted(B["t"], (b + 1) * DAY), len(B["t"]) - 1)
        out["legs"].append(dict(start=f(a * DAY), end=f(b * DAY), days=int(b - a + 1), btc_from=float(B["o"][ia]), btc_to=float(B["c"][ib - 1]),
                                btc_pct=round((B["c"][ib - 1] / B["o"][ia] - 1) * 100, 1)))
    print("legs", out["legs"], flush=True)
    # ---- 2. signals ----
    SIG = {c: families(G[c]) for c in COINS}
    keys = list(SIG["BTC"].keys()); out["signals"] = {"|".join(map(str, k)): {c: int(len(SIG[c][k]["t"])) for c in COINS} for k in keys}
    print("signal sets", len(keys), f"{time.time() - t_start:.0f}s", flush=True)
    jobs = [(k, {c: SIG[c][k] for c in COINS}, cuts) for k in keys]
    jobs.sort(key=lambda j: -sum(len(j[1][c]["t"]) for c in COINS))
    rows = []; TR = {}
    with Pool(4, initializer=init) as P:
        for key, res in P.imap_unordered(run_set, jobs):
            for row, T in res:
                rows.append(row)
                if T is not None: TR[tuple(row[k] for k in ("fam", "sub", "tf", "entry", "exit", "src", "regime", "session", "scope"))] = T
            print("done", key, f"{time.time() - t_start:.0f}s", flush=True)
    out["n_rows"] = len(rows)
    # ---- 3. choose on IS, report OOS ----
    def rk(r): return tuple(r[k] for k in ("fam", "sub", "tf", "entry", "exit", "src", "regime", "session", "scope"))
    surv = lambda r: r["IS"]["avgR"] is not None and r["IS"]["avgR"] > 0 and r["OOS"]["n"] >= 40 and r["OOS"]["avgR"] > 0
    IDX = {rk(r): r for r in rows}
    def tstat(r):
        T = TR.get(rk(r)); cut = cuts[r["regime"]]
        if T is None: return -9
        x = T[T[:, 0] < cut][:, 2]; return float(x.mean() / (x.std(ddof=1) + 1e-12) * np.sqrt(len(x))) if len(x) > 2 else -9
    out["chosen"] = {}; out["family_best"] = {}; out["both_positive"] = {}; out["chosen_alt"] = {}
    for scope in ("BTC", "ALL"):
        for rg in REGIMES:
            for ses in SESSIONS:
                cand = [r for r in rows if r["src"] == "BTC" and r["scope"] == scope and r["regime"] == rg and r["session"] == ses and r["IS"]["n"] >= 40]
                if not cand: continue
                best = max(cand, key=lambda r: r["IS"]["avgR"]); k = f"{scope}|{rg}|{ses}"
                c80 = [r for r in cand if r["IS"]["n"] >= 80]
                b80 = max(c80, key=lambda r: r["IS"]["avgR"]) if c80 else None; bt = max(cand, key=tstat)
                out["chosen_alt"][k] = {nm: dict(b, survives=surv(b), t_IS=round(tstat(b), 2)) for nm, b in (("best_avg_ISn80", b80), ("best_tstat_ISn40", bt)) if b}
                out["chosen"][k] = dict(best, survives=surv(best))
                top = sorted(cand, key=lambda r: -r["IS"]["avgR"])[:10]
                out["chosen"][k]["top10_by_IS"] = [dict(v=f"{r['fam']}/{r['sub']}/{r['tf']}m/{r['entry']}/{r['exit']}", IS=r["IS"], OOS=r["OOS"]) for r in top]
                bp = [r for r in cand if surv(r)]
                out["both_positive"][k] = dict(variants=len(cand), positive_IS=sum(r["IS"]["avgR"] > 0 for r in cand), survive=len(bp),
                                               best_oos=[dict(v=f"{r['fam']}/{r['sub']}/{r['tf']}m/{r['entry']}/{r['exit']}", IS=r["IS"], OOS=r["OOS"], all=r["all"])
                                                         for r in sorted(bp, key=lambda r: -r["IS"]["avgR"])[:8]])
                for fam in ("bounce", "reject", "breakdown", "lowerhigh", "session", "failvwap"):
                    cf = [r for r in cand if r["fam"] == fam]
                    if cf:
                        b = max(cf, key=lambda r: r["IS"]["avgR"]); out["family_best"][f"{k}|{fam}"] = dict(v=f"{b['sub']}/{b['tf']}m/{b['entry']}/{b['exit']}",
                                                                                                            IS=b["IS"], OOS=b["OOS"], all=b["all"], survives=surv(b))
                print("chosen", k, out["chosen"][k]["fam"], out["chosen"][k]["sub"], out["chosen"][k]["tf"], out["chosen"][k]["entry"], out["chosen"][k]["exit"],
                      out["chosen"][k]["IS"], out["chosen"][k]["OOS"], "SURVIVES" if out["chosen"][k]["survives"] else "no", "| both+:", out["both_positive"][k]["survive"], "/", len(cand), flush=True)
    # ---- 3b. robustness + 4. compounding for every IS-chosen survivor and the IS-best surviving variant per family ----
    S_ = {}
    for k, r in out["chosen"].items():
        if r["survives"]: S_[rk(r)] = r
    for k, d in out["chosen_alt"].items():
        for nm, r in d.items():
            if r["survives"]: S_[rk(r)] = IDX[rk(r)]
    for k, r in out["family_best"].items():
        if r["survives"]:
            scope, rg, ses, fam = k.split("|"); sub, tf, entry, ex = r["v"].split("/")
            key = (fam, sub, int(tf[:-1]), entry, ex, "BTC", rg, ses, scope); S_[key] = IDX[key]
    out["survivors"] = []
    for key, r in S_.items():
        T = TR[key]; fam, sub, tf, entry, ex, src, rg, ses, scope = key; cut = cuts[rg]
        legs_ = []
        for L in out["legs"]:
            a = int(dt.datetime.strptime(L["start"], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp() * 1000); b = a + L["days"] * DAY
            legs_.append(dict(leg=f"{L['start']}..{L['end']}", **stats(T[(T[:, 0] >= a) & (T[:, 0] < b)])))
        coin = {c: stats(T[T[:, 5] == i]) for i, c in enumerate(COINS)}
        alone = {c: dict(BTCregime=IDX[(fam, sub, tf, entry, ex, "BTC", rg, ses, c)]["all"],
                         own=(IDX[(fam, sub, tf, entry, ex, "own", rg, ses, c)]["all"] if (c != "BTC" and rg != "none") else None)) for c in COINS}
        nofilter = IDX[(fam, sub, tf, entry, ex, "BTC", "none", ses, scope)]
        To = T[T[:, 0] >= cut]; oos_days = (t1 - cut) / DAY; oos_regdays = int((regdays[rg] >= cut // DAY).sum())
        comp = {}
        for lev in (3.0, 5.0, 10.0):
            full = compound(T, lev=lev); oos = compound(To, lev=lev)
            g_cal = oos["final"] ** (1 / max(oos_days, 1)) - 1; g_reg = oos["final"] ** (1 / max(oos_regdays, 1)) - 1
            comp[f"{lev:g}x"] = dict(full=full, oos=oos, oos_daily_pct_calendar=round(g_cal * 100, 3), oos_daily_pct_regime_day=round(g_reg * 100, 3),
                                     usd_per_day_40=round(40 * g_cal, 3), usd_per_day_1000=round(1000 * g_cal, 2),
                                     usd_per_regime_day_40=round(40 * g_reg, 3), usd_per_regime_day_1000=round(1000 * g_reg, 2))
        kinds = {k2: int((T[:, 6] == i).sum()) for i, k2 in enumerate(("target", "stop", "time"))}
        out["survivors"].append(dict(rule="/".join(map(str, key)), all=r["all"], IS=r["IS"], OOS=r["OOS"], exits=kinds,
                                     per_day_calendar=round(len(T) / ((t1 - t0) / DAY), 2), per_regime_day=round(len(T) / max(len(regdays[rg]), 1), 2),
                                     oos_days=round(oos_days), oos_regime_days=oos_regdays, legs=legs_, per_coin_in_book=coin, coin_alone=alone,
                                     same_rule_no_regime=dict(all=nofilter["all"], IS=nofilter["IS"], OOS=nofilter["OOS"]), compound=comp))
        print("SURVIVOR", "/".join(map(str, key)), r["all"], r["IS"], r["OOS"], legs_, comp["3x"], flush=True)
    out["rows"] = rows; out["tested"] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()); out["runtime_s"] = round(time.time() - t_start)
    json.dump(out, open(os.path.join(HERE, "bearshorts-results.json"), "w"), default=str)
    print("runtime", out["runtime_s"], "s")

FINAL = [("breakdown", "wide", 15, "maker", "3.0", "BTC", "e", "alex", "ALL"), ("breakdown", "wide", 15, "maker", "3.0", "BTC", "b", "alex", "ALL"),
         ("session", "first_low@16:30", 5, "taker", "time", "BTC", "b", "24/7", "ALL"), ("session", "first_low@16:30", 5, "maker", "time", "BTC", "b", "24/7", "ALL")]
def fixed_notional(T, lev, floor=0.06):
    """Leverage-equivalent sizing: notional = lev x equity on every trade (risk = lev x stop distance), -6% Athens-day floor."""
    eq = 1.0; peak = 1.0; dd = 0.0; day = None; d0 = 1.0; worst = 0.0
    for x in T.tolist():
        dk = dt.datetime.fromtimestamp(x[0] / 1000, TZ).date()
        if dk != day: day = dk; d0 = eq
        if eq <= d0 * (1 - floor): continue
        rf = lev * x[3] * x[4]; worst = max(worst, rf); eq *= 1 + x[2] * rf; eq = max(eq, 0.0); peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
    return dict(final=round(eq, 4), maxdd_pct=round(dd * 100, 1), max_risk_pct_one_trade=round(worst * 100, 2))

def sizing():
    """The final rules again (same code path), sized three ways: 1.5% risk capped at 3/5/10x notional, and fixed 3/5/10x notional."""
    init(); t1 = int(max(G[c]["t"][-1] for c in COINS)); out = {}
    hours = np.arange((int(G["BTC"]["t"][0]) // DAY + 50) * 24, t1 // 3_600_000) * 3_600_000; Hf = G["REG"]["BTC"].flags(hours); cuts = {}
    for rg in REGIMES:
        dset = np.unique(hours[Hf[rg]] // DAY); cuts[rg] = int(dset[int(len(dset) * 2 / 3)]) * DAY
    SIG = {c: families(G[c]) for c in COINS}; done = {}
    for key in FINAL:
        k3 = key[:3]
        if k3 not in done: done[k3] = dict((tuple(r[k] for k in ("fam", "sub", "tf", "entry", "exit", "src", "regime", "session", "scope")), T) for r, T in run_set((k3, {c: SIG[c][k3] for c in COINS}, cuts))[1])
        T = done[k3][key]; cut = cuts[key[6]]; To = T[T[:, 0] >= cut]; days = (t1 - T[0, 0]) / DAY; odays = (t1 - cut) / DAY
        r = dict(n=len(T), stop_pct_median=round(float(np.median(T[:, 3])) * 100, 3), stop_pct_p90=round(float(np.percentile(T[:, 3], 90)) * 100, 3))
        for lev in (3.0, 5.0, 10.0):
            a = compound(T, lev=lev); b = compound(To, lev=lev); g = b["final"] ** (1 / odays) - 1
            r[f"risk1.5%_cap{lev:g}x"] = dict(full=a, oos=b, usd_day_40=round(40 * g, 3), usd_day_1000=round(1000 * g, 2))
            a = fixed_notional(T, lev); b = fixed_notional(To, lev); g = b["final"] ** (1 / odays) - 1
            r[f"fixed_{lev:g}x_notional"] = dict(full=a, oos=b, usd_day_40=round(40 * g, 3), usd_day_1000=round(1000 * g, 2))
        # simple expectancy: avg R x trades/day x $ risked per trade (1.5% of the account)
        r["expect_usd_day_40"] = round(float(To[:, 2].mean()) * len(To) / odays * 0.015 * 40, 3); r["expect_usd_day_1000"] = round(float(To[:, 2].mean()) * len(To) / odays * 0.015 * 1000, 2)
        r["trades_per_day_oos"] = round(len(To) / odays, 3); r["oos_from"] = dt.datetime.fromtimestamp(cut / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
        out["/".join(map(str, key))] = r; print("/".join(map(str, key)), json.dumps(r), flush=True)
    json.dump(out, open(os.path.join(HERE, "bearshorts-sizing.json"), "w"), indent=1)

if __name__ == "__main__":
    if sys.argv[1:] == ["sizing"]: sizing()
    else: main()
