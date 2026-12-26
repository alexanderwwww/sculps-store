# DEGEN LAB (Alex, 24 Nov 2026: "simulate it on the act with our systems and find what is winning all the time"). One pass over
# recorded live streams (degen/stream.py --record): every coin in range, every second, every entry system in degen/systems.py
# alone and with the valid-dip law, each with its own paper book, the SAME exits (settings "exit": TP / stop / trail / X
# Scalper SELL / dev sell / sellers / time), the SAME shared refusals (rug signs, thin flow, cost check), the SAME fills (the
# first trade after the cursor's latency, 4 s in / 3 s out) and the SAME ~5% round trip. Ranked by net after costs, with both
# halves of the time, so a rule that only worked once does not win.
#   python3 degen/lab.py REC1.jsonl.gz [REC2 ...] [--out lab.json]
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import stream as ST
import core
from core import Book, Position, risk, score, exit_check
from systems import fires, SYSTEMS
A = sys.argv[1:]; OUT = A[A.index("--out") + 1] if "--out" in A else None
FILES = [a for a in A if a.endswith(".gz") or a.endswith(".jsonl")]
S = json.load(open(os.path.join(HERE, "settings.json")))
BASE = ["xs_flip", "xs_retest", "break_retest", "vwap_ema9", "sfp", "symbiote_mover", "trend_pullback", "momentum_score"]
NAMES = BASE + ["valid_dip"] + [b + "+valid_dip" for b in BASE] + ["vote2+valid_dip", "vote3+valid_dip"]

class Paper:
    def __init__(s, name): s.name = name; s.pos = {}; s.pend = {}; s.wait = []; s.closed = []; s.cool = {}
def run(files):
    book = Book(S); core.load_kols(os.path.join(HERE, "kols.json")); P = {n: Paper(n) for n in NAMES}; last = None; t_first = None; cost = S["cost_round_trip"]
    def tick(now):
        for p in P.values():  # paper fills that waited for a trade
            for m, d in list(p.pend.items()):
                if now > d + 30: fill(p, m, now)
            for q, due in list(p.wait):
                c = book.coins.get(q.mint)
                if now >= due + 30 or (c and c.last_t >= due): close(p, q, c, now)
            for q in list(p.pos.values()):
                c = book.coins.get(q.mint)
                if c and q.state == "open":
                    w = exit_check(q, c, now, S)
                    if w: q.state = "closing"; q.exit_reason = w; p.wait.append((q, now + S["exit_latency_s"]))
        if int(now) % 60 == 0: book.gc()
        for c in list(book.coins.values()):
            if now - c.last_t > 30 or not (S["mc_min_usd"] <= book.usd(c.mc_sol) <= S["mc_max_usd"]): continue
            why, f = risk(c, now, book, S, cool=False)
            if why: continue
            ctx = {"sol_usd": book.sol_usd}; ctx["score"] = score(c, now, book, S, f)[0]
            for n, p in P.items():
                if c.mint in p.pos or c.mint in p.pend or now < p.cool.get(c.mint, 0): continue
                try: ok = fires(n, c, now, ctx)
                except Exception: ok = False
                if ok: p.pend[c.mint] = now + S["entry_latency_s"]; p.cool[c.mint] = now + S["entry"]["cooldown_s"]
    def fill(p, m, now):
        p.pend.pop(m, None); c = book.coins.get(m)
        if c and c.px: q = Position(m, c.sym, now, c.px, S["size_sol"], None); q.state = "open"; p.pos[m] = q
    def close(p, q, c, now):
        p.wait.remove((q, next(d for x, d in p.wait if x is q))); p.pos.pop(q.mint, None)
        q.exit_px = c.px if c else q.px; q.exit_t = now; q.net = q.exit_px / q.px - 1 - cost; p.closed.append(q)
        p.cool[q.mint] = max(p.cool.get(q.mint, 0), now + (S["entry"]["cooldown_loss_s"] if q.net < 0 else S["entry"]["cooldown_s"]))
    n_ev = 0
    for path in files:
        last = None
        for kind, o in ST.read_rec(path):
            n_ev += 1; t = o["t"]
            if t_first is None: t_first = t
            if kind == "sol": book.sol_usd = o["usd"]; continue
            if kind == "create": book.on_create(o); continue
            if kind == "complete": book.on_complete(o); continue
            if last is None: last = t
            while last + 1 <= t: last += 1; book.now = max(book.now, last); tick(last)
            c = book.on_trade(o)
            if not c: continue
            for p in P.values():
                if c.mint in p.pend and t >= p.pend[c.mint]: fill(p, c.mint, t)
                q = p.pos.get(c.mint)
                if q and q.state == "open":
                    w = exit_check(q, c, t, S)
                    if w: q.state = "closing"; q.exit_reason = w; p.wait.append((q, t + S["exit_latency_s"]))
    return P, n_ev, t_first, book.now

def stats(L):
    if not L: return {"n": 0, "win": None, "avg": None, "sum_sol": 0.0, "rug_gaps": 0, "rug_gap_cost_sol": 0.0}
    n = [q.net for q in L]
    gap = [x for x in n if x < S["exit"]["sl"] - S["cost_round_trip"] - 0.03]  # rugs that jumped through the stop
    return {"n": len(L), "win": round(sum(1 for x in n if x > 0) / len(n), 3), "avg": round(sum(n) / len(n), 4), "sum_sol": round(sum(n) * S["size_sol"], 4),
            "rug_gaps": len(gap), "rug_gap_cost_sol": round(sum(x - (S["exit"]["sl"] - S["cost_round_trip"]) for x in gap) * S["size_sol"], 4)}
if __name__ == "__main__":
    t0 = time.time(); P, n_ev, ta, tb = run(FILES); mid = (ta + tb) / 2; rows = []
    for n, p in P.items():
        a = stats(p.closed); h1 = stats([q for q in p.closed if q.t < mid]); h2 = stats([q for q in p.closed if q.t >= mid])
        ex = {}
        for q in p.closed: k = q.exit_reason.split(" ")[0]; ex[k] = ex.get(k, 0) + 1
        rows.append({"system": n, **a, "h1": h1, "h2": h2, "exits": ex, "law_ok": "valid_dip" in n})
    rows.sort(key=lambda r: (-(r["sum_sol"] or 0)))
    hours = (tb - ta) / 3600
    print(f"{n_ev:,} stream events, {hours:.2f} h of live pump.fun + PumpSwap trades, cost {S['cost_round_trip']:.0%} round trip, size {S['size_sol']} SOL, ran {time.time() - t0:.0f} s")
    print(f"{'system':34} {'trades':>6} {'win':>6} {'avg net':>8} {'SOL':>8} {'rug gaps':>9} | {'1st half':>18} | {'2nd half':>18}")
    for r in rows:
        f = lambda h: f"{h['n']:>3} {('%.0f%%' % (100 * h['win'])) if h['win'] is not None else '-':>4} {h['sum_sol']:+.4f}"
        print(f"{r['system']:34} {r['n']:>6} {('%.0f%%' % (100 * r['win'])) if r['win'] is not None else '-':>6} {('%+.1f%%' % (100 * r['avg'])) if r['avg'] is not None else '-':>8} {r['sum_sol']:+8.4f} {str(r['rug_gaps']) + ' ' + ('%+.3f' % r['rug_gap_cost_sol']):>9} | {f(r['h1']):>18} | {f(r['h2']):>18}")
    if OUT: json.dump({"events": n_ev, "hours": hours, "files": FILES, "cost": S["cost_round_trip"], "exit": S["exit"], "rows": rows}, open(OUT, "w"), indent=1)
