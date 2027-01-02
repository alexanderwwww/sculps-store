# Early exit on the buyer share after entry (26 Nov, the x30 study). The merged tape (research/smartwf/load.py: trades.pkl.gz, creates.pkl,
# xm.json, lists.json in the cwd) goes through the REAL tourney.py once (chain-clock landing fills + measured slippage, 0.8 SOL, 6%, 9 s
# in and out, --dumpgate, min age 60 s). Every base trade of the six entries gets shadow copies of itself that are the same Trade with one
# extra rule: at entry + C s (C 20/30/45), if the buyers' share of the SOL traded since the entry is under X (or the net SOL flow buy-sell
# since the entry is under Y), the exit is decided then and fills at the price in effect 9 s later, like every exit in tourney.py.
# smart_pb_dev / smart_pb use a WALK-FORWARD list (lists.json from smartwf/lists.py: each trade checks the list whose cut is the latest
# before that print), never smartwallets.json.     cd <tape dir> && python3 .../x30/replay.py
import sys, os, json, pickle, tempfile, time, collections, shutil, bisect
import numpy as np, pandas as pd
DEG = "/home/user/sculps-store/tools/supercomputer/degen"; sys.path.insert(0, DEG)
import stream as ST
D = pd.read_pickle("trades.pkl.gz"); C = pd.read_pickle("creates.pkl"); XM = json.load(open("xm.json"))["xm"]
LJ = json.load(open("lists.json"))
CUTS = sorted((v, k) for k, v in LJ["cuts"].items()); CT = [v for v, _ in CUTS]; CL = [set(LJ["lists"][k]) for _, k in CUTS]
def wf_list(tt):
    i = bisect.bisect_right(CT, tt) - 1
    return CL[i] if i >= 0 else ()
TMP = tempfile.mkdtemp(prefix="x30-")
first = min(D.t.min(), C.t.min())
BASES = ["smart_pb_dev_wf", "smart_pb_wf", "crowd_dip_safe", "crowd_dip", "final_stretch", "older_dip"]
sys.argv = [sys.argv[0], "--journal", os.path.join(TMP, "j"), "--status-file", os.path.join(TMP, "s"), "--coins", "10000000", "--start", str(first - 1),
            "--size", "0.8", "--cost", "0.06", "--only", ",".join(BASES), "--dumpgate"]
import tourney as TY
pin = f"{TY.JOURNAL}.lists-{int(TY.START)}.json"
json.dump({"kol": {}, "smart": sorted(TY.SMART)}, open(pin, "w"))
def core(c, key):  # tourney._smart_core verbatim, the list looked up walk-forward per print
    st = c.__dict__.setdefault(key, {"n": 0, "first": {}, "ts": None, "mx": 0.0, "dead": False})
    if st["dead"]: return None
    new = c.n - st["n"]; st["n"] = c.n
    rows = list(c.tr)[-new:] if 0 < new <= len(c.tr) else (list(c.tr) if new > 0 else [])
    for tt, buy, sol, px, user in rows:
        if buy and user in wf_list(tt) and user not in st["first"]: st["first"][user] = tt
        if st["ts"] is None:
            if tt - c.born >= 120 and sum(1 for v in st["first"].values() if tt - 60 <= v <= tt) >= 2:
                if px * ST.supply(c.mayhem) < 60: st["dead"] = True; return None
                st["ts"], st["mx"] = tt, px
        else:
            if tt > st["ts"] + 180: st["dead"] = True; return None
            st["mx"] = max(st["mx"], px)
            if px <= 0.9 * st["mx"]:
                st["dead"] = True
                return f"{sum(1 for v in st['first'].values() if v <= st['ts'])} smart wallets (wf), pullback {px / st['mx'] - 1:.0%} {tt - st['ts']:.0f} s after", {"tp": 0.15, "sl": -0.50, "hold": 600}
    return None
def _dev(c, t, U, bar):
    r = core(c, "_wf_dev"); return r if r and not TY.dump_flag(c) else None
TY.system("smart_pb_dev_wf", "smart_pb_dev, walk-forward list")(_dev)
TY.system("smart_pb_wf", "smart_pb, walk-forward list")(lambda c, t, U, bar: core(c, "_wf"))
VARS = [(cs, "share", x) for cs in (20, 30, 45) for x in (0.30, 0.35, 0.40, 0.45, 0.50, 0.55)] + \
       [(cs, "flow", y) for cs in (20, 30, 45) for y in (-3.0, -1.0, -0.5, 0.0, 0.5, 1.0)]
RES = collections.defaultdict(dict); FEAT = {}
o_init, o_price, o_end = TY.Trade.__init__, TY.Trade.on_price, TY.Trade.end
def t_init(s, sysname, coin, t_sig, why, exits, tc=None):
    o_init(s, sysname, coin, t_sig, why, exits, tc); s.sh = []; s.chk = None
    if "#" in sysname: return
    for v in VARS:
        x = TY.Trade.__new__(TY.Trade); o_init(x, sysname + "#" + "%d/%s/%g" % v, coin, t_sig, why, exits, tc); x.sh = []; x.chk = v; s.sh.append(x)
def window(coin, a, b):
    bs = ss = 0.0
    for tt, buy, sol, px, user in coin.tr:
        if a <= tt <= b:
            if buy: bs += sol
            else: ss += sol
    return bs, ss
def early(x, t, coin):
    cs, kind, th = x.chk
    if x.done or x.entry is None or x.exit_dec is not None or t < x.t_in + cs: return
    x.chk = None  # one check only
    bs, ss = window(coin, x.t_in, x.t_in + cs)
    hit = (bs + ss >= 0.01 and bs / (bs + ss) < th) if kind == "share" else (bs - ss < th)
    if hit: x.exit_dec, x.exit_why = x.t_in + cs, f"early {kind} {th:g} at {cs} s"
def rec(s, coin):
    key = (s.sys.split("#")[0], s.mint); v = s.sys.split("#")[1] if "#" in s.sys else "base"
    if s.done and s.done != "cancel" and v not in RES[key]: RES[key][v] = dict(s.done)
def p_price(s, t, px, coin, tc=None):
    if s.done: return
    for x in s.sh:
        if x.done: continue
        if x.chk: early(x, t, coin)
        o_price(x, t, px, coin, tc)
        if x.done: rec(x, coin)
    if s.entry is not None and (s.sys, s.mint) not in FEAT and t >= s.t_in + 45:
        FEAT[(s.sys, s.mint)] = {cs: window(coin, s.t_in, s.t_in + cs) for cs in (20, 30, 45)}
    o_price(s, t, px, coin, tc)
    if s.done:
        rec(s, coin)
        for x in s.sh:
            if not x.done: o_end(x, t, px, "base closed", coin); rec(x, coin)
def p_end(s, t, px, why, coin):
    for x in s.sh:
        if not x.done: o_end(x, t, px, why, coin); rec(x, coin)
    o_end(s, t, px, why, coin); rec(s, coin)
TY.Trade.__init__, TY.Trade.on_price, TY.Trade.end = t_init, p_price, p_end
ev_t = np.r_[C.t.values, np.array([a[1] for a in XM], float), D.t.values]
ev_k = np.r_[np.zeros(len(C)), np.ones(len(XM)), np.full(len(D), 2)]
order = np.lexsort((ev_k, ev_t)); nC, nX = len(C), len(XM)
Cv = C[["t", "mint", "creator", "slot"]].values.tolist()
Dv = D[["t", "mint", "buy", "sol", "tok", "px", "mc", "user", "creator", "amm", "mayhem", "slot"]].values.tolist()
del D
X = TY.Tourney(); last = 0; prev = None; n = 0; t0 = time.time()
for idx in order:
    if idx < nC:
        t, mint, cr, slot = Cv[idx]; a = ["C", t, mint, None, None, cr or None, int(slot) if slot >= 0 else None]
    elif idx < nC + nX: a = XM[idx - nC]; t = a[1]
    else:
        t, mint, buy, sol, tok, px, mc, user, cr, amm, may, slot = Dv[idx - nC - nX]
        a = ["T", t, mint, int(buy), sol, tok, px, mc, user, cr or "", int(amm), -1, int(may), int(slot)]
    if prev is not None and t - prev > TY.OUTAGE_S: X.outage(prev, t - prev)
    prev = t if prev is None else max(prev, t)
    if a[0] == "M": X.on("migrated", {"t": t, "mint": a[2]})
    elif a[0] == "X": X.on("bad", {"t": t, "mint": a[2]})
    else:
        u = ST.unpack(a)
        if u: X.on(*u)
    X.t = max(X.t, t)
    if X.t - last > 30: last = X.t; X.sweep(X.t)
    n += 1
    if n % 1000000 == 0: print(n, f"{time.time() - t0:.0f}s", len(X.coins), len(RES), flush=True)
X.sweep(X.t + 4 * 3600)
rows = [json.loads(l) for l in open(TY.JOURNAL)]
pickle.dump({"rows": rows, "res": dict(RES), "feat": FEAT, "vars": VARS, "cuts": LJ["cuts"]}, open("x30.pkl", "wb"))
print("done", collections.Counter((r["system"], bool(r.get("blind"))) for r in rows), flush=True)
shutil.rmtree(TMP, ignore_errors=True)
