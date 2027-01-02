#!/usr/bin/env python3
"""Detail for the declared pick (and its filtered variants): per coin, both halves, cost x2, and the regime check on 1h bars
from May (rising vs falling 2-week BTC blocks). Writes /home/user/degen-rec/perps/report.json and research/perp_pick.json."""
import json, sys, os, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from perp_fetch import load, MEMES
import perp_bt as B, perp_study as S

R = json.load(open("/home/user/degen-rec/perps/grid.json"))["rows"]
P = S.passes
def pick(d):
    tp = [r for r in R if r["dir"] == d and P(r["train"])]
    return max(tp, key=lambda r: r["train"]["net"]) if tp else None

def detail(cfg, exec_name="15m", t_from=S.START, t_to=10**14, cost=B.COST, mult=4):
    d = 1 if cfg["dir"] == "short" else -1
    f = tuple(x for x in cfg["filt"].split("+") if x != "-")
    X, sets = S.build(exec_name, cfg["tf"], MEMES, t_from, t_to)
    e = sets[(d, cfg["sig"], f)]; o, h, l, c, t, cf = X; ent, end, st, coin = e
    tk, xi, net = B.sim(o, h, l, c, cf, ent.astype(np.int64), end.astype(np.int64), d, cfg["tp"], cfg["sl"], cfg["hold"] * mult, cost)
    return {"st": st[tk], "xt": t[xi[tk]], "net": net[tk], "coin": coin[tk]}

def fmt(s): return f"{s['n']} / {100*s['win']:.0f}% / {100*s['avg']:+.2f}% / ${s['net']:+.0f} / DD ${s['dd']:.0f}"

def main():
    out = {}
    for d in ("short", "long"):
        p = pick(d); out[d] = {"pick": p}
        if not p: continue
        print(f"\n== {d} pick: {p['tf']} {p['sig']} filt={p['filt']} TP{p['tp']} SL{p['sl']} {p['hold']}h")
        r = detail(p); tr, te = S.halves(r)
        for nm, m in (("train", tr), ("test", te)):
            print(f" {nm}: {fmt(B.stats(r['net'][m], r['xt'][m]))}  days with a trade: {len(set((r['st'][m] // 86400000).tolist()))}")
        r2 = detail(p, cost=2 * B.COST); tr2, te2 = S.halves(r2)
        print(" cost x2 test:", fmt(B.stats(r2["net"][te2], r2["xt"][te2])))
        pc = {}
        for ci, cn in enumerate(MEMES):
            a = B.stats(r["net"][tr & (r["coin"] == ci)], r["xt"][tr & (r["coin"] == ci)])
            b = B.stats(r["net"][te & (r["coin"] == ci)], r["xt"][te & (r["coin"] == ci)])
            pc[cn] = {"train": a, "test": b}; print(f"  {cn:9s} train {fmt(a)} | test {fmt(b)}")
        out[d]["per_coin"] = pc
        # regime check on 1h bars (1h exec), 2-week blocks from 1 May, tagged by BTC move
        if p["tf"] == "1h":
            btc = np.array(load("BTC_1h"), float)
            t0 = int(dt.datetime(2026, 5, 3, tzinfo=dt.timezone.utc).timestamp() * 1000)
            rr = detail(p, exec_name="1h", t_from=t0, mult=1)
            blocks = []; b0 = t0
            while b0 < btc[-1, 0]:
                b1 = b0 + 14 * 86400000
                i0 = np.searchsorted(btc[:, 0], b0); i1 = min(np.searchsorted(btc[:, 0], b1), len(btc) - 1)
                mv = btc[i1, 4] / btc[i0, 4] - 1; m = (rr["st"] >= b0) & (rr["st"] < b1)
                s = B.stats(rr["net"][m], rr["xt"][m]); s["btc"] = float(mv); s["from"] = dt.datetime.utcfromtimestamp(b0 / 1000).date().isoformat()
                blocks.append(s); print(f"  regime {s['from']} BTC {100*mv:+.0f}%: {fmt(s)}"); b0 = b1
            for lab, cond in (("rising", lambda s: s["btc"] > 0.02), ("flat", lambda s: abs(s["btc"]) <= 0.02), ("falling", lambda s: s["btc"] < -0.02)):
                bs = [s for s in blocks if cond(s)]; n = sum(s["n"] for s in bs)
                if n: print(f"  {lab}: {n} trades, win {100*sum(s['win']*s['n'] for s in bs)/n:.0f}%, net ${sum(s['net'] for s in bs):+.0f}")
            out[d]["regime"] = blocks
        # same rule with each filter, test half, for the record
        fam = [x for x in R if x["dir"] == d and x["tf"] == p["tf"] and x["sig"] == p["sig"] and x["tp"] == p["tp"] and x["sl"] == p["sl"] and x["hold"] == p["hold"]]
        for x in fam: print(f"  filt {x['filt']:15s} train {fmt(x['train'])} | test {fmt(x['test'])}")
        out[d]["family"] = fam
    json.dump(out, open("/home/user/degen-rec/perps/report.json", "w"))
    if out["short"]["pick"] and P(out["short"]["pick"]["test"]):
        json.dump(out["short"]["pick"], open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "perp_pick.json"), "w"), indent=1)
        print("perp_pick.json written")

if __name__ == "__main__":
    main()
