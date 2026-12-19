# Big-loser study 25 Nov (research/biglosers-25nov.md), step 1: replay the recordings through the REAL tourney.py with only
# smart_pb_dev and crowd_dip (--dumpgate, 0.5 SOL, 6%), and save for every trade the features known AT its signal plus the live
# Trade's own result. Never touches the live feed/journal/status: temp journal + status in a temp dir.
#   python3 bl25_cap.py OUT.json NAME:FILE[+FILE...][:START[:COINS]] ...
#   FILE+FILE = recordings played as ONE continuous stream (one Tourney); START pins tourney.START (default: first print - 1).
import collections, gzip, json, math, os, shutil, sys, tempfile, time, zlib
OUT, SPECS = sys.argv[1], sys.argv[2:]
# copy of bl25_cap.py + turnover systems
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import stream as ST
TMP = tempfile.mkdtemp(prefix="bl25-")
sys.argv = [sys.argv[0], "--journal", os.path.join(TMP, "j0"), "--status-file", os.path.join(TMP, "s"), "--coins", "1000000",
            "--size", "0.5", "--cost", "0.06", "--only", os.environ.get("BL_ONLY", "smart_pb_dev,crowd_dip"), "--dumpgate"]
import tourney as TY
# Turnover study 25 Nov (research/turnover-25nov.md): turnover entries, registered here only (not in tourney.py).
# tv_<k>_<zone>_<x>: the first moment the 5-min volume is >= k x the cap (cap >= 60 SOL), price in the zone
# (hi: within 5% of the 5-min high; pb: 5-20% under it); exits x=c: TP +15%, no stop, 30 min; x=s: TP +15%, SL -20%, 10 min.
def _tvq(c, t):
    q = c.__dict__.get("_tvq")
    if q and q[0] == c.n: return q[1]
    w = c.w(t, 300)["vol"]; h = c.hi(t, 300); r = (w, h); c._tvq = (c.n, r); return r
def _mk_tv(k, zone, ex):
    def f(c, t, U, bar):
        mc = c.px * ST.supply(c.mayhem)
        if mc < 60: return None
        v, h = _tvq(c, t); dd = c.px / h - 1 if h else 0
        if not (dd >= -0.05 if zone == "hi" else -0.20 <= dd < -0.05): return None
        if v >= k * mc: return f"turnover {v / mc:.1f}x, {dd:.0%} from the 5-min high", dict(ex)
    return f
TVX = {"c": {"tp": 0.15, "hold": 1800}, "s": {"tp": 0.15, "sl": -0.20, "hold": 600}}
TVN = []
for _k in (1.0, 1.5, 2.0, 3.0):
    for _z in ("hi", "pb"):
        for _x in TVX:
            nm = f"tv_{int(_k*10)}_{_z}_{_x}"; TVN.append(nm); TY.system(nm, nm)(_mk_tv(_k, _z, TVX[_x]))
TY.ONLY |= set(TVN)

def lines(paths):
    for path in paths:
        f = gzip.open(path, "rt") if path.endswith(".gz") else open(path)
        while True:
            try: l = f.readline()
            except (EOFError, OSError, zlib.error): break
            if not l: break
            try: a = json.loads(l)
            except ValueError: continue
            if a[0] == "H": yield "H", {"t": a[1]}
            elif a[0] == "M": yield "migrated", {"t": a[1], "mint": a[2]}
            elif a[0] == "P": yield "play", {"t": a[1], "mint": a[2]}
            elif a[0] == "X": yield "bad", {"t": a[1], "mint": a[2]}
            else:
                try: u = ST.unpack(a)
                except Exception: u = None
                if u: yield u

CAPS = []; AMM = {}
def feats(c, t):
    sup = ST.supply(c.mayhem); mc = c.px * sup
    F = {"t": t, "hour": time.gmtime(t).tm_hour, "age": t - c.born, "mc": mc, "mayhem": int(c.mayhem), "amm": int(AMM.get(c.mint, 0)),
         "grad": int(c.grad_t is not None), "holders": c.holders, "hgrow60": c.holders - c.holders_at(t - 60),
         "runup": c.px / c.base if c.base else 1, "dd_ath": c.px / c.peak - 1 if c.peak else 0}
    k = sorted(c.imp)[len(c.imp) // 2] if c.imp else 0
    F["imp"] = k; F["depth"] = 1 / k if k else 9999  # SOL that moves the price e^1; 0.5 SOL costs ~exp(k*0.25)
    tr = [r for r in c.tr if r[0] <= t]
    hi = max(tr, key=lambda r: r[3]) if tr else None
    F["dd5"] = c.px / hi[3] - 1 if hi else 0; F["since_hi"] = t - hi[0] if hi else 0
    for W in (10, 30, 60, 300):
        w = c.w(t, W); F[f"vol{W}"] = w["vol"]; F[f"buy{W}"] = w["buy_sol"]; F[f"sell{W}"] = w["sell_sol"]
        F[f"sr{W}"] = w["sell_sol"] / w["vol"] if w["vol"] else 0.5; F[f"buyers{W}"] = w["buyers"]; F[f"sells_n{W}"] = w["sells"]
    F["vol5_mc"] = F["vol300"] / mc if mc else 0
    sm = {}
    for tt, b, sol, px, u in tr:
        if b and u in TY.SMART: sm[u] = sm.get(u, 0) + sol
    F["smart_n"] = len(sm); F["smart_sol"] = sum(sm.values()); F["smart_max"] = max(sm.values(), default=0)
    sm_sold = sum(1 for tt, b, sol, px, u in tr if not b and u in sm); F["smart_sells"] = sm_sold
    cr = c.creator; hold = c.bal.get(cr, 0.0) if cr else 0.0
    F["dev_bought"] = c.dev_bought / sup; F["dev_hold"] = max(hold, 0) / sup; F["dev_prev"] = c.dev_prev
    F["dev_sold_out"] = int(c.dev_bought > 0 and hold <= 0); F["dev_none"] = int(c.dev_bought <= 0)
    pos = sorted((b for b in c.bal.values() if b > 1), reverse=True)
    F["top1"] = pos[0] / sup if pos else 0; F["top10"] = sum(pos[:10]) / sup
    return F

class CapTrade(TY.Trade):
    def __init__(s, sysname, coin, t_sig, why, exits):
        super().__init__(sysname, coin, t_sig, why, exits)
        s.cap = {"sys": sysname, "mint": coin.mint, "f": feats(coin, t_sig), "real": None, "tmin_ok": t_sig >= TMIN}
        CAPS.append(s.cap)
TY.Trade = CapTrade
o_on, o_close = TY.Tourney.on, TY.Tourney._close
def on(s, k, o):
    if k == "trade" and o.get("src") == "amm": AMM[o["mint"]] = 1
    return o_on(s, k, o)
def close(s, key):
    tr = s.open.get(key)
    if tr is not None and tr.done and tr.done != "cancel":
        tr.cap["real"] = dict(tr.done); tr.cap["blind"] = s.coins[tr.mint].hold is not None
    o_close(s, key)
TY.Tourney.on, TY.Tourney._close = on, close

TMIN = 0.0
for i, spec in enumerate(SPECS):
    name, paths, *rest = spec.split(":"); paths = paths.split("+")
    first = next(o["t"] for k, o in lines(paths) if k in ("trade", "create"))
    TY.START = float(rest[0]) if rest and rest[0] else first - 1
    TY.N_COINS = int(rest[1]) if len(rest) > 1 else 1000000
    TMIN = float(rest[2]) if len(rest) > 2 else 0.0
    TY.JOURNAL = os.path.join(TMP, f"j{i}")
    pin = "/home/user/sculps-store/.claude/skills/trading-why/tourney2-journal.jsonl.lists-1795603586.json"
    shutil.copy(pin, f"{TY.JOURNAL}.lists-{int(TY.START)}.json")  # the live run's pinned lists (smart = smartwallets.json today)
    n0 = len(CAPS); X = TY.Tourney(); last = 0; prev = None; tl = first
    for k, o in lines(paths):
        t = o.get("t")
        if t is not None:
            if prev is not None and t - prev > TY.OUTAGE_S: X.outage(prev, t - prev)
            prev = t if prev is None else max(prev, t); tl = prev
        if k == "H":
            X.t = max(X.t, t)
        else: X.on(k, o)
        if X.t - last > 30: last = X.t; X.sweep(X.t)
    X.sweep(X.t + 4 * 3600)  # end everything still open at the recording's end (time cap)
    for cp in CAPS[n0:]: cp["file"] = name
    got = [c for c in CAPS[n0:] if c["real"]]
    print(name, time.strftime("%d %H:%M", time.gmtime(first)), "->", time.strftime("%d %H:%M", time.gmtime(tl)), "coins", len(X.coins),
          collections.Counter(c["sys"] for c in got), flush=True)
    json.dump(CAPS, open(OUT, "w"))
shutil.rmtree(TMP, ignore_errors=True)
