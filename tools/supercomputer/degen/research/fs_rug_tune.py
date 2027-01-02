# final_stretch_rug tune (26 Nov 2026). Replays recorded chain trades through tourney.py's own Tourney/Trade code (same entry,
# 9 s lags, impact, 0.5 SOL, 6% round trip) with final_stretch, final_stretch_sl and a grid of rug-exit variants side by side.
#   PKL=DIR python3 fs_rug_tune.py tape OUT_DIR   the merged tape (research/proven/load.py): TRAIN = before the 60% time quantile of
#                                                   non-mayhem trades (as humans/hum.py), TEST = after
#   python3 fs_rug_tune.py feed FEED START OUT_DIR one tournament feed, replayed exactly as tourney.py run() reads it (outages, blind)
# Rows get "worst": the lowest print after the fill until the exit fill, relative to the entry, and the rug events seen in the hold.
import sys, os, json, itertools, collections
HERE = os.path.dirname(os.path.abspath(__file__)); DEGEN = os.path.dirname(HERE); sys.path.insert(0, DEGEN)
ARGV = list(sys.argv); MODE = ARGV[1]; OUT = ARGV[-1]; os.makedirs(OUT, exist_ok=True)
GRID = [(d, x, y) for d in (0, 1) for x in (0, 0.005, 0.01, 0.02, 0.03, 0.05) for y in (0, 1, 2, 3, 5, 8, 12)]
def gname(d, x, y): return f"fsr_d{d}_x{x}_y{y}"
NAMES = ["final_stretch", "final_stretch_sl", "final_stretch_rug"] + [gname(*g) for g in GRID]
empty = os.path.join(OUT, "empty.jsonl"); open(empty, "w").close()
J = os.path.join(OUT, f"j-{MODE}.jsonl")
if os.path.exists(J): os.remove(J)
start = sys.argv[3] if MODE == "feed" else "0"
sys.argv = [sys.argv[0], "--journal", J, "--status-file", os.path.join(OUT, "st.json"), "--start", start, "--coins", "3000" if MODE == "feed" else "100000000",
            "--size", "0.5", "--cost", "0.06", "--feed", sys.argv[2] if MODE == "feed" else empty, "--only", ",".join(NAMES)]
import tourney as TY, stream as ST
pin = "/home/user/sculps-store/.claude/skills/trading-why/tourney2-journal.jsonl.lists-1795643670.json"
import shutil; shutil.copy(pin, f"{J}.lists-{int(float(start))}.json")  # the KOL/smart lists without a network fetch (not used here)
for d, x, y in GRID: TY.system(gname(d, x, y), "grid")(TY.fs_rug("_g" + gname(d, x, y), x, y, d))

_op = TY.Trade.on_price
def on_price(s, t, px, coin):
    had = s.entry is not None and s.exit_dec is None and not s.done
    _op(s, t, px, coin)
    if s.entry is not None and t >= (s.t_in or 0):
        s.lo = min(getattr(s, "lo", s.entry), px)
        if had and coin.tr:  # rug events while held (the fullest signal set), for the per-trade report
            tt, buy, sol, p, user = coin.tr[-1]
            if not buy:
                ev = s.__dict__.setdefault("ev", collections.Counter())
                if coin.creator and user == coin.creator: ev["dev_sell"] += 1
                tok = getattr(coin, "last_tok", 0.0); pre = coin.bal.get(user, 0.0) + tok
                if sum(1 for b in coin.bal.values() if b > pre) < 10: ev["top10_max_pct"] = max(ev["top10_max_pct"], round(100 * tok / ST.supply(coin.mayhem), 2))
                ev["max_sell_sol"] = max(ev["max_sell_sol"], round(sol, 2))
TY.Trade.on_price = on_price
EXTRA = {}
_cl = TY.Tourney._close
def _close(s, key):
    tr = s.open.get(key)
    if tr is not None and tr.entry: EXTRA[key] = {"worst": round(getattr(tr, "lo", tr.entry) / tr.entry - 1, 4), "t_in": tr.t_in, "t_out": tr.t_out, "ev": dict(getattr(tr, "ev", {}))}
    _cl(s, key)
TY.Tourney._close = _close

X = TY.Tourney()
if MODE == "tape":
    P = os.environ["PKL"]
    import numpy as np, pandas as pd
    D = pd.read_pickle(P + "/trades.pkl"); C = pd.read_pickle(P + "/creates.pkl")
    SPLIT = float(np.quantile(D.t.values[D.mayhem.values == 0], 0.6))
    D = D.sort_values("t", kind="stable")
    ev = [(t, 0, m, cr) for t, m, cr in zip(C.t.values, C.mint.values, C.creator.values)]
    ci = 0; ev.sort(); last = 0; n = 0
    for t, m, buy, sol, tok, px, mc, user, cr, amm, my in zip(D.t.values, D.mint.values, D.buy.values, D.sol.values, D.tok.values, D.px.values, D.mc.values, D.user.values, D.creator.values, D.amm.values, D.mayhem.values):
        while ci < len(ev) and ev[ci][0] <= t:
            X.on("create", {"t": float(ev[ci][0]), "mint": ev[ci][2], "creator": ev[ci][3] or None}); ci += 1
        X.on("trade", {"t": float(t), "mint": m, "buy": bool(buy), "sol": float(sol), "tok": float(tok), "px": float(px), "mc_sol": float(mc), "user": user,
                       "creator": cr or None, "src": "amm" if amm else "curve", "prog": None, "mayhem": bool(my), "slot": None})
        if X.t - last > 30: last = X.t; X.sweep(X.t)
        n += 1
        if n % 500000 == 0: print("trades", n, flush=True)
    X.sweep(X.t + 4 * 3600)
else:  # tourney.py run(), without follow/status
    SPLIT = None; prev = None; last = 0
    for l in open(ARGV[2]):
        try: a = json.loads(l)
        except ValueError: continue
        k = a[0]; ta = a[1] if len(a) > 1 and isinstance(a[1], (int, float)) else None
        if ta is not None:
            if prev is not None and ta - prev > TY.OUTAGE_S: X.outage(prev, ta - prev)
            prev = ta if prev is None else max(prev, ta)
        if k == "H":
            if X.feed and a[2].get("lines", 0) < X.feed.get("lines", 0): X.came_back(a[1])
            X.feed = {**a[2]}; X.t = max(X.t, a[1])
        elif k == "M": X.on("migrated", {"t": a[1], "mint": a[2]})
        elif k == "P": X.on("play", {"t": a[1], "mint": a[2]})
        elif k == "X": X.on("bad", {"t": a[1], "mint": a[2]})
        else:
            u = ST.unpack(a)
            if u: X.on(*u)
        if X.t - last > 30: last = X.t; X.sweep(X.t)
    X.sweep(X.t)  # still running live: open trades stay open (not forced to the cap)
rows = []
for l in open(J):
    r = json.loads(l); r.update(EXTRA.get((r["system"], r["mint"]), {}))
    if SPLIT is not None: r["part"] = "train" if r["signal_utc"] < SPLIT else "test"
    rows.append(r)
json.dump({"split": SPLIT, "rows": rows, "open": [list(k) for k in X.open]}, open(os.path.join(OUT, f"rows-{MODE}.json"), "w"))
print("done", len(rows), "rows, split", SPLIT, flush=True)
