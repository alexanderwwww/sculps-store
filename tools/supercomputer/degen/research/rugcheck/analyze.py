# rugcheck 27 Nov 2026: reads the 7 forensics.py outputs (tournament-2 rounds, in time order). Train = rounds 1-4, test = rounds 5-7.
# Part 1: which signal-moment feature separates final_stretch's rugs (net <= -50% at 0.45 SOL / 6%) from the rest; rules picked on
#         train only, read once on test. Known ruggers are built ONLY from crashes that happened before the signal.
# Part 2: every system's board (train / test / all), net without its best 3, worst trade, drawdown, and the wallet simulation.
# Usage: python3 analyze.py OUTDIR
import bisect, collections, glob, json, math, os, sys
D = sys.argv[1]
R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(D, "out-*.json")), key=lambda p: int(p.split("-")[-1][:-5]))]
assert len(R) == 7, len(R)
TRAIN = {0, 1, 2, 3}
# ---------------------------------------------------------------- known ruggers, strictly earlier
crash_ev = []  # (t, mint, set(dumpers))
for r in R:
    for t, m, dl in r["crash"]: crash_ev.append((t, m, {w for w, _, _ in dl}))
crash_ev.sort(key=lambda x: x[0]); CT = [x[0] for x in crash_ev]
coin_all = {}
for r in R: coin_all.update(r["coins"])
# early buyers of coins that crashed, by crash time; creators by creation time with their crash
early_ev = sorted(((v["crash"], m, set(v["early"])) for m, v in coin_all.items() if v["crash"]), key=lambda x: x[0]); ET = [x[0] for x in early_ev]
cre_ev = sorted(((v["ct"], m, v["creator"], v["crash"]) for m, v in coin_all.items() if v["creator"]), key=lambda x: x[0])
def known(sig):
    t, m = sig["t"], sig["mint"]
    i = bisect.bisect_left(CT, t); dump = collections.Counter()
    for _, mm, ws in crash_ev[:i]:
        if mm != m:
            for w in ws: dump[w] += 1
    hb = sig["holders_big"]
    f = {}
    f["kr_holders_n"] = sum(1 for w, _ in hb if dump[w] > 0)
    f["kr_holders_share"] = sum(s for w, s in hb if dump[w] > 0)
    f["kr_holders_n2"] = sum(1 for w, _ in hb if dump[w] >= 2)
    j = bisect.bisect_left(ET, t); eb = collections.Counter()
    for _, mm, ws in early_ev[:j]:
        if mm != m:
            for w in ws: eb[w] += 1
    f["kr_early_n"] = sum(1 for w in sig["early"] if eb[w] > 0)
    f["kr_early_frac"] = f["kr_early_n"] / len(sig["early"]) if sig["early"] else 0
    f["kr_early_holders_n"] = sum(1 for w, _ in hb if eb[w] > 0)
    cr = sig["creator"]
    prev = [x for x in cre_ev if x[2] == cr and x[0] < t and x[1] != m]
    f["cr_prev_coins"] = len(prev); f["cr_prev_crashed"] = sum(1 for x in prev if x[3] and x[3] < t)
    return f

def auc(pos, neg):
    if not pos or not neg: return None
    s = 0.0
    for p in pos:
        for q in neg: s += 1 if p > q else 0.5 if p == q else 0
    return s / (len(pos) * len(neg))
def stats(rows, size=0.45):
    n = len(rows)
    if not n: return {"n": 0}
    P = [x["pnl_sol"] for x in rows]
    srt = sorted(P)
    eq = 0.54; pk = eq; dd = 0.0
    for x in sorted(rows, key=lambda x: x["signal_utc"] + x["hold_s"] + 9):
        eq += x["pnl_sol"]; pk = max(pk, eq); dd = max(dd, pk - eq)
    return {"n": n, "win": round(100 * sum(1 for x in rows if x["net"] > 0) / n, 1), "net": round(sum(P), 3), "wo3": round(sum(srt[:-3]), 3) if n > 3 else None,
            "worst": round(min(x["net"] for x in rows), 3), "dd054": round(dd, 3), "mean": round(sum(x["net"] for x in rows) / n, 4)}

# ---------------------------------------------------------------- part 1
FS = []
for ri, r in enumerate(R):
    sig = {s["mint"]: s for s in r["sig"] if s["system"] == "final_stretch"}
    for x in r["rows"]:
        if x["system"] != "final_stretch" or x.get("blind"): continue
        s = sig.get(x["mint"])
        if not s: continue
        f = dict(s["f"]); f.update(known(s))
        FS.append({"round": ri, "row": x, "f": f, "rug": x["net"] <= -0.5})
print("PART 1  final_stretch, 9 s / 6% / 0.45 SOL")
print("all", stats([z["row"] for z in FS]), "rugs", sum(z["rug"] for z in FS), " <= -90%:", sum(1 for z in FS if z["row"]["net"] <= -0.9))
tr = [z for z in FS if z["round"] in TRAIN]; te = [z for z in FS if z["round"] not in TRAIN]
print("train", stats([z["row"] for z in tr]), "rugs", sum(z["rug"] for z in tr)); print("test ", stats([z["row"] for z in te]), "rugs", sum(z["rug"] for z in te))
keys = sorted(FS[0]["f"])
print("\nfeature AUC (rug higher = >0.5) train / test, rug median vs other median (all)")
A = []
for k in keys:
    a1 = auc([z["f"][k] for z in tr if z["rug"]], [z["f"][k] for z in tr if not z["rug"]])
    a2 = auc([z["f"][k] for z in te if z["rug"]], [z["f"][k] for z in te if not z["rug"]])
    med = lambda L: sorted(L)[len(L) // 2] if L else None
    A.append((k, a1, a2, med([z["f"][k] for z in FS if z["rug"]]), med([z["f"][k] for z in FS if not z["rug"]])))
for k, a1, a2, m1, m2 in sorted(A, key=lambda x: -abs((x[1] or .5) - .5)):
    print(f"  {k:22s} {a1:.2f} / {a2:.2f}   rug {m1:.4g}  other {m2:.4g}" if a1 is not None and a2 is not None else f"  {k} n/a")
# rule search on TRAIN only: skip when feature >= q (or <= q), q = train deciles; kept >= 40 train trades; score = train net kept
def cands(Z):
    out = []
    for k in keys:
        vals = sorted({z["f"][k] for z in Z})
        qs = sorted({vals[int(len(vals) * p / 10)] for p in range(1, 10)}) if len(vals) > 10 else vals
        for q in qs:
            for side in (">=", "<="):
                out.append((k, side, q))
    return out
def keep(z, rule):
    k, side, q = rule; v = z["f"][k]
    return not (v >= q if side == ">=" else v <= q)
res = []
for rule in cands(tr):
    K = [z for z in tr if keep(z, rule)]
    if len(K) < 40: continue
    st = stats([z["row"] for z in K]); res.append((st["net"], st["wo3"], rule, st))
res.sort(key=lambda x: -x[0])
print("\ntop 10 single-feature skip rules on TRAIN (skip when ...):")
for net, wo3, rule, st in res[:10]:
    print(f"  {rule[0]} {rule[1]} {rule[2]:.4g}: {st}  rugs left {sum(1 for z in tr if keep(z, rule) and z['rug'])}/{sum(z['rug'] for z in tr)}")
# PRE-REGISTERED pick (written before the test half is read): #1 = best train net; #2 = best train net without its best 3 among
# rules that keep >= 40 trades and remove >= 1/3 of train rugs
pick1 = res[0][2]
r2 = [x for x in res if sum(1 for z in tr if not keep(z, x[2]) and z["rug"]) >= sum(z["rug"] for z in tr) / 3]
pick2 = max(r2, key=lambda x: x[1])[2] if r2 else None
print("\nPRE-REGISTERED picks:", pick1, pick2)
for nm, rule in (("pick1", pick1), ("pick2", pick2)):
    if not rule: continue
    for part, Z in (("train", tr), ("TEST", te)):
        K = [z for z in Z if keep(z, rule)]; S = [z for z in Z if not keep(z, rule)]
        print(f"  {nm} {part}: kept {stats([z['row'] for z in K])}; skipped {len(S)} (rugs {sum(z['rug'] for z in S)}/{sum(z['rug'] for z in Z)}, winners {sum(1 for z in S if z['row']['net'] > 0)})")
    print(f"  {nm} TEST baseline: {stats([z['row'] for z in te])}")
# hindsight check: best rule ON TEST (to show what overfitting would claim; not a result)
best_te = max(((stats([z['row'] for z in te if keep(z, x[2])])["net"], x[2]) for x in res), key=lambda x: x[0])
print("  (hindsight, NOT a result) best of the train-eligible rules read on test:", best_te)
# rug crash timing: did the crash happen inside the 9 s entry lag / within 60 s / later?
print("\nrugs: seconds from signal to the trade's exit, and their exit reasons")
for z in sorted([z for z in FS if z["rug"]], key=lambda z: z["row"]["signal_utc"]):
    x = z["row"]; f = z["f"]
    print(f"  r{z['round']+1} {x['mint'][:6]} net {x['net']:+.2f} hold {x['hold_s']:>5}s peak {x['peak']:+.2f} {x['why_out'][:28]:28s} top10 {f['top10']:.2f} dev {f['dev_share']:.3f} early_hold {f['early_hold']:.3f} kr_h {f['kr_holders_n']} kr_e {f['kr_early_n']} age {f['age_s']:.0f} buy60 {f['buyshare60']:.2f}")
json.dump([{"round": z["round"] + 1, "mint": z["row"]["mint"], "net": z["row"]["net"], "rug": z["rug"], **z["f"]} for z in FS], open(os.path.join(D, "fs-features.json"), "w"))

# ---------------------------------------------------------------- part 2
print("\nPART 2  every system: all | train (r1-4) | TEST (r5-7)")
byS = collections.defaultdict(lambda: collections.defaultdict(list))
for ri, r in enumerate(R):
    for x in r["rows"]:
        if x.get("blind"): continue
        byS[x["system"]]["all"].append(x); byS[x["system"]]["train" if ri in TRAIN else "test"].append(x)
names = sorted(byS, key=lambda n: -stats(byS[n]["train"]).get("net", -99) if byS[n]["train"] else 99)
for n in names:
    print(f"{n:24s} ALL {stats(byS[n]['all'])}\n{'':24s} tr  {stats(byS[n]['train'])}\n{'':24s} TE  {stats(byS[n]['test'])}")
def wallet(rows, w0=0.54, cap=0.45, frac=0.8):
    w = w0; lo = w0; busy = 0; n = 0; path = []
    for x in sorted(rows, key=lambda x: x["signal_utc"]):
        if x["signal_utc"] < busy: continue  # one trade at a time
        sz = min(cap, w * frac); w += x["net"] * sz; lo = min(lo, w); n += 1; busy = x["signal_utc"] + 9 + x["hold_s"] + 9; path.append(round(w, 3))
    return {"trades": n, "end": round(w, 3), "low": round(lo, 3), "below_0.5": any(p < 0.5 for p in path)}
json.dump({n: {p: stats(byS[n][p]) for p in ("all", "train", "test")} for n in byS}, open(os.path.join(D, "boards.json"), "w"), indent=1)
eligible = [n for n in names if n != "final_stretch" and len(byS[n]["train"]) >= 20]
if eligible:
    best = max(eligible, key=lambda n: stats(byS[n]["train"])["net"])
    print(f"\nPRE-REGISTERED stable pick (best train net, train n >= 20): {best}")
    print("  train", stats(byS[best]["train"]), "\n  TEST ", stats(byS[best]["test"]))
    print("  wallet sim TEST only:", wallet(byS[best]["test"]), " all 7 rounds:", wallet(byS[best]["all"]))
print("final_stretch wallet sim all 7 rounds:", wallet(byS["final_stretch"]["all"]))
