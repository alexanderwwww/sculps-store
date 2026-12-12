# Smart-wallet study library (25 Nov 2026). Reads the pickles of sw_load.py.
# Execution model = tourney.py Trade: entry at the first chain price >= signal + 9 s; TP/SL/time checked on every later print;
# exit filled at the first price >= decision + 9 s; a coin whose trades stop sells at its last price; cost off the gross.
# Signal model = tourney.py s_kol: each listed wallet's FIRST buy on the coin; fires at the first trade where >= k listed wallets
# bought within the window and the coin is >= MIN_AGE old (tourney's --min-age gate, applied to every system).
import numpy as np
from collections import defaultdict

LAG = 9.0
CAP = 3.0          # gross capped at +300% (bad prints; the count of capped trades is reported)

def born_of(c, d, trust_born):
    if np.isfinite(c["born"]): return c["born"]
    if trust_born: return None                      # tourney feeds: only coins born after START are traded
    return c["first"] if c["first"] - d["t0"] > 120 else c["first"] - 3600  # rec files: missed create -> first print; seen at start -> old

def sim(c, ts, tp=0.5, sl=-0.3, hold=1800, exit_at=None, t_end=None):
    """One paper trade. exit_at: an extra decision time (e.g. the 2nd listed wallet's sell). Returns (gross, capped, exit_why) or None."""
    t, px = c["t"], c["px"]; n = len(t)
    i0 = int(np.searchsorted(t, ts + LAG, "left"))
    if i0 >= n: return None
    e, tin = px[i0], t[i0]
    j = int(np.searchsorted(t, tin + hold, "left"))  # first print at/after the time limit
    k1 = min(j + 1, n)
    r = px[i0 + 1:k1] / e - 1; tt = t[i0 + 1:k1]
    cond = (r >= tp) | (r <= sl) | (tt - tin >= hold)
    if exit_at is not None: cond |= tt >= exit_at
    hit = np.flatnonzero(cond)
    if len(hit):
        k = hit[0]; dec = tt[k]
        why = "tp" if r[k] >= tp else "sl" if r[k] <= sl else ("wallets" if exit_at is not None and tt[k] >= exit_at and tt[k] - tin < hold else "time")
        f = int(np.searchsorted(t, dec + LAG, "left"))
        if f >= n:
            if t_end is not None and t_end - t[-1] < 120: return None   # the recording ended, not the coin: unknown
            f = n - 1
        g = px[f] / e - 1
    else:
        if t_end is not None and t_end - t[-1] < 120: return None
        g = px[-1] / e - 1; why = "end"
    return (min(g, CAP), g > CAP, why)

def first_buys(c, W, smin=0.0):
    """[(time, uid, sol, idx)] of each listed wallet's first buy on this coin (a wallet counts only if that buy >= smin SOL)."""
    m = c["b"] & np.isin(c["u"], W)
    out = {};
    for i in np.flatnonzero(m):
        u = c["u"][i]
        if u not in out: out[u] = (c["t"][i], u, c["sol"][i], i)
    return sorted(x for x in out.values() if x[2] >= smin)

def cluster_signal(c, born, ev, k, win, min_age):
    """First time >= born + min_age where >= k events fall inside [time - win, time] (checked at event times and at the age gate)."""
    if len(ev) < k: return None
    tg_i = int(np.searchsorted(c["t"], born + min_age, "left"))
    if tg_i >= len(c["t"]): return None
    tg = c["t"][tg_i]
    times = np.array([e[0] for e in ev])
    cands = [tg] + [x for x in times if x >= tg]
    for T in sorted(cands):
        if np.sum((times <= T) & (times >= T - win)) >= k: return T
    return None

def pullback(c, ts, pb, within=180, need_hi=0.0):
    """First print after ts (inside `within` s) that is pb under the highest print since ts (and that high >= need_hi over the ts price)."""
    t, px = c["t"], c["px"]; i = int(np.searchsorted(t, ts, "left")); j = int(np.searchsorted(t, ts + within, "right"))
    if i >= len(t): return None
    p0 = px[i]; seg = px[i:j]; mx = np.maximum.accumulate(seg)
    ok = (seg <= mx * (1 - pb)) & (mx >= p0 * (1 + need_hi))
    h = np.flatnonzero(ok)
    return t[i + h[0]] if len(h) else None

def ctx(c, ts):
    """Coin state at ts: mc (SOL), buyers in 60 s, top-10 holders' share, under 5-min high."""
    t = c["t"]; i = int(np.searchsorted(t, ts, "right"))
    if i == 0: return None
    px = c["px"][i - 1]; j60 = int(np.searchsorted(t, ts - 60, "left")); j300 = int(np.searchsorted(t, ts - 300, "left"))
    bu = c["u"][j60:i][c["b"][j60:i]]
    if "inv" not in c: c["uq"], c["inv"] = np.unique(c["u"], return_inverse=True)
    sg = np.where(c["b"][:i], c["tok"][:i], -c["tok"][:i])
    bal = np.bincount(c["inv"][:i], weights=sg)
    top = np.sort(bal[bal > 0])[-10:].sum() / 1e9
    return {"mc": px * 1e9, "buyers60": len(set(bu.tolist())), "top10": top, "dd5": px / c["px"][j300:i].max() - 1}

# ---------------------------------------------------------------- wallet scoring on training data
def trips(d, half_t):
    """Round trips per wallet (winners.py rule: first buy until 90%+ of bought tokens sold); net = out - in - 2% in."""
    W = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0, []])  # n, net, net_h1, net_h2, wins, holds
    for c in d["coins"].values():
        pos = {}
        for tt, b, s, k, u in zip(c["t"], c["b"], c["sol"], c["tok"], c["u"]):
            p = pos.get(u)
            if b:
                if p is None: p = pos[u] = [0.0, 0.0, 0.0, tt, 0.0]
                p[0] += k; p[1] += s; p[4] = max(p[4], p[0])
            elif p is not None:
                p[0] -= k; p[2] += s
                if p[0] <= 0.1 * p[4]:
                    net = p[2] - p[1] * 1.02; w = W[u]; w[0] += 1; w[1] += net; w[2 if p[3] < half_t else 3] += net; w[4] += net > 0; w[5].append(tt - p[3])
                    del pos[u]
    return W

def follow_scores(d, trust_born, tp=0.5, sl=-0.3, hold=1800, min_age=60):
    """For each wallet: our simulated net (gross - 6%) following its FIRST buy on each coin, 9 s late, age gate as tourney."""
    S = defaultdict(list)  # u -> [(t, gross)]
    for c in d["coins"].values():
        born = born_of(c, d, trust_born)
        if born is None: continue
        seen = set(); t = c["t"]
        for i in np.flatnonzero(c["b"]):
            u = c["u"][i]
            if u in seen: continue
            seen.add(u)
            ts = max(t[i], born + min_age)
            r = sim(c, ts, tp, sl, hold, t_end=d["t1"])
            if r: S[u].append((ts, r[0]))
    return S
