# Dynamic-exit study (26 Nov 2026), step 3: the honest test of every exit (and every leech re-entry mode) on every family.
# PRE-DECLARED before looking at any test number:
#   TRAIN = signals before the 60% trade-count quantile of the tape, TEST = the rest. Walk-forward: 3 folds, train [0, b), test
#   [b, b+15%) for b = 55/70/85%, the pick re-made on each fold's own train.
#   PICK (one variant per family and exit type, train only, n >= 30): among variants with train win >= 60% AND net > 0, the best
#   train net without its best 3 trades; if none qualifies, the best train net without its best 3 (and the row says so).
#   STRICT PASS = test n >= 30, win >= 60%, net > 0, net without the best 3 > 0, AND the walk-forward pooled the same four,
#   AND at least 2 of the 3 folds net > 0.
#   LEECH (Alex 26 Nov: "scalp more than one dip in a coin, like a leech"): after an exit fill, the same coin may be bought again on
#   the next valid setup (dip / momentum return / higher low / any of them / the family's own signal) once a cooldown has passed,
#   while it is alive: 60 s volume >= a floor, not mayhem, dev not sold out, no dev sell in 120 s, no single sell >= 5 SOL in 60 s,
#   under 3 h old, above 10% of its peak. Max entries per coin 2/3/5, cooldown 30/120 s, floor 3/10 SOL; every re-entry uses the
#   same exit. The leech setting is picked on train with the same rule, given that type's single-entry exit pick.
#        python3 run.py TAPE_DIR OUT.json
import sys, os, json, pickle, time, collections
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core as K
D, OUTF = sys.argv[1], sys.argv[2]
P = pickle.load(open(D + "/sigs.pkl", "rb")); FAM = P["fam"]
if os.path.exists(D + "/brain_sigs.pkl"): FAM.update(pickle.load(open(D + "/brain_sigs.pkl", "rb")))
ONLY = [x for x in os.environ.get("ONLY", "").split(",") if x]
if ONLY: FAM = {k: v for k, v in FAM.items() if k in ONLY}
T = K.Tape(D)
V = K.variants(); NAMES = [K.vname(v) for v in V]
LOCKS = {"lock0.08", "lock0.12", "lock0.2"}; RUGS = {"dev", "top", "big2", "big5"}
def vtype(v):
    base, S, half = v
    S = [x for x in S if not x.startswith("be")]
    if half: return "partial"
    core = [x for x in S if x not in LOCKS and x not in RUGS]
    if not S: return "fixed"
    if not core: return "lock" if any(x in LOCKS for x in S) and not any(x in RUGS for x in S) else ("rug" if not any(x in LOCKS for x in S) else "combo")
    if len(S) == 1:
        x = core[0]
        return {"bs": "momentum_share", "fl": "momentum_flow", "dr": "volume_dryup", "st": "structure", "at": "atr_trail"}[x[:2]]
    return "combo"
VT = [vtype(v) for v in V]
TYPES = ["fixed", "momentum_share", "momentum_flow", "volume_dryup", "structure", "atr_trail", "lock", "rug", "partial", "combo", "ALL"]
FROZEN = {"final_stretch": (("tp0.15", "time1800"), (), None), "crowd_dip_safe": (("tp0.15", "time1800"), (), None),
          "crowd_dip_morning": (("tp0.15", "sl-0.25", "time1800"), (), None), "smart_pb_dev": (("tp0.15", "sl-0.5", "time600"), (), None)}
q = lambda f: T.q(f)
FOLDS = [(0.0, b, b, b + 0.15 + (1e-9 if b == 0.85 else 0)) for b in (0.55, 0.70, 0.85)]
MAIN = (0.0, 0.6, 0.6, 1.0 + 1e-9)

def all_nets(R):
    G = np.empty((len(V), len(R["cost"])))
    for k, v in enumerate(V): g, _ = K.gross_of(R, v); G[k] = g - R["cost"]
    return G
def st(net): return K.stats(net)
def ok(s): return s["n"] >= 30 and s["win"] >= 0.6 and s["sol"] > 0
def pick(G, mask, cand):
    best = None
    for k in cand:
        s = st(G[k][mask])
        if s["n"] < 30: continue
        key = (ok(s), s["wo3"], s["sol"])
        if best is None or key > best[0]: best = (key, k, s)
    return best

# ---------------------------------------------------------------- leech machinery
SETUP_CACHE = {}
def setups(m, fam):
    if (m, fam) in SETUP_CACHE: return SETUP_CACHE[(m, fam)]
    c = T.coin(m); t, px, cs, cb = c["t"], c["px"], c["cs"], c["cb"]; n = len(t); ar = np.arange(1, n + 1)
    i60 = np.searchsorted(t, t - 60, side="left"); vol60 = cs[ar] - cs[i60]
    i30 = np.searchsorted(t, t - 30, side="left"); v30 = cs[ar] - cs[i30]; bs30 = (cb[ar] - cb[i30]) / np.maximum(v30, 1e-12)
    s = pd.Series(px, index=pd.to_datetime(t, unit="s"))
    hi300 = s.rolling("300s", closed="both").max().values; mx30 = s.rolling("30s", closed="both").max().values
    mn120 = s.rolling("120s", closed="both").min().values
    j120 = np.searchsorted(t, t - 120, side="right") - 1; mn_prev = np.where(j120 >= 0, mn120[np.maximum(j120, 0)], np.inf)
    j60 = np.searchsorted(t, t - 60, side="right") - 1; p60 = np.where(j60 >= 0, px[np.maximum(j60, 0)], px)
    sell = c["buy"] == 0
    devs = sell & (c["usr"] == c["cre"]) & (c["cre"] >= 0) & (c["sol"] >= 0.01); big = sell & (c["sol"] >= 5)
    cdv = np.r_[0, np.cumsum(devs)]; cbg = np.r_[0, np.cumsum(big)]
    k120 = np.searchsorted(t, t - 120, side="left")
    alive = (~c["may"].astype(bool)) & (~c["devsold"]) & ((cdv[ar] - cdv[k120]) == 0) & ((cbg[ar] - cbg[i60]) == 0) & \
            (t - c["born"] < 3 * 3600 - 1800) & (px > 0.1 * c["peak"]) & (t - c["born"] >= 60)
    dd = px / hi300 - 1
    S = {"dip": (dd >= -0.35) & (dd <= -0.12) & (bs30 >= 0.55),
         "mom": (px >= 0.98 * hi300) & (px / p60 - 1 >= 0.05) & (bs30 >= 0.6),
         "hl": (mn120 > mn_prev) & (px >= 0.999 * mx30) & (bs30 >= 0.55)}
    S["any"] = S["dip"] | S["mom"] | S["hl"]
    if fam.startswith("crowd_dip"):
        base, gate = K.cd_cond(T, c); S["own"] = base & gate
    out = {}
    for name, b in S.items():
        for F in (3, 10):
            out[(name, F)] = t[b & alive & (vol60 >= F)]
    SETUP_CACHE[(m, fam)] = out
    return out
CC = {}
def comp1(m, ts):
    k = (m, round(ts, 3))
    if k not in CC: CC[k] = K.comps(T, m, ts)
    return CC[k]
def one(r, v):
    g, to = K.gross_of(K.stack([r]), v); return float(g[0] - r["cost"]), float(to[0])
def leech(fam, firsts, v, setup, F, cd, mx):
    """firsts: the family's first entries (comps dicts). Returns rows (t_sig, net, entry_no)."""
    rows = []
    for r in firsts:
        net, to = one(r, v); rows.append((r["t_sig"], net, 1)); m = r["m"]
        if mx < 2: continue
        tset = setups(m, fam)[(setup, F)]
        for k in range(2, mx + 1):
            j = np.searchsorted(tset, to + cd, side="right")
            if j >= len(tset): break
            r2 = comp1(m, float(tset[j]))
            if r2 is None: break
            net2, to2 = one(r2, v)
            if to2 <= r2["t_in"]: break
            rows.append((r2["t_sig"], net2, k)); to = to2
    return rows
LGRID = [(s_, F, cd, mx) for s_ in ("dip", "mom", "hl", "any", "own") for F in (3, 10) for cd in (30, 120) for mx in (2, 3, 5)]

def evaluate(fam, R, G, split):
    a, b, c_, d = split; tr = (R["t"] >= q(a)) & (R["t"] < q(b)); te = (R["t"] >= q(c_)) & (R["t"] < q(d) if d <= 1 else True)
    out = {}
    for typ in TYPES:
        cand = range(len(V)) if typ == "ALL" else [k for k in range(len(V)) if VT[k] == typ]
        p = pick(G, tr, cand)
        if p is None: out[typ] = None; continue
        key, k, s_tr = p; s_te = st(G[k][te])
        out[typ] = {"variant": NAMES[k], "k": k, "train_ok": bool(key[0]), "train": s_tr, "test": s_te,
                    "test_netsol_series": [float(x) for x in G[k][te]]}
    return out

def lrows_split(rows, lo, hi): return [x for x in rows if lo <= x[0] < hi]
def leech_eval(fam, R, firsts, k, split):
    a, b, c_, d = split; lo_tr, hi_tr, lo_te, hi_te = q(a), q(b), q(c_), (q(d) if d <= 1 else 1e18)
    v = V[k]; best = None; table = {}
    for cfg in LGRID:
        if cfg[0] == "own" and not fam.startswith("crowd_dip"): continue
        rows = leech(fam, firsts, v, *cfg)
        s_tr = st([x[1] for x in lrows_split(rows, lo_tr, hi_tr)])
        table[cfg] = rows
        if s_tr["n"] < 30: continue
        key = (ok(s_tr), s_tr["wo3"], s_tr["sol"])
        if best is None or key > best[0]: best = (key, cfg, s_tr)
    if best is None: return None
    rows = table[best[1]]; te_rows = lrows_split(rows, lo_te, hi_te)
    by = collections.defaultdict(list)
    for x in te_rows: by[min(x[2], 3)].append(x[1])
    by_all = collections.defaultdict(list)
    for x in rows: by_all[min(x[2], 3)].append(x[1])
    return {"cfg": list(best[1]), "train_ok": bool(best[0][0]), "train": best[2], "test": st([x[1] for x in te_rows]),
            "test_by_entry": {str(e): st(v_) for e, v_ in sorted(by.items())}, "all_by_entry": {str(e): st(v_) for e, v_ in sorted(by_all.items())},
            "test_series": [x[1] for x in te_rows]}

RES = {}
t0 = time.time()
for fam, L in FAM.items():
    if not L: continue
    R = K.stack(L); G = all_nets(R)
    firsts = L
    print(f"\n######## {fam}: {len(L)} entries, train {int(((R['t'] < q(0.6))).sum())} / test {int((R['t'] >= q(0.6)).sum())}  ({time.time() - t0:.0f}s)", flush=True)
    res = {"n": len(L)}
    if fam in FROZEN:
        g_, _ = K.gross_of(R, FROZEN[fam]); nf = g_ - R["cost"]
        tr = R["t"] < q(0.6); res["frozen"] = {"variant": K.vname(FROZEN[fam]), "train": st(nf[tr]), "test": st(nf[~tr]), "all": st(nf)}
        print("frozen", res["frozen"]["variant"], "train", res["frozen"]["train"], "test", res["frozen"]["test"])
    main = evaluate(fam, R, G, MAIN); res["main"] = main
    # HINDSIGHT ceiling (not a pick, never used to choose): the best TEST cell of all variants with 60%+ wins, by net without best 3
    te_m = R["t"] >= q(0.6); hs = None; n60 = 0
    for kk in range(len(V)):
        s_ = st(G[kk][te_m])
        if s_["n"] >= 30 and s_["win"] >= 0.6:
            n60 += 1
            if hs is None or s_["wo3"] > hs[1]["wo3"]: hs = (kk, s_)
    res["hindsight"] = {"variants_60pct_on_test": n60, "best": ({"variant": NAMES[hs[0]], "test": hs[1], "train": st(G[hs[0]][~te_m])} if hs else None)}
    print("HINDSIGHT (not a pick):", n60, "variants at 60%+ on test; best", res["hindsight"]["best"])
    wf = [evaluate(fam, R, G, f) for f in FOLDS]
    res["wf"] = {}
    for typ in TYPES:
        series = []; folds = []
        for w in wf:
            if w.get(typ): series += w[typ]["test_netsol_series"]; folds.append(round(sum(w[typ]["test_netsol_series"]) * K.SIZE, 3))
            else: folds.append(None)
        res["wf"][typ] = {"pooled": st(series), "folds": folds, "picks": [w[typ]["variant"] if w.get(typ) else None for w in wf]}
    # leech on each type's main pick, and its own walk-forward (the leech setting re-picked per fold, on that fold's exit pick)
    res["leech"] = {}; res["leech_wf"] = {}
    for typ in TYPES:
        if not main.get(typ): continue
        res["leech"][typ] = leech_eval(fam, R, firsts, main[typ]["k"], MAIN)
        ser = []; folds = []
        for f, w in zip(FOLDS, wf):
            if not w.get(typ): folds.append(None); continue
            le = leech_eval(fam, R, firsts, w[typ]["k"], f)
            if le: ser += le["test_series"]; folds.append(round(sum(le["test_series"]) * K.SIZE, 3))
            else: folds.append(None)
        res["leech_wf"][typ] = {"pooled": st(ser), "folds": folds}
    for typ in TYPES:
        z = main.get(typ)
        if not z: print(f"  {typ:15s} -"); continue
        w = res["wf"][typ]; le = res["leech"].get(typ); lw = res["leech_wf"].get(typ)
        s = z["test"]
        strict = ok(s) and s["wo3"] > 0 and ok(w["pooled"]) and w["pooled"]["wo3"] > 0 and sum(1 for x in w["folds"] if x and x > 0) >= 2
        z["strict"] = bool(strict)
        lstrict = False
        if le:
            s2 = le["test"]; lstrict = ok(s2) and s2["wo3"] > 0 and ok(lw["pooled"]) and lw["pooled"]["wo3"] > 0 and sum(1 for x in lw["folds"] if x and x > 0) >= 2
            le["strict"] = bool(lstrict)
        print(f"  {typ:15s} {'STRICT' if strict else '':6s} test n{s['n']} {s['win']*100:.0f}% {s['avg']:+.1f}% {s['sol']:+.2f} wo3 {s['wo3']:+.2f} | train n{z['train']['n']} {z['train']['win']*100:.0f}% {z['train']['sol']:+.2f}{'' if z['train_ok'] else ' (no 60%/+ cell)'} | WF n{w['pooled']['n']} {w['pooled']['win']*100:.0f}% {w['pooled']['sol']:+.2f} wo3 {w['pooled']['wo3']:+.2f} folds {w['folds']} | {z['variant']}")
        if le:
            print(f"  {'':15s} LEECH {'STRICT' if lstrict else ''} {le['cfg']} test n{le['test']['n']} {le['test']['win']*100:.0f}% {le['test']['sol']:+.2f} wo3 {le['test']['wo3']:+.2f} | WF n{lw['pooled']['n']} {lw['pooled']['win']*100:.0f}% {lw['pooled']['sol']:+.2f} wo3 {lw['pooled']['wo3']:+.2f} folds {lw['folds']} | by entry (test) " +
                  " ".join(f"#{e}: n{x['n']} {x['win']*100:.0f}% {x['avg']:+.1f}%" for e, x in le["test_by_entry"].items()))
    # leech diagnostic, all data, loosest leech (floor 3 SOL, cooldown 30 s, up to 5 entries): does the 2nd/3rd+ entry win more or less?
    res["leech_diag"] = {}
    vd = FROZEN.get(fam) or (V[main["ALL"]["k"]] if main.get("ALL") else (("tp0.15", "time1800"), (), None))
    for s_ in ("dip", "mom", "hl", "any") + (("own",) if fam.startswith("crowd_dip") else ()):
        rows = leech(fam, firsts, vd, s_, 3, 30, 5); by = collections.defaultdict(list)
        for x in rows: by[min(x[2], 3)].append(x[1])
        res["leech_diag"][s_] = {"exit": K.vname(vd), "by_entry": {str(e): st(v_) for e, v_ in sorted(by.items())}, "total": st([x[1] for x in rows])}
        print(f"  diag leech {s_:4s} exit {K.vname(vd)}: " + " | ".join(f"#{e}{'+' if e == 3 else ''} n{x['n']} {x['win']*100:.0f}% {x['avg']:+.1f}% {x['sol']:+.2f}" for e, x in res["leech_diag"][s_]["by_entry"].items()))
    for typ in list(main):
        if main[typ]: main[typ].pop("test_netsol_series", None)
    for typ in res["leech"]:
        if res["leech"][typ]: res["leech"][typ].pop("test_series", None)
    RES[fam] = res
json.dump({"split_utc": q(0.6), "folds_utc": [[q(f[2]), q(min(f[3], 1))] for f in FOLDS], "T0": T.T0, "T1": T.T1, "n_variants": len(V), "res": RES}, open(OUTF, "w"), indent=1, default=float)
print("done", f"{time.time() - t0:.0f}s")
