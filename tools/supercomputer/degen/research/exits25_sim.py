# Exits study 25 Nov, step 2: simulate exit rules on the captured signals (exits25_cap.py), with the tournament's execution:
# entry at the first price >= decision + 9 s, exits filled at the first price >= trigger + 9 s, the coin's own slippage at 0.5 SOL,
# a coin that ends (rug / stall / 3 h) sells at its last price. Returns gross; cost (6% or 3%) is taken off by the caller.
import math, pickle, os
LAG, SIZE = 9.0, 0.5
D = os.environ.get("EX25", "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad/ex25")

def load(names):
    out = []
    for n in names:
        P = pickle.load(open(os.path.join(D, f"cap{n}.pkl"), "rb"))
        for c in P["caps"]: c["period"] = n; out.append(c)
        SMART.update(P["smart"])
    return out
SMART = set()

def slipf(k, size): return math.exp(min(k * size / 2, 1.0))

def sim(cp, P):
    """P keys: tp, sl, hold, flow=(W, X, minhold), top=(n, frac), smart_sell=min_sol, dev_sell, hstall=(W, g, minhold),
    low=buffer (signal-bar low), vstop=(W, V, minhold), be=(arm, level), trail=(arm, frac), half=at, confirm=(delay, d, wait, flowW)."""
    T = cp["ticks"]; ts = cp["t_sig"]; pre = cp["pre"]
    if not T: return None
    # --- entry
    i = 0; n = len(T)
    dec = ts
    if "confirm" in P:
        cd, d, wait, fw = P["confirm"]; dec = None
        for j in range(n):
            t = T[j][0]
            if t < ts + cd: continue
            if t > ts + cd + wait: break
            ok = T[j][3] >= cp["px_sig"] * (1 + d)
            if ok and fw:
                fl = sum((s if b else -s) for tt, b, s, *_ in T[max(0, j - 400):j + 1] if tt > t - fw)
                ok = fl > 0
            if ok: dec = t; break
        if dec is None: return None
    while i < n and T[i][0] < dec + LAG: i += 1
    if i >= n: return None
    t_in, e0 = T[i][0], T[i][3]; e = e0 * slipf(T[i][7], SIZE)
    end_t = cp["end"][0] if cp["end"] else T[-1][0]
    # state
    peak = e0; bal = dict(cp["top"]); top_n = [u for u, _ in cp["top"]]
    lo = cp["bar_low"]
    # rolling windows over the whole tape (pre + post)
    tape = [(r[0], r[1], r[2]) for r in pre if r[0] < ts] + [(x[0], x[1], x[2]) for x in T]
    off = len(tape) - n
    hold_hist = [(t, h) for t, h in cp["hh"]] + [(x[0], x[6]) for x in T]
    hoff = len(hold_hist) - n
    def flow(j, W):
        tj = T[j][0]; s = 0.0; k = off + j
        while k >= 0 and tape[k][0] > tj - W:
            s += tape[k][2] if tape[k][1] else -tape[k][2]; k -= 1
        return s
    def vol(j, W):
        tj = T[j][0]; s = 0.0; k = off + j
        while k >= 0 and tape[k][0] > tj - W: s += tape[k][2]; k -= 1
        return s
    def hgrowth(j, W):
        tj = T[j][0]; k = hoff + j; h_now = hold_hist[k][1]
        while k >= 0 and hold_hist[k][0] > tj - W: k -= 1
        return h_now - (hold_hist[k][1] if k >= 0 else cp["hh_floor"])
    half_dec = half_px = half_so = None; exit_dec = None; why = None
    def fill(j, px, k, reason):
        so = slipf(k, SIZE / 2 if half_px is not None else SIZE)
        g = (px / so) / e - 1
        if half_px is not None: g = 0.5 * ((half_px / half_so) / e - 1) + 0.5 * g
        return {"gross": g, "why": reason, "hold": (T[j][0] if j is not None else end_t) - t_in, "peak": peak / e0 - 1}
    for j in range(i + 1, n):
        t, b, sol, px, user, tok, hol, km = T[j]
        if cp["end"] and t > cp["end"][0]: break
        peak = max(peak, px)
        if half_dec is not None and half_px is None and t >= half_dec + LAG: half_px, half_so = px, slipf(km, SIZE / 2)
        if exit_dec is not None:
            if t >= exit_dec + LAG: return fill(j, px, km, why)
            continue
        r = px / e0 - 1; age = t - t_in
        # holders' balances (top 10 at the signal)
        sold_frac = 0.0
        if not b and user in bal and bal[user] > 0:
            sold_frac = min(1.0, tok / bal[user]); bal[user] = max(0.0, bal[user] - tok)
        elif b and user in bal: bal[user] += tok
        if "half" in P:
            if half_dec is None and r >= P["half"]: half_dec = t
        w = None
        if "tp" in P and r >= P["tp"] and half_dec is None: w = "tp"
        elif "half" in P and half_px is not None and r >= P.get("tp2", 9e9): w = "tp2"
        elif "sl" in P and r <= P["sl"]: w = "sl"
        elif "hold" in P and age >= P["hold"]: w = "time"
        if w is None and "uw" in P and age >= P["uw"][0] and r <= P["uw"][1]: w = "time stop: still under water"
        if w is None and "be" in P and (peak / e0 - 1) >= P["be"][0] and r <= P["be"][1]: w = "breakeven"
        if w is None and "trail" in P and (peak / e0 - 1) >= P["trail"][0] and px <= peak * (1 - P["trail"][1]): w = "trail"
        if w is None and "flow" in P:
            W, X, mh = P["flow"]
            if age >= mh and flow(j, W) <= -X: w = "flow"
        if w is None and "top" in P and not b and user in top_n[:P["top"][0]] and sold_frac >= P["top"][1] and sol >= 0.3: w = "top holder sold"
        if w is None and "smart_sell" in P and not b and user in SMART and sol >= P["smart_sell"]: w = "smart sold"
        if w is None and P.get("dev_sell") and not b and user == cp["creator"] and sol >= 0.2: w = "dev sold"
        if w is None and "hstall" in P:
            W, g, mh = P["hstall"]
            if age >= mh and hgrowth(j, W) <= g: w = "holders stalled"
        if w is None and "low" in P and px < lo * (1 - P["low"]) and age >= P.get("low_mh", 0): w = "lost the signal-bar low"
        if w is None and "vstop" in P:
            W, V, mh = P["vstop"]
            if age >= mh and vol(j, W) < V: w = "volume dried"
        if w is None and "half" in P and half_px is not None and "rest_trail" in P and px <= peak * (1 - P["rest_trail"]): w = "rest trail"
        if w: exit_dec, why = t, w
    # the coin ended (or the capture did): sell at the last price
    if cp["end"] and cp["end"][1]: px, km = cp["end"][1], T[-1][7]
    else: px, km = T[-1][3], T[-1][7]
    if half_dec is not None and half_px is None: half_px, half_so = px, slipf(km, SIZE / 2)
    return fill(None, px, km, why or ("end: " + (cp["end"][2] if cp["end"] else "?")))

def stats(R, cost):
    R = [r for r in R if r]
    n = len(R)
    if not n: return {"n": 0, "win": 0, "avg": 0, "worst": 0, "sum": 0, "avg_loss": 0}
    net = [r["gross"] - cost for r in R]
    return {"n": n, "win": sum(1 for x in net if x > 0) / n, "avg": sum(net) / n, "worst": min(net), "sum": sum(net),
            "avg_loss": (sum(x for x in net if x <= 0) / max(1, sum(1 for x in net if x <= 0)))}
