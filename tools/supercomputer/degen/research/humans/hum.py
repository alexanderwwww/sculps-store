# Human patterns (YouTube/written guides, 25 Nov 2026) on the merged recordings (proven/trades.pkl, 3.31M trades).
# Fills via degen/research/proven/sim.py: entry first print >= signal + 9 s, exit first print >= decision + 9 s, own impact at 0.5 SOL,
# 6% on the curve, 3-5.6% on PumpSwap by cap. Non-mayhem coins only. One trade per coin per variant (its first signal).
# TRAIN = before the 60% time quantile (25 Nov 11:53 UTC), TEST = after.   python3 hum.py PKL_DIR OUT.json
import sys, json, itertools, math, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen/research/proven")
import sim
D = pd.read_pickle(sys.argv[1] + "/trades.pkl"); D = D[D.mayhem == 0].sort_values("t", kind="stable").reset_index(drop=True)
CR = pd.read_pickle(sys.argv[1] + "/creates.pkl").set_index("mint")
SPLIT = float(np.quantile(D.t.values, 0.6))
C = sim.Coins(D)
K = 30 * 1.073e9
def prog(px): return (np.sqrt(K * px) - 30) / 85
BAR = 15.0
coins = {}
for m, g in D.groupby("mint", sort=False):
    if len(g) < 20: continue
    t = g.t.values; px = g.px.values; sol = g.sol.values; buy = g.buy.values; amm = g.amm.values; user = g.user.values
    born = CR.t[m] if m in CR.index else None
    b = ((t - t[0]) // BAR).astype(int); nb = b[-1] + 1
    o = np.full(nb, np.nan); h = np.full(nb, np.nan); l = np.full(nb, np.nan); c = np.full(nb, np.nan); v = np.zeros(nb); bv = np.zeros(nb)
    np.add.at(v, b, sol); np.add.at(bv, b, sol * buy)
    first = np.r_[True, b[1:] != b[:-1]]; last = np.r_[b[1:] != b[:-1], True]
    o[b[first]] = px[first]; c[b[last]] = px[last]
    hs = pd.Series(px).groupby(b).max(); ls = pd.Series(px).groupby(b).min(); h[hs.index] = hs.values; l[ls.index] = ls.values
    cc = pd.Series(c).ffill().values; o = np.where(np.isnan(o), cc, o); h = np.where(np.isnan(h), cc, h); l = np.where(np.isnan(l), cc, l)
    coins[m] = dict(t=t, px=px, sol=sol, buy=buy, amm=amm, user=user, born=born, t0=t[0], o=o, h=h, l=l, c=cc, v=v, bv=bv,
                    creator=g.creator.values[0])
import os
if os.environ.get("SMOKE"): coins = dict(list(coins.items())[:int(os.environ["SMOKE"])])
print("coins", len(coins), "split", SPLIT, flush=True)

def bar_t(cn, k): return cn["t0"] + (k + 1) * BAR  # bar k closes here

# ---------------------------------------------------------------- the patterns (each yields (t_sig, exits_override or None))
def flag(cn, pole_min, fmin, fmax, retr_lo, retr_hi, vr, bm):
    """Bull flag: pole (+pole_min within <= 8 bars = 2 min), flag fmin-fmax bars under the pole top retracing retr_lo-retr_hi of the pole
    on flag volume <= vr x pole volume per bar, breakout close above every flag high on volume >= bm x the flag's per-bar average."""
    h, l, c, v = cn["h"], cn["l"], cn["c"], cn["v"]
    for k in range(fmin + 3, min(len(c), 480)):  # first 2 h of the coin (scan cost)
        w0 = max(0, k - fmax - 1); seg = h[w0:k]
        b = w0 + int(np.argmax(seg)); nf = k - 1 - b
        if nf < fmin or nf > fmax: continue
        a0 = max(0, b - 8); L0 = l[a0:b + 1].min(); H = h[b]
        if H / L0 - 1 < pole_min: continue
        FL = l[b + 1:k].min(); retr = (H - FL) / (H - L0)
        if not retr_lo <= retr <= retr_hi: continue
        a = a0 + int(np.argmin(l[a0:b + 1]))
        pv = v[a:b + 1].mean(); fv = v[b + 1:k].mean()
        if fv > vr * pv: continue
        if c[k] <= h[b + 1:k].max() or v[k] < bm * max(fv, 1e-9): continue
        return bar_t(cn, k), {"stop": FL / c[k] - 1, "mm": (H - L0) / c[k]}
    return None

def curve_cross(cn, p, max_age=None, min_age=60, vol60=0.0):
    """KOTH / velocity / final stretch: the first curve print whose progress crosses p (coin >= min_age s old, and <= max_age)."""
    if cn["born"] is None: return None
    t, px, amm, sol = cn["t"], cn["px"], cn["amm"], cn["sol"]
    pr = prog(px); idx = np.where((amm == 0) & (pr >= p))[0]
    if not len(idx): return None
    i = idx[0]; age = t[i] - cn["born"]
    if max_age is not None and age > max_age: return None
    if age < min_age:
        return None
    if vol60 and sol[(t >= t[i] - 60) & (t <= t[i])].sum() < vol60: return None
    return t[i], None

def mig_reclaim(cn, dip, wait):
    """Migration-line reclaim (gist.ly ZiOn5jBKixg): after graduation, price dips >= dip under the graduation cap, then a print back above it."""
    t, px, amm = cn["t"], cn["px"], cn["amm"]
    ia = np.where(amm == 1)[0]
    if not len(ia) or not (amm == 0).any(): return None
    G = 411e-9 * 1.0  # graduation cap 411 SOL as px (measured: median last curve mc 410.9 SOL)
    j0 = ia[0]; dipped = False
    for j in range(j0, len(t)):
        if amm[j] != 1: continue
        if t[j] - t[j0] > wait: return None
        if px[j] <= G * (1 - dip): dipped = True
        elif dipped and px[j] >= G: return t[j], None
    return None

def devbuy(cn, smin):
    """Dev's opening buy >= smin SOL (gengengen, dev.to): signal at the create."""
    if cn["born"] is None: return None
    t, user, buy, sol = cn["t"], cn["user"], cn["buy"], cn["sol"]
    sel = (user == cn["creator"]) & (buy == 1) & (t <= cn["born"] + 2)
    if sol[sel].sum() >= smin: return cn["born"], None
    return None

def dbl_bottom(cn, drop, bounce, tol):
    """Double bottom (W): >= drop under a prior high, low1, bounce >= bounce to the neckline, low2 within tol of low1, close over the neckline."""
    h, l, c = cn["h"], cn["l"], cn["c"]; n = len(c)
    for k in range(8, n):
        w0 = max(0, k - 80); seg_l = l[w0:k]
        i1 = w0 + int(np.argmin(seg_l)); L1 = l[i1]
        if h[max(0, i1 - 40):i1 + 1].max() / L1 - 1 < drop / (1 - drop) * 1.0: continue
        if k - i1 < 4: continue
        nk = i1 + 1 + int(np.argmax(h[i1 + 1:k])); N = h[nk]
        if N / L1 - 1 < bounce or k - nk < 2: continue
        L2 = l[nk + 1:k].min()
        if abs(L2 / L1 - 1) > tol: continue
        if c[k] > N and c[k - 1] <= N: return bar_t(cn, k), {"stop": min(L1, L2) * 0.97 / c[k] - 1, "mm": (N - L1) / c[k]}
    return None

def ema_cross(cn, fast, slow, vmin, mc_lo=100, mc_hi=2000, fees_vol=25, max_age=4200):
    """EMA cross on 15 s bars: EMA fast crosses above EMA slow at a bar close, close above both, bar volume >= vmin SOL,
    cap 100-2000 SOL, >= fees_vol SOL traded so far (global fees ~0.3 SOL), coin <= 70 min old."""
    if cn["born"] is None: return None
    c, v = cn["c"], cn["v"]
    if len(c) < slow + 2: return None
    ef = pd.Series(c).ewm(span=fast, adjust=False).mean().values; es = pd.Series(c).ewm(span=slow, adjust=False).mean().values
    cumv = np.cumsum(v)
    for k in range(slow, len(c)):
        if ef[k] > es[k] and ef[k - 1] <= es[k - 1] and c[k] > ef[k] and v[k] >= vmin and cumv[k] >= fees_vol:
            T = bar_t(cn, k)
            if T - cn["born"] > max_age: return None
            mc = c[k] * 1e9
            if mc_lo <= mc <= mc_hi: return T, None
    return None

SOL_USD = 70.0  # 25 Nov 2026 (scalp SKILL: "SOL $70")
def round_break(cn, level_usd, base_min, vol60):
    """Psychological level (starwifpump): the coin sat under a round cap for >= base_min s (first came within 10% of it), then a print
    >= 2% over it with >= vol60 SOL traded in the last 60 s."""
    t, px, sol = cn["t"], cn["px"], cn["sol"]
    L = level_usd / SOL_USD / 1e9
    near = np.where(px >= 0.9 * L)[0]
    if not len(near): return None
    i0 = near[0]
    if px[:i0 + 1].max() > L: return None
    over = np.where((px >= 1.02 * L) & (t - t[i0] >= base_min))[0]
    if not len(over): return None
    i = over[0]
    if px[i0:i].max() > 1.02 * L: return None  # broke earlier, before the base was long enough: not this setup
    if sol[(t >= t[i] - 60) & (t <= t[i])].sum() < vol60: return None
    return t[i], None

def vol_anomaly(cn, mult, body, red):
    """Volume anomaly (Rainy Rave): a 1 m bar whose volume is >= mult x the average of the 10 bars before, with a small body
    (|close/open - 1| <= body) and red (sellers hit it, price held: absorption) when red=1; buy at the bar's close."""
    o, c, v = cn["o"], cn["c"], cn["v"]; n = len(c) // 4
    if n < 12: return None
    O = o[0:n * 4:4]; Cc = c[3:n * 4:4]; V = v[:n * 4].reshape(n, 4).sum(1)
    for k in range(10, n):
        avg = V[k - 10:k].mean()
        if avg < 0.5 or V[k] < mult * avg: continue
        if abs(Cc[k] / O[k] - 1) > body: continue
        if red and not Cc[k] < O[k]: continue
        return cn["t0"] + (k + 1) * 60, None
    return None

PATTERNS = {
    "flag": (flag, [dict(pole_min=pm, fmin=fm, fmax=fx, retr_lo=rl, retr_hi=rh, vr=vr, bm=bm)
                    for pm in (0.3, 0.6) for fm, fx in ((3, 8), (4, 16)) for rl, rh in ((0.2, 0.5), (0.38, 0.62)) for vr in (0.5, 0.8) for bm in (1.0, 1.5)]),
    "koth": (curve_cross, [dict(p=p, vol60=v) for p in (0.3, 0.4, 0.5) for v in (0, 5, 15)]),
    "velocity": (curve_cross, [dict(p=p, max_age=a) for p in (0.2, 0.3) for a in (180, 300)]),
    "final_stretch": (curve_cross, [dict(p=p, vol60=v) for p in (0.7, 0.8, 0.9) for v in (0, 10)]),
    "mig_reclaim": (mig_reclaim, [dict(dip=d, wait=w) for d in (0.05, 0.12, 0.25) for w in (900, 3600)]),
    "devbuy": (devbuy, [dict(smin=s) for s in (1, 2, 3)]),
    "ema_cross": (ema_cross, [dict(fast=f, slow=sl, vmin=vm) for f, sl in ((5, 13), (9, 21)) for vm in (0.5, 2, 5)]),
    "round_break": (round_break, [dict(level_usd=L, base_min=bm, vol60=v) for L in (20000, 50000, 100000) for bm in (120, 600) for v in (0, 10)]),
    "vol_anomaly": (vol_anomaly, [dict(mult=m, body=b, red=r) for m in (4, 8) for b in (0.03, 0.08) for r in (0, 1)]),
    "dbl_bottom": (dbl_bottom, [dict(drop=d, bounce=b, tol=tl) for d in (0.3, 0.5) for b in (0.1, 0.2) for tl in (0.03, 0.06)]),
}
EXITS = [dict(tp=tp, sl=sl, hold=hd) for tp in (0.15, 0.3, 0.5) for sl in (-0.1, -0.2, -0.35) for hd in (120, 300, 900)] + \
        [dict(tp=0.15, hold=1800), dict(tp=0.3, hold=1800), dict(trail=0.15, trail_arm=0.15, sl=-0.25, hold=1800)]

def stats(R):
    if not R: return {"n": 0}
    net = np.array([r["net"] for r in R]); s = np.sort(net)
    return {"n": len(R), "win": round(float((net > 0).mean()), 3), "avg": round(float(net.mean() * 100), 2),
            "sol": round(float(net.sum() * sim.SIZE), 3), "wo3": round(float(s[:-3].sum() * sim.SIZE), 3) if len(s) > 3 else None}

out = []
for pname, (fn, grid) in PATTERNS.items():
    if os.environ.get("PAT") and pname not in os.environ["PAT"].split(","): continue
    sl = os.environ.get("SLICE")
    if sl: lo, hi = map(int, sl.split(":")); grid = grid[lo:hi]
    for prm in grid:
        sigs = []
        for m, cn in coins.items():
            r = fn(cn, **prm)
            if r: sigs.append((m, r[0], r[1]))
        ex_list = list(EXITS)
        if pname in ("flag", "dbl_bottom"):
            ex_list += [dict(measured=1, hold=300), dict(measured=1, hold=900)]
        for ex in ex_list:
            R = {"tr": [], "te": []}
            for m, ts, ov in sigs:
                e = dict(ex)
                if e.pop("measured", None):
                    if not ov: continue
                    e["tp"] = max(0.1, ov["mm"]); e["sl"] = min(-0.05, ov["stop"])
                r = sim.trade(C, m, ts, e)
                if r: R["tr" if ts < SPLIT else "te"].append(r)
            te = R["te"]; Tm = np.median([r["t_sig"] for r in te]) if te else 0
            out.append({"pattern": pname, "prm": prm, "exit": ex, "train": stats(R["tr"]), "test": stats(te),
                        "test_h1": stats([r for r in te if r["t_sig"] < Tm]), "test_h2": stats([r for r in te if r["t_sig"] >= Tm])})
        print(pname, prm, "signals", len(sigs), flush=True)
json.dump(out, open(sys.argv[2], "w"))
