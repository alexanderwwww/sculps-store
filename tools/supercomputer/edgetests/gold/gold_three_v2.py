# Third backtest, version 2 (12 Dec 2026), on the fixed two-trade code gold_two_v2.py.
#   Alex: "always around 3 or 4 o'clock the New York market always reverses to Asia. So it takes the opposite direction ... you will
#   also take the reverse position from 3 to 4 o'clock. Like try 4:30 ... until it closes to Asian hours". Then: "dont matter we gonna
#   do a different wallet that lets all hours" (an account that may hold through the 17:00-18:00 NY break).
# Trade A: at 15:00 / 15:30 / 16:00 / 16:30 NY take the side opposite to New York's move since 08:00 NY (New York up -> SELL), with his
#   stops (short 0.10% & 4.74x, long 0.17% & 2.26x) or the other stop versions. Ends at its stop, its target, or the exit time:
#   16:40 NY (Lucid's flat rule) | the Asia open 18:00 NY | 18:05 | 18:15 (held through the daily break, Mon-Thu only).
# Third backtest = trade A + his two trades (gold_two_v2.run, same stop version) the same evening.
#   python3 -I gold_three_v2.py <dukascopy folder | npy> <from> <to> <label>
import os, sys, json, bisect, datetime as dt, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gold_two_v2 as G

ENTRIES = ((900, "15:00 NY"), (930, "15:30 NY"), (960, "16:00 NY"), (990, "16:30 NY"))
EXITS = (("16:40 NY", 1000, 10), ("Asia open 18:00 NY", 1080, 75), ("18:05 NY", 1085, 75), ("18:15 NY", 1095, 75))
STOPS = (("his stops", True, G.HIS), ("his targets, no stop", False, G.HIS),
         ("0.17% both sides", True, {"sell": (0.0017, 2.26), "buy": (0.0017, 2.26)}), ("no stop, 0.17% targets", False, {"sell": (0.0017, 2.26), "buy": (0.0017, 2.26)}))

def ms(day, minute): return int(dt.datetime.combine(day, dt.time(minute // 60, minute % 60), G.NY).timestamp() * 1000)
def row_at(t1m, t, tol=5):
    k = bisect.bisect_left(t1m, t)
    return k if k < len(t1m) and t1m[k] - t <= tol * 60000 else None
def ny_days(a, d0, d1):
    C = G.thirty(a); days = sorted({G.tday(c[0]) for c in C})
    return [(d, days[n - 1]) for n, d in enumerate(days) if n and d0 <= d <= d1]

def trade_a(a, t1m, nd, e_min, cut_min, gap, stops, cfg, force=None):
    """force: None = Alex's reverse side; 'buy' / 'sell' = baseline that ignores New York's move"""
    if nd.weekday() >= 5 or (cut_min >= 1080 and nd.weekday() == 4): return None      # no weekend hold
    k0, kE = row_at(t1m, ms(nd, 480)), row_at(t1m, ms(nd, e_min))
    if k0 is None or kE is None: return None
    p0, pE = float(a[k0, 1]), float(a[kE, 1]); move = pE - p0
    if move == 0: return None
    side = force or ("sell" if move > 0 else "buy")
    pct, rr = cfg[side]
    e = pE + (G.SPREAD if side == "buy" else 0.0); dist = e * pct
    st = (e + dist if side == "sell" else e - dist) if stops else None
    tg = e - rr * dist if side == "sell" else e + rr * dist
    w = G.walk(a, t1m, int(t1m[kE]), side, st, tg, ms(nd, cut_min), max_gap_min=gap)
    if not w: return None
    p = G.pnl(side, e, w[1])
    return dict(day=str(nd), side=side, ny_move=round(move, 2), t_in=int(t1m[kE]), e=round(e, 2), stop=None if st is None else round(st, 2),
                tgt=round(tg, 2), t_out=int(w[0]), x=round(float(w[1]), 2), how=w[2], pts=round(float(p), 2), usd=round(float(p * G.USD_PT), 2))

def claim(a, t1m, pairs, e_min):
    out = {}
    for lab, end, tol in (("to 16:40 NY", 1000, 5), ("to the Asia open 18:00 NY", 1080, 15)):
        n = rev = 0; pts = []
        for d, nd in pairs:
            if end == 1080 and nd.weekday() == 4: continue
            k0, kE, kX = row_at(t1m, ms(nd, 480)), row_at(t1m, ms(nd, e_min)), row_at(t1m, ms(nd, end), tol)
            if None in (k0, kE, kX): continue
            m1 = float(a[kE, 1] - a[k0, 1]); m2 = float(a[kX, 1] - a[kE, 1])
            if m1 == 0: continue
            n += 1; rev += m1 * m2 < 0; pts.append(-np.sign(m1) * m2)
        out[lab] = dict(days=n, turned=rev, pct=round(rev / n, 3) if n else None, avg_pts=round(float(np.mean(pts)), 2) if pts else None)
    return out

def summ(T):
    if not T: return dict(trades=0)
    u = [t["usd"] for t in T]; days = {}
    for t in T: k = G.tday(t["t_out"]); days[k] = days.get(k, 0.0) + t["usd"]
    eq = pk = dd = 0.0; run_ = lng = 0
    for k in sorted(days): eq += days[k]; pk = max(pk, eq); dd = min(dd, eq - pk)
    for t in sorted(T, key=lambda t: t["t_out"]): run_ = run_ + 1 if t["usd"] < 0 else 0; lng = max(lng, run_)
    how = {}
    for t in T: how[t["how"]] = how.get(t["how"], 0) + 1
    return dict(trades=len(T), win=round(sum(x > 0 for x in u) / len(u), 3), total=round(sum(u), 2), worst_trade=round(min(u)),
                worst_day=round(min(days.values())), worst_stretch=round(dd), losing_run=lng, exits=how, lucid=G.lucid(days))

if __name__ == "__main__":
    src, d0, d1, label = sys.argv[1], dt.date.fromisoformat(sys.argv[2]), dt.date.fromisoformat(sys.argv[3]), sys.argv[4]
    a = G.load(src); t1m = a[:, 0].astype(np.int64); pairs = ny_days(a, d0, d1)
    res = {"label": label, "from": str(d0), "to": str(d1), "evenings": len(pairs), "claim": {}, "runs": {}}
    print(f"== {label}: {d0} to {d1}, {len(pairs)} evenings")
    for e, lab in ENTRIES:
        res["claim"][lab] = claim(a, t1m, pairs, e); print(f"  turns after {lab}: {json.dumps(res['claim'][lab])}")
    for sname, stops, cfg in STOPS:
        two = [r[k] for r in G.run(a, d0, d1, stops=stops, side_cfg=cfg) for k in ("t1", "t2") if k in r]
        two5 = [r[k] for r in G.run(a, d0, d1, stops=stops, side_cfg=cfg, t1_delay=5) for k in ("t1", "t2") if k in r]
        R = res["runs"][sname] = {"his two trades": summ(two), "his two trades, trade 1 at 18:05": summ(two5)}
        print(f"  [{sname}] his two trades: {json.dumps(summ(two))}")
        print(f"  [{sname}] his two trades, trade 1 at 18:05: {json.dumps(summ(two5))}")
        for e, elab in ENTRIES:
            for xlab, cut, gap in EXITS:
                A = [x for x in (trade_a(a, t1m, nd, e, cut, gap, stops, cfg) for d, nd in pairs) if x]
                k = f"A {elab} -> {xlab}"
                R[k] = {"trade A": summ(A), "all three": summ(A + two), "all three, trade 1 at 18:05": summ(A + two5), "A_trades": A}
                print(f"    {k}: {json.dumps(summ(A))}")
                print(f"      all three: {json.dumps(summ(A + two))}")
                print(f"      all three, trade 1 at 18:05: {json.dumps(summ(A + two5))}")
        for force in ("buy", "sell"):
            for xlab, cut, gap in EXITS[1:3]:
                A = [x for x in (trade_a(a, t1m, nd, 990, cut, gap, stops, cfg, force=force) for d, nd in pairs) if x]
                k = f"baseline always {force.upper()} 16:30 NY -> {xlab}"; R[k] = {"trade A": summ(A)}
                print(f"    {k}: {json.dumps(summ(A))}")
    json.dump(res, open(os.path.join(os.environ.get("OUT", "."), f"v2_three_{label}.json"), "w"))
