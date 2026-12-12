#!/usr/bin/env python3
"""Meme-perp study 2 (26 Nov 2026): rules that win 60%+ AND net positive after taker fee + slippage + funding.
Data: perp2_fetch.py cache (live meme list, 1h bars ~208 days, hourly funding). Signals AND exits on 1h bars
(a bar that touches both TP and SL counts SL first, so 1h exits are the conservative side of 15m exits).
Cost 0.19% round trip (taker 0.045% x2 + slippage 0.05% x2, perp_bt.COST), funding summed over each hold (perp_bt.sim).
Setups, both sides: failed breakout/breakdown, range fade, funding-extreme fade, BTC-led lag, session open (fade and follow).
Exits: TP 2/3/4/5/8%, SL 4/6/8/10/12%, hold 4/12/24/48 h. Filter: none or BTC 1h EMA20/EMA50 regime in the trade's direction.
Split A (declared before reading): train = first 60% of calendar time (trades must close before the cut), test = last 40%.
  Per family (setup x side x filter) the pick is the highest train net among train passers (>=30 trades, >=60% win, avg > 0).
Split B: 3-fold anchored walk-forward over 5 equal chunks (train 0-40 test 40-60, train 0-60 test 60-80, train 0-80 test 80-100),
  re-picking inside the family on each train.
PASS = test n >= 30, win >= 60%, net > 0, net without the best 3 trades > 0, AND walk-forward pooled win >= 60%, net > 0,
  and at least 2 of 3 folds net positive."""
import itertools, json, sys, os, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perp_fetch as PF
PF.OUT = "/home/user/degen-rec/perps2"
import perp_bt as B

H = B.H
TPS = [0.02, 0.03, 0.04, 0.05, 0.08]; SLS = [0.04, 0.06, 0.08, 0.10, 0.12]; HOLDS = [4, 12, 24, 48]
OUT = "/home/user/degen-rec/perps2/study.json"

def arr(n): return np.array(PF.load(n), float)

def roll(x, n, f):
    out = np.full(len(x), np.nan)
    for i in range(n, len(x)): out[i] = f(x[i - n:i])
    return out

def first(m): return m & ~np.r_[False, m[:-1]]

def setups():
    S = [("failbo", None)]
    S += [(f"range{w}", w) for w in (8, 15)]
    S += [(f"fund{k}", k) for k in (25, 50, 100)]            # 1e-6 units: 0.0025%, 0.005%, 0.01% an hour
    S += [(f"btclag{w}_{x}", (w, x)) for w, x in ((1, 1), (1, 2), (4, 2), (4, 3))]
    S += [(f"sess{h}_{m}{x}", (h, m, x)) for h in ("utc0", "ldn10", "us16") for m in ("fade", "follow") for x in (1, 2)]
    return S

def masks(name, p, d, a, F, btc_r1, btc_r4, frate, hour_utc, hour_ath):
    o, h, l, c = a[:, 1], a[:, 2], a[:, 3], a[:, 4]
    if name == "failbo":
        return (h > F["hi24"]) & (c < F["hi24"]) if d == 1 else (l < F["lo24"]) & (c > F["lo24"])
    if name.startswith("range"):
        hi, lo = F["hi48"], F["lo48"]; w = (hi - lo) / c; flat = np.abs(F["e20"] / F["e50"] - 1) < 0.01
        pos = (c - lo) / np.maximum(hi - lo, 1e-12)
        m = (w <= p / 100) & flat & ((pos >= 0.85) & (c < hi) if d == 1 else (pos <= 0.15) & (c > lo))
        return first(m)
    if name.startswith("fund"):
        k = p * 1e-6
        return first(frate >= k) if d == 1 else first(frate <= -k)
    if name.startswith("btclag"):
        w, x = p; br = btc_r1 if w == 1 else btc_r4; cr = F["r1"] if w == 1 else F["r4"]; x /= 100
        # BTC moved x% over w hours and the meme has not followed (less than 30% of BTC's move): trade the catch-up
        return (br <= -x) & (cr > 0.3 * br) if d == 1 else (br >= x) & (cr < 0.3 * br)
    if name.startswith("sess"):
        hs, mode, x = p; x /= 100; r = c / o - 1
        at = (hour_utc == 0) if hs == "utc0" else (hour_ath == 10) if hs == "ldn10" else (hour_ath == 16)   # bar OPEN hour
        up = d == 1 if mode == "fade" else d == -1      # fade shorts an up bar; follow shorts a down bar
        return at & ((r >= x) if up else (r <= -x))
    raise ValueError(name)

def build():
    coins = [c for c, _ in json.load(open(f"{PF.OUT}/coins.json"))]
    btc = arr("BTC_1h"); bctx = B.context(btc)
    bt = btc[:, 0]; bc = btc[:, 4]; b1 = np.r_[np.nan, bc[1:] / bc[:-1] - 1]; b4 = np.r_[np.full(4, np.nan), bc[4:] / bc[:-4] - 1]
    O, Hh, L, C, T, CF = [], [], [], [], [], []; off = 0; sets = {}
    for coin in coins:
        a = arr(f"{coin}_1h"); fund = PF.load(f"{coin}_fund")
        if len(a) < 500: continue
        c = a[:, 4]
        F = {"hi24": B.roll_max_prev(a[:, 2], 24), "lo24": B.roll_min_prev(a[:, 3], 24),
             "hi48": B.roll_max_prev(a[:, 2], 48), "lo48": B.roll_min_prev(a[:, 3], 48),
             "e20": B.ema(c, 20), "e50": B.ema(c, 50),
             "r1": np.r_[np.nan, c[1:] / c[:-1] - 1], "r4": np.r_[np.full(4, np.nan), c[4:] / c[:-4] - 1]}
        k = np.searchsorted(bt, a[:, 0]); ok = (k < len(bt)) & (bt[np.minimum(k, len(bt) - 1)] == a[:, 0]); k = np.minimum(k, len(bt) - 1)
        br1 = np.where(ok, b1[k], np.nan); br4 = np.where(ok, b4[k], np.nan)
        tclose = a[:, 0] + H
        fa = np.array(fund) if fund else np.zeros((0, 2))
        j = np.searchsorted(fa[:, 0], tclose, side="right") - 1 if len(fa) else np.zeros(len(a), int) - 1
        frate = np.where(j >= 0, fa[np.maximum(j, 0), 1], 0.0) if len(fa) else np.zeros(len(a))
        hu = np.array([dt.datetime.fromtimestamp(x / 1000, dt.timezone.utc).hour for x in a[:, 0]])
        ha = B.athens_hour(a[:, 0])
        bci = B.ctx_at(bctx, tclose); bi = np.maximum(bci, 0)
        regime = {1: (bci >= 0) & (bctx["e20"][bi] < bctx["e50"][bi]), -1: (bci >= 0) & (bctx["e20"][bi] > bctx["e50"][bi])}
        n = len(a); idx_all = np.arange(n); end = off + n - 1
        warm = idx_all >= 60
        for name, p in setups():
            for d in (1, -1):
                m = np.nan_to_num(masks(name, p, d, a, F, br1, br4, frate, hu, ha), nan=0).astype(bool) & warm
                m[-1] = False                                        # entry is the next bar's open
                for filt in ("-", "btc"):
                    mm = m & regime[d] if filt == "btc" else m
                    i = np.nonzero(mm)[0]
                    e = sets.setdefault((name, d, filt), [[], [], [], []])
                    e[0].append(i + 1 + off); e[1].append(np.full(len(i), end)); e[2].append(tclose[i]); e[3].append(np.full(len(i), coins.index(coin)))
        O.append(a[:, 1]); Hh.append(a[:, 2]); L.append(a[:, 3]); C.append(c); T.append(a[:, 0]); CF.append(B.cum_funding(a[:, 0], fund)); off += n
    X = tuple(np.concatenate(v) for v in (O, Hh, L, C, T, CF))
    sets = {k: tuple(np.concatenate(v) for v in e) for k, e in sets.items()}
    return coins, X, sets

def sim_all(X, e, d, tp, sl, hold):
    o, h, l, c, t, cf = X; ent, end, st, coin = e
    if len(ent) == 0: return None
    tk, xi, net = B.sim(o, h, l, c, cf, ent.astype(np.int64), end.astype(np.int64), d, tp, sl, hold, B.COST)
    return {"st": st[tk], "xt": t[xi[tk]] + H, "net": net[tk], "coin": coin[tk]}

def st(r, m):
    s = B.stats(r["net"][m], r["xt"][m])
    nn = np.sort(r["net"][m])[::-1]; s["net_ex3"] = float(nn[3:].sum() * 100) if len(nn) else 0.0
    return s

def ok(s): return s["n"] >= 30 and s["win"] >= 0.60 and s["avg"] > 0

def main():
    coins, X, sets = build()
    T0 = X[4].min() + 60 * H; T1 = X[4].max() + H
    cut = lambda f: T0 + f * (T1 - T0)
    grid = list(itertools.product(TPS, SLS, HOLDS))
    res = {}
    for key, e in sets.items():
        name, d, filt = key; rows = []
        for tp, sl, hd in grid:
            r = sim_all(X, e, d, tp, sl, hd)
            if r is not None and len(r["net"]): rows.append(((tp, sl, hd), r))
        res[key] = rows
    def window(r, a, b, need_close=None):
        m = (r["st"] >= cut(a)) & (r["st"] < cut(b))
        if need_close is not None: m &= r["xt"] <= cut(need_close)
        return m
    def pick(rows, a, b):
        best = None
        for cfg, r in rows:
            s = st(r, window(r, a, b, b))
            if ok(s) and (best is None or s["net"] > best[1]["net"]): best = (cfg, s, r)
        return best
    out = {"coins": coins, "T0": int(T0), "T1": int(T1), "cut60": int(cut(0.6)), "families": []}
    # the current paper rule, as-is
    cur = dict(res[("failbo", 1, "-")])
    rr = cur.get((0.08, 0.08, 24))
    out["current_rule"] = {"train": st(rr, window(rr, 0, 0.6, 0.6)), "test": st(rr, window(rr, 0.6, 1.01))}
    for key, rows in res.items():
        name, d, filt = key
        p = pick(rows, 0, 0.6)
        fam = {"setup": name, "dir": "short" if d == 1 else "long", "filt": filt}
        if p is None: fam["pick"] = None; out["families"].append(fam); continue
        cfg, s_tr, r = p
        s_te = st(r, window(r, 0.6, 1.01))
        wf = []; pool = []
        for a, b in ((0.4, 0.6), (0.6, 0.8), (0.8, 1.01)):
            q = pick(rows, 0, a)
            if q is None: wf.append(None); continue
            m = window(q[2], a, b); wf.append({"cfg": q[0], **st(q[2], m)}); pool.append(q[2]["net"][m])
        pn = np.concatenate(pool) if pool else np.zeros(0)
        wfp = {"n": int(len(pn)), "win": float((pn > 0).mean()) if len(pn) else 0.0, "net": float(pn.sum() * 100),
               "folds_pos": int(sum(1 for f in wf if f and f["net"] > 0))}
        passed = (s_te["n"] >= 30 and s_te["win"] >= 0.6 and s_te["net"] > 0 and s_te["net_ex3"] > 0
                  and wfp["win"] >= 0.6 and wfp["net"] > 0 and wfp["folds_pos"] >= 2 and len(pool) == 3)
        fam.update(pick={"tp": cfg[0], "sl": cfg[1], "hold": cfg[2]}, train=s_tr, test=s_te, wf=wf, wf_pool=wfp, passed=passed)
        out["families"].append(fam)
    json.dump(out, open(OUT, "w"), indent=1)
    f = lambda t: dt.datetime.fromtimestamp(t / 1000, B.ATH).strftime("%d %b %H:%M")
    print("coins", len(coins), "| data", f(T0), "->", f(T1), "| 60% cut", f(cut(0.6)))
    c = out["current_rule"]; print("CURRENT failbo short TP8/SL8/24h:", {k: (v["n"], round(100 * v["win"]), round(100 * v["avg"], 2), round(v["net"])) for k, v in c.items()})
    for fam in sorted(out["families"], key=lambda x: -(x.get("test") or {}).get("net", -1e9)):
        if not fam.get("pick"): continue
        te, w = fam["test"], fam["wf_pool"]
        print(f"{'PASS' if fam['passed'] else '    '} {fam['setup']:16s} {fam['dir']:5s} {fam['filt']:3s} {fam['pick']} "
              f"train {fam['train']['n']}/{100*fam['train']['win']:.0f}%/{fam['train']['net']:+.0f} | test {te['n']}/{100*te['win']:.0f}%/"
              f"{100*te['avg']:+.2f}%/{te['net']:+.0f} ex3 {te['net_ex3']:+.0f} dd {te['dd']:.0f} | WF {w['n']}/{100*w['win']:.0f}%/{w['net']:+.0f} folds+ {w['folds_pos']}")

if __name__ == "__main__":
    main()
