# crowd_dip_safe study 25 Nov, step 3: re-play any crowd-dip variant from replay.py's capture with tourney.Trade's own fill rules
# (entry = first print >= signal + 9 s at that print's slip; TP/SL/hold decided on prints, filled at the first print >= decision + 9 s;
# a coin that ends (rug / stall / 3 h cap) sells at its last price; a trade open while the coin was held across our feed outage = blind,
# off the board). check() proves it reproduces the real tourney rows of crowd_dip and crowd_dip_safe.
import pickle, time, collections
import numpy as np
LAG, COST, SIZE = 9.0, 0.06, 0.5
def load(p):
    return pickle.load(open(p, "rb"))
def trade(R, m, t_sig, tp=0.15, hold=1800, sl=None):
    S = R["series"][m]; te, pe, why_end, held = R["ends"].get(m, (1e18, None, "open", False))
    entry = None; dec = None; si = 1.0; t_in = None; peak = None
    for t, px, sl_ in S:
        if t <= t_sig: continue
        if t > te: break
        if t == te and why_end.startswith("stall across"): break
        if entry is None:
            if t >= t_sig + LAG: entry, t_in, si, peak = px, t, sl_, px
            continue
        peak = max(peak, px)
        if dec is not None:
            if t >= dec + LAG: return res(m, t_sig, t_in, entry, si, px, sl_, t, peak, False)
            continue
        r = px / entry - 1
        if r >= tp or (sl is not None and r <= sl) or t - t_in >= hold: dec = t
    if entry is None: return None
    last = [x for x in S if x[0] <= te][-1]
    return res(m, t_sig, t_in, entry, si, pe if pe else last[1], last[2], te, peak, held)
def res(m, t_sig, t_in, e, si, px, so, t, peak, blind):
    g = px / so / (e * si) - 1
    return {"mint": m, "t_sig": t_sig, "t_in": t_in, "t_out": t, "gross": g, "net": g - COST, "pnl": (g - COST) * SIZE, "peak": peak / e - 1, "blind": blind}
def signals(R, M=100, lo=-0.45, hi=-0.20, G=10, V=1.4, dead=True, bad=frozenset(), extra=None):
    """crowd_dip's first signal per coin (cap >= M, lo <= dd <= hi, 5-min vol >= 0.5x cap, +G holders in 60 s); kept when vol >= V x cap.
    dead=True (as tourney): a first signal that fails the gate kills the coin. dead=False: the first moment everything holds.
    extra(row) -> bool: an extra gate at that same moment (dead semantics)."""
    out = {}; killed = set()
    for c in R["cands"]:
        m = c["mint"]
        if m in out or m in killed or m in bad: continue
        if not (c["mc"] >= M and lo <= c["dd"] <= hi and c["vr"] >= 0.5 and c["g"] >= G): continue
        ok = c["vr"] >= V and (extra is None or extra(c))
        if ok: out[m] = c
        elif dead: killed.add(m)
    return out
def run(R, sig, **ex):
    T = []
    for m, c in sig.items():
        r = trade(R, m, c["t"], **ex)
        if r and not r["blind"]: r["f"] = c; T.append(r)
    return T
def summ(T):
    if not T: return {"n": 0, "win": 0, "net": 0, "wo3": 0, "avg": 0}
    p = np.array([r["pnl"] for r in T]); s = np.sort(p)
    return {"n": len(T), "win": round(float((p > 0).mean()), 3), "net": round(float(p.sum()), 3), "wo3": round(float(s[:-3].sum()), 3), "avg": round(float(p.mean() / SIZE * 100), 2)}
def check(R, bad):
    for sysn, V in (("crowd_dip_safe", 1.4), ("crowd_dip", 0.5)):
        real = {r["mint"]: r for r in R["rows"] if r["system"] == sysn and not r.get("blind") and r["mint"] not in bad}
        mine = {r["mint"]: r for r in run(R, signals(R, V=V, dead=(sysn == "crowd_dip_safe"), bad=bad))}
        both = set(real) & set(mine)
        d = [abs(real[m]["pnl_sol"] - mine[m]["pnl"]) for m in both]
        print(sysn, "real", len(real), round(sum(r["pnl_sol"] for r in real.values()), 3), "sim", len(mine), round(sum(r["pnl"] for r in mine.values()), 3),
              "only real", len(set(real) - set(mine)), "only sim", len(set(mine) - set(real)), "max |d pnl|", round(max(d), 5) if d else None)
