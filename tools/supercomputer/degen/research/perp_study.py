#!/usr/bin/env python3
"""Shorts (and mirrored longs) on Hyperliquid meme perps, 25 Nov 2026. Data: perp_fetch.py cache.
Train: signals 6 Oct -> 4 Nov 15:00 Athens (trades must also close before the cut). Test: 4 Nov 15:00 Athens -> end (once).
Pick declared in advance, per direction: among configs passing on train (>=60% win, avg net > 0, >=30 trades) the highest
train net $. Then the test is read once. Regime check: 1h-signal version on 1h bars, May -> 3 Oct, rising vs falling 2-week blocks."""
import itertools, json, sys, os, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from perp_fetch import load, MEMES
import perp_bt as B

CUT = int(dt.datetime(2026, 11, 4, 13, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
START = int(dt.datetime(2026, 10, 6, tzinfo=dt.timezone.utc).timestamp() * 1000)
M15 = 900000; H = B.H
TPS = [0.01, 0.02, 0.03, 0.05, 0.08]; SLS = [0.01, 0.02, 0.03, 0.05, 0.08]; HOLDH = [1, 4, 12, 24]
FILTS = [()] + [f for r in (1, 2, 3) for f in itertools.combinations(("trend", "btc", "win"), r)]

def arr(name): return np.array(load(name), float)

def build(exec_name, tf, coins, t_from, t_to):
    """Exec bars (concatenated) and, per (dir, sig, filt), entries."""
    btc_ctx = B.context(arr("BTC_1h"))
    O, Hh, L, C, T, CF, coin_of = [], [], [], [], [], [], []; off = 0; sets = {}
    for ci, coin in enumerate(coins):
        ex = arr(f"{coin}_{exec_name}"); h1 = arr(f"{coin}_1h"); fund = load(f"{coin}_fund")
        ctx = B.context(h1)
        if tf == "15m": tfa = arr(f"{coin}_15m"); F = B.tf_feats(tfa, 96); step = M15; bars_1h = 4
        else: tfa = h1; F = B.tf_feats(tfa, 24); step = H; bars_1h = 1
        tclose = tfa[:, 0] + step
        ctxi = B.ctx_at(ctx, tclose); bci = B.ctx_at(btc_ctx, tclose)
        fa = np.array(fund) if fund else np.zeros((0, 2))
        k = np.searchsorted(fa[:, 0], tclose, side="right") - 1
        frate = np.where(k >= 0, fa[np.maximum(k, 0), 1], 0.0) if len(fa) else np.zeros(len(tclose))
        hr = B.athens_hour(tclose)
        ent_idx = np.searchsorted(ex[:, 0], tclose)            # exec bar opening at the signal close
        valid = (tclose >= t_from) & (tclose < t_to) & (ent_idx < len(ex)) & (ex[np.minimum(ent_idx, len(ex) - 1), 0] == tclose)
        end = off + len(ex) - 1
        for d in (1, -1):
            fm = B.filter_masks(d, ctxi, ctx, bci, btc_ctx, hr)
            for s in B.SIGS:
                if tf == "15m" and s.startswith("fund"): continue
                sm = B.signal_mask(s, F, d, ctxi, ctx, frate, bars_1h) & valid
                for f in FILTS:
                    m = sm.copy()
                    for x in f: m &= fm[x]
                    idx = np.nonzero(m)[0]
                    e = sets.setdefault((d, s, f), [[], [], [], []])
                    e[0].append(ent_idx[idx] + off); e[1].append(np.full(len(idx), end)); e[2].append(tclose[idx]); e[3].append(np.full(len(idx), ci))
        O.append(ex[:, 1]); Hh.append(ex[:, 2]); L.append(ex[:, 3]); C.append(ex[:, 4]); T.append(ex[:, 0])
        CF.append(B.cum_funding(ex[:, 0], fund)); off += len(ex)
    X = tuple(np.concatenate(v) for v in (O, Hh, L, C, T, CF))
    sets = {k: tuple(np.concatenate(v) for v in e) for k, e in sets.items()}
    return X, sets

def run(X, e, d, tp, sl, hold):
    o, h, l, c, t, cf = X; ent, end, st, coin = e
    if len(ent) == 0: return None
    tk, xi, net = B.sim(o, h, l, c, cf, ent.astype(np.int64), end.astype(np.int64), d, tp, sl, hold, B.COST)
    return {"st": st[tk], "xt": t[xi[tk]], "net": net[tk], "coin": coin[tk]}

def halves(r):
    tr = (r["st"] < CUT) & (r["xt"] < CUT); te = r["st"] >= CUT
    return tr, te

def passes(s): return s["n"] >= 30 and s["win"] >= 0.60 and s["avg"] > 0

def main():
    out = {"rows": []}
    for tf in ("15m", "1h"):
        X, sets = build("15m", tf, MEMES, START, 10**14)
        bars = 4  # 15m bars per hour
        for (d, s, f), e in sets.items():
            for tp, sl, hh in itertools.product(TPS, SLS, HOLDH):
                r = run(X, e, d, tp, sl, hh * bars)
                if r is None: continue
                tr, te = halves(r)
                a = B.stats(r["net"][tr], r["xt"][tr]); b = B.stats(r["net"][te], r["xt"][te])
                out["rows"].append({"dir": "short" if d == 1 else "long", "tf": tf, "sig": s, "filt": "+".join(f) or "-",
                                    "tp": tp, "sl": sl, "hold": hh, "train": a, "test": b})
        print(tf, "done", len(out["rows"]), flush=True)
    json.dump(out, open("/home/user/degen-rec/perps/grid.json", "w"))

if __name__ == "__main__":
    main()
