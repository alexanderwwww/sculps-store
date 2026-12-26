# Index day-trading rules (topic "index"), backtested on REAL candles with REAL costs. Read-only: public candle data only
# (Yahoo chart API for ES=F/NQ=F, Hyperliquid info API for the crypto cross-check). It never places, closes or modifies an order.
#   python3 edgetests/index.py [--coins 15] [--refresh]        (data helpers + cache shared with edgetests/candles.py)
# Rules: 1 noise-area momentum + VWAP trail (Zarattini/Aziz/Barbon), 2 last-30-min momentum (Gao et al., Baltussen et al.),
#        3 5m opening-range direction, 10R (Zarattini/Aziz), 4 VWAP trend (Zarattini/Aziz), 5 Topstep 50K survival frame on top
#        of the signals that have a stop, 6 small opening-gap fade.
# Session = 09:30-16:00 New York, weekdays, complete sessions only (so DST weeks are handled by the NY clock, not Athens).
# Primary market: ES (MES $5/pt) and NQ (MNQ $2/pt), Yahoo 5m, 60 days. Cost: 1 tick each side + $1.5 RT -> ES 0.80 pt, NQ 1.25 pt.
# Cross-check: same rules on the 15 busiest Hyperliquid perps, 15m bars (~52 days), NY session clock; cost 0.09% taker + 0.04% slip RT.
# Grading: stop and target in the same candle = stop; a gap through the stop exits at the open (walk() from candles.py).
# R: rules 2/3/6 have a real stop -> R = entry-to-stop distance. Rules 1/4 have a trailing/VWAP stop -> R = distance to that stop
#    at entry, floored at 0.10% of price; their survival is judged on net bps per trade (R explodes when the stop sits on the price).
# Split: first 2/3 of each market's time span = in-sample, last 1/3 = out-of-sample. "Survives" = net > 0 in BOTH and n >= 40.
import os, sys, json, math, random, statistics as st, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import candles as C
from candles import NY, ATH, IDX, HL_RT, walk, hourvol, busy_crypto, smas

# ---------------- sessions ----------------
def sessions(K, step):
    by = {}
    for i, x in enumerate(K):
        d = dt.datetime.fromtimestamp(x[0] / 1000, NY)
        m = d.hour * 60 + d.minute
        if d.weekday() < 5 and 570 <= m < 960: by.setdefault(d.date(), []).append((m, i))
    need = 390 // step; S = []
    for day in sorted(by):
        L = by[day]
        if len(L) != need or L[0][0] != 570 or L[-1][1] - L[0][1] != need - 1: continue  # holidays / half days / holes
        S.append(dict(d=day, i0=L[0][1], i1=L[-1][1]))
    return S

def at(s, T, step):  # index of the bar that CLOSES at NY minute T
    return s["i0"] + (T - 570) // step - 1

def vwaps(K, s):  # RTH-only VWAP, typical price, cumulative from 09:30
    out = []; pv = vv = 0.0
    for i in range(s["i0"], s["i1"] + 1):
        h, l, c, v = K[i][2], K[i][3], K[i][4], K[i][5]
        pv += (h + l + c) / 3 * v; vv += v
        out.append(pv / vv if vv else c)
    return out

class Book:
    def __init__(s, metric="r"): s.v = {}; s.metric = metric
    def add(s, var, mkt, t, side, e, stop, x, cost_frac, tags=None, floor=0.0):
        risk = max(abs(e - stop), floor * e)
        if risk <= 0: return
        g = (x - e) / risk * side; n = g - cost_frac * e / risk
        gb = (x - e) / e * side * 1e4; nb = gb - cost_frac * 1e4
        row = dict(m=mkt, t=t, g=g, n=n, gb=gb, nb=nb, side=side, e=e, stop=stop, x=x, cf=cost_frac)
        s.v.setdefault(var, []).append(row)
        for k, ok in (tags or {}).items():
            if ok: s.v.setdefault(var + " +" + k, []).append(row)
        if tags and all(tags.values()): s.v.setdefault(var + " +ALL3", []).append(row)

SPLIT = {}
def report(title, book, out):
    key = "n" if book.metric == "r" else "nb"
    out.append(f"\n## {title}   (survival judged on {'net R' if key == 'n' else 'net bps/trade'})")
    out.append(f"{'variant':40s} {'n':>4s} {'win':>4s} {'netR':>6s} {'grsR':>6s} {'netbp':>6s} | {'ISn':>4s} {'IS':>6s} | {'OOSn':>4s} {'OOS':>6s} | best / worst | surv")
    res = {}
    for var, T in book.v.items():
        n = len(T); w = sum(x["n"] > 0 for x in T) / n
        net, gr, nb = st.mean(x["n"] for x in T), st.mean(x["g"] for x in T), st.mean(x["nb"] for x in T)
        IS = [x[key] for x in T if x["t"] < SPLIT[x["m"]]]; OS = [x[key] for x in T if x["t"] >= SPLIT[x["m"]]]
        ri = st.mean(IS) if IS else float("nan"); ro = st.mean(OS) if OS else float("nan")
        by = {}
        for x in T: by.setdefault(x["m"], []).append(x[key])
        rk = sorted((sum(v) / len(v), m) for m, v in by.items() if len(v) >= 3)
        best = f"{rk[-1][1]} {rk[-1][0]:+.2f}" if rk else "-"; worst = f"{rk[0][1]} {rk[0][0]:+.2f}" if rk else "-"
        surv = bool(n >= 40 and IS and OS and ri > 0 and ro > 0)
        res[var] = dict(n=n, win=round(w, 3), net=round(net, 3), gross=round(gr, 3), netbps=round(nb, 2), is_n=len(IS), is_=round(ri, 3),
                        oos_n=len(OS), oos=round(ro, 3), best=best, worst=worst, survives=surv)
        out.append(f"{var:40s} {n:4d} {w:4.0%} {net:+6.2f} {gr:+6.2f} {nb:+6.1f} | {len(IS):4d} {ri:+6.2f} | {len(OS):4d} {ro:+6.2f} | {best} / {worst} | {'YES' if surv else 'no'}")
    return res

# ---------------- markets ----------------
def markets(ncoin):
    M = []
    for s in IDX:
        K = C.yahoo(s); c = IDX[s]["cost"]
        M.append(dict(name=s, kind="idx", K=K, step=5, cost=lambda e, c=c: c / e, ctick=c, tick=IDX[s]["tick"], pv=IDX[s]["pv"]))
    for coin in C.top_coins(ncoin):
        K = C.hl(coin, "15m")
        M.append(dict(name=coin, kind="hl", K=K, step=15, cost=lambda e: HL_RT, ctick=None, tick=None, pv=None))
    for m in M:
        m["S"] = sessions(m["K"], m["step"]); m["sma"] = smas(m["K"], 24 * 60 // m["step"])
        K = m["K"]; SPLIT[m["name"]] = K[0][0] + (K[-1][0] - K[0][0]) * 2 / 3
    return M

def filt(m, j, side):  # the three existing filters, evaluated on the bar that gives the signal
    K = m["K"]; sma = m["sma"][j]
    return dict(trend=sma is not None and ((K[j][4] > sma) if side > 0 else (K[j][4] < sma)),
                vol=hourvol(K, j, 60 // m["step"]) >= 1.3,
                busy=busy_crypto(K[j][0] + m["step"] * 60000))

# ---------------- rule 1: noise area + VWAP trail ----------------
def rule1(M, daily):
    B = Book("bps")
    for m in M:
        K, S, step = m["K"], m["S"], m["step"]; dd = []
        for k in range(14, len(S)):
            s, prev = S[k], S[k - 1]; P = S[k - 14:k]
            o, pc = K[s["i0"]][1], K[prev["i1"]][4]; vw = vwaps(K, s)
            rets = [K[S[q]["i1"]][4] / K[S[q - 1]["i1"]][4] - 1 for q in range(k - 14, k) if q >= 1]
            sd = st.pstdev(rets) if len(rets) >= 5 else None
            lev = min(4, 0.02 / sd) if sd else 1
            pos = 0; e = stop0 = t0 = None; tg = None; day = 0.0
            for T in range(600, 961, 30):
                j = at(s, T, step); p = K[j][4]
                sig = st.mean(abs(K[at(q, T, step)][4] / K[q["i0"]][1] - 1) for q in P)
                UB, LB = max(o, pc) * (1 + sig), min(o, pc) * (1 - sig); v = vw[j - s["i0"]]
                ex = T == 960 or (pos > 0 and p < max(UB, v)) or (pos < 0 and p > min(LB, v))
                if pos and ex:
                    B.add("noise-area VM=1 + VWAP trail", m["name"], t0, pos, e, stop0, p, m["cost"](e), tg, floor=0.001)
                    day += ((p - e) / e * pos - m["cost"](e)) * lev; pos = 0
                if T == 960: break
                if not pos:
                    if p > max(UB, v): pos, stop0 = 1, max(UB, v)
                    elif p < min(LB, v): pos, stop0 = -1, min(LB, v)
                    if pos: e, t0, tg = p, K[j][0], filt(m, j, pos)
            dd.append(day)
        daily[m["name"]] = dd
    return B

# ---------------- rule 2: last 30 minutes ----------------
def rule2(M):
    B = Book("r")
    for m in M:
        K, S, step = m["K"], m["S"], m["step"]; mv = []; rr = []
        for k in range(1, len(S)):
            s, pc = S[k], K[S[k - 1]["i1"]][4]
            j = at(s, 930, step); e = K[j][4]; xj = s["i1"]; x = K[xj][4]
            hist = mv[-20:]; mv.append(abs(x / e - 1))
            r1 = K[at(s, 600, step)][4] / pc - 1; rest = e / pc - 1
            med = st.median(rr[-60:]) if len(rr) >= 10 else None; rr.append(abs(rest))
            if len(hist) < 10: continue
            dist = 1.5 * st.mean(hist) * e; cf = m["cost"](e)
            for name, r, extra in (("sign(r1) prevclose->10:00", r1, True), ("sign(r_rest) prevclose->15:30", rest, True),
                                   ("sign(r_rest), |r_rest|>median", rest, med is not None and abs(rest) > med)):
                if not extra or r == 0: continue
                side = 1 if r > 0 else -1; stop = e - side * dist
                B.add(name + " (no stop, paper)", m["name"], K[j][0], side, e, stop, x, cf)
                px, _ = walk(K, j, side, e, stop, None, xj - j)
                B.add(name + " + 1.5x hard stop", m["name"], K[j][0], side, e, stop, px, cf, filt(m, j, side))
    return B

# ---------------- rule 3: 5m opening range direction, 10R ----------------
def rule3(M):
    B = Book("r")
    for m in M:
        K, S = m["K"], m["S"]
        for s in S:
            i = s["i0"]; o, h, l, c = K[i][1:5]
            if c == o or i + 1 > s["i1"]: continue
            side = 1 if c > o else -1; e = K[i + 1][1]; stop = l if side > 0 else h
            risk = abs(e - stop); cf = m["cost"](e)
            if risk <= 0 or (side > 0 and e <= stop) or (side < 0 and e >= stop): continue
            if risk < 2 * cf * e: continue  # risk floor of the replication
            tags = filt(m, i, side)
            for R in (10, 3):
                tgt = e + side * R * risk
                px, _ = walk(K, i, side, e, stop, tgt, s["i1"] - i)
                name = f"first-bar dir, {R}R" + (" (rule)" if R == 10 else " (variant)")
                B.add(name, m["name"], K[i + 1][0], side, e, stop, px, cf, tags if R == 10 else None)
                if R == 10 and m["tick"] and abs(c - o) >= 2 * m["tick"]: B.add("first-bar dir, 10R, skip |C-O|<2 ticks", m["name"], K[i + 1][0], side, e, stop, px, cf)
    return B

# ---------------- rule 4: VWAP trend ----------------
def rule4(M):
    B = Book("bps")
    for m in M:
        K, S = m["K"], m["S"]
        for thr, name in ((0.0, "VWAP cross, raw"), (0.0005, "VWAP cross, >=0.05% beyond")):
            for s in S:
                vw = vwaps(K, s); pos = 0; e = t0 = stop0 = tg = None
                for j in range(s["i0"], s["i1"] + 1):
                    v = vw[j - s["i0"]]; d = (K[j][4] - v) / v
                    want = 1 if d > thr else -1 if d < -thr else pos
                    last = j == s["i1"]
                    if pos and (last or want != pos):
                        x = K[j][4] if last else K[j + 1][1]
                        B.add(name, m["name"], t0, pos, e, stop0, x, m["cost"](e), tg, floor=0.001); pos = 0
                    if not last and want and not pos:
                        pos = want; e = K[j + 1][1]; stop0 = v; t0 = K[j + 1][0]; tg = filt(m, j, pos)
    return B

# ---------------- rule 6: small gap fade ----------------
def rule6(M):
    B = Book("r")
    for m in M:
        K, S, step = m["K"], m["S"], m["step"]
        for k in range(1, len(S)):
            s = S[k]; pc = K[S[k - 1]["i1"]][4]; i = s["i0"]; o = K[i][1]
            gap = (o - pc) / pc
            if not (0.0015 <= abs(gap) <= 0.005): continue
            side = -1 if gap > 0 else 1
            if (K[i][4] < K[i][1]) != (side < 0) or K[i][4] == K[i][1]: continue  # first bar must close back toward the prior close
            e = K[i][4]; g = abs(o - pc)
            stop = min(K[i][2], e + g) if side < 0 else max(K[i][3], e - g)
            if (stop - e) * side >= 0: continue
            if (pc - e) * side <= 0: continue  # already filled
            jx = at(s, 630, step)
            px, _ = walk(K, i, side, e, stop, pc, jx - i)
            B.add("gap 0.15-0.5% fade, 1st bar back", m["name"], K[i][0], side, e, stop, px, m["cost"](e), filt(m, i, side))
    return B

# ---------------- rule 5: Topstep 50K frame on top of signals with a stop ----------------
def topstep(days, R=200, target=3000, mll=2000, lock=700, dstop=400, cons=0.5):
    bal = 0.0; peak = 0.0; best = 0.0
    for dpl in days:  # dpl: list of $ results of that day's trades in order
        day = 0.0; losses = 0
        for p in dpl[:2]:
            if day <= -dstop or day >= lock or losses >= 2: break
            day += p; losses += p < 0
            if bal + day <= min(0.0, peak) - mll: return "fail"  # trailing MLL, stops trailing at the start balance
        bal += day; peak = max(peak, bal); best = max(best, day)
        if bal >= target and best <= cons * bal: return "pass"
    return "open"

def rule5(M, books, out):
    out.append("\n## 5. Topstep 50K frame (R=$200, -2R day stop, +$700 lock, <=2 trades/day, trailing $2,000 MLL, $3,000 target, 50% consistency)")
    out.append("Contracts = floor($200 / (stop pts x $/pt)); trades needing <1 contract are skipped. Monte Carlo: 5,000 runs of 60 days resampled from the real day results;")
    out.append("'no edge' = same days with the sign of each trade randomized.")
    res = {}
    for title, B, var in books:
        for mk in ("ES", "NQ"):
            m = next(x for x in M if x["name"] == mk); T = [x for x in B.v.get(var, []) if x["m"] == mk]
            byday = {}
            for x in T:
                pts = abs(x["e"] - x["stop"]); n = int(200 // (pts * m["pv"])) if pts else 0
                if n < 1: continue
                byday.setdefault(dt.datetime.fromtimestamp(x["t"] / 1000, NY).date(), []).append(n * ((x["x"] - x["e"]) * x["side"] * m["pv"] - m["ctick"] * m["pv"]))
            D = [byday[d] for d in sorted(byday)]
            if len(D) < 10: continue
            rng = random.Random(7); runs = {"pass": 0, "fail": 0, "open": 0}; ctl = {"pass": 0, "fail": 0, "open": 0}
            for _ in range(5000):
                seq = [rng.choice(D) for _ in range(60)]
                runs[topstep(seq)] += 1
                ctl[topstep([[abs(p) * rng.choice((1, -1)) for p in d] for d in seq])] += 1
            hist = topstep(D); tot = sum(sum(d) for d in D)
            row = dict(days=len(D), net=round(tot), hist=hist, mc_pass=runs["pass"] / 5000, mc_fail=runs["fail"] / 5000, ctl_pass=ctl["pass"] / 5000)
            res[f"{title} {mk}"] = row
            out.append(f"{title:34s} {mk}  days={len(D):3d} net=${tot:+7.0f}  real path={hist:4s}  MC pass {row['mc_pass']:.0%} fail {row['mc_fail']:.0%}  | no-edge pass {row['ctl_pass']:.0%}")
    return res

if __name__ == "__main__":
    M = markets(C.NCOIN); daily = {}
    IDXM = [m for m in M if m["kind"] == "idx"]; HLM = [m for m in M if m["kind"] == "hl"]
    out = [f"# Index rule tests  run {dt.datetime.now(ATH):%Y-%m-%d %H:%M} Athens"]
    for m in M:
        out.append(f"{m['name']:>9s}: {len(m['S'])} complete NY sessions {m['S'][0]['d']} .. {m['S'][-1]['d']}  ({m['step']}m bars)")
    out.append(f"cost: ES {IDX['ES']['cost']:.2f} pt RT, NQ {IDX['NQ']['cost']:.2f} pt RT, Hyperliquid {HL_RT:.2%} RT")
    allres = {}
    for grp, MM in (("ES+NQ (Yahoo 5m)", IDXM), ("15 busiest Hyperliquid perps (15m, NY session clock)", HLM)):
        out.append(f"\n# ===== {grp} =====")
        b1 = rule1(MM, daily); b2 = rule2(MM); b3 = rule3(MM); b4 = rule4(MM); b6 = rule6(MM)
        for t, b in (("1. noise area + VWAP trail", b1), ("2. last 30 min momentum (entry 15:30, exit 16:00 NY)", b2),
                     ("3. 5m opening range direction" if MM is IDXM else "3. opening range direction (first 15m bar)", b3),
                     ("4. VWAP trend", b4), ("6. small gap fade", b6)):
            allres[f"{grp} | {t}"] = report(t, b, out)
        if MM is IDXM:
            for mk in ("ES", "NQ"):
                d = daily.get(mk, [])
                if len(d) > 2:
                    sh = st.mean(d) / st.pstdev(d) * math.sqrt(252) if st.pstdev(d) else 0
                    out.append(f"rule 1 vol-sized daily book {mk}: {len(d)} days, total {sum(d):+.1%}, mean {st.mean(d):+.3%}/day, annualized Sharpe {sh:+.2f}")
            allres["rule5"] = rule5(IDXM, (("3. ORB 10R", b3, "first-bar dir, 10R (rule)"),
                                           ("2. r_rest + hard stop", b2, "sign(r_rest) prevclose->15:30 + 1.5x hard stop"),
                                           ("6. gap fade", b6, "gap 0.15-0.5% fade, 1st bar back")), out)
    print("\n".join(out))
    json.dump(allres, open(os.path.join(C.CACHE, "index_results.json"), "w"), indent=1, default=str)
