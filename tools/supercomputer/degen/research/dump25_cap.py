# Dump-gate study 25 Nov (research/dumpgate-25nov.md), step 1: replay the recordings, in time order and in ONE process (so the
# wallet memory — first time seen, past 60 s flips, a dev's past coins — carries from file to file), through the REAL tourney.py
# with the seven tournament systems at 0.5 SOL / 6%. For every signal it saves features known AT the signal (no look-ahead), the
# price ticks for 140 s after it (for the label) and the live Trade's own result (for the systems' P&L).
#   python3 dump25_cap.py OUT.pkl NAME:FILE[:TMIN_SIG] ...   (files in time order; TMIN_SIG drops signals before it: overlap)
import collections, gzip, json, math, os, pickle, statistics, sys, tempfile
OUT, SPECS = sys.argv[1], sys.argv[2:]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import stream as ST
SYSS = "crowd_dip,smart_pb,second_leg,kol_cluster,kol_15,migration,older_dip"
TMP = tempfile.mkdtemp(prefix="dg25-")
sys.argv = [sys.argv[0], "--journal", os.path.join(TMP, "j0"), "--status-file", os.path.join(TMP, "s"), "--coins", "1000000",
            "--size", "0.5", "--cost", "0.06", "--only", SYSS]
import tourney as TY

def lines(path):
    f = gzip.open(path, "rt") if path.endswith(".gz") else open(path)
    while True:
        try: l = f.readline()
        except Exception: return
        if not l: return
        try: a = json.loads(l)
        except ValueError: continue
        if a[0] == "H": yield "H", {"t": a[1]}
        elif a[0] == "M": yield "migrated", {"t": a[1], "mint": a[2]}
        elif a[0] == "P": yield "play", {"t": a[1], "mint": a[2]}
        else:
            u = ST.unpack(a)
            if u: yield u

# ---------------------------------------------------------------- memory across coins and files (causal: updated as the tape plays)
FIRSTMINT = {}                   # wallet -> the mint of its first trade we ever saw
FLIP = {}                        # wallet -> [flips on coins, last flip mint]: sold within 60 s of its first buy on that coin
CREC = collections.defaultdict(list)  # creator -> [coin stat dicts] of its earlier coins
CST = {}                         # mint -> {"born", "base", "peak", "rug"}
H = {}                           # mint -> trades so far [(t, buy, sol, tok, user, slot)] (freed when the coin ends)
FB = {}                          # mint -> {wallet: first buy t}
SLOT0 = {}                       # mint -> creation slot
CAPS, LIVE = [], {}
TMIN = 0.0

def feats(c, t):
    h = H.get(c.mint, []); mc = c.px * 1e9; me = c.mint
    F = {"age": t - c.born, "mc": mc, "lmc": math.log(max(mc, 1)), "grad": int(c.grad_t is not None), "mayhem": int(c.mayhem),
         "n_tr": len(h), "holders": c.holders, "runup": (c.px / c.base) if c.base else 1, "dd_peak": c.px / c.peak - 1 if c.peak else 0,
         "dd5": c.px / c.hi(t, 300) - 1, "hgrow60": c.holders - c.holders_at(t - 60)}
    pos = sorted(((b, u) for u, b in c.bal.items() if b > 1), reverse=True)
    F["top1"] = pos[0][0] / 1e9 if pos else 0; F["top5"] = sum(b for b, _ in pos[:5]) / 1e9; F["top10"] = sum(b for b, _ in pos[:10]) / 1e9
    held = sum(b for b, _ in pos) or 1; F["top10_of_held"] = sum(b for b, _ in pos[:10]) / held
    cr = c.creator
    dev_b = sum(x[3] for x in h if x[1] and x[4] == cr); dev_s = sum(x[3] for x in h if not x[1] and x[4] == cr)
    F["dev_bought"] = dev_b / 1e9; F["dev_sold_frac"] = dev_s / dev_b if dev_b else (1.0 if dev_s else 0.0)
    F["dev_hold"] = max(c.bal.get(cr, 0), 0) / 1e9; F["dev_sells"] = sum(1 for x in h if not x[1] and x[4] == cr)
    prev = [p for p in CREC.get(cr, []) if p["born"] < c.born]
    F["dev_prev"] = len(prev); F["dev_prev_rug"] = sum(p["rug"] for p in prev) / len(prev) if prev else -1
    F["dev_prev_peak"] = max((p["peak"] / p["base"] for p in prev if p["base"]), default=0)
    s0 = SLOT0.get(me) or (h[0][5] if h else None)
    bw = {}
    if s0 is not None:
        for x in h:
            if x[5] is not None and x[5] - s0 > 2: break
            if x[1] and x[5] is not None: bw[x[4]] = bw.get(x[4], 0) + x[3]
    F["bundle_n"] = len(bw); F["bundle_bought"] = sum(bw.values()) / 1e9
    F["bundle_hold"] = sum(max(c.bal.get(u, 0), 0) for u in bw) / 1e9
    F["bundle_kept"] = F["bundle_hold"] / F["bundle_bought"] if F["bundle_bought"] else 0
    sl = collections.defaultdict(set)
    for x in h:
        if x[1] and x[5] is not None: sl[x[5]].add(x[4])
    cl = set(u for v in sl.values() if len(v) >= 3 for u in v)
    F["cluster_slots"] = sum(1 for v in sl.values() if len(v) >= 3); F["cluster_max"] = max((len(v) for v in sl.values()), default=0)
    F["cluster_hold"] = sum(max(c.bal.get(u, 0), 0) for u in cl) / 1e9
    buyers = set(x[4] for x in h if x[1])
    fresh = set(u for u in buyers if FIRSTMINT.get(u) == me)
    F["fresh_frac"] = len(fresh) / len(buyers) if buyers else 0
    F["fresh_hold"] = sum(max(c.bal.get(u, 0), 0) for u in fresh) / 1e9
    F["fresh_top10"] = sum(1 for _, u in pos[:10] if u in fresh) / max(1, min(10, len(pos)))
    def flipper(u):
        f = FLIP.get(u)
        return bool(f) and (f[0] - (1 if f[1] == me else 0)) >= 1
    fl = set(u for u in buyers if flipper(u))
    F["flip_frac"] = len(fl) / len(buyers) if buyers else 0
    F["flip_hold"] = sum(max(c.bal.get(u, 0), 0) for u in fl) / 1e9
    r60 = [x for x in h if x[0] >= t - 60]; b60 = [x for x in r60 if x[1]]
    bs60 = sum(x[2] for x in b60) or 0
    F["flip_buy60"] = sum(x[2] for x in b60 if x[4] in fl) / bs60 if bs60 else 0
    F["fresh_buy60"] = sum(x[2] for x in b60 if x[4] in fresh) / bs60 if bs60 else 0
    sz = [x[2] for x in b60 if x[2] > 0]
    F["buy_cv60"] = statistics.pstdev(sz) / statistics.mean(sz) if len(sz) >= 3 else -1
    cnt = collections.Counter(round(v, 2) for v in sz)
    F["buy_dup60"] = sum(v for v in cnt.values() if v > 1) / len(sz) if sz else 0
    F["avg_buy60"] = statistics.mean(sz) if sz else 0
    for W in (15, 30, 60, 120):
        x = [r for r in h if r[0] >= t - W]; v = sum(r[2] for r in x); s = sum(r[2] for r in x if not r[1])
        F[f"sr{W}"] = s / v if v else 0.5; F[f"vol{W}"] = v; F[f"flow{W}"] = v - 2 * s
    x = [r for r in h if t - 120 <= r[0] < t - 30]; v = sum(r[2] for r in x); s = sum(r[2] for r in x if not r[1])
    F["sr_trend"] = F["sr30"] - (s / v if v else 0.5)
    F["vol300_mc"] = sum(r[2] for r in h if r[0] >= t - 300) / mc if mc else 0
    F["tr60"] = len(r60); F["traders60"] = len(set(x[4] for x in r60))
    F["max_sell60"] = max((x[3] for x in r60 if not x[1]), default=0) / 1e9
    F["max_sell60_sol_mc"] = max((x[2] for x in r60 if not x[1]), default=0) / mc if mc else 0
    F["imp"] = sorted(c.imp)[len(c.imp) // 2] if c.imp else 0
    F["imp_x_size"] = F["imp"] * 0.5
    F["smart_n"] = len(c.__dict__.get("_smart", {}).get("first", {}))
    F["kol_n"] = len(c.kol)
    F["buyers_all"] = len(buyers); F["sell_frac_wallets"] = len(set(x[4] for x in h if not x[1])) / len(buyers) if buyers else 0
    return F

class CapTrade(TY.Trade):
    def __init__(s, sysname, coin, t_sig, why, exits):
        super().__init__(sysname, coin, t_sig, why, exits)
        s.cap = None
        if t_sig < TMIN: return
        s.cap = {"sys": sysname, "mint": coin.mint, "t_sig": t_sig, "px_sig": coin.px, "f": feats(coin, t_sig), "ticks": [], "real": None, "end": None}
        CAPS.append(s.cap); LIVE.setdefault(coin.mint, []).append(s.cap)
TY.Trade = CapTrade

o_on, o_end, o_close = TY.Tourney.on, TY.Tourney.end, TY.Tourney._close
def on(s, k, o):
    if k == "create":
        if o["t"] >= TY.START and o["mint"] not in s.coins:
            H[o["mint"]] = []; FB[o["mint"]] = {}; SLOT0[o["mint"]] = o.get("slot")
            CST[o["mint"]] = st = {"born": o["t"], "base": None, "peak": 0.0, "rug": 0}
            if o.get("creator"): CREC[o["creator"]].append(st)
        return o_on(s, k, o)
    if k == "trade" and o.get("px", 0) > 0:
        u, m, t = o.get("user"), o["mint"], o["t"]
        if u and u not in FIRSTMINT: FIRSTMINT[u] = m
        if m in H and not (s.coins.get(m) and s.coins[m].ended):
            H[m].append((t, o["buy"], o["sol"], o.get("tok") or 0.0, u, o.get("slot")))
            fb = FB[m]
            if o["buy"]: fb.setdefault(u, t)
            elif u in fb and t - fb[u] <= 60:
                f = FLIP.setdefault(u, [0, None])
                if f[1] != m: f[0] += 1; f[1] = m
            st = CST[m]
            if st["base"] is None: st["base"] = o["px"]
            st["peak"] = max(st["peak"], o["px"])
            for cp in LIVE.get(m, []):
                if t - cp["t_sig"] <= 150: cp["ticks"].append((t, o["px"]))
    o_on(s, k, o)
def end(s, c, t, why):
    o_end(s, c, t, why)
    if c.mint in CST and why.startswith("rug"): CST[c.mint]["rug"] = 1
    H.pop(c.mint, None); FB.pop(c.mint, None)
    for cp in LIVE.pop(c.mint, []): cp["end"] = (t, why)
def close(s, key):
    tr = s.open.get(key)
    if tr is not None and tr.cap is not None and tr.done and tr.done != "cancel": tr.cap["real"] = dict(tr.done)
    o_close(s, key)
TY.Tourney.on, TY.Tourney.end, TY.Tourney._close = on, end, close

for i, spec in enumerate(SPECS):
    name, path, *rest = spec.split(":"); TMIN = float(rest[0]) if rest else 0.0
    first = next(o["t"] for k, o in lines(path) if k in ("trade", "create"))
    TY.START = first - 1; TY.JOURNAL = os.path.join(TMP, f"j{i}")
    n0 = len(CAPS); X = TY.Tourney(); last = 0; prev = None
    for k, o in lines(path):
        t = o.get("t")
        if t is not None:
            if prev is not None and t - prev > TY.OUTAGE_S: X.outage(prev, t - prev)
            prev = t if prev is None else max(prev, t)
        if k == "H": X.t = max(X.t, t)
        else: X.on(k, o)
        if X.t - last > 30: last = X.t; X.sweep(X.t)
    for cp in CAPS[n0:]: cp["file"] = name
    for m in list(LIVE): LIVE.pop(m)
    H.clear(); FB.clear(); SLOT0.clear()
    print(name, "coins", len(X.coins), "signals", collections.Counter(c["sys"] for c in CAPS[n0:]), "closed", sum(1 for c in CAPS[n0:] if c["real"]),
          round((X.t - first) / 3600, 2), "h", "wallets", len(FIRSTMINT), flush=True)
    pickle.dump(CAPS, open(OUT, "wb"))
import shutil; shutil.rmtree(TMP, ignore_errors=True)
