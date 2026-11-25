# Copy simulator, fills like tourney.Trade: entry at the first print >= signal + LAG, exit decided on prints, filled at the first print
# >= decision + LAG (a coin that stops trading sells at its last print). Own impact per side for SIZE SOL: exp(k*SIZE/2), k = median
# |ln px move| per SOL of the coin's last 50 prints (sol >= 0.02), as tourney.Coin.slip. Cost on top: 6% on the bonding curve;
# PumpSwap by cap (degen/research/deep table, GMGN, impact excluded): cap < 2,000 SOL 5.6%, < 10,000 SOL 4.7%, else 3.0%. Gross capped +300%.
import numpy as np, math
LAG = 9.0; SIZE = 0.5

class Coins:
    def __init__(s, D):
        s.c = {}
        for m, g in D.groupby("mint", sort=False):
            t = g.t.values; px = g.px.values; sol = g.sol.values
            lr = np.abs(np.diff(np.log(px), prepend=np.log(px[0])))
            imp = np.where(sol >= 0.02, lr / np.maximum(sol, 1e-9), np.nan); imp[0] = np.nan
            s.c[m] = (t, px, imp, g.amm.values, g.mc.values, g.mayhem.values)
    def slip(s, m, i):
        imp = s.c[m][2][max(0, i - 120):i + 1]; imp = imp[~np.isnan(imp)][-50:]
        if len(imp) == 0: return 1.0
        return math.exp(min(np.median(imp) * SIZE / 2, 1.0))
    def cost(s, m, i):
        t, px, imp, amm, mc, may = s.c[m]
        if not amm[i]: return 0.06
        return 0.056 if mc[i] < 2000 else 0.047 if mc[i] < 10000 else 0.03

def trade(C, m, t_sig, ex, mirror_t=None, t_end=None):
    """ex: dict tp, sl, hold, trail_arm, trail. mirror_t: the copied wallet's sell time (exit decision at it). Returns dict or None."""
    t, px, imp, amm, mc, may = C.c[m]
    i = np.searchsorted(t, t_sig + LAG)
    if i >= len(t) or (t_end and t[i] > t_end): return None
    e = px[i]; si = C.slip(m, i); cost = C.cost(m, i); ti = t[i]; peak = e; dec = None; why = None
    j = i + 1
    while j < len(t):
        p = px[j]; tj = t[j]
        if dec is not None:
            if tj >= dec + LAG: break
            j += 1; continue
        if mirror_t is not None and tj >= mirror_t: dec, why = mirror_t, "mirror"
        peak = max(peak, p); r = p / e - 1
        if dec is None:
            if "tp" in ex and r >= ex["tp"]: dec, why = tj, "tp"
            elif "sl" in ex and r <= ex["sl"]: dec, why = tj, "sl"
            elif "trail" in ex and peak / e - 1 >= ex.get("trail_arm", 0) and p <= peak * (1 - ex["trail"]): dec, why = tj, "trail"
            elif "hold" in ex and tj - ti >= ex["hold"]: dec, why = tj, "time"
        j += 1
    j = min(j, len(t) - 1)
    if t_end and t[j] > t_end + 4 * 3600: return None
    so = C.slip(m, j)
    g = min(px[j] / so / (e * si) - 1, 3.0)
    return {"mint": m, "t_sig": t_sig, "t_in": ti, "t_out": t[j], "gross": g, "net": g - cost, "pnl": (g - cost) * SIZE, "why": why or "end",
            "amm": int(amm[i]), "mayhem": int(may[i]), "cost": cost}

def summ(R, label=""):
    if not R: return {"label": label, "n": 0}
    net = np.array([r["pnl"] for r in R]); srt = np.sort(net)
    T = np.array([r["t_sig"] for r in R]); mid = np.median(T)
    h1 = net[T < mid].sum(); h2 = net[T >= mid].sum()
    return {"label": label, "n": len(R), "win": round(float((net > 0).mean()), 3), "net_sol": round(float(net.sum()), 3),
            "avg_pct": round(float(net.mean() / SIZE * 100), 2), "net_wo_best3": round(float(srt[:-3].sum()), 3), "h1": round(float(h1), 3), "h2": round(float(h2), 3)}
