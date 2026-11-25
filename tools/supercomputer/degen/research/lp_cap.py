# Low-cap pump study 25 Nov (.claude/skills/scalp/SKILL.md, "Low-cap pump start"; research/lp_cap.py + lp_eval.py), step 1: replay one recording and save, for every low-cap coin moment that
# passes a LOOSE gate (at most one row per coin per second), the features a human meme trader reads at the start of a pump, plus every
# print of that coin from its first candidate to +15 min, so exits can be simulated with the 9 s lag offline.
#   python3 lp_cap.py OUT.pkl FILE [FILE...]     (files played as one stream)
import collections, gzip, json, math, os, pickle, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
sys.argv, ARGS = [sys.argv[0]], sys.argv[1:]
import stream as ST
import tourney as TY
OUT, FILES = ARGS[0], ARGS[1:]
MC_MAX = 260.0  # SOL (~$18K at $70)

def lines(paths):
    for path in paths:
        f = gzip.open(path, "rt") if path.endswith(".gz") else open(path)
        while True:
            try: l = f.readline()
            except (EOFError, OSError, zlib.error): break
            if not l: break
            if l[2] not in "TCS": continue
            try: u = ST.unpack(json.loads(l))
            except Exception: u = None
            if u: yield u

coins = {}; X = {}; rows = []; paths = {}; U = 70.0
for k, o in lines(FILES):
    if k == "sol": U = o["usd"]; continue
    if k == "create":
        if o["mint"] not in coins:
            coins[o["mint"]] = TY.Coin(o["mint"], o["t"], o.get("creator"), len(coins))
            X[o["mint"]] = {"seen": set(), "first": collections.deque(), "last_row": 0, "rec_until": 0, "sells": collections.deque(), "dead": False}
        continue
    if k != "trade" or not o.get("px", 0) > 0: continue
    c = coins.get(o["mint"])
    if c is None: continue
    x = X[c.mint]
    if x["dead"]: continue
    t = o["t"]; px = o["px"]; u = o.get("user"); buy = o["buy"]
    if o.get("mayhem"): c.mayhem = True
    c.on_trade(t, buy, o["sol"], px, u); c.on_holder(t, buy, o.get("tok") or 0.0, u)
    if buy and c.creator and u == c.creator: c.dev_bought += o.get("tok") or 0.0
    if buy and u not in x["seen"]: x["seen"].add(u); x["first"].append(t)
    while x["first"] and x["first"][0] < t - 120: x["first"].popleft()
    if not buy: x["sells"].append((t, u, o["sol"]))
    while x["sells"] and x["sells"][0][0] < t - 60: x["sells"].popleft()
    if t <= x["rec_until"]:
        k_imp = sorted(c.imp)[len(c.imp) // 2] if c.imp else 0.0
        paths[c.mint].append((t, px, k_imp))
    age = t - c.born
    if age > 3 * 3600 or (c.peak > 0 and px <= 0.1 * c.peak and age > 120): x["dead"] = t > x["rec_until"]; continue
    sup = ST.supply(c.mayhem); mc = px * sup
    if age < 60 or mc > MC_MAX or t - x["last_row"] < 1.0: continue
    w30 = c.w(t, 30)
    if w30["vol"] < 0.3 or w30["buyers"] < 3 or w30["buy_sol"] < 0.55 * w30["vol"]: continue
    if px < 0.97 * c.hi(t, 60): continue
    # the gate passed: features
    x["last_row"] = t
    w10 = c.w(t, 10); w60 = c.w(t, 60); w120 = c.w(t, 120)
    trs = list(c.tr)
    vprev30 = sum(r[2] for r in trs if t - 60 <= r[0] < t - 30); vprev60 = sum(r[2] for r in trs if t - 120 <= r[0] < t - 60)
    pre = [r[3] for r in trs if t - 300 <= r[0] < t - 30]; base = [r[3] for r in trs if t - 180 <= r[0] < t - 30]
    hi_pre = max(pre) if pre else 0.0
    p30 = next((r[3] for r in trs if r[0] >= t - 30), px); p60 = next((r[3] for r in trs if r[0] >= t - 60), px)
    sell_users = collections.Counter()
    for tt, uu, ss in x["sells"]:
        if tt >= t - 30: sell_users[uu] += ss
    pos = sorted(((b, w) for w, b in c.bal.items() if b > 1), reverse=True)[:10]
    top_set = {w for _, w in pos}
    hold = c.bal.get(c.creator, 0.0) if c.creator else 0.0
    rows.append({"mint": c.mint, "t": t, "age": age, "mc": mc, "mc_usd": mc * U, "mayhem": int(c.mayhem), "U": U,
                 "buyers10": w10["buyers"], "buyers30": w30["buyers"], "buyers60": w60["buyers"],
                 "new30": sum(1 for v in x["first"] if v >= t - 30), "new60": sum(1 for v in x["first"] if v >= t - 60),
                 "bs10": w10["buy_sol"] / w10["vol"] if w10["vol"] else 0.5, "bs30": w30["buy_sol"] / w30["vol"], "bs60": w60["buy_sol"] / w60["vol"] if w60["vol"] else 0.5,
                 "vol10": w10["vol"], "vol30": w30["vol"], "vol60": w60["vol"], "vprev30": vprev30, "vprev60": vprev60, "vol120": w120["vol"],
                 "ret30": px / p30 - 1, "ret60": px / p60 - 1, "hi_pre": px / hi_pre - 1 if hi_pre else 9.0,
                 "base_rng": (max(base) / min(base) - 1) if len(base) >= 3 else 9.0, "n_base": len(base),
                 "runup": px / c.base if c.base else 1.0, "ath": px / c.peak, "holders": c.holders, "hgrow60": c.holders - c.holders_at(t - 60),
                 "dev_sold30": int(bool(c.creator) and c.creator in sell_users), "dev_out": int(c.dev_bought > 0 and hold <= 1),
                 "top_sold30": sum(v for w, v in sell_users.items() if w in top_set), "top1": pos[0][0] / sup if pos else 0.0,
                 "top10": sum(b for b, _ in pos) / sup, "kimp": sorted(c.imp)[len(c.imp) // 2] if c.imp else 0.0})
    if t > x["rec_until"]:
        if c.mint not in paths: paths[c.mint] = []
        paths[c.mint].append((t, px, rows[-1]["kimp"]))
    x["rec_until"] = t + 900
pickle.dump({"rows": rows, "paths": paths, "files": FILES}, open(OUT, "wb"))
print(OUT, "coins", len(coins), "rows", len(rows), "coins w/ rows", len(paths), flush=True)
