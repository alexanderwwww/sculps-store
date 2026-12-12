# THE EQUATION (26 Nov, Alex: "look at it as a mathematical equation, find the gaps, use muscle memory").
# EV per trade = p*W - (1-p)*L - C. The merged tape (research/smartwf/load.py: trades.pkl.gz, creates.pkl, xm.json in the cwd) goes through
# the REAL tourney.py once, every system, with today's fills (chain-clock landing, measured impact, 0.8 SOL, 6%, --dumpgate, min age 60 s).
# Lag in and out from EQ_LAG (default 9 s). Per trade it keeps what the equation needs:
#   px_sig  the last print at the signal (what we saw)           px_dec  the price when the exit was decided
#   entry   the fill (price in effect at signal + lag)           fill    the exit fill (decision + lag)
#   path    lowest price and the worst 10 s drop while held      feat    the coin at the signal (memory.vec's fields + extras)
# Out: eq-<lag>.pkl.               cd <tape dir> && EQ_LAG=9 python3 .../research/eq/replay.py
import sys, os, json, pickle, tempfile, time, collections, shutil, math
import numpy as np, pandas as pd
DEG = "/home/user/sculps-store/tools/supercomputer/degen"; sys.path.insert(0, DEG)
import stream as ST
LAG = float(os.environ.get("EQ_LAG", 9))
D = pd.read_pickle("trades.pkl.gz"); C = pd.read_pickle("creates.pkl"); XM = json.load(open("xm.json"))["xm"]
TMP = tempfile.mkdtemp(prefix="eq-")
first = min(D.t.min(), C.t.min())
sys.argv = [sys.argv[0], "--journal", os.path.join(TMP, "j"), "--status-file", os.path.join(TMP, "s"), "--coins", "10000000", "--start", str(first - 1),
            "--size", "0.8", "--cost", "0.06", "--dumpgate"]
import snipe as SN
import tourney as TY
TY.LAG_IN = TY.LAG_OUT = LAG
# the lists a fresh start would pin, without a network call (kolscan cache as it is now)
KOL = dict(json.load(open(os.path.join(DEG, "kols.json")))["wallets"]); KOL.update({w: v[0] for w, v in SN.load_top(SN.load_settings(), fetch=False).items()})
json.dump({"kol": KOL, "smart": sorted(TY.SMART)}, open(f"{TY.JOURNAL}.lists-{int(TY.START)}.json", "w"))
U = 70.0
def feats(c, t, tc):
    w60, w120, w300 = c.w(t, 60), c.w(t, 120), c.w(t, 300)
    px = c.px or 0.0; sup = ST.supply(c.mayhem); mc = px * sup
    vs = math.sqrt(max(px, 0) * 30 * 1.073e9) if not c.mayhem else None
    prog = 1.0 if c.grad_t else (min(1.0, max(0.0, (vs - 30) / 85)) if vs else 0.5)
    top = sorted((b for b in c.bal.values() if b > 1), reverse=True)[:10]
    net = w60["buy_sol"] - w60["sell_sol"]
    i = {"from_hi5m": px / c.hi(t, 300) - 1 if c.hi(t, 300) else 0.0, "ret60": px / w60["px0"] - 1 if w60["px0"] else 0.0,
         "buy_share60": w60["buy_sol"] / w60["vol"] if w60["vol"] else 0.5, "net60_sol": net, "buyers120": w120["buyers"], "mc_usd": mc * U,
         "dip": {"vol60": w60["vol"], "net60": net}, "prog": prog, "src": "amm" if c.grad_t else "curve", "top10_chain": sum(top) / sup if top else None}
    x = {"age": t - c.born, "holders": c.holders, "hold_g60": c.holders - c.holders_at(t - 60), "vol5_cap": w300["vol"] / mc if mc else 0.0,
         "dev_frac": c.bal.get(c.creator, 0.0) / sup if c.creator else 0.0, "dev_out": int(c.dev_bought > 0 and c.bal.get(c.creator, 0.0) <= 1),
         "mayhem": int(c.mayhem), "delay": t - tc, "buyers60": w60["buyers"], "vol300": w300["vol"], "imp": sorted(c.imp)[len(c.imp) // 2] if c.imp else 0.0}
    return i, x
o_init, o_price, o_end, o_fill, o_lad = TY.Trade.__init__, TY.Trade.on_price, TY.Trade.end, TY.Trade._fill, TY.Trade._ladder_done
CUR = {"tc": None}
def t_init(s, sysname, coin, t_sig, why, exits, tc=None):
    o_init(s, sysname, coin, t_sig, why, exits, tc)
    s.px_sig = coin.px; s.px_dec = None; s.mn = None; s.drop10 = 0.0; s.win = collections.deque(); s.f_in, s.f_x = feats(coin, t_sig, tc if tc is not None else t_sig)
def p_price(s, t, px, coin, tc=None):
    if s.done: return
    before_dec, before_prev = s.exit_dec, s.prev
    o_price(s, t, px, coin, tc)
    if before_dec is None and s.exit_dec is not None and s.px_dec is None:
        s.px_dec = (before_prev[1] if before_prev else px) if (s.exit_why or "").startswith("time") else px
    if s.entry is not None:
        tcc = t if tc is None else tc
        s.mn = px if s.mn is None else min(s.mn, px)
        s.win.append((tcc, px))
        while s.win and s.win[0][0] < tcc - 10: s.win.popleft()
        hi = max(p for _, p in s.win); s.drop10 = min(s.drop10, px / hi - 1)
def p_end(s, t, px, why, coin):
    if not s.done and s.exit_dec is None and s.px_dec is None: s.px_dec = px
    o_end(s, t, px, why, coin)
RES = {}
def keep(s):
    if isinstance(s.done, dict) and (s.sys, s.mint) not in RES:
        RES[(s.sys, s.mint)] = {"px_sig": s.px_sig, "px_dec": s.px_dec, "entry": s.entry if not s.ladder else s.ladder.entry, "mn": s.mn, "drop10": s.drop10,
                                "t_sig": s.t_sig, "in": s.f_in, "x": s.f_x, "si": s.slip_in, "half": s.half_px is not None, "ladder": bool(s.ladder), **s.done}
def p_fill(s, px, t, coin):
    o_fill(s, px, t, coin); s.fill = px; keep(s)
def p_lad(s, coin, why):
    o_lad(s, coin, why); s.fill = None; keep(s)
TY.Trade.__init__, TY.Trade.on_price, TY.Trade.end, TY.Trade._fill, TY.Trade._ladder_done = t_init, p_price, p_end, p_fill, p_lad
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
pickle.dump({"rows": rows, "res": RES, "lag": LAG, "errors": dict(X.errors)}, open(f"eq-{LAG:g}.pkl", "wb"))
print("done", LAG, len(rows), collections.Counter(r["system"] for r in rows if not r.get("blind")).most_common(), dict(X.errors), flush=True)
shutil.rmtree(TMP, ignore_errors=True)
