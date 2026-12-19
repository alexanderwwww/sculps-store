# The merged tape through the REAL tourney.py (fixed chain-clock fills, 0.8 SOL, 6%, 9 s, --dumpgate) once. Systems:
#   smart_pb_dev (frozen, smartwallets.json) ; cp_orig = this file's copy of it (must match row for row) ; wf_<cut> = the same rule with
#   the fol4 list rebuilt from copies finished before <cut>. Features at the signal and the 30 s after it are captured per trade.
import sys, os, json, pickle, tempfile, time, collections, shutil, re
import numpy as np, pandas as pd
DEG = "/home/user/sculps-store/tools/supercomputer/degen"; sys.path.insert(0, DEG)
import stream as ST
D = pd.read_pickle("trades.pkl.gz"); C = pd.read_pickle("creates.pkl"); XM = json.load(open("xm.json"))["xm"]
LJ = json.load(open("lists.json"))
TMP = tempfile.mkdtemp(prefix="wf-")
first = min(D.t.min(), C.t.min())
NAMES = ["cp_orig"] + [f"wf_{k}" for k in LJ["lists"]]
sys.argv = [sys.argv[0], "--journal", os.path.join(TMP, "j"), "--status-file", os.path.join(TMP, "s"), "--coins", "10000000", "--start", str(first - 1),
            "--size", "0.8", "--cost", "0.06", "--only", ",".join(["smart_pb_dev"] + NAMES), "--dumpgate"]
import tourney as TY
pin = f"{TY.JOURNAL}.lists-{int(TY.START)}.json"
json.dump({"kol": {}, "smart": sorted(TY.SMART)}, open(pin, "w"))
ORIG = set(TY.SMART)
def core(c, key, LST):  # verbatim copy of tourney._smart_core with the list as a parameter
    st = c.__dict__.setdefault(key, {"n": 0, "first": {}, "ts": None, "mx": 0.0, "dead": False})
    if st["dead"] or not LST: return None
    new = c.n - st["n"]; st["n"] = c.n
    rows = list(c.tr)[-new:] if 0 < new <= len(c.tr) else (list(c.tr) if new > 0 else [])
    for tt, buy, sol, px, user in rows:
        if buy and user in LST and user not in st["first"]: st["first"][user] = tt
        if st["ts"] is None:
            if tt - c.born >= 120 and sum(1 for v in st["first"].values() if tt - 60 <= v <= tt) >= 2:
                if px * ST.supply(c.mayhem) < 60: st["dead"] = True; return None
                st["ts"], st["mx"] = tt, px
        else:
            if tt > st["ts"] + 180: st["dead"] = True; return None
            st["mx"] = max(st["mx"], px)
            if px <= 0.9 * st["mx"]:
                st["dead"] = True
                return f"{sum(1 for v in st['first'].values() if v <= st['ts'])} smart wallets, pullback {px / st['mx'] - 1:.0%} {tt - st['ts']:.0f} s after", {"tp": 0.15, "sl": -0.50, "hold": 600}
    return None
def mk(name, LST):
    def f(c, t, U, bar):
        r = core(c, "_" + name, LST)
        return r if r and not TY.dump_flag(c) else None
    TY.system(name, name)(f)
mk("cp_orig", ORIG)
for k, v in LJ["lists"].items(): mk(f"wf_{k}", set(v))
FEAT = {}; WATCH = collections.defaultdict(list); WEND = {}
o_init = TY.Trade.__init__
def t_init(s, sysname, coin, t_sig, why, exits, tc=None):
    o_init(s, sysname, coin, t_sig, why, exits, tc)
    c = coin; mc = c.px * ST.supply(c.mayhem); w300 = c.w(t_sig, 300); w30 = c.w(t_sig, 30); w60 = c.w(t_sig, 60)
    st = c.__dict__.get("_" + sysname if sysname != "smart_pb_dev" else "_smart_dev", {})
    FEAT[(sysname, c.mint)] = {"t": t_sig, "mc": mc, "age": t_sig - c.born, "vc": w300["vol"] / mc if mc else 0, "vol300": w300["vol"],
        "pre30_buy": w30["buy_sol"] / w30["vol"] if w30["vol"] else 0.5, "pre30_buyers": w30["buyers"], "pre30_n": w30["buys"] + w30["sells"],
        "buyers60": w60["buyers"], "holders": c.holders, "mayhem": int(bool(c.mayhem)), "amm": int(c.grad_t is not None),
        "dev_bought": c.dev_bought, "dev_hold": (c.bal.get(c.creator, 0.0) / c.dev_bought) if c.dev_bought > 0 else None,
        "dev_prev": c.dev_prev, "delay": t_sig - (tc if tc is not None else t_sig), "runup": c.px / c.base if c.base else 1,
        "sig_wait": t_sig - st["ts"] if st.get("ts") else None, "n_smart": int(re.match(r"(\d+)", why).group(1))}
    WEND[c.mint] = max(WEND.get(c.mint, 0), t_sig + 40)
TY.Trade.__init__ = t_init
o_tr = TY.Coin.on_trade
def on_trade(s, t, buy, sol, px, user):
    if s.mint in WEND and t <= WEND[s.mint]: WATCH[s.mint].append((t, int(buy), sol, px))
    return o_tr(s, t, buy, sol, px, user)
TY.Coin.on_trade = on_trade
# events: creates, X/M, trades, in time order (create before a trade at the same time, as cds/stream.py)
ev_t = np.r_[C.t.values, np.array([a[1] for a in XM], float), D.t.values]
ev_k = np.r_[np.zeros(len(C)), np.ones(len(XM)), np.full(len(D), 2)]
order = np.lexsort((ev_k, ev_t)); nC, nX = len(C), len(XM)
Cv = C[["t", "mint", "creator", "slot"]].values.tolist()
Dv = D[["t", "mint", "buy", "sol", "tok", "px", "mc", "user", "creator", "amm", "mayhem", "slot"]].values.tolist()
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
    if n % 500000 == 0: print(n, f"{time.time() - t0:.0f}s", len(X.coins), len(FEAT), flush=True)
X.sweep(X.t + 4 * 3600)
rows = [json.loads(l) for l in open(TY.JOURNAL)]
pickle.dump({"rows": rows, "feat": FEAT, "watch": dict(WATCH), "outages": X.outages, "cuts": LJ["cuts"]}, open("replay.pkl", "wb"))
print("done", collections.Counter((r["system"], bool(r.get("blind"))) for r in rows))
shutil.rmtree(TMP, ignore_errors=True)
