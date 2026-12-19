# DEGEN GUT (Alex, 24 Nov 2026: "a human trader doesn't know more than you, yet trades all the time. It's a gut feeling; try to
# recreate that"). One number instead of more yes/no gates: the probability that an entry now (filled 4 s later, live exits from
# settings.json, out 3 s after the trigger) nets more than the 5% round trip. Every chart and holder feature is a weight, not a
# veto. Hard vetoes stay only for certain rugs and scam wallets: the dev sold, the biggest 5-min buyer dumped >= half of it, and
# GMGN phishing > settings gate phishing_max (Alex 24 Nov: "when you see scam wallets, move away"; read live, not in recordings).
# NOT wired into engine.py on purpose: the numbers have to hold on both halves first (see the meme-scalp skill, "deeper chart read").
#   python3 degen/gut.py --fit REC.jsonl.gz [REC2 ...]   fit on the first half of the time, report the second half, save gut_model.json
#   from gut import Gut; g = Gut(); p, why = g.score(trades, t, born=..., sol_usd=..., phishing=...)
#     trades: numpy array, one row per trade of the coin, time-ordered, columns
#             0 t, 1 buy(1/0), 2 sol, 3 tok, 4 px, 5 mc_sol, 6 user id (any number), 7 is_creator(1/0), 8 amm(1/0), 9 prog(-1 on amm)
import gzip, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); MODEL = os.path.join(HERE, "gut_model.json")
SET = json.load(open(os.path.join(HERE, "settings.json")))
SUPPLY = 1e9
LOG = ["mc_usd", "age", "pump", "dip_age", "pump_age", "dip_rate_vs_pump", "low_age", "buyers60", "sellers60", "vol60", "holders", "n_dips", "dip_speed_pm"]
LIN = ["from_hi5", "pos5", "prog", "dip_sell_share", "pump_buy_share", "bounce", "buy_share60", "net15", "ret60", "ret300", "wick15", "green15",
       "higher_low", "top10_pct", "dev_pct", "early_pct", "amm"]

def _c15(A, j0, j1, t_end, step=15):
    if j1 <= j0: return []
    W = A[j0:j1]; b = np.floor((W[:, 0] - t_end) / step).astype(int); out = []
    for k in np.unique(b):
        p = W[b == k]; out.append((p[0, 4], p[:, 4].max(), p[:, 4].min(), p[-1, 4]))
    return out

def features(A, t, born=None, sol_usd=140.0):
    """The chart at time t, from trades strictly before t. None when the coin is too quiet to read."""
    T = A[:, 0]; j = int(np.searchsorted(T, t, side="left"))
    if j < 10 or t - T[j - 1] > 15: return None
    px = A[j - 1, 4]; j300 = int(np.searchsorted(T, t - 300)); W = A[j300:j]
    if len(W) < 8: return None
    ih = int(np.argmax(W[:, 4])); hi = W[ih, 4]; t_hi = W[ih, 0]; lo5 = W[:, 4].min()
    P = A[int(np.searchsorted(T, t_hi - 300)):j300 + ih + 1]; il = int(np.argmin(P[:, 4])); lo_pre = P[il, 4]; t_lo_pre = P[il, 0]
    D = W[ih + 1:]; PU = P[il:]
    dip_sol = D[:, 2].sum() if len(D) else 0.0; pump_sol = PU[:, 2].sum(); dip_sell = D[D[:, 1] == 0, 2].sum() if len(D) else 0.0
    pump_buy = PU[PU[:, 1] == 1, 2].sum(); dip_age = t - t_hi; pump_age = max(t_hi - t_lo_pre, 1.0)
    if len(D): idl = int(np.argmin(D[:, 4])); dlo = D[idl, 4]; t_dlo = D[idl, 0]
    else: dlo = px; t_dlo = t
    W60 = A[int(np.searchsorted(T, t - 60)):j]; W15 = A[int(np.searchsorted(T, t - 15)):j]; j30 = int(np.searchsorted(T, t - 30)); W30 = A[j30:j]
    b60 = W60[W60[:, 1] == 1]; s60 = W60[W60[:, 1] == 0]
    def at(ago):
        k = int(np.searchsorted(T, t - ago, side="right")) - 1; return A[k, 4] if k >= 0 else None
    p60, p300 = at(60), at(300)
    c15 = _c15(A, int(np.searchsorted(T, t - 120)), j, t); wick = green = None
    if c15:
        o, h, l, c = c15[-1]; wick = (min(o, c) - l) / (h - l) if h > l else 0.0; green = float(c > o)
    prev = A[int(np.searchsorted(T, t - 90)):j30, 4]
    hl = float(W30[:, 4].min() > prev.min()) if len(W30) and len(prev) else None
    pk = 0; nd = 0; ind = False
    for k in _c15(A, int(np.searchsorted(T, t - 3600)), j, t):
        if k[3] > pk: pk = k[3]; ind = False
        elif not ind and k[3] <= pk * 0.85: nd += 1; ind = True
    return {"px": px, "mc_usd": A[j - 1, 5] * sol_usd, "amm": A[j - 1, 8], "prog": A[j - 1, 9], "age": (t - born) if born else None,
            "from_hi5": px / hi - 1, "pos5": (px - lo5) / (hi - lo5) if hi > lo5 else None, "pump": hi / lo_pre - 1,
            "dip_age": dip_age, "dip_speed_pm": (1 - px / hi) / max(dip_age, 1) * 60, "pump_age": pump_age,
            "dip_rate_vs_pump": (dip_sol / max(dip_age, 1)) / max(pump_sol / pump_age, 1e-9),
            "dip_sell_share": dip_sell / dip_sol if dip_sol > 0 else None, "pump_buy_share": pump_buy / pump_sol if pump_sol > 0 else None,
            "bounce": px / dlo - 1, "low_age": t - t_dlo, "buyers60": len(set(b60[:, 6])), "sellers60": len(set(s60[:, 6])),
            "buy_share60": b60[:, 2].sum() / max(W60[:, 2].sum(), 1e-9), "vol60": W60[:, 2].sum(),
            "net15": W15[W15[:, 1] == 1, 2].sum() - W15[W15[:, 1] == 0, 2].sum(),
            "ret60": px / p60 - 1 if p60 else None, "ret300": px / p300 - 1 if p300 else None, "wick15": wick, "green15": green, "higher_low": hl, "n_dips": nd}

def holders(A, t, born=None):
    """Balances rebuilt from the coin's trades before t (exact only when the stream saw the coin from creation) + the two rug flags."""
    j = int(np.searchsorted(A[:, 0], t)); W = A[:j]; bal = {}; early = set(); dev = None; dev_sold = False
    for r in W:
        u = r[6]; bal[u] = bal.get(u, 0.0) + (r[3] if r[1] == 1 else -r[3])
        if r[7] == 1:
            dev = u
            if r[1] == 0: dev_sold = True
        elif r[1] == 1 and born and r[0] - born <= 1.5: early.add(u)
    hv = sorted((v for v in bal.values() if v > 1), reverse=True)
    W5 = W[W[:, 0] >= t - 300]; bb = {}; ss = {}
    for r in W5: d = bb if r[1] == 1 else ss; d[r[6]] = d.get(r[6], 0.0) + r[2]
    w = max(bb, key=bb.get) if bb else None
    return {"holders": len(hv), "top10_pct": 100 * sum(hv[:10]) / SUPPLY, "dev_pct": 100 * max(bal.get(dev, 0.0), 0.0) / SUPPLY if dev is not None else 0.0,
            "early_pct": 100 * sum(max(bal.get(u, 0.0), 0.0) for u in early) / SUPPLY, "exact": float(bool(born) and born <= A[0, 0] + 2),
            "dev_sold": dev_sold, "whale_dump": bool(w is not None and bb[w] >= 1.0 and ss.get(w, 0.0) >= 0.5 * bb[w])}

def _tf(k, v):
    if v is None: return None
    v = float(v)
    if k in LOG: v = float(np.log1p(max(v, 0.0)))
    if k == "net15": v = float(np.sign(v) * np.log1p(abs(v)))
    if k in ("bounce", "ret60", "ret300"): v = min(max(v, -1.0), 2.0)
    return v

def _vec(f, spec):
    x = []
    for k in LOG + LIN:
        v = _tf(k, f.get(k)); m, s = spec[k]
        x += [1.0 if v is None else 0.0, float(np.clip(((m if v is None else v) - m) / (s or 1.0), -4, 4))]
    return x + [float(f.get("exact", 0.0))]

class Gut:
    def __init__(s, path=MODEL): M = json.load(open(path)); s.w = np.array(M["w"]); s.spec = M["spec"]; s.meta = M.get("meta", {})
    def prob(s, f): return float(1 / (1 + np.exp(-(s.w[0] + np.dot(s.w[1:], _vec(f, s.spec))))))
    def score(s, A, t, born=None, sol_usd=140.0, phishing=None, grok=None):
        """(p, why). p = 0 on a hard veto. grok: cached Grok verdict; 'avoid' is the only Grok input (settings grok_veto)."""
        if phishing is not None and phishing > SET["gate"]["phishing_max"]: return 0.0, f"phishing {phishing:g}% > {SET['gate']['phishing_max']}% (scam wallets)"
        if grok == "avoid" and SET.get("grok_veto", True): return 0.0, "Grok says avoid"
        f = features(A, t, born, sol_usd)
        if f is None: return 0.0, "too quiet to read"
        h = holders(A, t, born)
        if h["dev_sold"]: return 0.0, "dev sold"
        if h["whale_dump"]: return 0.0, "biggest buyer dumping"
        f.update(h); return s.prob(f), "gut"

# ---------- fitting on recordings (degen/stream.py --record) ----------
def simulate(A, t_sig, S=SET):
    X = S["exit"]; T = A[:, 0]; due = t_sig + S["entry_latency_s"]; j = int(np.searchsorted(T, due))
    if j >= len(A) or T[j] > due + 30:
        k = int(np.searchsorted(T, due + 30, side="right")) - 1
        if k < 0: return None
        e_px = A[k, 4]; e_t = due + 30; j = k + 1
    else: e_px = A[j, 4]; e_t = T[j]; j += 1
    best = e_px; trig = None; wb = {}; ws = {}
    for r in A[int(np.searchsorted(T, e_t - 300)):j]:
        if r[1] == 1: wb[r[6]] = wb.get(r[6], 0.0) + r[2]
    for r in A[j:]:
        tt = r[0]
        if tt - e_t > X["max_hold_s"]: trig = e_t + X["max_hold_s"]; break
        g = r[4] / e_px - 1; best = max(best, r[4]); b = best / e_px - 1
        if g >= X["tp"] or g <= X["sl"] or (b >= X["trail_arm"] and r[4] <= best * (1 - X["trail"])) or (r[7] == 1 and r[1] == 0): trig = tt; break
        if r[1] == 0 and r[6] in wb:
            ws[r[6]] = ws.get(r[6], 0.0) + r[2]
            if wb[r[6]] >= 1.0 and ws[r[6]] >= 0.5 * wb[r[6]]: trig = tt; break
        if r[1] == 1: wb[r[6]] = wb.get(r[6], 0.0) + r[2]
    if trig is None: trig = max(e_t + X["max_hold_s"], T[-1])
    due = trig + S["exit_latency_s"]; k = int(np.searchsorted(T, due))
    x_px = A[k, 4] if k < len(A) and T[k] <= due + 30 else A[max(int(np.searchsorted(T, due + 30, side="right")) - 1, 0), 4]
    return {"net": min(x_px / e_px - 1, 1.0) - S["cost_round_trip"], "exit_t": due}  # gross capped at +100%: bigger jumps in 3 s are price glitches

def load(files):
    import collections
    T = collections.defaultdict(list); born = {}; sol = 140.0; users = {}
    for path in files:
        with (gzip.open if path.endswith(".gz") else open)(path, "rt") as fh:
            while True:
                try: line = fh.readline()
                except (EOFError, OSError): break
                if not line: break
                try: a = json.loads(line)
                except Exception: continue
                if a[0] == "T": T[a[2]].append((a[1], a[3], a[4], a[5], a[6], a[7], users.setdefault(a[8], len(users)), 1 if (a[9] and a[8] == a[9]) else 0, a[10], a[11] if a[11] is not None else -1))
                elif a[0] == "C": born[a[2]] = a[1]
                elif a[0] == "S": sol = a[2]
    coins = {}
    for m, L in T.items():
        if len(L) >= 20: A = np.array(L, dtype=np.float64); coins[m] = A[np.argsort(A[:, 0], kind="stable")]
    return coins, born, sol

def samples(coins, born, sol_usd):
    """Every coin, every 5 s, at a dip moment (>= 5% under the 5-min high after a >= 15% pump), certain rugs left out."""
    out = []
    for m, A in coins.items():
        T = A[:, 0]; t = np.ceil(T[0] / 5) * 5 + 5
        while t <= T[-1]:
            j = int(np.searchsorted(T, t))
            if j > 0 and t - T[j - 1] <= 15 and 3000 <= A[j - 1, 5] * sol_usd <= 300000:
                f = features(A, t, born.get(m), sol_usd)
                if f and f["from_hi5"] <= -0.05 and f["pump"] >= 0.15:
                    h = holders(A, t, born.get(m))
                    if not (h["dev_sold"] or h["whale_dump"]):
                        s = simulate(A, t)
                        if s: f.update(h); f.update(s); f["mint"] = m; f["t"] = t; out.append(f)
            t += 5
    return out

def take(L):
    """Signals -> trades the engine could take: one position at a time, the coin's exit before the next entry, no re-entry into a loser."""
    busy = 0; lost = set(); keep = []
    for r in sorted(L, key=lambda r: r["t"]):
        if r["mint"] in lost or r["t"] < busy: continue
        keep.append(r); busy = r["exit_t"]
        if r["net"] < 0: lost.add(r["mint"])
    return keep

def fit(files, l2=5.0):
    coins, born, sol = load(files); L = samples(coins, born, sol)
    t0 = min(r["t"] for r in L); t1 = max(r["t"] for r in L); mid = (t0 + t1) / 2; hrs = (t1 - t0) / 3600 / 2
    H1 = [r for r in L if r["t"] < mid]; H2 = [r for r in L if r["t"] >= mid]
    spec = {}
    for k in LOG + LIN:  # median / std on the first half only
        v = [_tf(k, r.get(k)) for r in H1 if r.get(k) is not None]
        spec[k] = (float(np.median(v)) if v else 0.0, float(np.std(v)) if v and np.std(v) > 0 else 1.0)
    X = np.array([[1.0] + _vec(r, spec) for r in H1]); y = np.array([1.0 if r["net"] > 0 else 0.0 for r in H1]); w = np.zeros(X.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + l2 * np.r_[0, w[1:]]
        Hm = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(len(w)); Hm[0, 0] -= l2; w -= np.linalg.solve(Hm, g)
    M = {"w": list(map(float, w)), "spec": spec, "meta": {"files": files, "hours": round(2 * hrs, 2), "samples_h1": len(H1), "samples_h2": len(H2), "l2": l2}}
    g = Gut.__new__(Gut); g.w = w; g.spec = spec
    for r in L: r["p"] = g.prob(r)
    ps = sorted(r["p"] for r in H1); rows = []
    print(f"{len(L)} dip moments over {2 * hrs:.2f} h (first half fits, second half is unseen); net after {SET['cost_round_trip']:.0%}, live exits")
    for q in (0.0, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98):
        thr = ps[int(q * (len(ps) - 1))]; row = {"top": round(1 - q, 2), "p_min": round(thr, 3)}
        for nm, H in (("h1", H1), ("h2", H2)):
            for cap, (lo, hi) in (("all", (0, 1e12)), ("live", (SET["mc_min_usd"], SET["mc_max_usd"]))):
                tr = take([r for r in H if r["p"] >= thr and lo <= r["mc_usd"] <= hi])
                row[f"{nm}_{cap}"] = {"n": len(tr), "win": round(sum(r["net"] > 0 for r in tr) / len(tr), 2) if tr else None,
                                      "avg": round(float(np.mean([r["net"] for r in tr])), 4) if tr else None, "per_h": round(len(tr) / hrs, 1)}
        rows.append(row)
        f = lambda d: f"n {d['n']:3d} win {d['win'] if d['win'] is not None else 0:4.0%} avg {d['avg'] if d['avg'] is not None else 0:+6.1%} {d['per_h']:4.1f}/h"
        print(f"p >= {thr:.3f} (top {1 - q:3.0%})  ALL h1 {f(row['h1_all'])} | h2 {f(row['h2_all'])}  ||  LIVE CAPS h1 {f(row['h1_live'])} | h2 {f(row['h2_live'])}")
    ok = [r for r in rows if all(r[k]["avg"] is not None and r[k]["avg"] > 0 and r[k]["n"] >= 10 for k in ("h1_live", "h2_live"))]
    M["meta"]["thresholds"] = rows; M["meta"]["net_positive_both_halves_live"] = ok[0]["p_min"] if ok else None
    print("threshold net-positive on BOTH halves (live caps, n >= 10 each):", ok[0]["p_min"] if ok else "none")
    json.dump(M, open(MODEL, "w"), indent=0); return M

if __name__ == "__main__":
    A = sys.argv[1:]
    if "--fit" in A: fit([a for a in A if a.endswith(".gz") or a.endswith(".jsonl")])
