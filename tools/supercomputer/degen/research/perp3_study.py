#!/usr/bin/env python3
"""Perp study 3 (26 Nov 2026): session-hour mechanics on more hours and more assets, to find rules that diversify the book.
Same data, costs, fills and pass bar as perp2_study.py (1h bars, SL first, 0.19% round trip + funding, $100/trade).
(a) HOUR SCAN on the 24 meme perps: every Athens hour (bar OPEN hour, DST-aware), bar move down/up >= 1% or 2%, follow or fade
    = 24 x 2 x 2 x 2 = 192 families, each picked over the same TP 2-8% x SL 4-12% x hold 4-48 h grid (100 exits) on train.
    PASS = perp2's bar: test (last 40%) n >= 30, win >= 60%, net > 0, net without best 3 > 0, AND 3-fold walk-forward pooled
    win >= 60% and net > 0, AND (stricter than perp2, because 192 families were tried) ALL 3 folds net positive.
    Multiple-testing null: the same pipeline on families whose entries are random bars (null A: any bar, same side, same count;
    null B: a same-sign >= x% bar at a random hour, which keeps the move but removes the hour). Expected chance passes =
    null pass rate x 192. Independence of a passer: share of its trades that overlap an open position of the two frozen rules
    on the same coin, and the correlation of daily net with them.
(b) The two frozen rules, unchanged, on non-meme majors and HIP-3 xyz assets (perp3_fetch.py): confirmation, not to trade.
(c) Daily cap on the frozen rules: when k coins fire in the same hour, keep only the top-N by |bar move| (and bottom-N, contrast).
Run: python3 -u perp3_study.py [scan|null|assets|cap]   (no argument = all). Writes /home/user/degen-rec/perps3/study3.json"""
import itertools, json, sys, os, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perp_fetch as PF
import perp_bt as B

H = B.H
TPS = [0.02, 0.03, 0.04, 0.05, 0.08]; SLS = [0.04, 0.06, 0.08, 0.10, 0.12]; HOLDS = [4, 12, 24, 48]
GRID = list(itertools.product(TPS, SLS, HOLDS))
M2 = "/home/user/degen-rec/perps2"; M3 = "/home/user/degen-rec/perps3"; OUT = f"{M3}/study3.json"
FROZEN = {"us_open_short": ("ath", 16, -1, 0.01, 1, (0.03, 0.08, 48)),     # (clock, hour, bar sign, x, trade side d, exit)
          "utc0_dip_long": ("utc", 0, -1, 0.02, -1, (0.03, 0.04, 12))}      # d = +1 short, -1 long (perp_bt convention)

def load(dirn, name):
    PF.OUT = dirn; return PF.load(name)

def build(dirn, coins):
    """Concatenated 1h arrays + per-bar features. Returns X=(o,h,l,c,t,cumF), and per bar: coin id, end idx, ret, hour_ath, hour_utc."""
    O, Hh, L, C, T, CF, CO, EN, R, HA, HU = ([] for _ in range(11)); off = 0; kept = []
    for coin in coins:
        k = coin.replace(":", "_")
        a = np.array(load(dirn, f"{k}_1h"), float)
        if len(a) < 500: continue
        fund = load(dirn, f"{k}_fund"); n = len(a); ci = len(kept); kept.append(coin)
        O.append(a[:, 1]); Hh.append(a[:, 2]); L.append(a[:, 3]); C.append(a[:, 4]); T.append(a[:, 0]); CF.append(B.cum_funding(a[:, 0], fund))
        CO.append(np.full(n, ci)); EN.append(np.full(n, off + n - 1)); R.append(a[:, 4] / a[:, 1] - 1)
        HA.append(B.athens_hour(a[:, 0])); HU.append(((a[:, 0] // H) % 24).astype(int)); off += n
    cat = lambda v: np.concatenate(v)
    X = tuple(cat(v) for v in (O, Hh, L, C, T, CF))
    F = {"coin": cat(CO), "end": cat(EN), "ret": cat(R), "ha": cat(HA), "hu": cat(HU)}
    idx = np.arange(len(F["ret"])); first_of_coin = np.r_[0, np.nonzero(np.diff(F["coin"]))[0] + 1]
    warm = np.zeros(len(idx), bool); start = np.zeros(len(idx), int)
    for s0 in first_of_coin: start[s0:] = s0
    warm = (idx - start) >= 60
    F["valid"] = warm & (idx < F["end"])                     # signal bar needs a next bar (the entry)
    return kept, X, F

def entries(F, m):
    i = np.nonzero(m & F["valid"])[0]
    return (i + 1, F["end"][i], F["ret"][i])

def sim(X, e, d, tp, sl, hold):
    o, h, l, c, t, cf = X; ent, end, ret = e
    if len(ent) == 0: return None
    tk, xi, net = B.sim(o, h, l, c, cf, ent.astype(np.int64), end.astype(np.int64), d, tp, sl, hold, B.COST)
    return {"st": t[ent[tk]], "xt": t[xi[tk]] + H, "net": net[tk], "ent": ent[tk], "xi": xi[tk], "ret": ret[tk]}

def st(r, m):
    s = B.stats(r["net"][m], r["xt"][m]); nn = np.sort(r["net"][m])[::-1]
    s["net_ex3"] = float(nn[3:].sum() * 100) if len(nn) else 0.0
    return s

def ok(s): return s["n"] >= 30 and s["win"] >= 0.60 and s["avg"] > 0

class Split:
    def __init__(self, X):
        self.T0 = X[4].min() + 60 * H; self.T1 = X[4].max() + H
    def cut(self, f): return self.T0 + f * (self.T1 - self.T0)
    def win(self, r, a, b, close=None):
        m = (r["st"] >= self.cut(a)) & (r["st"] < self.cut(b))
        if close is not None: m &= r["xt"] <= self.cut(close)
        return m

def evaluate(X, e, d, sp, strict_folds=3):
    """perp2's pipeline for one family. Returns dict with pick/train/test/wf and passed (folds_pos >= strict_folds)."""
    rows = [(cfg, r) for cfg in GRID for r in [sim(X, e, d, *cfg)] if r is not None and len(r["net"])]
    def pick(a, b):
        best = None
        for cfg, r in rows:
            s = st(r, sp.win(r, a, b, b))
            if ok(s) and (best is None or s["net"] > best[1]["net"]): best = (cfg, s, r)
        return best
    p = pick(0, 0.6)
    if p is None: return {"pick": None, "passed": False}
    cfg, s_tr, r = p; s_te = st(r, sp.win(r, 0.6, 1.01))
    wf = []; pool = []
    for a, b in ((0.4, 0.6), (0.6, 0.8), (0.8, 1.01)):
        q = pick(0, a)
        if q is None: wf.append(None); continue
        m = sp.win(q[2], a, b); wf.append({"cfg": q[0], **st(q[2], m)}); pool.append(q[2]["net"][m])
    pn = np.concatenate(pool) if pool else np.zeros(0)
    wfp = {"n": int(len(pn)), "win": float((pn > 0).mean()) if len(pn) else 0.0, "net": float(pn.sum() * 100),
           "folds_pos": int(sum(1 for f in wf if f and f["net"] > 0))}
    base = (s_te["n"] >= 30 and s_te["win"] >= 0.6 and s_te["net"] > 0 and s_te["net_ex3"] > 0
            and wfp["win"] >= 0.6 and wfp["net"] > 0 and len(pool) == 3)
    return {"pick": {"tp": cfg[0], "sl": cfg[1], "hold": cfg[2]}, "train": s_tr, "test": s_te, "wf": wf, "wf_pool": wfp,
            "pass_2of3": bool(base and wfp["folds_pos"] >= 2), "passed": bool(base and wfp["folds_pos"] >= strict_folds), "_r": r}

def fam_mask(F, h, sign, x):
    r = F["ret"]; return (F["ha"] == h) & ((r <= -x) if sign < 0 else (r >= x))

def scan_families():
    for h in range(24):
        for sign in (-1, 1):
            for x in (0.01, 0.02):
                for mode in ("follow", "fade"):
                    # perp_bt d: +1 short, -1 long. follow a down bar = short; fade a down bar = long; mirror for up bars
                    d = (1 if sign < 0 else -1) * (1 if mode == "follow" else -1)
                    yield (h, sign, x, mode, d)

def fmt(s): return f"{s['n']}/{100*s['win']:.0f}%/{100*s['avg']:+.2f}%/${s['net']:+.0f}"

def frozen_trades(X, F, name, sp=None, mask_extra=None):
    clk, hr, sign, x, d, cfg = FROZEN[name]
    m = ((F["ha"] if clk == "ath" else F["hu"]) == hr) & ((F["ret"] <= -x) if sign < 0 else (F["ret"] >= x))
    if mask_extra is not None: m &= mask_extra
    return d, sim(X, entries(F, m), d, *cfg)

def daily(r):
    days = (r["st"] // 86400000).astype(int); out = {}
    for k, v in zip(days, r["net"]): out[k] = out.get(k, 0) + v
    return out

def overlap(X, F, r, d_new, frozen_r):
    """Share of the new rule's trades whose entry falls inside an open frozen-rule position on the same coin."""
    co = F["coin"]; hit = 0
    spans = {}
    for fr in frozen_r:
        for a, b in zip(fr["ent"], fr["xi"]): spans.setdefault(co[a], []).append((a, b))
    for a in r["ent"]:
        if any(s <= a <= e for s, e in spans.get(co[a], [])): hit += 1
    return hit / max(len(r["ent"]), 1)

def corr(d1, d2):
    ks = sorted(set(d1) | set(d2))
    if len(ks) < 5: return 0.0
    a = np.array([d1.get(k, 0) for k in ks]); b = np.array([d2.get(k, 0) for k in ks])
    return float(np.corrcoef(a, b)[0, 1])

def main():
    what = sys.argv[1:] or ["scan", "null", "assets", "cap"]
    coins = [c for c, _ in json.load(open(f"{M2}/coins.json"))]
    kept, X, F = build(M2, coins); sp = Split(X)
    f = lambda t: dt.datetime.fromtimestamp(t / 1000, B.ATH).strftime("%d %b %H:%M")
    print(f"memes {len(kept)} | {f(sp.T0)} -> {f(sp.T1)} Athens | 60% cut {f(sp.cut(0.6))}", flush=True)
    out = json.load(open(OUT)) if os.path.exists(OUT) else {}
    fr = {n: frozen_trades(X, F, n)[1] for n in FROZEN}
    if "scan" in what:
        rows = []; npass = n2 = 0
        for h, sign, x, mode, d in scan_families():
            ev = evaluate(X, entries(F, fam_mask(F, h, sign, x)), d, sp)
            row = {"hour_ath": h, "bar": "down" if sign < 0 else "up", "x": x, "mode": mode, "side": "short" if d == 1 else "long",
                   **{k: v for k, v in ev.items() if k != "_r"}}
            known = (h == 16 and sign < 0 and mode == "follow" and x == 0.01)
            row["known"] = known
            if ev["pick"]:
                r = ev["_r"]
                row["overlap_frozen"] = overlap(X, F, r, d, list(fr.values()))
                row["corr_daily"] = {n: corr(daily(r), daily(fr[n])) for n in fr}
                te = st(r, sp.win(r, 0.6, 1.01)); row["test_days"] = int(len(set((r["st"][sp.win(r, 0.6, 1.01)] // 86400000).tolist())))
            npass += ev["passed"]; n2 += ev.get("pass_2of3", False)
            rows.append(row)
        out["scan"] = {"families": len(rows), "passed_3of3": npass, "passed_2of3": n2, "rows": rows}
        print(f"\nSCAN: {len(rows)} families, pass (3/3 folds) {npass}, pass (perp2 bar, 2/3 folds) {n2}")
        for row in sorted([r for r in rows if r["pick"]], key=lambda r: -r["test"]["net"])[:30]:
            w = row["wf_pool"]
            print(f"{'PASS' if row['passed'] else 'p2/3' if row['pass_2of3'] else '    '} {'known' if row['known'] else '     '} "
                  f"{row['hour_ath']:02d}h {row['bar']:4s} {100*row['x']:.0f}% {row['mode']:6s} {row['side']:5s} {row['pick']} "
                  f"test {fmt(row['test'])} ex3 {row['test']['net_ex3']:+.0f} dd {row['test']['dd']:.0f} | WF {w['n']}/{100*w['win']:.0f}%/{w['net']:+.0f} "
                  f"folds+ {w['folds_pos']} | ovl {100*row.get('overlap_frozen',0):.0f}% corr {[round(v,2) for v in row.get('corr_daily',{}).values()]} days {row.get('test_days')}", flush=True)
    if "null" in what:
        rng = np.random.default_rng(26112026); K = int(os.environ.get("NULLK", "400"))
        valid = np.nonzero(F["valid"])[0]; res = {"A": [0, 0, 0], "B": [0, 0, 0]}; samples = {"A": [], "B": []}
        fams = list(scan_families())
        for k in range(K):
            h, sign, x, mode, d = fams[rng.integers(len(fams))]
            n = int((fam_mask(F, h, sign, x) & F["valid"]).sum())
            for kind in ("A", "B"):
                pool = valid if kind == "A" else valid[((F["ret"][valid] <= -x) if sign < 0 else (F["ret"][valid] >= x))]
                m = np.zeros(len(F["ret"]), bool); m[rng.choice(pool, size=min(n, len(pool)), replace=False)] = True
                ev = evaluate(X, entries(F, m), d, sp)
                res[kind][0] += 1; res[kind][1] += ev["passed"]; res[kind][2] += ev.get("pass_2of3", False)
                if ev["passed"]: samples[kind].append((ev["wf_pool"]["net"], ev["test"]["net"]))
            if (k + 1) % 50 == 0: print("null", k + 1, res, flush=True)
        out["null"] = {kind: {"families": v[0], "pass_3of3": v[1], "pass_2of3": v[2], "rate_3of3": v[1] / v[0], "rate_2of3": v[2] / v[0],
                              "expected_chance_passes_in_192_3of3": 192 * v[1] / v[0], "expected_chance_passes_in_192_2of3": 192 * v[2] / v[0]}
                       for kind, v in res.items()}
        for kind in res: out["null"][kind]["passer_wf_test_net"] = samples[kind]
        print("\nNULL:", json.dumps({k: {a: b for a, b in v.items() if a != "passer_wf_test_net"} for k, v in out["null"].items()}, indent=1))
        # family-wise: for each real strict passer, the chance one random family passes strictly AND beats both its WF and test net,
        # times 192 = expected number of chance families that good in this scan
        if "scan" in out:
            for row in [r for r in out["scan"]["rows"] if r["passed"]]:
                w, t = row["wf_pool"]["net"], row["test"]["net"]
                e = {k: 192 * sum(1 for a, b in samples[k] if a >= w and b >= t) / res[k][0] for k in res}
                row["chance_expected"] = e
                print(f"  {row['hour_ath']:02d}h {row['bar']} {100*row['x']:.0f}% {row['mode']} {row['side']}: WF ${w:+.0f} test ${t:+.0f} "
                      f"-> chance families this good in 192: A {e['A']:.2f}  B {e['B']:.2f}")
    if "assets" in what:
        groups = json.load(open(f"{M3}/coins.json")); out["assets"] = {}
        for g, rows in groups.items():
            kg, Xg, Fg = build(M3, [c for c, _ in rows]); spg = Split(Xg); out["assets"][g] = {}
            for n in FROZEN:
                d, r = frozen_trades(Xg, Fg, n)
                if r is None: continue
                allm = np.ones(len(r["net"]), bool); te = spg.win(r, 0.6, 1.01)
                pc = {kg[int(Fg["coin"][e])]: round(100 * float(r["net"][Fg["coin"][r["ent"]] == Fg["coin"][e]].sum()), 1) for e in np.unique(r["ent"])}
                pos = sum(v > 0 for v in pc.values())
                out["assets"][g][n] = {"all": st(r, allm), "train": st(r, spg.win(r, 0, 0.6)), "test": st(r, te), "coins_pos": f"{pos}/{len(pc)}", "per_coin": pc}
                print(f"ASSETS {g:6s} {n:14s} all {fmt(st(r, allm))} | train {fmt(st(r, spg.win(r, 0, 0.6)))} | test {fmt(st(r, te))} ex3 "
                      f"{st(r, te)['net_ex3']:+.0f} | coins+ {pos}/{len(pc)}", flush=True)
    if "cap" in what:
        out["cap"] = {}
        for n in FROZEN:
            clk, hr, sign, x, d, cfg = FROZEN[n]
            m = ((F["ha"] if clk == "ath" else F["hu"]) == hr) & (F["ret"] <= -x) & F["valid"]
            i = np.nonzero(m)[0]; tsig = X[4][i]; mv = np.abs(F["ret"][i])
            rk = np.zeros(len(i), int); rkb = np.zeros(len(i), int)
            for t in np.unique(tsig):
                g = np.nonzero(tsig == t)[0]
                rk[g[np.argsort(-mv[g])]] = np.arange(len(g)); rkb[g[np.argsort(mv[g])]] = np.arange(len(g))
            out["cap"][n] = {}
            for N in (None, 1, 2, 3, 5, 8):
                for kind in (("top",) if N is None else ("top", "bottom")):
                    keep = np.ones(len(i), bool) if N is None else (rk < N if kind == "top" else rkb < N)
                    mm = np.zeros(len(F["ret"]), bool); mm[i[keep]] = True
                    r = sim(X, entries(F, mm), d, *cfg)
                    a_ = st(r, np.ones(len(r["net"]), bool)); t_ = st(r, sp.win(r, 0.6, 1.01))
                    lab = "all" if N is None else f"{kind}{N}"
                    out["cap"][n][lab] = {"all": a_, "test": t_}
                    print(f"CAP {n:14s} {lab:8s} all {fmt(a_)} dd {a_['dd']:.0f} net/dd {a_['net']/max(a_['dd'],1):.2f} | test {fmt(t_)} "
                          f"dd {t_['dd']:.0f} net/dd {t_['net']/max(t_['dd'],1):.2f} ex3 {t_['net_ex3']:+.0f}", flush=True)
    json.dump(out, open(OUT, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))

if __name__ == "__main__":
    main()
