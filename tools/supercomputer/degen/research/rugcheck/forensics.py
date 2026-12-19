# rugcheck 27 Nov 2026 (Alex: "only do stable meme scalps, without rugs. Do the rug check first, there must be a way they're rugging").
# One tournament-2 round replayed through the REAL tourney.py (its Tourney, Trade, systems and run loop; nothing re-implemented),
# with two passive hooks that never change a decision:
#   1. every coin: creation slot, each wallet's first buy (slot, time, tokens), tokens bought/sold per wallet, and its first CRASH
#      (a print <= 50% of the highest print of the previous 15 s, after 120 s of age) with the wallets that sold >= 0.5% of supply in
#      that window (the dumpers);
#   2. every final_stretch signal (and any system named in --watch): a feature snapshot of the coin at the signal moment.
# Usage: python3 forensics.py --start S --feed F --journal J --status-file X --size 0.45 --cost 0.06 --coins 3000 --only ... --out OUT.json
import collections, json, math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); DEG = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, DEG)
OUT = sys.argv[sys.argv.index("--out") + 1]
WATCH = set(sys.argv[sys.argv.index("--watch") + 1].split(",")) if "--watch" in sys.argv else {"final_stretch"}
import tourney as TY
import stream as ST

CO = {}      # mint -> per-coin extra state
CRASH = []   # (t, mint, [(wallet, share, sol)])
SIG = []     # feature rows
def cx(mint):
    d = CO.get(mint)
    if d is None: d = CO[mint] = {"cslot": None, "ct": None, "creator": None, "w": {}, "win": collections.deque(), "crash": None, "early": None}
    return d

_on = TY.Tourney.on
def on(self, k, o):
    if k == "create" and o["t"] >= TY.START:
        d = cx(o["mint"]); d["cslot"], d["ct"], d["creator"] = o.get("slot"), o["t"], o.get("creator")
    _on(self, k, o)
    if k != "trade" or not o.get("px", 0) > 0: return
    c = self.coins.get(o["mint"])
    if c is None: return
    d = cx(o["mint"]); u = o.get("user"); t = o["t"]; tok = o.get("tok") or 0.0
    if u:
        w = d["w"].get(u)
        if w is None: w = d["w"][u] = [None, None, 0.0, 0.0, 0]  # first-buy slot, first-buy t, bought tok, sold tok, buys
        if o["buy"]:
            if w[0] is None: w[0], w[1] = o.get("slot"), t
            w[2] += tok; w[4] += 1
        else: w[3] += tok
    q = d["win"]; q.append((t, o["px"], o["buy"], u, tok, o["sol"]))
    while q and q[0][0] < t - 15: q.popleft()
    if d["crash"] is None and t - c.born > 120:
        hi = max(x[1] for x in q)
        if o["px"] <= 0.5 * hi:
            sup = ST.supply(c.mayhem); agg = collections.defaultdict(lambda: [0.0, 0.0])
            for x in q:
                if not x[2] and x[3]: agg[x[3]][0] += x[4]; agg[x[3]][1] += x[5]
            dumpers = [(w_, round(a[0] / sup, 5), round(a[1], 3)) for w_, a in agg.items() if a[0] >= 0.005 * sup]
            d["crash"] = t; CRASH.append((round(t, 2), o["mint"], dumpers))
TY.Tourney.on = on

def footprint(c, t):
    """Volume footprint (TradingView style) from the coin's last 300 s of prints, up to the signal: delta = buy SOL - sell SOL per
    candle, cumulative delta, candle direction vs delta (red + positive delta = absorption, green + negative = distribution),
    price-level imbalance (10 log buckets over the 5-min range, one side >= 3x the other), biggest single sell share of the minute."""
    R = [r for r in c.tr if r[0] <= t]; f = {}
    def cand(sec, k):  # the k-th candle back (0 = the one ending at t), sec wide
        x = [r for r in R if t - (k + 1) * sec < r[0] <= t - k * sec]
        if not x: return None
        d = sum(r[2] if r[1] else -r[2] for r in x); v = sum(r[2] for r in x)
        return d, v, x[-1][3] / x[0][3] - 1 if x[0][3] else 0
    for sec, nb in ((15, 8), (60, 5)):
        C = [cand(sec, k) for k in range(nb)]
        c0 = C[0] or (0, 0, 0)
        f[f"fp{sec}_delta"] = c0[0]; f[f"fp{sec}_delta_rel"] = c0[0] / c0[1] if c0[1] else 0
        f[f"fp{sec}_distrib"] = sum(1 for x in C if x and x[2] > 0 and x[0] < 0)
        f[f"fp{sec}_absorb"] = sum(1 for x in C if x and x[2] < 0 and x[0] > 0)
        f[f"fp{sec}_neg_n"] = sum(1 for x in C if x and x[0] < 0)
        f[f"fp{sec}_last_distrib"] = int(bool(C[0]) and c0[2] > 0 and c0[0] < 0)
    tot = sum(r[2] for r in R); cd = sum(r[2] if r[1] else -r[2] for r in R)
    f["fp_cd300"] = cd; f["fp_cd300_rel"] = cd / tot if tot else 0
    x60 = [r for r in R if r[0] > t - 60]; v60 = sum(r[2] for r in x60)
    f["fp_bigsell60_share"] = max([r[2] for r in x60 if not r[1]] or [0]) / v60 if v60 else 0
    P = [r[3] for r in R if r[3] > 0]; f["fp_sell_imb_above"] = f["fp_buy_imb_below"] = f["fp_sell_imb_levels"] = f["fp_buy_imb_levels"] = 0
    if P and max(P) > min(P):
        lo, hi = math.log(min(P)), math.log(max(P)); B = [[0.0, 0.0] for _ in range(10)]
        bi = lambda p: min(9, int((math.log(p) - lo) / (hi - lo) * 10))
        for r in R:
            if r[3] > 0: B[bi(r[3])][0 if r[1] else 1] += r[2]
        cur = bi(c.px) if c.px and c.px > 0 else 9
        for i, (b, s) in enumerate(B):
            if s >= 0.5 and s >= 3 * b:
                f["fp_sell_imb_levels"] += 1; f["fp_sell_imb_above"] += i > cur
            if b >= 0.5 and b >= 3 * s:
                f["fp_buy_imb_levels"] += 1; f["fp_buy_imb_below"] += i < cur
    return f

def feats(c, t, name):
    d = cx(c.mint); sup = ST.supply(c.mayhem); f = {}
    f["age_s"] = t - c.born; f["mc_sol"] = c.px * sup; f["mayhem"] = int(c.mayhem)
    import datetime; f["hour_ath"] = datetime.datetime.fromtimestamp(t, TY._ATH).hour
    bal = {w: b for w, b in c.bal.items() if b > 1}
    top = sorted(bal.items(), key=lambda x: -x[1])
    f["holders"] = c.holders
    f["top1"] = top[0][1] / sup if top else 0; f["top10"] = sum(b for _, b in top[:10]) / sup; f["top20"] = sum(b for _, b in top[:20]) / sup
    cr = c.creator
    f["dev_share"] = c.bal.get(cr, 0.0) / sup if cr else 0
    f["dev_bought"] = c.dev_bought / sup
    f["dev_sold_any"] = int(bool(cr) and cr in d["w"] and d["w"][cr][3] > 0)
    f["dev_sold_frac"] = (d["w"][cr][3] / d["w"][cr][2]) if cr in d["w"] and d["w"][cr][2] > 0 else 0
    f["dev_prev"] = c.dev_prev
    cs = d["cslot"]
    early = [w for w, v in d["w"].items() if v[0] is not None and cs is not None and v[0] <= cs + 2 and w != cr]
    f["early_n"] = len(early)
    f["early_bought"] = sum(d["w"][w][2] for w in early) / sup
    f["early_hold"] = sum(max(c.bal.get(w, 0.0), 0) for w in early) / sup
    f["early_sold_frac"] = (sum(d["w"][w][3] for w in early) / max(sum(d["w"][w][2] for w in early), 1e-9)) if early else 0
    f["early_unsold_n"] = sum(1 for w in early if d["w"][w][3] <= 0.01 * d["w"][w][2])
    first5 = [w for w, v in d["w"].items() if v[1] is not None and d["ct"] and v[1] <= d["ct"] + 5 and w != cr]
    f["first5s_n"] = len(first5); f["first5s_hold"] = sum(max(c.bal.get(w, 0.0), 0) for w in first5) / sup
    # same-slot clusters: slots where >= 3 different wallets made their FIRST buy
    sc = collections.Counter(v[0] for v in d["w"].values() if v[0] is not None)
    f["max_slot_firstbuys"] = max(sc.values()) if sc else 0
    f["n_cluster_slots"] = sum(1 for v in sc.values() if v >= 3)
    for sec in (30, 60, 300):
        w = c.w(t, sec)
        f[f"vol{sec}"] = w["vol"]; f[f"buyshare{sec}"] = w["buy_sol"] / w["vol"] if w["vol"] else 0; f[f"buyers{sec}"] = w["buyers"]
        f[f"sellers{sec}"] = len({r[4] for r in c.tr if r[0] >= t - sec and not r[1]}); f[f"nbuys{sec}"] = w["buys"]; f[f"nsells{sec}"] = w["sells"]
    by = collections.defaultdict(float)
    for r in c.tr:
        if r[0] >= t - 60 and r[1]: by[r[4]] += r[2]
    f["big_buyer60_share"] = max(by.values()) / f["vol60"] if by and f["vol60"] else 0
    f["big_buy60_sol"] = max(by.values()) if by else 0
    f["volcap300"] = f["vol300"] / f["mc_sol"] if f["mc_sol"] else 0
    w60 = c.w(t, 60); f["ret60"] = c.px / w60["px0"] - 1 if w60["px0"] else 0
    f["holders_g60"] = c.holders - c.holders_at(t - 60)
    f["unique_wallets"] = len(d["w"]); f["unique_buyers_ever"] = sum(1 for v in d["w"].values() if v[4] > 0)
    f["n_trades"] = c.n
    f["pre_crash"] = int(d["crash"] is not None and d["crash"] <= t)
    f.update(footprint(c, t))
    # wallets for the known-rugger feature (built later from strictly earlier crashes)
    holders_big = [[w, round(b / sup, 5)] for w, b in top if b >= 0.003 * sup]
    return f, holders_big, early

_Trade = TY.Trade
class Trade(_Trade):
    def __init__(s, sysname, coin, t_sig, why, exits, tc=None):
        super().__init__(sysname, coin, t_sig, why, exits, tc)
        if sysname in WATCH:
            f, hb, early = feats(coin, t_sig, sysname)
            SIG.append({"system": sysname, "mint": coin.mint, "t": t_sig, "creator": coin.creator, "f": f, "holders_big": hb, "early": early})
TY.Trade = Trade

t0 = time.time()
TY.run()
rows = [json.loads(l) for l in open(TY.JOURNAL)]
early_all = {m: [w for w, v in d["w"].items() if v[0] is not None and d["cslot"] is not None and v[0] <= d["cslot"] + 2 and w != d["creator"]] for m, d in CO.items() if d["ct"]}
json.dump({"start": TY.START, "sig": SIG, "crash": CRASH, "rows": rows,
           "coins": {m: {"ct": d["ct"], "creator": d["creator"], "crash": d["crash"], "early": early_all.get(m, [])} for m, d in CO.items() if d["ct"]}},
          open(OUT, "w"))
print(f"done {TY.START}: {len(SIG)} signals, {len(CRASH)} crashes, {len(rows)} rows, {time.time() - t0:.0f} s", flush=True)
