# Dynamic-exit study (26 Nov 2026), the shared core: the tape (load.py), the entry signals of the strongest systems, the exit
# components (each one = the first print where it would decide to sell) and the fills.
# Fills exactly as tourney.Trade: entry at the first print >= signal + 9 s at that print's own impact for 0.5 SOL; an exit decided
# on a print fills at the first print >= decision + 9 s. The coin's own end is respected as tourney.py ends it: rug (a print under
# 10% of the coin's peak after 120 s of age: sold at that print, no lag), stall (15 min without a print: last price), 3 h after
# birth (last price). A trade whose 30-min window touches one of OUR feed outages (no print of any coin for > 60 s) is dropped, as
# tourney.py keeps such trades off the board (blind). Cost: 6% on the curve; PumpSwap by cap (proven/sim.py table). Gross capped +300%.
import math, collections, datetime
import numpy as np, pandas as pd
from zoneinfo import ZoneInfo
LAG, SIZE, HOLD_MAX = 9.0, 0.5, 1800.0
FS_PX = (30 + 0.7 * 85) ** 2 / (30 * 1.073e9)
ATH = ZoneInfo("Europe/Athens")

class Tape:
    def __init__(s, d):
        Z = np.load(d + "/tape.npz", allow_pickle=True)
        for k in ("t", "mi", "buy", "sol", "tok", "px", "mc", "user", "amm", "mayhem"): setattr(s, k, Z[k])
        s.start = Z["start"]; s.stop = np.r_[s.start[1:], len(s.t)]; s.mints = Z["mints"]; s.users = Z["users"]
        s.k_of = {m: k for k, m in enumerate(s.mints)}
        C = pd.read_pickle(d + "/creates.pkl")
        s.born = dict(zip(C.mint.values, C.t.values))
        cr = C.creator.fillna("").values.astype(str); pos = np.searchsorted(s.users, cr); pos = np.minimum(pos, len(s.users) - 1)
        s.creator = {m: (int(p) if s.users[p] == c and c else -1) for m, c, p in zip(C.mint.values, cr, pos)}
        cr_t = collections.defaultdict(list)
        for m, c, t in zip(C.mint.values, cr, C.t.values):
            if c: cr_t[c].append(t)
        s.serial = {m: (bool(c) and any(t - 4 * 3600 <= x < t for x in cr_t[c])) for m, c, t in zip(C.mint.values, cr, C.t.values)}
        tu = np.sort(s.t); g = np.diff(tu); gi = np.flatnonzero(g > 60)
        s.gap_s, s.gap_e = tu[gi], tu[gi + 1]
        s.T0, s.T1 = float(tu[0]), float(tu[-1])
        s.qt = tu  # time quantiles by trade count (as research/latcost/tape.py)
        s.cc = {}
    def q(s, f): return float(s.qt[min(int(f * len(s.qt)), len(s.qt) - 1)])
    def blind(s, a, b):
        k = np.searchsorted(s.gap_e, a, side="right")
        return k < len(s.gap_s) and s.gap_s[k] < b

    def coin(s, m):
        if m in s.cc: return s.cc[m]
        k = s.k_of[m]; a, b = s.start[k], s.stop[k]
        t = s.t[a:b]; px = s.px[a:b]; sol = s.sol[a:b]; buy = s.buy[a:b]; usr = s.user[a:b]; tok = s.tok[a:b]
        lr = np.abs(np.diff(np.log(px), prepend=np.log(px[0])))
        imp = np.where(sol >= 0.02, lr / np.maximum(sol, 1e-9), np.nan); imp[0] = np.nan
        cs = np.r_[0, np.cumsum(sol)]; cb = np.r_[0, np.cumsum(sol * buy)]
        born = s.born.get(m, t[0]); cre = s.creator.get(m, -1)
        # balances before each print (holders, big-holder sells, dev sold out)
        bal = collections.defaultdict(float); hold = 0; H = np.zeros(len(t), np.int32); before = np.zeros(len(t)); devbal = np.zeros(len(t)); devbought = np.zeros(len(t))
        db = 0.0
        for j in range(len(t)):
            u = usr[j]; b0 = bal[u]; before[j] = b0
            b1 = b0 + (tok[j] if buy[j] else -tok[j]); bal[u] = b1; hold += int(b1 > 1) - int(b0 > 1); H[j] = hold
            if u == cre and buy[j]: db += tok[j]
            devbought[j] = db; devbal[j] = bal[cre] if cre >= 0 else 0.0
        peak = np.maximum.accumulate(px)
        may = np.maximum.accumulate(s.mayhem[a:b])
        c = dict(m=m, t=t, px=px, sol=sol, buy=buy, usr=usr, tok=tok, imp=imp, cs=cs, cb=cb, born=born, cre=cre, H=H, before=before,
                 devsold=(devbought > 0) & (devbal <= 1), peak=peak, may=may, amm=s.amm[a:b], mc=s.mc[a:b], kc={})
        rug = np.flatnonzero((px <= 0.1 * peak) & (t - born > 120))
        c["rug"] = int(rug[0]) if len(rug) else len(t)
        st = np.flatnonzero(np.diff(t) > 900)
        c["stall_after"] = st  # print q with no next print for 15 min: the coin ended there
        s.cc[m] = c
        return c

    def slip(s, c, i, size=SIZE):
        key = (i, size)
        if key in c["kc"]: return c["kc"][key]
        x = c["imp"][max(0, i - 120):i + 1]; x = x[~np.isnan(x)][-50:]
        v = 1.0 if len(x) == 0 else math.exp(min(float(np.median(x)) * size / 2, 1.0))
        c["kc"][key] = v; return v

    def cost(s, c, i):
        if not c["amm"][i]: return 0.06
        mc = c["mc"][i]
        return 0.056 if mc < 2000 else 0.047 if mc < 10000 else 0.03

# ---------------------------------------------------------------- the entry signals (each as tourney.py decides it)
def sig_final_stretch(T, m):
    c = T.coin(m)
    if m not in T.born: return []
    t, px = c["t"], c["px"]
    hit = np.flatnonzero(px >= FS_PX)
    if not len(hit): return []
    i = hit[0]
    # tourney decides on the first call at/over 70% once the coin is >= 60 s old (MIN_AGE): if the first crossing came earlier, the
    # first call already sees a previous peak >= 70% and the coin is skipped for good
    if t[i] - c["born"] < 60:
        return []
    if c["may"][i]: return []
    i0 = np.searchsorted(t, t[i] - 60, side="left")
    if c["cs"][i + 1] - c["cs"][i0] < 10: return []
    return [float(t[i])]

def cd_cond(T, c, j0=0):
    """crowd_dip's 4 conditions at every print (bool array) and its volume gate (5-min volume >= 1.4x the cap)."""
    t, px = c["t"], c["px"]; mc = px * 1e9
    s = pd.Series(px, index=pd.to_datetime(t, unit="s"))
    hi = s.rolling("300s", closed="both").max().values
    dd = px / hi - 1
    i300 = np.searchsorted(t, t - 300, side="left"); v300 = c["cs"][np.arange(1, len(t) + 1)] - c["cs"][i300]
    ih = np.searchsorted(t, t - 60, side="right") - 1; Hat = np.where(ih >= 0, c["H"][np.maximum(ih, 0)], 0); g = c["H"] - Hat
    base = (~c["may"].astype(bool)) & (mc >= 100) & (dd >= -0.45) & (dd <= -0.20) & (v300 >= 0.5 * mc) & (g >= 10) & (t - c["born"] >= 60)
    return base, v300 >= 1.4 * mc

def sig_crowd_dip_safe(T, m, morning=False):
    if m not in T.born: return []
    c = T.coin(m)
    if c["px"].max() * 1e9 < 100: return []
    base, gate = cd_cond(T, c)
    j = np.flatnonzero(base)
    if not len(j): return []
    j = j[0]
    if not gate[j]: return []
    t = float(c["t"][j])
    if morning and not (8 <= datetime.datetime.fromtimestamp(t, ATH).hour < 16): return []
    return [t]

def sig_smart_pb_dev(T, m, SMART):
    if m not in T.born: return []
    c = T.coin(m); t, px, usr, buy = c["t"], c["px"], c["usr"], c["buy"]
    first = {}; ts = None; mx = 0.0
    born = c["born"]
    for j in range(len(t)):
        if t[j] - born < 0: continue
        u = usr[j]
        if buy[j] and u in SMART and u not in first: first[u] = t[j]
        if ts is None:
            if t[j] - born >= 120 and sum(1 for v in first.values() if t[j] - 60 <= v <= t[j]) >= 2:
                if px[j] * (2e9 if c["may"][j] else 1e9) < 60: return []
                ts, mx = t[j], px[j]
        else:
            if t[j] > ts + 180: return []
            mx = max(mx, px[j])
            if px[j] <= 0.9 * mx:
                if c["devsold"][j] or T.serial.get(m): return []
                return [float(t[j])]
    return []

# ---------------------------------------------------------------- exit components
TPS = (0.10, 0.15, 0.25, 0.40); SLS = (-0.20, -0.25, -0.35, -0.50); HOLDS = (300, 600, 900, 1800)
COMP = ([f"tp{x}" for x in TPS] + [f"sl{x}" for x in SLS] + [f"time{h}" for h in HOLDS] +
        [f"bs{W}_{X}" for W in (15, 30) for X in (0.3, 0.4, 0.5)] + [f"flow{N}_{th}" for N, th in ((15, 0), (30, 0), (60, 0), (30, 1))] +
        [f"dry{Y}" for Y in (0.1, 0.25, 0.5)] + [f"st{B}_{bf}" for B in (10, 20) for bf in (0, 0.03)] + [f"atr{k}" for k in (1.5, 2.5, 4)] +
        [f"lock{X}" for X in (0.08, 0.12, 0.20)] + ["dev", "top", "big2", "big5"] + [f"be{h}" for h in (0.10, 0.15)])
CI = {n: k for k, n in enumerate(COMP)}

def bars(tt, p, t0, B):
    """bars of B s from t0 over the prints (tt, p): ids, per-bar low/high/close/end-time (only bars with prints)."""
    bid = np.floor((tt - t0) / B).astype(np.int64)
    u, st = np.unique(bid, return_index=True); en = np.r_[st[1:], len(bid)]
    lo = np.minimum.reduceat(p, st); hi = np.maximum.reduceat(p, st); cl = p[en - 1]
    return bid, u, st, lo, hi, cl

def comps(T, m, t_sig):
    """Every exit component for one entry. Returns None (no entry print / blind) or a dict with the decision time per component
    (inf = never), the gross fill per component at 0.5 SOL and at 0.25 SOL (a half), t_in, t_out per component, cost."""
    c = T.coin(m); t, px = c["t"], c["px"]; n = len(t)
    i = int(np.searchsorted(t, t_sig + LAG, side="left"))
    end = min(c["rug"], n - 1)
    sa = c["stall_after"]; k = np.searchsorted(sa, i, side="left")
    if k < len(sa): end = min(end, int(sa[k]))
    cap = int(np.searchsorted(t, c["born"] + 3 * 3600, side="right")) - 1
    end = min(end, cap)
    if i >= n or i > end: return None
    ti = float(t[i])
    if T.blind(ti - 60, ti + 60): return None  # entry inside our own outage; later outages are kept, as tourney.py keeps them on the board
    e = px[i]; si = T.slip(c, i); cost = T.cost(c, i)
    kk = min(int(np.searchsorted(t, ti + HOLD_MAX, side="left")), end)
    J = np.arange(i + 1, kk + 1)
    D = np.full(len(COMP), np.inf)
    if len(J):
        tt = t[J]; p = px[J]; r = p / e - 1
        def first(mask, k_):
            h = np.flatnonzero(mask)
            if len(h): D[CI[k_]] = tt[h[0]]
        for x in TPS: first(r >= x, f"tp{x}")
        for x in SLS: first(r <= x, f"sl{x}")
        for h in HOLDS: first(tt >= ti + h, f"time{h}")
        cs, cb = c["cs"], c["cb"]
        for W in (15, 30):
            i0 = np.searchsorted(t, tt - W, side="right"); v = cs[J + 1] - cs[i0]; bsol = cb[J + 1] - cb[i0]
            for X in (0.3, 0.4, 0.5): first((tt >= ti + W) & (v >= 1.0) & (bsol < X * np.maximum(v, 1e-12)), f"bs{W}_{X}")
        for N, th in ((15, 0), (30, 0), (60, 0), (30, 1)):
            i0 = np.searchsorted(t, tt - N, side="right"); v = cs[J + 1] - cs[i0]; net = 2 * (cb[J + 1] - cb[i0]) - v
            first((tt >= ti + N) & (net < -th), f"flow{N}_{th}")
        i0e = np.searchsorted(t, ti - 30, side="right"); v30e = cs[i + 1] - cs[i0e]
        i0 = np.searchsorted(t, tt - 30, side="right"); v30 = cs[J + 1] - cs[i0]
        for Y in (0.1, 0.25, 0.5): first((tt >= ti + 30) & (v30 < Y * v30e), f"dry{Y}")
        for B in (10, 20):
            bid, u, st, lo, hi, cl = bars(tt, p, ti, B)
            # pivot low at bar q (lower than both neighbours), confirmed when bar q+1 is complete = at the first print of a later bar
            if len(u) >= 3:
                piv = np.flatnonzero((lo[1:-1] < lo[:-2]) & (lo[1:-1] < lo[2:])) + 1
                conf_t = np.array([tt[st[q + 2]] if q + 2 < len(u) else np.inf for q in piv])
                lev = lo[piv]
                if len(piv):
                    kq = np.searchsorted(conf_t, tt, side="right") - 1
                    L = np.where(kq >= 0, lev[np.maximum(kq, 0)], -np.inf)
                    for bf in (0, 0.03): first(p < L * (1 - bf), f"st{B}_{bf}")
        # ATR-like trail: 15 s bars from 120 s before the entry; ATR = mean true range (log) of the completed bars so far
        j0 = int(np.searchsorted(t, ti - 120, side="left"))
        tt2 = t[j0:kk + 1]; p2 = px[j0:kk + 1]
        bid, u, st, lo, hi, cl = bars(tt2, p2, ti - 120, 15)
        pc = np.r_[cl[0], cl[:-1]]
        tr = np.log(np.maximum(hi, pc) / np.minimum(lo, pc))
        ctr = np.r_[0, np.cumsum(tr)]
        bj = np.floor((tt - (ti - 120)) / 15).astype(np.int64)
        ncomp = np.searchsorted(u, bj, side="left")  # bars completed before this print's bar
        atr = np.where(ncomp >= 2, ctr[np.minimum(ncomp, len(ctr) - 1)] / np.maximum(ncomp, 1), np.nan)
        pk = np.maximum.accumulate(np.r_[e, p])[1:]
        for kx in (1.5, 2.5, 4):
            first(~np.isnan(atr) & (p < pk * np.exp(-kx * np.nan_to_num(atr, nan=1.0))), f"atr{kx}")
        rp = pk / e - 1
        for X in (0.08, 0.12, 0.20):
            a = np.flatnonzero(rp >= X)
            if len(a): first((np.arange(len(J)) > a[0]) & (r <= cost + 0.01), f"lock{X}")
        sell = c["buy"][J] == 0; sol = c["sol"][J]
        first(sell & (c["usr"][J] == c["cre"]) & (sol >= 0.01) & (c["cre"] >= 0), "dev")
        first(sell & (c["before"][J] >= 2e7) & (sol >= 0.3), "top")
        first(sell & (sol >= 2), "big2"); first(sell & (sol >= 5), "big5")
        for h in (0.10, 0.15):
            dh = D[CI[f"tp{h}"]]
            if np.isfinite(dh): first((tt >= dh + LAG) & (r <= 0), f"be{h}")
    # fills
    G = np.empty(len(COMP)); GH = np.empty(len(COMP)); TO = np.empty(len(COMP))
    def fill(dec, size):
        if np.isfinite(dec):
            x = int(np.searchsorted(t, dec + LAG, side="left"))
            x = min(x, end)
        else: x = end  # never decided inside the window: the coin's end (or the 30-min time stop decides first)
        if c["rug"] <= x: x = c["rug"]
        return min(px[x] / T.slip(c, x, size) / (e * si) - 1, 3.0), float(t[x])
    memo = {}
    for q, dec in enumerate(D):
        if dec not in memo: memo[dec] = (fill(dec, SIZE), fill(dec, SIZE / 2))
        (g1, to), (g2, _) = memo[dec]; G[q] = g1; GH[q] = g2; TO[q] = to
    gend, toend = fill(np.inf, SIZE)
    # the half's own slip at 0.25 SOL for its entry share
    return {"m": m, "t_sig": t_sig, "t_in": ti, "D": D, "G": G, "GH": GH, "TO": TO, "cost": cost, "gend": gend, "toend": toend,
            "amm": int(c["amm"][i])}

# ---------------------------------------------------------------- variants
def variants():
    """(name, base comps, dyn comps, half) ; half = None or (tp comp, be flag)."""
    V = []
    core = [f"bs{W}_{X}" for W in (15, 30) for X in (0.3, 0.4, 0.5)] + [f"flow{N}_{th}" for N, th in ((15, 0), (30, 0), (60, 0), (30, 1))] + \
           [f"dry{Y}" for Y in (0.1, 0.25, 0.5)] + [f"st{B}_{bf}" for B in (10, 20) for bf in (0, 0.03)] + [f"atr{k}" for k in (1.5, 2.5, 4)]
    locks = [f"lock{X}" for X in (0.08, 0.12, 0.20)]
    rugs = [("dev",), ("dev", "top"), ("dev", "top", "big5"), ("big2",)]
    sets = [()] + [(x,) for x in core] + [(x,) for x in locks] + [r for r in rugs]
    sets += [(x, l) for x in core for l in locks] + [(x,) + r for x in core for r in rugs] + [(x, l) + r for x in core for l in locks for r in rugs]
    sets += [(l,) + r for l in locks for r in rugs]
    for tp in (None, 0.15, 0.25, 0.40):
        for sl in (None, -0.20, -0.35):
            for h in (300, 900, 1800):
                base = tuple(x for x in ((f"tp{tp}" if tp else None), (f"sl{sl}" if sl else None), f"time{h}") if x)
                for S in sets: V.append((base, S, None))
    for hh in (0.10, 0.15):
        for be in (0, 1):
            for tp in (None, 0.40):
                for sl in (None, -0.35):
                    for h in (900, 1800):
                        base = tuple(x for x in ((f"tp{tp}" if tp else None), (f"sl{sl}" if sl else None), f"time{h}") if x)
                        for S in sets:
                            if S == () and not be: continue
                            V.append((base, S + ((f"be{hh}",) if be else ()), (f"tp{hh}", be)))
    return V

def vname(v):
    base, S, half = v
    s = "+".join(base + S)
    return (f"half@{half[0][2:]}|" if half else "") + s

def gross_of(R, v):
    """R: dict of stacked arrays (D, G, GH, TO, cost) for a list of trades; v: a variant -> (gross, t_out) arrays."""
    base, S, half = v
    idx = np.array([CI[x] for x in base + S])
    Dv = R["D"][:, idx]; a = np.argmin(Dv, axis=1); rows = np.arange(len(a))
    q = idx[a]; g = R["G"][rows, q]; to = R["TO"][rows, q]
    if half:
        hq = CI[half[0]]; dh = R["D"][:, hq]; dr = Dv[rows, a]
        on = np.isfinite(dh) & (dh < dr)
        g = np.where(on, 0.5 * R["GH"][rows, hq] + 0.5 * R["GH"][rows, q], g)
        to = np.where(on, np.maximum(R["TO"][rows, hq], to), to)
    return g, to

def stack(L):
    return {"D": np.array([x["D"] for x in L]).reshape(len(L), len(COMP)), "G": np.array([x["G"] for x in L]).reshape(len(L), len(COMP)),
            "GH": np.array([x["GH"] for x in L]).reshape(len(L), len(COMP)), "TO": np.array([x["TO"] for x in L]).reshape(len(L), len(COMP)),
            "cost": np.array([x["cost"] for x in L]), "t": np.array([x["t_sig"] for x in L]), "m": [x["m"] for x in L]}

def stats(net):
    net = np.asarray(net, float)
    if len(net) == 0: return {"n": 0, "win": 0.0, "avg": 0.0, "sol": 0.0, "wo3": 0.0}
    s = np.sort(net)
    return {"n": int(len(net)), "win": round(float((net > 0).mean()), 3), "avg": round(float(net.mean() * 100), 2),
            "sol": round(float(net.sum() * SIZE), 3), "wo3": round(float(s[:-3].sum() * SIZE), 3) if len(s) > 3 else round(float(min(0, s.sum()) * SIZE), 3)}
