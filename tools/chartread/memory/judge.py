"""Judges chartread's call rules on test/evaluate.mjs output (after test/features.cjs), the way the v2 inspector asked:
  python3 -I judge.py FEATURES.jsonl EVAL_OUT.json TABLE_OUT.txt
* Per market (NQ, GOLD, BTC) and timeframe, one feed, charts 100 candles apart (no shared outcome windows).
* Every rule is judged against the SAME-SIDE base rate: the hit rate of every chart's long (or short) in that market, timeframe
  and split. A rule that shorts a falling market inherits the base rate of shorts, not 50%.
* Fees: R net of a round trip. NQ / gold: Kraken Futures taker 0.05% per side (its public fee schedule, first tier) + 0.02% slippage;
  BTC: Hyperliquid taker 0.045% per side + 0.02% slippage (hlscalp's live-fee numbers). Kraken Prop's own fees are not public.
* A rule may call in a market/timeframe only if, on OLD (40-80% of its time): 30+ calls, hit rate above the same-side base with
  p < 0.05, net R > 0; and then on TEST (newest 20%, read once): Holm-adjusted p < 0.05 over every rule/cell that reached it,
  net R > 0, 20+ calls. Nothing else turns a call on.
p: one-sided, normal approximation of the Poisson-binomial (each call's own same-side base rate), continuity-corrected."""
import json, math, sys
import numpy as np
IN, OUT, TAB = sys.argv[1:4]
R = [json.loads(l) for l in open(IN)]
FEE = {"NQ": 2 * 0.0005 + 0.0002, "GOLD": 2 * 0.0005 + 0.0002, "BTC": 2 * 0.00045 + 0.0002}

def net(r, side):
    g = r["L"] if side == "LONG" else r["S"]
    if g["res"] == "missed": return None
    return g["R"] - FEE[r["g"]] / max(g["risk"], 1e-9)

def px0(r):
    c = r["ctx"]; v = c.get("vwap") or c.get("pdh") or (c.get("range") or {}).get("hi"); return v if v and v > 0 else None
_PX = {}
for _r in R:
    if px0(_r): _PX.setdefault(_r["m"], []).append((_r["t"], px0(_r)))
for _v in _PX.values(): _v.sort()
def px(r):   # the chart's price (for a fee in dollars per contract): its VWAP / prior day high, else the nearest chart of the same feed
    v = px0(r)
    if v: return v
    import bisect; a = _PX[r["m"]]; i = bisect.bisect_left(a, (r["t"], 0)); c = [a[j] for j in (i - 1, i) if 0 <= j < len(a)]
    return min(c, key=lambda x: abs(x[0] - r["t"]))[1]

def hit(r, side): return (r["L"] if side == "LONG" else r["S"])["res"] == "tp"
def filled(r, side): return (r["L"] if side == "LONG" else r["S"])["res"] != "missed"

# ---------------------------------------------------------------- the rules (each: row -> "LONG" / "SHORT" / None)
def r_v1(r): return r["v1"] if r["v1"] in ("LONG", "SHORT") else None
def r_match(r):
    v = r["votes"]
    if v["n"] < 8: return None
    if v["pLong"] >= 0.6 and v["pLong"] > v["pShort"]: return "LONG"
    if v["pShort"] >= 0.6 and v["pShort"] > v["pLong"]: return "SHORT"
    return None
def r_trend(r):
    n = max(1, r["htfN"]); return "LONG" if r["hsum"] >= n else "SHORT" if r["hsum"] <= -n else None
def r_crt(r):
    s = r["ctx"].get("sweep", 0); return "LONG" if s > 0 else "SHORT" if s < 0 else None
def r_crt_trend(r):
    a, b = r_crt(r), r_trend(r); return a if a and a == b else None
def r_fade(r):   # the opposite of a fresh break of structure (failed-breakout reading)
    f = r["ctx"].get("failed", 0); return "LONG" if f > 0 else "SHORT" if f < 0 else None
RULES = {"v1 score rules": r_v1, "aligned matches 60%+": r_match, "trend on both higher timeframes": r_trend, "CRT range sweep": r_crt,
         "CRT sweep with the trend": r_crt_trend, "failed breakout": r_fade}

def base_rates(rows):
    out = {}
    for side in ("LONG", "SHORT"):
        f = [r for r in rows if filled(r, side)]
        gs = [(r["L"] if side == "LONG" else r["S"]) for r in f]
        out[side] = dict(hit=sum(hit(r, side) for r in f) / max(1, len(f)), net=float(np.mean([net(r, side) for r in f])) if f else 0.0, n=len(f),
                         gross=float(np.mean([g["R"] for g in gs])) if f else 0.0, m1=float(np.mean([1 / max(g["risk"], 1e-9) for g in gs])) if f else 0.0,
                         m2=float(np.mean([1 / max(g["risk"] * px(r), 1e-9) for r, g in zip(f, gs)])) if f else 0.0)
    return out

def judge(rows, rule, base):
    calls = [(r, rule(r)) for r in rows]; calls = [(r, s) for r, s in calls if s and filled(r, s)]
    n = len(calls)
    if not n: return dict(n=0, hit=None, base=None, p=1.0, net=None, base_net=None, longs=0)
    h = sum(hit(r, s) for r, s in calls); ps = [base[s]["hit"] for _, s in calls]; mu = sum(ps); var = sum(p * (1 - p) for p in ps)
    z = (h - 0.5 - mu) / math.sqrt(var) if var > 0 else 0.0
    p = 0.5 * math.erfc(z / math.sqrt(2))
    nets = [net(r, s) for r, s in calls]
    # fee-free parts, so the panel can take off ANY account's fees (v4): gross mean R, mean 1/risk (a % fee), mean 1/(price x risk) (a $ fee)
    gs = [(r["L"] if s == "LONG" else r["S"]) for r, s in calls]
    return dict(n=n, hit=h / n, base=mu / n, p=p, net=float(np.mean(nets)), base_net=float(np.mean([base[s]["net"] for _, s in calls])), longs=sum(s == "LONG" for _, s in calls),
                gross=float(np.mean([g["R"] for g in gs])), m1=float(np.mean([1 / max(g["risk"], 1e-9) for g in gs])),
                m2=float(np.mean([1 / max(g["risk"] * px(r), 1e-9) for (r, _), g in zip(calls, gs)])),
                base_gross=float(np.mean([base[s]["gross"] for _, s in calls])), base_m1=float(np.mean([base[s]["m1"] for _, s in calls])), base_m2=float(np.mean([base[s]["m2"] for _, s in calls])))

cells = sorted({(r["g"], r["tf"]) for r in R}, key=lambda x: (["NQ", "GOLD", "BTC"].index(x[0]) if x[0] in ("NQ", "GOLD", "BTC") else 9, ["5m", "15m", "1h", "4h"].index(x[1])))
report = {"fees": FEE, "cells": {}, "rules": list(RULES), "enabled": []}
to_test = []
for g, tf in cells:
    rows = [r for r in R if r["g"] == g and r["tf"] == tf]; old = [r for r in rows if r["split"] == "old"]; test = [r for r in rows if r["split"] == "test"]
    bo, bt = base_rates(old), base_rates(test)
    c = report["cells"][f"{g} {tf}"] = dict(g=g, tf=tf, feed=rows[0]["m"], charts=dict(old=len(old), test=len(test)),
        from_=min(r["t"] for r in rows), test_from=min((r["t"] for r in test), default=None), to=max(r["t"] for r in rows),
        base=dict(old=bo, test=bt), rules={})
    for name, rule in RULES.items():
        o = judge(old, rule, bo); t = judge(test, rule, bt)
        passed_old = o["n"] >= 30 and o["p"] < 0.05 and (o["net"] or -1) > 0
        c["rules"][name] = dict(old=o, test=t, passed_old=passed_old, hit_old=o["n"] >= 30 and o["p"] < 0.05)
        if passed_old: to_test.append((g, tf, name, t))
# Holm over every rule/cell that reached the test
k = len(to_test)
for rank, (g, tf, name, t) in enumerate(sorted(to_test, key=lambda x: x[3]["p"])):
    adj = min(1.0, t["p"] * (k - rank))
    ok = adj < 0.05 and (t["net"] or -1) > 0 and t["n"] >= 20
    report["cells"][f"{g} {tf}"]["rules"][name]["test_adj_p"] = adj
    report["cells"][f"{g} {tf}"]["rules"][name]["passed_test"] = ok
    if ok: report["enabled"].append(dict(g=g, tf=tf, rule=name))
# the one line per cell the panel shows: the rule that did best on OLD (lowest p), and what it did on TEST
for key, c in report["cells"].items():
    best = min(c["rules"].items(), key=lambda kv: (kv[1]["old"]["p"], -(kv[1]["old"]["n"])))
    name, v = best; c["best"] = name
    on = [e for e in report["enabled"] if f"{e['g']} {e['tf']}" == key]
    o, t = v["old"], v["test"]
    if on: c["verdict"] = f"calls on: {on[0]['rule']}"
    elif not v["passed_old"]:
        c["verdict"] = (f"no rule beat the same-side base rate on old data (best: {name}, {o['hit'] * 100:.0f}% vs {o['base'] * 100:.0f}% base, p = {o['p']:.2f}, {o['net']:+.2f}R after fees)"
                        if o["n"] else "no rule made calls here")
    else:
        c["verdict"] = (f"{name} looked good on old data but did not hold on unseen data ({t['hit'] * 100:.0f}% vs {t['base'] * 100:.0f}% base, "
                        f"p = {v.get('test_adj_p', 1):.2f} after Holm, {t['net']:+.2f}R after fees)" if t["n"] else f"{name}: no calls on unseen data")
report["tested"] = len(to_test)
json.dump(report, open(OUT, "w"), indent=1)

L = []
pct = lambda x: "  -  " if x is None else f"{x * 100:4.1f}%"
for key, c in report["cells"].items():
    bt = c["base"]["test"]
    L.append(f"{key:9s} feed {c['feed']:<20s} charts old {c['charts']['old']:4d} test {c['charts']['test']:4d} | test base: long {pct(bt['LONG']['hit'])} {bt['LONG']['net']:+.2f}R  short {pct(bt['SHORT']['hit'])} {bt['SHORT']['net']:+.2f}R")
    for name, v in c["rules"].items():
        o, t = v["old"], v["test"]
        f = lambda s: f"n {s['n']:4d} hit {pct(s['hit'])} vs base {pct(s['base'])} p {s['p']:.3f} net {s['net']:+.2f}R" if s["n"] else "n    0"
        L.append(f"    {name:32s} OLD {f(o)} {'PASS' if v['passed_old'] else '    '} | TEST {f(t)}" + (f" holm {v['test_adj_p']:.3f} {'ON' if v['passed_test'] else 'off'}" if 'test_adj_p' in v else ""))
    L.append(f"    -> {c['verdict']}")
L.append(f"rules that reached the test: {len(to_test)}; calls switched on: {len(report['enabled'])}")
open(TAB, "w").write("\n".join(L) + "\n"); print("\n".join(L))
