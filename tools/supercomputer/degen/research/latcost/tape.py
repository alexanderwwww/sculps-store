# Lag x cost grid (26 Nov 2026), shared tape + fills. The merged, de-duplicated chain tape from research/proven/load.py (trades.pkl,
# creates.pkl: 3.31M trades, 24 Nov 08:44 - 25 Nov 22:25 Athens). Fills as proven/sim.py / tourney.Trade but with the lag as a
# parameter and the cost left out: entry at the first print >= signal + LAG, exit decided on prints (TP / SL / time, or the copied
# wallet's sell), filled at the first print >= decision + LAG (a coin that stops trading sells at its last print); own impact per side
# for SIZE SOL = exp(k * SIZE / 2), k = median |ln move| per SOL of the coin's last 50 prints. Gross capped at +300%.
# The cost (every fee: platform, pool, priority, tip) is subtracted per grid cell: net = gross - COST.
import math, numpy as np, pandas as pd
SIZE = 0.5

class Tape:
    def __init__(s, pc_dir, mints=None):
        D = pd.read_pickle(pc_dir + "/trades.pkl")
        s.SPLIT = float(np.quantile(D.t.values, 0.6)); s.Q30 = float(np.quantile(D.t.values, 0.3)); s.T1 = float(D.t.max())
        s.C = pd.read_pickle(pc_dir + "/creates.pkl")
        s.D = D
        D = D.sort_values(["mint", "t"], kind="stable")
        m = D.mint.values; st = np.r_[0, np.flatnonzero(m[1:] != m[:-1]) + 1]; en = np.r_[st[1:], len(D)]
        t, px, sol, amm, may = D.t.values, D.px.values, D.sol.values, D.amm.values, D.mayhem.values
        s.c = {}
        for a, b in zip(st, en):
            if mints is not None and m[a] not in mints: continue
            p = px[a:b]; so = sol[a:b]
            lr = np.abs(np.diff(np.log(p), prepend=np.log(p[0])))
            imp = np.where(so >= 0.02, lr / np.maximum(so, 1e-9), np.nan); imp[0] = np.nan
            s.c[m[a]] = (t[a:b], p, imp, amm[a:b], may[a:b])
        s.kc = {}

    def slip(s, m, i):
        k = (m, i)
        if k in s.kc: return s.kc[k]
        imp = s.c[m][2][max(0, i - 120):i + 1]; imp = imp[~np.isnan(imp)][-50:]
        v = 1.0 if len(imp) == 0 else math.exp(min(float(np.median(imp)) * SIZE / 2, 1.0))
        s.kc[k] = v; return v

    def fill(s, m, t_sig, lag, exits, mirror_t=None):
        """exits: list of (tp, sl, hold, mirror) with None for off. Returns np.array of gross per exit, or None (no entry print)."""
        if m not in s.c: return None
        t, px, _, _, _ = s.c[m]; n = len(t)
        i = int(np.searchsorted(t, t_sig + lag))
        if i >= n: return None
        e = px[i]; ti = t[i]; si = s.slip(m, i)
        hmax = max(x[2] for x in exits)
        k = min(int(np.searchsorted(t, ti + hmax)) + 1, n)
        r = px[i + 1:k] / e - 1; tt = t[i + 1:k]
        out = np.empty(len(exits))
        for q, (tp, sl, hold, mir) in enumerate(exits):
            kh = int(np.searchsorted(tt, ti + hold))  # first print >= ti + hold within the window
            cand = []
            if kh < len(tt): cand.append(tt[kh])
            if tp is not None:
                h = np.flatnonzero(r[:kh + 1] >= tp)
                if len(h): cand.append(tt[h[0]])
            if sl is not None:
                h = np.flatnonzero(r[:kh + 1] <= sl)
                if len(h): cand.append(tt[h[0]])
            if mir and mirror_t is not None and mirror_t > t_sig:
                jm = int(np.searchsorted(t, mirror_t))
                if jm < n: cand.append(max(mirror_t, ti))
            if cand:
                dec = min(cand); x = min(int(np.searchsorted(t, dec + lag)), n - 1)
            else: x = n - 1
            out[q] = min(px[x] / s.slip(m, x) / (e * si) - 1, 3.0)
        return out

def stats(g, cost, ts=None):
    """g: gross array of one variant's trades. Returns n, win, avg %, net SOL at SIZE, net without the best 3."""
    if len(g) == 0: return {"n": 0, "win": 0.0, "avg": 0.0, "sol": 0.0, "wo3": 0.0}
    net = g - cost; s = np.sort(net)
    return {"n": int(len(g)), "win": round(float((net > 0).mean()), 3), "avg": round(float(net.mean() * 100), 2),
            "sol": round(float(net.sum() * SIZE), 3), "wo3": round(float(s[:-3].sum() * SIZE), 3) if len(s) > 3 else 0.0}
