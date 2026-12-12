# rugcheck 27 Nov 2026, part 3 (Alex: "put coins into safety tiers, rate them, and test again").
# One rug-risk score per coin at the signal: L2 logistic regression on the signal-moment features (log1p of the heavy-tailed ones,
# standardised on TRAIN), fit on the train rounds (1-4) only, label rug = net <= -50% at 0.45 SOL. Tiers A (safest) .. D (riskiest) =
# train-score quartiles. Every tier, and the "trade only A" / "A+B" systems, read on the TEST rounds (5-7) once. Two families:
# final_stretch, and the stable-scalp entries (pooled: one model for all stable_* systems, since each has only ~5 trades a round).
# Usage: python3 tiers.py OUTDIR   (OUTDIR = forensics.py outputs made with --watch <every system>)
import bisect, collections, glob, json, math, os, sys
import numpy as np
from sklearn.linear_model import LogisticRegression
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]
R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(D, "out-*.json")), key=lambda p: int(p.split("-")[-1][:-5]))]
assert len(R) == 7
TRAIN = {0, 1, 2, 3}
# known-rugger features from strictly earlier crashes (same as analyze.py)
crash_ev = sorted(((t, m, {w for w, _, _ in dl}) for r in R for t, m, dl in r["crash"]), key=lambda x: x[0]); CT = [x[0] for x in crash_ev]
coin_all = {}
for r in R: coin_all.update(r["coins"])
early_ev = sorted(((v["crash"], m, set(v["early"])) for m, v in coin_all.items() if v["crash"]), key=lambda x: x[0]); ET = [x[0] for x in early_ev]
cre_ev = sorted(((v["ct"], m, v["creator"], v["crash"]) for m, v in coin_all.items() if v["creator"]), key=lambda x: x[0])
_kc = {}
def known(s):
    key = (s["mint"], round(s["t"], 1))
    if key in _kc: return _kc[key]
    t, m = s["t"], s["mint"]; dump = collections.Counter(); eb = collections.Counter()
    for _, mm, ws in crash_ev[:bisect.bisect_left(CT, t)]:
        if mm != m:
            for w in ws: dump[w] += 1
    for _, mm, ws in early_ev[:bisect.bisect_left(ET, t)]:
        if mm != m:
            for w in ws: eb[w] += 1
    hb = s["holders_big"]; cr = s["creator"]
    prev = [x for x in cre_ev if x[2] == cr and x[0] < t and x[1] != m]
    f = {"kr_holders_n": sum(1 for w, _ in hb if dump[w] > 0), "kr_holders_share": sum(v for w, v in hb if dump[w] > 0),
         "kr_early_n": sum(1 for w in s["early"] if eb[w] > 0), "kr_early_holders_n": sum(1 for w, _ in hb if eb[w] > 0),
         "cr_prev_coins": len(prev), "cr_prev_crashed": sum(1 for x in prev if x[3] and x[3] < t)}
    _kc[key] = f; return f
def trades(fam):
    out = []
    for ri, r in enumerate(R):
        sig = {(s["system"], s["mint"]): s for s in r["sig"]}
        for x in r["rows"]:
            if x.get("blind") or not fam(x["system"]): continue
            s = sig.get((x["system"], x["mint"]))
            if not s: continue
            f = dict(s["f"]); f.update(known(s))
            out.append({"round": ri, "row": x, "f": f, "rug": x["net"] <= -0.5})
    return out
LOG = {"age_s", "mc_sol", "holders", "vol30", "vol60", "vol300", "buyers30", "buyers60", "buyers300", "sellers30", "sellers60", "sellers300",
       "nbuys30", "nbuys60", "nbuys300", "nsells30", "nsells60", "nsells300", "big_buy60_sol", "unique_wallets", "unique_buyers_ever", "n_trades",
       "early_n", "first5s_n", "max_slot_firstbuys", "n_cluster_slots", "kr_holders_n", "kr_early_n", "kr_early_holders_n", "cr_prev_coins", "volcap300"}
DROP = {"mayhem", "pre_crash"}
def X(Z, keys): return np.array([[math.log1p(max(z["f"][k], 0)) if k in LOG else float(z["f"][k]) for k in keys] for z in Z])
def stats(rows):
    n = len(rows)
    if not n: return "n0"
    P = sorted(x["pnl_sol"] for x in rows); eq = pk = 0.54; dd = 0.0
    for x in sorted(rows, key=lambda x: x["signal_utc"] + x["hold_s"]):
        eq += x["pnl_sol"]; pk = max(pk, eq); dd = max(dd, pk - eq)
    return (f"n{n} win {100 * sum(1 for x in rows if x['net'] > 0) / n:.0f}% rugs {sum(1 for x in rows if x['net'] <= -0.5)} net {sum(P):+.2f} "
            f"wo3 {sum(P[:-3]) if n > 3 else float('nan'):+.2f} worst {min(x['net'] for x in rows):+.0%} dd {dd:.2f}")
def wallet(rows, w0=0.54):
    w = lo = w0; busy = 0; n = 0
    for x in sorted(rows, key=lambda x: x["signal_utc"]):
        if x["signal_utc"] < busy: continue
        w += x["net"] * min(0.45, w * 0.8); lo = min(lo, w); n += 1; busy = x["signal_utc"] + 18 + x["hold_s"]
    return f"{n} trades, 0.54 -> {w:.3f} SOL, low {lo:.3f}, {'FALLS below 0.5' if lo < 0.5 else 'never below 0.5'}"
def run(name, fam):
    Z = trades(fam); tr = [z for z in Z if z["round"] in TRAIN]; te = [z for z in Z if z["round"] not in TRAIN]
    keys = [k for k in sorted(Z[0]["f"]) if k not in DROP]
    print(f"\n=== {name}: train {len(tr)} trades ({sum(z['rug'] for z in tr)} rugs), test {len(te)} ({sum(z['rug'] for z in te)} rugs)")
    if sum(z["rug"] for z in tr) < 3: print("  too few train rugs to fit a score"); return
    Xt = X(tr, keys); mu, sd = Xt.mean(0), Xt.std(0) + 1e-9
    m = LogisticRegression(C=0.3, max_iter=5000, class_weight="balanced").fit((Xt - mu) / sd, [z["rug"] for z in tr])
    sc = lambda Zs: m.predict_proba((X(Zs, keys) - mu) / sd)[:, 1]
    st, se = sc(tr), sc(te)
    q = np.quantile(st, [0.25, 0.5, 0.75])
    tier = lambda v: "ABCD"[int(np.searchsorted(q, v, side="right"))]
    for z, v in zip(tr, st): z["tier"] = tier(v)
    for z, v in zip(te, se): z["tier"] = tier(v)
    from sklearn.metrics import roc_auc_score
    a_tr = roc_auc_score([z["rug"] for z in tr], st); a_te = roc_auc_score([z["rug"] for z in te], se) if 0 < sum(z["rug"] for z in te) < len(te) else float("nan")
    print(f"  score AUC train {a_tr:.2f} (in-sample) / TEST {a_te:.2f}; cut points {np.round(q, 3).tolist()}")
    top = sorted(zip(keys, m.coef_[0]), key=lambda x: -abs(x[1]))[:6]
    print("  heaviest weights (+ = riskier):", ", ".join(f"{k} {w:+.2f}" for k, w in top))
    for T in "ABCD":
        print(f"  tier {T}: train {stats([z['row'] for z in tr if z['tier'] == T])} | TEST {stats([z['row'] for z in te if z['tier'] == T])}")
    for lab, S in (("A only", "A"), ("A+B", "AB")):
        print(f"  trade {lab}: TEST {stats([z['row'] for z in te if z['tier'] in S])}; wallet TEST: {wallet([z['row'] for z in te if z['tier'] in S])}")
    print(f"  no filter: TEST {stats([z['row'] for z in te])}; wallet TEST: {wallet([z['row'] for z in te])}")
    json.dump([{"round": z["round"] + 1, "system": z["row"]["system"], "mint": z["row"]["mint"], "net": z["row"]["net"], "tier": z["tier"]} for z in Z],
              open(os.path.join(D, f"tiers-{name}.json"), "w"))
run("final_stretch", lambda s: s == "final_stretch")
run("stable", lambda s: s.startswith("stable_"))
for g in ("grad", "big", "old"):
    run(f"stable_{g}", lambda s, g=g: s.startswith(f"stable_{g}_"))

# ---------------------------------------------------------------- footprint (Alex 27 Nov: "volume footprint like TradingView")
# Entry filters, fixed BEFORE reading any result: F1 skip when the 60 s delta into the signal is negative; F2 skip when the last 15 s
# or the last 1m candle is distribution (green with negative delta); F3 skip when the 5-min cumulative delta is negative; F4 skip when
# one sell was >= 20% of the last minute's volume. Read on train and on TEST. Plus each footprint feature's rug AUC train / test.
from sklearn.metrics import roc_auc_score
FPF = {"F1 delta60<0": lambda f: f["fp60_delta"] < 0, "F2 last candle distribution": lambda f: f["fp15_last_distrib"] or f["fp60_last_distrib"],
       "F3 cum delta 5m<0": lambda f: f["fp_cd300"] < 0, "F4 big sell >=20% of 1m": lambda f: f["fp_bigsell60_share"] >= 0.2}
for name, fam in (("final_stretch", lambda s: s == "final_stretch"), ("stable (all stable_*, no fp exit)", lambda s: s.startswith("stable_") and "_fp" not in s)):
    Z = trades(fam); tr = [z for z in Z if z["round"] in TRAIN]; te = [z for z in Z if z["round"] not in TRAIN]
    print(f"\n=== FOOTPRINT entry filters, {name}: baseline train {stats([z['row'] for z in tr])} | TEST {stats([z['row'] for z in te])}")
    for k, fn in FPF.items():
        print(f"  skip {k}: train {stats([z['row'] for z in tr if not fn(z['f'])])} | TEST {stats([z['row'] for z in te if not fn(z['f'])])}")
    out = []
    for k in sorted(z for z in Z[0]["f"] if z.startswith("fp")):
        try:
            a = roc_auc_score([z["rug"] for z in tr], [z["f"][k] for z in tr]); b = roc_auc_score([z["rug"] for z in te], [z["f"][k] for z in te])
            out.append(f"{k} {a:.2f}/{b:.2f}")
        except ValueError: pass
    print("  rug AUC train/TEST:", ", ".join(out))
# Exit read: the fp1/fp2 systems vs their base on the same entries (systems board, train / TEST)
by = collections.defaultdict(lambda: ([], []))
for ri, r in enumerate(R):
    for x in r["rows"]:
        if not x.get("blind"): by[x["system"]][0 if ri in TRAIN else 1].append(x)
print("\n=== FOOTPRINT exit read (fp1 = 3 SOL / 2x, fp2 = 6 SOL / 3x) vs the same entry without it")
for base, fps in (("final_stretch", ("fs_fp1", "fs_fp2")),) + tuple((f"stable_{k}_{t}_b", (f"stable_{k}_{t}_b_fp1", f"stable_{k}_{t}_b_fp2")) for k, t in (("grad", "any"), ("grad", "pb"), ("big", "any"), ("old", "any"))):
    for n in (base,) + fps:
        print(f"  {n:24s} train {stats(by[n][0])} | TEST {stats(by[n][1])}")
