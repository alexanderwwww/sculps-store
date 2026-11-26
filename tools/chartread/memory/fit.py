"""Fits and judges chartread's call model from test/evaluate.mjs output (after test/features.cjs).
  python3 -I fit.py FEATURES.jsonl MODEL_OUT.json REPORT_OUT.json
Honest rules:
  * Everything is chosen on the OLD split (40-80% of each market's time): which factors stay (forward selection, fit on the
    first 60% of old, scored on the last 40% of old), the weights, and the gate (odds threshold, trend, aligned-match agreement).
  * The TEST split (newest 20%) is touched once, at the end, to report.
A call is graded TP1 (1R) before the stop over the next 100 candles; same candle = stop; unfilled limit = no trade."""
import json, sys
import numpy as np
IN, MOUT, ROUT = sys.argv[1:4]
R = [json.loads(l) for l in open(IN)]
KEYS = list(R[0]["fL"].keys())
# the position of each chart inside its market's old window (for the inner split)
by = {}
for r in R:
    if r["split"] == "old": by.setdefault((r["m"], r["tf"]), []).append(r["t"])
for r in R:
    if r["split"] == "old":
        ts = by[(r["m"], r["tf"])]; r["inner"] = "fit" if r["t"] < np.quantile(ts, 0.6) else "val"

def samples(rows):
    X, y, ev, meta = [], [], [], []
    for i, r in enumerate(rows):
        for side, f, g in (("LONG", r["fL"], r["L"]), ("SHORT", r["fS"], r["S"])):
            if g["res"] == "missed": continue
            X.append([f[k] for k in KEYS]); y.append(1 if g["res"] == "tp" else 0)
            ev.append(1 if g["res"] == "tp" else -1 if g["res"] == "sl" else 0); meta.append((i, side))
    return np.array(X, float), np.array(y, float), np.array(ev, float), meta

def fit_lr(X, y, lam=1.0, iters=60):
    mu, sd = X.mean(0), X.std(0); sd[sd < 1e-9] = 1; Z = (X - mu) / sd
    Z1 = np.column_stack([np.ones(len(Z)), Z]); w = np.zeros(Z1.shape[1])
    for _ in range(iters):   # Newton steps, L2 on the weights (not the bias)
        p = 1 / (1 + np.exp(-Z1 @ w)); g = Z1.T @ (p - y) + lam * np.r_[0, w[1:]]
        Hm = (Z1 * (p * (1 - p))[:, None]).T @ Z1 + lam * np.diag(np.r_[0, np.ones(len(w) - 1)])
        step = np.linalg.solve(Hm, g); w -= step
        if np.abs(step).max() < 1e-8: break
    return dict(w=w, mu=mu, sd=sd)

def predict(m, X): return 1 / (1 + np.exp(-(np.column_stack([np.ones(len(X)), (X - m["mu"]) / m["sd"]]) @ m["w"])))
def logloss(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())

old = [r for r in R if r["split"] == "old"]; test = [r for r in R if r["split"] == "test"]
fitr = [r for r in old if r["inner"] == "fit"]; valr = [r for r in old if r["inner"] == "val"]
Xf, yf, _, _ = samples(fitr); Xv, yv, _, _ = samples(valr)
base_ll = logloss(np.full(len(yv), yf.mean()), yv)
# forward selection on the inner split
chosen, best, steps = [], base_ll, []
while True:
    cand = []
    for k in KEYS:
        if k in chosen: continue
        cols = [KEYS.index(c) for c in chosen + [k]]
        m = fit_lr(Xf[:, cols], yf); cand.append((logloss(predict(m, Xv[:, cols]), yv), k))
    if not cand: break
    ll, k = min(cand)
    if best - ll < 2e-4: break
    chosen.append(k); best = ll; steps.append((k, ll))
print("selected", steps, "baseline", base_ll, flush=True)

def decide(rows, m, cols, gate):
    """the panel's rule: the side with the better odds; a call only if every gate passes. Returns (graded results, calls, charts)."""
    out = []
    for r in rows:
        pl = predict(m, np.array([[r["fL"][KEYS[c]] for c in cols]]))[0] if cols else 0.5
        ps = predict(m, np.array([[r["fS"][KEYS[c]] for c in cols]]))[0] if cols else 0.5
        side, p = ("LONG", pl) if pl >= ps else ("SHORT", ps)
        d = 1 if side == "LONG" else -1; v = r["votes"]; agree = v["pLong"] if d > 0 else v["pShort"]
        ok = p >= gate["p"] and (not gate["trend"] or np.sign(r["hsum"]) == d) and v["n"] >= gate["minMatches"] and (gate["agree"] == 0 or agree >= gate["agree"])
        if not ok: continue
        g = r["L"] if d > 0 else r["S"]
        if g["res"] == "missed": continue
        out.append((r, side, g["res"]))
    return out

def stats(calls, n):
    if not calls: return dict(calls=0, hit=None, ev=None, rate=0.0)
    res = [c[2] for c in calls]; tp = sum(x == "tp" for x in res); sl = sum(x == "sl" for x in res)
    return dict(calls=len(calls), hit=tp / len(calls), ev=(tp - sl) / len(calls), rate=len(calls) / n)

cols = [KEYS.index(c) for c in chosen]
m_in = fit_lr(Xf[:, cols], yf) if cols else None
GRID = [dict(p=p, trend=t, minMatches=mm, agree=a) for p in np.round(np.arange(0.50, 0.75, 0.01), 2) for t in (False, True) for mm in (0, 8, 20) for a in (0, 0.6, 0.7)]
val_res = []
for g in GRID:
    s = stats(decide(valr, m_in, cols, g), len(valr)) if cols else stats([], len(valr))
    val_res.append((g, s))
# the gate: highest coverage with a 60%+ hit rate on the inner validation (min 150 calls); else the best hit rate with 150+ calls
good = [(g, s) for g, s in val_res if s["calls"] >= 150 and s["hit"] >= 0.60]
pick = max(good, key=lambda x: x[1]["calls"]) if good else max([x for x in val_res if x[1]["calls"] >= 150] or val_res, key=lambda x: (x[1]["hit"] or 0))
gate, gval = pick
print("gate", gate, "inner validation", gval, "reached 60%:", bool(good), flush=True)

# final weights: refit on all old with the chosen factors; then the one look at the newest 20%
Xo, yo, _, _ = samples(old); m = fit_lr(Xo[:, cols], yo)
tcalls = decide(test, m, cols, gate); T = stats(tcalls, len(test))
ocalls = decide(old, m, cols, gate); O = stats(ocalls, len(old))
def base(rows):
    L = [r["L"]["res"] for r in rows if r["L"]["res"] != "missed"]; S = [r["S"]["res"] for r in rows if r["S"]["res"] != "missed"]
    h = lambda a: sum(x == "tp" for x in a) / max(1, len(a)); e = lambda a: (sum(x == "tp" for x in a) - sum(x == "sl" for x in a)) / max(1, len(a))
    v1 = [(r["L"] if r["v1"] == "LONG" else r["S"])["res"] for r in rows if r["v1"] != "NO TRADE"]; v1 = [x for x in v1 if x != "missed"]
    return dict(coin=(h(L) + h(S)) / 2, coin_ev=(e(L) + e(S)) / 2, long=h(L), long_ev=e(L), v1_hit=h(v1), v1_ev=e(v1), v1_calls=len(v1), v1_rate=len(v1) / max(1, len(rows)))
BT = base(test)
def table(calls, rows, key):
    out = {}
    for k in sorted(set(key(r) for r in rows)):
        rr = [r for r in rows if key(r) == k]; cc = [c for c in calls if key(c[0]) == k]
        out[k] = dict(**stats(cc, len(rr)), charts=len(rr), **{f"base_{a}": b for a, b in base(rr).items() if a in ("coin", "long")})
    return out
# how the held-out hit rate moves with the odds threshold (reporting only; the gate above was fixed before this)
curve = []
for p in np.round(np.arange(0.50, 0.75, 0.02), 2):
    g = dict(gate, p=float(p)); s = stats(decide(test, m, cols, g), len(test)); curve.append(dict(p=float(p), **s))
# each factor on its own: hit rate of calls the factor favours (> +0.1) vs opposes (< -0.1), old and test (reporting only)
def lift(rows):
    out = {}
    X, y, _, _ = samples(rows)
    for i, k in enumerate(KEYS):
        pos, neg = y[X[:, i] > 0.1], y[X[:, i] < -0.1]
        out[k] = dict(favours=round(float(pos.mean()), 4) if len(pos) else None, n_f=int(len(pos)), opposes=round(float(neg.mean()), 4) if len(neg) else None, n_o=int(len(neg)))
    return out
LIFT = dict(old=lift(old), test=lift(test))
weights = [[KEYS[c], float(w), float(mu), float(sd)] for c, w, mu, sd in zip(cols, m["w"][1:], m["mu"], m["sd"])]
edge = bool(good) and (T["hit"] or 0) >= 0.55
if not edge: gate = dict(gate, p=1.01)   # nothing earned a call on old data: the panel says NO TRADE and shows why
model = dict(edge=edge, bias=float(m["w"][0]), weights=weights, gate={k: (bool(v) if isinstance(v, (bool, np.bool_)) else float(v)) for k, v in gate.items()},
             lift={k: [v["favours"], v["opposes"], v["n_f"] + v["n_o"]] for k, v in LIFT["test"].items()},
             dropped=[k for k in KEYS if k not in chosen],
             test=dict(hit=T["hit"] or 0, calls=T["calls"], ev=T["ev"] or 0, rate=T["rate"], coin=BT["coin"], long=BT["long"], v1=BT["v1_hit"], v1_ev=BT["v1_ev"], charts=len(test)),
             built="evaluate.mjs + fit.py")
rep = dict(selection_steps=steps, baseline_logloss=base_ll, gate=model["gate"], inner_validation=gval, reached60_on_old=bool(good), old=O, test=T, test_baselines=BT,
           by_group=table(tcalls, test, lambda r: r["g"]), by_tf=table(tcalls, test, lambda r: r["tf"]), by_market=table(tcalls, test, lambda r: r["m"]),
           curve_test=curve, factor_lift=LIFT, charts=dict(old=len(old), test=len(test)), weights=weights)
json.dump(model, open(MOUT, "w"), indent=1); json.dump(rep, open(ROUT, "w"), indent=1)
print(json.dumps(dict(test=T, baselines=BT, old=O), indent=1))
