from bt import *
def ema(x, n):
    a = 2 / (n + 1); out = np.empty_like(x); out[0] = x[0]
    for i in range(1, len(x)): out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out
def atr(b, n=14):
    h, l, c = b["h"], b["l"], b["c"]; pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return np.convolve(tr, np.ones(n) / n, "full")[:len(tr)]
def tfbars(p, tf):
    return p if tf == 1 else resample(p, tf)

# ---------- CRT: previous N-minute block range, a sweep of its low, a close back inside -> long to the far side ----------
def crt(p, col, tf=1, N=60, tgt="far", hold_blocks=1):
    b = tfbars(p, tf);
    if b is None: return []
    B = 60 * tf; blk = (b["t"] // (N * 60)).astype(np.int64); out = []
    m1 = lambda i: min(i * tf + tf - 1, len(p["c"]) - 1)
    starts = np.flatnonzero(np.r_[True, blk[1:] != blk[:-1]])
    for k in range(1, len(starts)):
        s0, s1 = starts[k - 1], starts[k]; e1 = starts[k + 1] if k + 1 < len(starts) else len(b["c"])
        if s1 - s0 < N // tf * 0.9: continue
        PH, PL = b["h"][s0:s1].max(), b["l"][s0:s1].min()
        if PH <= PL * 1.01: continue
        swept = None; swH = False
        for j in range(s1, e1):
            if b["h"][j] > PH: swH = True
            if b["l"][j] < PL: swept = b["l"][j] if swept is None else min(swept, b["l"][j])
            if swept is not None and not swH and b["c"][j] > PL:
                mid = (PH + PL) / 2; e = b["c"][j]
                if e >= mid: break
                if not alive(p, m1(j), 2000): break
                T = PH if tgt == "far" else mid
                rt = rt_cost(p, m1(j), col)
                if T / e - 1 < 3 * rt: break
                r = sim(b, p, j, swept * 0.995, T, int(hold_blocks * N / tf), col, B=B, m1idx=m1)
                if r: out.append(r)
                break
            if swH and swept is None: break  # took the high first: no long setup this block
    return out

# ---------- ORB: the first K minutes after migration (or after a volume burst): green -> long, stop at its low ----------
def orb(p, col, K=5, R=3.0, hold=60, mode="migr", burst_x=10, mode_entry="dir"):
    out = []; c = p["c"]; n = len(c)
    if mode == "migr":
        cr = int(__import__("calendar").timegm(__import__("time").strptime(p["created"], "%Y-%m-%dT%H:%M:%SZ")))
        if p["t"][0] - cr > 300: return out
        starts = [0]
    else:
        v = p["v"]; cs = np.r_[0, np.cumsum(v)]; starts = []; last = -10 ** 9
        for i in range(60, n - K - 1):
            base = (cs[i] - cs[i - 60]) / 60
            if v[i] >= burst_x * max(base, 50) and v[i] >= 5000 and i - last >= 120:
                starts.append(i); last = i
    for s in starts:
        if s + K >= n: continue
        oh, ol = p["h"][s:s + K].max(), p["l"][s:s + K].min(); o0, cK = p["o"][s], c[s + K - 1]
        if mode_entry == "dir":
            if cK <= o0: continue
            i = s + K - 1
        else:  # breakout: first close over the opening-range high within the next 2K minutes
            i = next((j for j in range(s + K, min(n, s + 3 * K)) if c[j] > oh), None)
            if i is None: continue
        e = c[i]; rt = rt_cost(p, i, col); risk_ = e - ol
        if risk_ <= 0: continue
        T = e + max(R * risk_, 3 * rt * e)
        r = sim(p, p, i, ol, T, hold, col)
        if r: out.append(r)
    return out

# ---------- X Scalper: BUY flip with a higher-timeframe trend filter, out on the SELL flip / stop / target ----------
_xs = {}
def xsd(p, key, b):
    k = (id(p), key)
    if k not in _xs: _xs[k] = xscalper([{"t": b["t"][i], "o": b["o"][i], "h": b["h"][i], "l": b["l"][i], "c": b["c"][i], "v": b["v"][i]} for i in range(len(b["c"]))])
    return _xs[k]
def xsx(p, col, tf=1, trend="htf", stopk=2.0, tgtk=None, hold=120):
    b = tfbars(p, tf)
    if b is None or len(b["c"]) < 60: return []
    x = xsd(p, tf, b); d = np.array(x["dir"]); B = 60 * tf
    m1 = lambda i: min(i * tf + tf - 1, len(p["c"]) - 1)
    sell = np.zeros(len(d), bool); buys = []
    for s in x["signals"]:
        if s["side"] == "SELL": sell[s["i"]] = True
        else: buys.append(s["i"])
    if trend == "htf":
        htf = {1: 5, 5: 15}[tf]; hb = tfbars(p, htf); hd = np.array(xsd(p, htf, hb)["dir"])
        k = htf // tf
        def ok(i):  # the last CLOSED higher-tf bar
            j = (i + 1) // k - 1; return j >= 0 and hd[j] == 1
    elif trend == "ema":
        e50 = ema(b["c"], 50); ok = lambda i: b["c"][i] > e50[i]
    else: ok = lambda i: True
    A = atr(b); out = []; busy = -1
    for i in buys:
        if i <= busy or i < 30 or not ok(i) or not alive(p, m1(i), 2000): continue
        e = b["c"][i]; rt = rt_cost(p, m1(i), col)
        stop = e - stopk * A[i]
        T = None if tgtk is None else e * (1 + max(tgtk * A[i] / e, 3 * rt))
        if tgtk is None and stopk * A[i] / e < 0: continue
        r = sim(b, p, i, stop, T, int(hold / tf), col, exit_sig=sell, B=B, m1idx=m1)
        if r: out.append(r); busy = r[1]
    return out
