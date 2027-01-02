# Exits study 25 Nov (research/exits-25nov.md), step 1: replay one recording through the REAL tourney.py (crowd_dip + smart_pb only,
# 0.5 SOL, 6% cost) and capture, for every signal, the tape around it: the 300 s before, every trade for 3,600 s after (price, side,
# SOL, wallet, tokens, holder count, the coin's impact median for slippage), the top-10 holders at the signal and the coin's end.
# The live Trade still runs beside it, so the capture's own baseline can be checked against the real fills.
#   python3 exits25_cap.py NAME FILE OUT.pkl [T_MAX]
import json, os, pickle, sys, tempfile
NAME, PATH, OUT = sys.argv[1:4]; TMAX = float(sys.argv[4]) if len(sys.argv) > 4 else 9e18
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import stream as ST

def lines():
    """(kind, o) for both formats: tourney feeds (with H/M/P lines) and stream.py recordings (.gz)."""
    import gzip
    f = gzip.open(PATH, "rt") if PATH.endswith(".gz") else open(PATH)
    while True:
        try: l = f.readline()
        except Exception: return  # EOF, or a corrupt tail (zlib.error) of a recording cut mid-block
        if not l: return
        try: a = json.loads(l)
        except ValueError: continue
        if a[0] == "H": yield "H", {"t": a[1]}
        elif a[0] == "M": yield "migrated", {"t": a[1], "mint": a[2]}
        elif a[0] == "P": yield "play", {"t": a[1], "mint": a[2]}
        else:
            u = ST.unpack(a)
            if u: yield u
first = next(o["t"] for k, o in lines() if k in ("trade", "create"))
TMP = tempfile.mkdtemp(prefix="ex25-")
sys.argv = [sys.argv[0], "--journal", os.path.join(TMP, "j"), "--status-file", os.path.join(TMP, "s"), "--start", str(first - 1),
            "--coins", "100000", "--size", "0.5", "--cost", "0.06", "--only", "crowd_dip,smart_pb"]
import tourney as TY
CAPS, LIVE, HOR = [], {}, 3600

class CapTrade(TY.Trade):
    def __init__(s, sysname, coin, t_sig, why, exits):
        super().__init__(sysname, coin, t_sig, why, exits)
        top = sorted(((b, u) for u, b in coin.bal.items() if b > 1), reverse=True)[:10]
        b1 = coin.b1[-1]
        s.cap = {"sys": sysname, "mint": coin.mint, "t_sig": t_sig, "px_sig": coin.px, "born": coin.born, "mc": coin.px * 1e9, "why": why,
                 "mayhem": coin.mayhem, "creator": coin.creator, "bar_low": b1[3], "bar_t": b1[0],
                 "pre": [(r[0], r[1], r[2], r[3]) for r in coin.tr], "hh": list(coin.hh), "hh_floor": coin.hh_floor,
                 "top": [(u, b) for b, u in top], "ticks": [], "end": None, "real": None,
                 "smart_first": dict(coin.__dict__.get("_smart", {}).get("first", {}))}
        CAPS.append(s.cap); LIVE.setdefault(coin.mint, []).append(s.cap)
TY.Trade = CapTrade

def fin(mint, t, px, why):
    for cp in LIVE.pop(mint, []):
        if cp["end"] is None: cp["end"] = (t, px, why)

o_on, o_end, o_close = TY.Tourney.on, TY.Tourney.end, TY.Tourney._close
def on(s, k, o):
    c = s.coins.get(o.get("mint")) if k == "trade" else None
    n0 = c.n if c else None
    o_on(s, k, o)
    if c is None or c.n == n0: return
    L = LIVE.get(c.mint)
    if L:
        km = sorted(c.imp)[len(c.imp) // 2] if c.imp else 0.0
        tick = (o["t"], int(o["buy"]), o["sol"], o["px"], o.get("user"), o.get("tok") or 0.0, c.holders, km)
        for cp in L:
            if o["t"] - cp["t_sig"] <= HOR: cp["ticks"].append(tick)
            elif cp["end"] is None: cp["end"] = (cp["ticks"][-1][0] if cp["ticks"] else cp["t_sig"], None, "horizon")
        LIVE[c.mint] = [cp for cp in L if cp["end"] is None]
        if not LIVE[c.mint]: LIVE.pop(c.mint)
def end(s, c, t, why):
    o_end(s, c, t, why); fin(c.mint, t, c.px, why)
def close(s, key):
    tr = s.open.get(key)
    if tr is not None and tr.done and tr.done != "cancel": tr.cap["real"] = dict(tr.done)
    o_close(s, key)
TY.Tourney.on, TY.Tourney.end, TY.Tourney._close = on, end, close

X = TY.Tourney(); last = 0; prev = None
for k, o in lines():
    t = o.get("t")
    if t is not None and t > TMAX: break
    if t is not None:
        if prev is not None and t - prev > TY.OUTAGE_S: X.outage(prev, t - prev)
        prev = t if prev is None else max(prev, t)
    if k == "H": X.t = max(X.t, t)
    else: X.on(k, o)
    if X.t - last > 30: last = X.t; X.sweep(X.t)
for m in list(LIVE):
    c = X.coins.get(m); fin(m, X.t, c.px if c else None, "feed end")
pickle.dump({"name": NAME, "caps": CAPS, "coins": len(X.coins), "t0": first, "t1": X.t, "smart": sorted(TY.SMART)}, open(OUT, "wb"))
print(NAME, "coins", len(X.coins), "signals", {s: sum(1 for c in CAPS if c["sys"] == s) for s in ("crowd_dip", "smart_pb")},
      "real closed", sum(1 for c in CAPS if c["real"]), round((X.t - first) / 3600, 2), "h")
import shutil; shutil.rmtree(TMP, ignore_errors=True)
