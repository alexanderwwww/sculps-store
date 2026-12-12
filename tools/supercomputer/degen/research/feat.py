# Chart features at time t from a coin's trade array (only trades strictly before t), and the live exit simulated after it.
# Columns of A: 0 t, 1 buy, 2 sol, 3 tok, 4 px, 5 mc_sol, 6 user id, 7 is_creator, 8 amm, 9 prog
import numpy as np, json, os
SET = json.load(open("/home/user/sculps-store/tools/supercomputer/degen/settings.json"))
X = SET["exit"]; COST = SET["cost_round_trip"]; LAT_IN = SET["entry_latency_s"]; LAT_OUT = SET["exit_latency_s"]

def candles(A, j0, j1, t_end, step):
    """OHLC + buy/sell SOL of [j0, j1) trades in buckets of `step` s ending at t_end (last bucket = (t_end-step, t_end])."""
    if j1 <= j0: return []
    t = A[j0:j1, 0]; b = np.floor((t - t_end) / step).astype(int)
    out = []
    for k in np.unique(b):
        m = b == k; p = A[j0:j1][m]
        out.append((k, p[0, 4], p[:, 4].max(), p[:, 4].min(), p[-1, 4], p[p[:, 1] == 1, 2].sum(), p[p[:, 1] == 0, 2].sum()))
    return out

def features(A, t, born, sol_usd):
    j = int(np.searchsorted(A[:, 0], t, side="left"))  # trades before t
    if j < 10: return None
    T = A[:, 0]; px = A[j - 1, 4]
    if t - T[j - 1] > 15: return None
    j300 = int(np.searchsorted(T, t - 300)); W = A[j300:j]
    if len(W) < 8: return None
    ih = int(np.argmax(W[:, 4])); hi = W[ih, 4]; t_hi = W[ih, 0]; lo5 = W[:, 4].min()
    jpre = int(np.searchsorted(T, t_hi - 300)); P = A[jpre:j300 + ih + 1]
    il = int(np.argmin(P[:, 4])); lo_pre = P[il, 4]; t_lo_pre = P[il, 0]
    D = W[ih + 1:]  # the dip: trades after the 5-min high
    PU = P[il:]     # the pump: pre-peak low -> peak
    dip_sol = D[:, 2].sum() if len(D) else 0.0; pump_sol = PU[:, 2].sum()
    dip_sell = D[D[:, 1] == 0, 2].sum() if len(D) else 0.0
    pump_buy = PU[PU[:, 1] == 1, 2].sum()
    dip_age = t - t_hi; pump_age = max(t_hi - t_lo_pre, 1.0)
    if len(D): idl = int(np.argmin(D[:, 4])); dlo = D[idl, 4]; t_dlo = D[idl, 0]
    else: dlo = px; t_dlo = t
    j60 = int(np.searchsorted(T, t - 60)); W60 = A[j60:j]; j15 = int(np.searchsorted(T, t - 15)); W15 = A[j15:j]
    j30 = int(np.searchsorted(T, t - 30)); W30 = A[j30:j]
    b60 = W60[W60[:, 1] == 1]; s60 = W60[W60[:, 1] == 0]
    def at(ago):
        k = int(np.searchsorted(T, t - ago, side="right")) - 1
        return A[k, 4] if k >= 0 else None
    p60, p300 = at(60), at(300)
    # 15 s candles over the last 2 min: wick on the last closed one, higher lows
    c15 = candles(A, int(np.searchsorted(T, t - 120)), j, t, 15)
    last = c15[-1] if c15 else None
    wick = None; green15 = None
    if last:
        o, h, l, c = last[1:5]; rng = h - l
        wick = (min(o, c) - l) / rng if rng > 0 else 0.0; green15 = c > o
    # higher low: the lowest low of the last 30 s is above the lowest low of the 30-90 s before
    j90 = int(np.searchsorted(T, t - 90)); prev = A[j90:j30, 4]
    hl = (W30[:, 4].min() > prev.min()) if len(W30) and len(prev) else None
    # how many >=15% dips this coin already had (15 s closes, from a running peak, reset on a new high)
    jall = int(np.searchsorted(T, t - 3600))
    cl = candles(A, jall, j, t, 15); pk = 0; nd = 0; ind = False
    for k in cl:
        c = k[4]
        if c > pk: pk = c; ind = False
        elif not ind and c <= pk * 0.85: nd += 1; ind = True
    return {"px": px, "mc_usd": A[j - 1, 5] * sol_usd, "amm": A[j - 1, 8], "prog": A[j - 1, 9],
            "age": (t - born) if born else None,
            "from_hi5": px / hi - 1, "pos5": (px - lo5) / (hi - lo5) if hi > lo5 else None, "pump": hi / lo_pre - 1,
            "dip_age": dip_age, "dip_speed_pm": (1 - px / hi) / max(dip_age, 1) * 60, "pump_age": pump_age,
            "dip_rate_vs_pump": (dip_sol / max(dip_age, 1)) / max(pump_sol / pump_age, 1e-9),
            "dip_sell_share": dip_sell / dip_sol if dip_sol > 0 else None, "pump_buy_share": pump_buy / pump_sol if pump_sol > 0 else None,
            "bounce": px / dlo - 1, "low_age": t - t_dlo,
            "buyers60": len(set(b60[:, 6])), "sellers60": len(set(s60[:, 6])), "n60": len(W60),
            "buy_share60": b60[:, 2].sum() / max(W60[:, 2].sum(), 1e-9), "vol60": W60[:, 2].sum(),
            "net15": W15[W15[:, 1] == 1, 2].sum() - W15[W15[:, 1] == 0, 2].sum(),
            "ret60": px / p60 - 1 if p60 else None, "ret300": px / p300 - 1 if p300 else None,
            "wick15": wick, "green15": green15, "higher_low": hl, "n_dips": nd}

def simulate(A, t_sig, tp=None, sl=None, arm=None, trail=None, hold=None, whale=True, dev=True):
    """Fill on the first trade >= t_sig+4 s (else last price at +34 s), exits on every trade/second, filled first trade >= trigger+3 s."""
    tp = X["tp"] if tp is None else tp; sl = X["sl"] if sl is None else sl; arm = X["trail_arm"] if arm is None else arm
    trail = X["trail"] if trail is None else trail; hold = X["max_hold_s"] if hold is None else hold
    T = A[:, 0]; due = t_sig + LAT_IN
    j = int(np.searchsorted(T, due))
    if j >= len(A) or T[j] > due + 30:
        k = int(np.searchsorted(T, due + 30, side="right")) - 1
        if k < 0: return None
        e_px = A[k, 4]; e_t = due + 30; j = k + 1
    else: e_px = A[j, 4]; e_t = T[j]; j += 1
    best = e_px; trig = None
    # whale: the biggest buyer of the 5 min before entry
    wb = {}; ws = {}
    if whale:
        k0 = int(np.searchsorted(T, e_t - 300)); B = A[k0:j]
        for r in B[B[:, 1] == 1]: wb[r[6]] = wb.get(r[6], 0) + r[2]
    n = len(A); i = j
    while i < n:
        r = A[i]; tt = r[0]
        if tt - e_t > hold: trig = e_t + hold; why = "time"; break
        p = r[4]; g = p / e_px - 1; best = max(best, p); b = best / e_px - 1
        if g >= tp: trig = tt; why = "tp"; break
        if g <= sl: trig = tt; why = "sl"; break
        if b >= arm and p <= best * (1 - trail): trig = tt; why = "trail"; break
        if dev and r[7] == 1 and r[1] == 0: trig = tt; why = "dev"; break
        if whale and r[1] == 0 and r[6] in wb:
            ws[r[6]] = ws.get(r[6], 0) + r[2]
            if wb[r[6]] >= 1.0 and ws[r[6]] >= 0.5 * wb[r[6]]: trig = tt; why = "whale"; break
        if whale and r[1] == 1: wb[r[6]] = wb.get(r[6], 0) + r[2]
        i += 1
    if trig is None:
        if n == 0: return None
        trig = max(e_t + hold, T[-1]); why = "end"
    due = trig + LAT_OUT; k = int(np.searchsorted(T, due))
    if k < n and T[k] <= due + 30: x_px = A[k, 4]
    else: k2 = int(np.searchsorted(T, due + 30, side="right")) - 1; x_px = A[max(k2, 0), 4]
    return {"net": x_px / e_px - 1 - COST, "gross": x_px / e_px - 1, "why": why, "e_t": e_t, "entry_slip": e_px}
