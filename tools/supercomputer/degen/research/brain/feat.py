# brain features (25 Nov 2026): the "picture" a trader's eye reads at one moment on one coin, from the last 300 s of prints only.
# Shared by research/brain/build.py (replay) and tourney.py system "brain" (live), so the model sees the same numbers in both.
# Inputs: numpy arrays of the coin's prints with t in (tc-300, tc]: T time, B buy 1/0, S SOL, P price after the trade, U wallet id
# (any hashable ints/strings); scalars: age_s, mc_sol (px x the mint's real supply), amm (PumpSwap 1/0), mayhem 1/0, kimp (median
# |ln move| per SOL of the last 50 prints = pool depth), dev_sold (creator sold anything so far 1/0).
import numpy as np
LAGS = (5, 10, 15, 30, 60, 120, 180, 300)
NAMES = ([f"r{L}" for L in LAGS] + ["dd60", "dd300", "up60", "up300", "t_hi300", "t_lo300"] +
         [f"bar{i}" for i in range(1, 7)] + ["bar_rng_max", "bar_rng_last", "hl4", "low_slope", "high_slope", "n_green10"] +
         ["v0_15", "v15_30", "v30_60", "v60_120", "v120_300", "vacc", "bs30", "bs60", "bs300", "n60", "n300", "net60",
          "ub60", "ub300", "us60", "big300", "top3_300", "avgbuy60", "maxbuy60", "new_ub60"] +
         ["age", "mc", "curve", "amm", "mayhem", "kimp", "dev_sold"])
GRAD_MC = 410.0  # SOL market cap where a pump.fun curve completes (approx.; curve % is only a scaled cap for the model)

def _px_at(T, P, t, p0):
    i = np.searchsorted(T, t, side="right") - 1
    return P[i] if i >= 0 else p0

def feats(tc, T, B, S, P, U, age_s, mc_sol, amm, mayhem, kimp, dev_sold):
    px = P[-1]; lp = np.log(px); p0 = P[0]
    f = [lp - np.log(_px_at(T, P, tc - L, p0)) for L in LAGS]
    m60 = T > tc - 60
    hi60, lo60 = P[m60].max() if m60.any() else px, P[m60].min() if m60.any() else px
    ih, il = int(np.argmax(P)), int(np.argmin(P))
    f += [lp - np.log(hi60), lp - np.log(P[ih]), lp - np.log(lo60), lp - np.log(P[il]), tc - T[ih], tc - T[il]]
    # 30 s bars over the last 300 s, oldest first; an empty bar carries the previous close
    edges = tc - 300 + 30 * np.arange(11)
    idx = np.searchsorted(T, edges, side="right")
    cl, hi, lo = [], [], []; prev = p0
    for k in range(10):
        a, b = idx[k], idx[k + 1]
        if b > a: seg = P[a:b]; o = prev; c = seg[-1]; h = max(seg.max(), o); l = min(seg.min(), o)
        else: o = c = h = l = prev
        cl.append(c); hi.append(h); lo.append(l); prev = c
    cl, hi, lo = np.log(cl), np.log(hi), np.log(lo)
    op = np.r_[np.log(p0), cl[:-1]]
    br = cl - op
    f += list(br[-6:][::-1])  # bar1 = the latest 30 s
    rng = hi - lo
    f += [rng.max(), rng[-1], float(sum(lo[k] > lo[k - 1] for k in range(6, 10))),
          np.polyfit(np.arange(5), lo[-5:], 1)[0], np.polyfit(np.arange(5), hi[-5:], 1)[0], float((br > 0).sum())]
    age = tc - T
    def vol(a, b, side=None):
        m = (age >= a) & (age < b)
        if side is not None: m &= (B == side)
        return S[m].sum()
    v = [vol(0, 15), vol(15, 30), vol(30, 60), vol(60, 120), vol(120, 301)]
    v60 = v[0] + v[1] + v[2]
    def bs(L):
        m = age < L; tot = S[m].sum(); return S[m & (B == 1)].sum() / tot if tot > 0 else 0.5
    f += list(np.log1p(v)) + [np.log((v60 + 0.1) / (v[3] + 0.1)), bs(30), bs(60), bs(300 + 1), float(m60.sum()), float(len(T)),
                              S[m60 & (B == 1)].sum() - S[m60 & (B == 0)].sum()]
    bm60 = m60 & (B == 1); bm = B == 1
    ub60 = set(U[bm60].tolist()); ub300 = U[bm]
    early = set(U[(B == 1) & (age >= 60)].tolist())
    if bm.any():
        uu, inv = np.unique(ub300, return_inverse=True); w = np.bincount(inv, weights=S[bm]); tot = w.sum()
        ws = np.sort(w)[::-1]; big = ws[0] / tot if tot > 0 else 0; top3 = ws[:3].sum() / tot if tot > 0 else 0
    else: big = top3 = 0.0; uu = []
    sb = S[bm60]
    f += [float(len(ub60)), float(len(uu)), float(len(set(U[m60 & (B == 0)].tolist()))), big, top3,
          sb.mean() if len(sb) else 0.0, sb.max() if len(sb) else 0.0, float(len(ub60 - early))]
    curve = 1.0 if amm else min(max((mc_sol - 28.0) / (GRAD_MC - 28.0), 0.0), 1.0)
    f += [np.log1p(age_s), np.log(max(mc_sol, 1e-3)), curve, float(amm), float(mayhem), np.log(max(kimp, 1e-6)), float(dev_sold)]
    return np.array(f, dtype=np.float32)
