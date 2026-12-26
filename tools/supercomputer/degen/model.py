# DEGEN · the calculated decision (Alex, 24 Nov 2026: "make your thinking more complicated than a single setting ... build
# the correct system"; then: "take a small profit, leave, next coin, non-stop", many short scalps, no long holds).
# 1. One pass over recorded live streams. Every second, every coin in range that passes the shared refusals AND the law
#    (systems.valid_dip: a validated dip inside a live pump, core.phase) is a CANDIDATE; its features are written down
#    (dip depth, run size, seconds since the peak, sellers fading, buyers back, flow, unique buyers, one-wallet share, public
#    scalpers (kols.json) buying, market cap, curve progress / PumpSwap, X Scalper 15 s and 1 m, ATR, returns, level margins).
# 2. Each candidate is followed forward as a paper scalp under EVERY exit plan in the grid (short holds only: TP 6-20%,
#    stop, trail, 45-180 s max), filled on the first trade after the cursor's latency (4 s in, 3 s out), minus the 5% round trip.
# 3. Time split: the FIRST half of the hours fits a logistic model (numpy) of "this scalp ends net positive" and picks the exit
#    plan and the probability bar that make the most SOL; the SECOND half (never seen by the fit) is the honest result, with
#    max_concurrent slots and one position per coin, as trades per day and net per trade.
#   python3 degen/model.py REC1.jsonl.gz [...] [--write]      (--write saves degen/model.json for the engine: entry_system "calc")
import json, math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import stream as ST
import core
from core import Book, Position, risk, xs_state, features, exit_check
from systems import valid_dip
S = json.load(open(os.path.join(HERE, "settings.json")))
if "--override" in sys.argv: S.update(json.loads(sys.argv[sys.argv.index("--override") + 1]))  # e.g. '{"mc_min_usd": 5000}' 
FEATS = ["depth", "now_off", "run", "since_peak", "fade", "buyback", "buy_share60", "net60", "n60", "buyers120", "top_wallet", "kol5m", "log_mc", "prog",
         "amm", "xs15", "xs1m", "atr15", "ret60", "ret15", "base_margin", "fib_margin", "dev_pct", "early_pct", "top10_pct", "dev_sold"]
PLANS = [{"tp": tp, "sl": sl, "trail_arm": round(tp * 0.6, 3), "trail": round(tp * 0.35, 3), "max_hold_s": mh, "sellers_x": 2.0, "xs_sell_15s": True, "dev_sell_exit": True}
         for tp in (0.06, 0.08, 0.10, 0.12, 0.15, 0.20) for sl in (-0.05, -0.08, -0.12) for mh in (45, 90, 180)]
# the same brackets with the instant stream exits OFF (sell burst, biggest buyer, X Scalper SELL, sellers): do they help or bleed?
PLANS += [{"tp": tp, "sl": sl, "trail_arm": round(tp * 0.6, 3), "trail": round(tp * 0.35, 3), "max_hold_s": mh, "sellers_x": 99, "xs_sell_15s": False, "dev_sell_exit": True,
           "burst_exit": False, "whale_exit": False, "bracket_only": True} for tp in (0.08, 0.12, 0.20) for sl in (-0.08, -0.12) for mh in (90, 180)]
# long holds are MEASURED only (aquarius-lessons 4 and 8 say the dip wants time; Alex trades long holds himself): never chosen
PLANS += [{"tp": tp, "sl": -0.15, "trail_arm": 9, "trail": 0.5, "max_hold_s": mh, "sellers_x": 99, "xs_sell_15s": False, "dev_sell_exit": True, "burst_exit": False, "whale_exit": False, "long": True}
          for tp in (0.3, 1.0) for mh in (600, 1800)]
REF = next(i for i, P in enumerate(PLANS) if P["tp"] == 0.10 and P["sl"] == -0.08 and P["max_hold_s"] == 90)

def lessons(C, hours):
    """The 866,559-trade brain's lessons (aquarius-lessons), checked on today's valid-dip candidates, all taken, plan REF."""
    def cell(L, i=REF):
        n = [c["out"][i] for c in L]
        return {"n": len(n), "win": round(sum(1 for x in n if x > 0) / len(n), 3) if n else None, "net": round(sum(n) / len(n), 4) if n else None}
    retr = lambda c: c["f"]["depth"] / max(1e-9, c["f"]["run"] / (1 + c["f"]["run"]))  # how much of the run the dip gave back
    out = {"plan_ref": PLANS[REF],
           "L4/L8 hold time (all dips)": {f"{P['max_hold_s']}s tp{P['tp']}" + (" LONG" if P.get("long") else ""): cell(C, i) for i, P in enumerate(PLANS) if P["sl"] in (-0.08, -0.15) and P["tp"] in (0.10, 0.3, 1.0)},
           "L13 dips on coins that really move (15 s ATR)": {k: cell([c for c in C if lo <= c["f"]["atr15"] < hi]) for k, lo, hi in [("<2%", 0, .02), ("2-4%", .02, .04), ("4-8%", .04, .08), (">=8%", .08, 9)]},
           "L14 Fibonacci: share of the run given back": {k: cell([c for c in C if lo <= retr(c) < hi]) for k, lo, hi in [("<38.2%", 0, .382), ("38.2-50%", .382, .5), ("50-61.8%", .5, .618), (">=61.8%", .618, 9)]},
           "L7 new pair (curve) vs graduated (PumpSwap)": {"curve": cell([c for c in C if not c["f"]["amm"]]), "pumpswap": cell([c for c in C if c["f"]["amm"]])},
           "L9 market cap": {k: cell([c for c in C if lo <= 10 ** c["f"]["log_mc"] < hi]) for k, lo, hi in [("20-40K", 0, 4e4), ("40-70K", 4e4, 7e4), ("70-100K", 7e4, 1e9)]},
           "L15 public scalpers (KOLs) buying in the last 5 min": {"none": cell([c for c in C if not c["f"]["kol5m"]]), "1+": cell([c for c in C if c["f"]["kol5m"]])},
           "rug signs (Alex: allowed, instant exit)": {"dev sold before": cell([c for c in C if c["f"]["dev_sold"] > 0]), "top10 > 35%": cell([c for c in C if c["f"]["top10_pct"] > 35]), "clean or unknown": cell([c for c in C if c["f"]["dev_sold"] == 0 and c["f"]["top10_pct"] <= 35])}}
    return out

def featvec(c, now, f, ctx, book):
    d = ctx["dip"]; x15, x1 = xs_state(c, now); R = c.recent
    s30 = sum(r[2] for r in R if not r[1] and now - r[0] <= 30); s60 = sum(r[2] for r in R if not r[1] and 30 < now - r[0] <= 60); b30 = sum(r[2] for r in R if r[1] and now - r[0] <= 30)
    return {"depth": d["depth"], "now_off": d["now_off"], "run": d["peak"] / d["low"] - 1, "since_peak": (len(d["B"]) - 1 - d["P"]) * 15, "fade": s30 / (s60 + 1e-9) if s60 else 0.0,
            "buyback": b30 / (s30 + 0.05), "buy_share60": f["buy_share60"], "net60": f["net60"], "n60": f["n60"], "buyers120": f["uniq_buyers120"], "top_wallet": f["top_wallet_share120"],
            "kol5m": f["kol_buyers5m"], "log_mc": math.log10(max(1, book.usd(c.mc_sol))), "prog": c.prog if c.prog is not None else 1.0, "amm": 1.0 if c.src == "amm" else 0.0,
            "xs15": (x15 or {}).get("dir", 0), "xs1m": (x1 or {}).get("dir", 0), "atr15": f["atr15"], "ret60": f["ret60"] or 0.0, "ret15": f["ret15"] or 0.0,
            "base_margin": d["dip"] / d["base_top"] - 1, "fib_margin": d["dip"] / d["fib618"] - 1,
            # rug signs are features, not refusals (Alex: "get 10% and go"); -1 = not known (coin not seen from its launch)
            "dev_pct": f["dev_pct"] if f["dev_pct"] is not None else -1.0, "early_pct": f["early_pct"] if f["early_pct"] is not None else -1.0,
            "top10_pct": f["top10_pct"] if f["top10_pct"] is not None else -1.0, "dev_sold": c.dev_sold}

def collect(files, cand_gap=30):
    """-> candidates [{t, mint, f, out: [net per plan]}], first and last stream time."""
    book = Book(S); core.load_kols(os.path.join(HERE, "kols.json")); cands = []; live = []  # live = (cand, plan_i, Position, closing_due)
    last_c = {}; t_first = None; last = None
    def step(now, coin=None):
        for item in list(live):
            cand, i, q, due = item; c = book.coins.get(q.mint)
            if q.state == "pend":
                if c and (c.last_t >= due or now >= due + 30): q.px = c.px; q.best = c.px; q.t = now; q.state = "open"
                continue
            if q.state == "open":
                if not c: continue
                w = exit_check(q, c, now, {"exit": PLANS[i]})
                if w: q.state = "closing"; q.reason = w; item[3] = now + S["exit_latency_s"]
            elif q.state == "closing" and (c is None or c.last_t >= item[3] or now >= item[3] + 30):
                px = c.px if c else q.px; cand["out"][i] = px / q.px - 1 - S["cost_round_trip"]; cand["why"][i] = q.reason; cand["hold"][i] = now - q.t; live.remove(item)
    def tick(now):
        step(now)
        if int(now) % 60 == 0: book.gc()
        for c in list(book.coins.values()):
            if now - c.last_t > 30 or now - last_c.get(c.mint, 0) < cand_gap: continue
            if not (S["mc_min_usd"] <= book.usd(c.mc_sol) <= S["mc_max_usd"]): continue
            why, f = risk(c, now, book, S, cool=False)
            if why: continue
            ctx = {"sol_usd": book.sol_usd}
            if not valid_dip(c, now, ctx): continue
            last_c[c.mint] = now
            cand = {"t": now, "mint": c.mint, "f": featvec(c, now, f, ctx, book), "out": [None] * len(PLANS), "why": [None] * len(PLANS), "hold": [None] * len(PLANS)}
            cands.append(cand)
            for i in range(len(PLANS)):
                q = Position(c.mint, c.sym, now, c.px, S["size_sol"], None); q.state = "pend"; live.append([cand, i, q, now + S["entry_latency_s"]])
    for path in files:
        last = None
        for kind, o in ST.read_rec(path):
            t = o["t"]
            if t_first is None: t_first = t
            if kind == "sol": book.sol_usd = o["usd"]; continue
            if kind == "create": book.on_create(o); continue
            if kind == "complete": book.on_complete(o); continue
            if last is None: last = t
            while last + 1 <= t: last += 1; book.now = max(book.now, last); tick(last)
            book.on_trade(o)
    return [c for c in cands if all(x is not None for x in c["out"])], t_first, book.now

def fit(X, y, l2=1.0, iters=400, lr=0.1):
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = (X - mu) / sd; w = np.zeros(Z.shape[1]); b = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Z @ w + b))); g = Z.T @ (p - y) / len(y) + l2 * w / len(y); w -= lr * g * 10; b -= lr * float(np.mean(p - y)) * 10
    return {"mu": mu.tolist(), "sd": sd.tolist(), "w": w.tolist(), "b": b}
def prob(m, X): Z = (X - np.array(m["mu"])) / np.array(m["sd"]); return 1 / (1 + np.exp(-(Z @ np.array(m["w"]) + m["b"])))

def schedule(C, take, slots, hold_i):
    """Apply the real limits: at most `slots` open at once, one position per coin; returns the trades actually taken."""
    open_ = []; out = []; cool = {}
    for c, ok in sorted(zip(C, take), key=lambda x: x[0]["t"]):
        if not ok: continue
        open_ = [(e, m) for e, m in open_ if e > c["t"]]
        if len(open_) >= slots or any(m == c["mint"] for _, m in open_) or c["t"] < cool.get(c["mint"], 0): continue
        end = c["t"] + S["entry_latency_s"] + (c["hold"][hold_i] or 0) + S["exit_latency_s"]
        out.append(c); open_.append((end, c["mint"])); cool[c["mint"]] = end + (S["entry"]["cooldown_loss_s"] if c["out"][hold_i] < 0 else S["entry"]["cooldown_s"])
    return out
def res(T, i, hours):
    if not T: return {"trades": 0, "per_day": 0}
    n = [c["out"][i] for c in T]
    gap = [x for x in n if x < PLANS[i]["sl"] - S["cost_round_trip"] - 0.03]  # a rug that jumped through the stop by > 3 points
    return {"trades": len(T), "per_day": round(len(T) / hours * 24), "win_rate": round(sum(1 for x in n if x > 0) / len(n), 3), "net_per_trade": round(sum(n) / len(n), 4),
            "rug_gaps": len(gap), "rug_gap_cost_sol": round(sum(x - (PLANS[i]["sl"] - S["cost_round_trip"]) for x in gap) * S["size_sol"], 4), "worst": round(min(n), 3),
            "sol_per_day_at_size": round(sum(n) * S["size_sol"] / hours * 24, 3), "median_hold_s": round(float(np.median([c["hold"][i] for c in T])))}

if __name__ == "__main__":
    A = sys.argv[1:]; files = [a for a in A if a.endswith(".gz") or a.endswith(".jsonl")]; t0 = time.time()
    C, ta, tb = collect(files); hours = (tb - ta) / 3600; mid = (ta + tb) / 2
    C1 = [c for c in C if c["t"] < mid]; C2 = [c for c in C if c["t"] >= mid]; h1 = h2 = hours / 2
    print(f"{hours:.2f} h of recorded live trades, {len(C)} valid-dip candidates ({len(C1)} first half / {len(C2)} second), collect {time.time() - t0:.0f} s")
    slots = S["max_concurrent"]; rows = []
    X1 = np.array([[c["f"][k] for k in FEATS] for c in C1], float) if C1 else None; X2 = np.array([[c["f"][k] for k in FEATS] for c in C2], float) if C2 else None
    for i, P in enumerate(PLANS):
        base1 = res(schedule(C1, [True] * len(C1), slots, i), i, h1); base2 = res(schedule(C2, [True] * len(C2), slots, i), i, h2)
        best = None
        if C1 and len(C1) >= 20:
            y1 = np.array([1.0 if c["out"][i] > 0 else 0.0 for c in C1]); m = fit(X1, y1); p1 = prob(m, X1)
            for thr in np.arange(0.3, 0.81, 0.05):
                T = schedule(C1, list(p1 >= thr), slots, i); r = res(T, i, h1)
                if r["trades"] >= 8 and (best is None or r["sol_per_day_at_size"] > best[1]["sol_per_day_at_size"]): best = (float(thr), r, m)
        oos = None
        if best and C2: oos = res(schedule(C2, list(prob(best[2], X2) >= best[0]), slots, i), i, h2)
        rows.append({"plan": P, "all_dips_h1": base1, "all_dips_h2": base2, "model_thr": best and round(best[0], 2), "model_h1": best and best[1], "model_h2_out_of_sample": oos, "model": best and best[2]})
    key = lambda r: -99 if r["plan"].get("long") else (r["model_h1"] or r["all_dips_h1"] or {}).get("sol_per_day_at_size", -9)
    rows.sort(key=key, reverse=True)
    print(f"{'plan (tp/sl/max hold)':24} | {'all valid dips: 1st half':30} | {'2nd half':30} | {'model 1st (fit)':30} | {'model 2nd (OUT OF SAMPLE)':30}")
    fmt = lambda r: "-" if not r or not r.get("trades") else f"{r['trades']:>3} {r['per_day']:>4}/d {100 * r['win_rate']:>3.0f}% {100 * r['net_per_trade']:+5.1f}% {r['sol_per_day_at_size']:+.3f}"
    for r in rows[:int(os.environ.get('ROWS', 15))]:
        P = r["plan"]; print(f"{'B ' if P.get('bracket_only') else ''}{P['tp']:.2f}/{P['sl']:.2f}/{P['max_hold_s']:>3}s thr {r['model_thr'] or '-':<4} | {fmt(r['all_dips_h1']):30} | {fmt(r['all_dips_h2']):30} | {fmt(r['model_h1']):30} | {fmt(r['model_h2_out_of_sample']):30}")
    L = lessons(C, hours); print(json.dumps(L, indent=1))
    out = {"hours": hours, "candidates": len(C), "files": files, "cost": S["cost_round_trip"], "feats": FEATS, "rows": rows, "lessons": L}
    json.dump(out, open(os.path.join(HERE, "model-report.json"), "w"), indent=0, default=float)
    if "--write" in A and rows and rows[0]["model"]:
        r = rows[0]; json.dump({"made": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "hours": hours, "feats": FEATS, "thr": r["model_thr"], "exit": r["plan"], "model": r["model"],
                                "first_half": r["model_h1"], "second_half_out_of_sample": r["model_h2_out_of_sample"]}, open(os.path.join(HERE, "model.json"), "w"), indent=1)
        print("wrote degen/model.json")
