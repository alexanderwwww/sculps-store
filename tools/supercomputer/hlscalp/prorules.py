# The pro scalper's three rules (.claude/skills/hlscalp/pro-scalper-2026-11-28.md, section 4) tested exactly as written, on the same
# cached Binance 1m BTC/ETH/SOL and the same fill math as chartcanon.py. Read-only: no network, no keys, no orders.
#   python3 prorules.py      -> adds "pro" to chartcanon-results.json and prints the table
# Shared: post-only entry fills only when a later 1m bar trades through it by >= 1 tick (tick ~ 5 significant figures = 1e-5 of price);
# TP resting maker; stop taker 0.045% + 0.02% slip; same-bar stop+target = stop; trend = 1h AND 4h on closed bars; entries only in
# 15:00-19:00 and 22:00-01:00 Athens Mon-Fri (x/settings.json schedule, zoneinfo); one position at a time across BTC > ETH > SOL;
# 1.5% risk, max 3x notional; 30 min off after a stop; 2 stops end the session; -3R ends the day until the next 16:30 session;
# fee gate: stop >= 0.30% and target >= 0.60% from entry. Pass = net positive in BOTH halves with >= 40 trades each, BTC alone and all three.
import datetime as dt, json, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chartcanon as C, calc, readers
MIN = C.MIN; TZ = C.TZ; TICK = 1e-5

def athens(t): return dt.datetime.fromtimestamp(t / 1000, TZ)
def ms(d): return int(d.timestamp() * 1000)

def fill(B, i, s, px, nbars, away=None):
    """rules.alo_fill with the >= 1 tick through-fill: the order rests at px, fills only when a bar trades below px - 1 tick (long)."""
    e = min(len(B["t"]), i + nbars)
    if i >= e: return False, None
    o, h, l = B["o"][i:e], B["h"][i:e], B["l"][i:e]; aw = 1e9 if away is None else away
    if s > 0: co, cf, ca = o > px * (1 + aw), l < px * (1 - TICK), h > px * (1 + aw)
    else: co, cf, ca = o < px * (1 - aw), h > px * (1 + TICK), l < px * (1 - aw)
    x = co | cf | ca; k = int(np.argmax(x))
    if not x[k]: return False, None
    return (bool(cf[k]) and not co[k]), i + k

def gate(e, stop, tgt):
    return abs(e - stop) / e >= 0.003 - 1e-12 and abs(tgt - e) / e >= 0.006 - 1e-12

# ---- signals: each = dict(t, coin, side, tries=[(t_post, px, stop, tgt, nbars, away)], exit_t or hold_min, tag)
def s1(M, coin):
    D = M[coin]; K = D["K"][5]; out = []
    for i, t in enumerate(K["t"].tolist()):
        d = athens(t)
        if d.weekday() >= 5 or (d.hour, d.minute) not in ((16, 30), (22, 0)): continue
        o, h, l, c = K["o"][i], K["h"][i], K["l"][i], K["c"][i]
        if abs(c - o) / o < 0.0005: continue
        s = 1 if c > o else -1; e = (h + l) / 2
        stop = l * (1 - 0.0002) if s > 0 else h * (1 + 0.0002)
        if abs(e - stop) / e < 0.003: stop = e - s * 0.003 * e
        tgt = e + s * 3 * abs(e - stop); t0 = t + 5 * MIN
        last = d.replace(hour=17, minute=30) if d.hour == 16 else d.replace(hour=22, minute=55)
        ex = d.replace(hour=18, minute=30) if d.hour == 16 else d.replace(hour=0, minute=55) + dt.timedelta(days=1)
        out.append(dict(t=t0, coin=coin, side=s, tries=[(t0, e, stop, tgt, (ms(last) - t0) // MIN, None)], exit_t=ms(ex)))
    return out

def s2(M, coin):
    D = M[coin]; K = D["K"][5]; c, h, l, t = K["c"], K["h"], K["l"], K["t"]; e20 = np.array(C.strats.ema(c.tolist(), 20)); out = []
    for k in range(30, len(c) - 4):
        for s in (1, -1):
            if s > 0:
                H12 = h[k - 11:k + 1].max(); prevH = h[k - 23:k - 11].max()
                if not (H12 > prevH and c[k] <= H12 * (1 - 0.0025)): continue
                ext = H12
            else:
                H12 = l[k - 11:k + 1].min(); prevH = l[k - 23:k - 11].min()
                if not (H12 < prevH and c[k] >= H12 * (1 + 0.0025)): continue
                ext = H12
            tries = []
            for a in range(3):
                kk = k + a
                if a and ((h[k + 1:kk + 1].max() > ext) if s > 0 else (l[k + 1:kk + 1].min() < ext)): break  # new 1h extreme first: cancel
                e = e20[kk]
                if (c[kk] - e) * s <= 0: continue  # the limit would be marketable: ALO rejects it
                lo = l[kk - 11:kk + 1].min() * (1 - 0.0005) if s > 0 else h[kk - 11:kk + 1].max() * (1 + 0.0005)
                stop = lo
                if (e - stop) * s <= 0 or abs(e - stop) / e < 0.003: stop = e - s * 0.003 * e
                if abs(e - stop) / e > 0.01: continue
                tgt = ext if (ext - e) * s >= 2 * abs(e - stop) else e + s * 2 * abs(e - stop)
                tries.append((int(t[kk]) + 5 * MIN, e, stop, tgt, 5, abs(ext - e) / e))
            if tries: out.append(dict(t=int(t[k]) + 5 * MIN, coin=coin, side=s, tries=tries, hold_min=90, s2=True))
    return out

def s3(M, coin):
    D = M[coin]; K = D["K"][5]; c, h, l, t = K["c"], K["h"], K["l"], K["t"]; out = []
    ad = [athens(x) for x in t.tolist()]; byday = {}
    for i, d in enumerate(ad): byday.setdefault(d.date(), []).append(i)
    for day, ix in byday.items():
        if day.weekday() >= 5: continue
        rng = [i for i in ix if 3 <= ad[i].hour < 15]
        if len(rng) < 140: continue
        HI = h[rng].max(); LO = l[rng].min()
        if not (0.006 <= (HI - LO) / LO <= 0.03): continue
        win = [i for i in ix if (ad[i].hour, ad[i].minute) >= (16, 30) and (ad[i] + dt.timedelta(minutes=5)).time() <= dt.time(18, 30)]
        for i in win:
            if c[i] > HI or c[i] < LO:
                s = 1 if c[i] > HI else -1; edge = HI if s > 0 else LO; tbrk = int(t[i]) + 5 * MIN
                if not D["trend"]["1h4h"].ok(tbrk, s): break  # first break of the day only; counter-trend = no trade
                for k in range(i + 1, min(len(c), i + 7)):
                    touch = l[k] <= edge * 1.0005 if s > 0 else h[k] >= edge * 0.9995
                    if touch and (c[k] - edge) * s > 0:
                        e = edge; st1 = e - s * 0.0035 * e; st2 = l[k] * (1 - 0.0002) if s > 0 else h[k] * (1 + 0.0002)
                        stop = st1 if (abs(e - st1) >= abs(e - st2)) else st2
                        if abs(e - stop) / e > 0.01: break
                        tgt = e + s * 2 * abs(e - stop); tp = int(t[k]) + 5 * MIN
                        out.append(dict(t=tp, coin=coin, side=s, tries=[(tp, e, stop, tgt, 10, None)], exit_t=ms(ad[i].replace(hour=18, minute=30))))
                        break
                break
    return out

def sday(t):  # the trading day starts at 16:30 Athens; the night session belongs to it
    return (athens(t) - dt.timedelta(hours=16, minutes=30)).date()

def simulate(M, sigs, S_):
    T = []; busy = 0; cd = 0; stops = {}; dayR = {}; ent = {}
    for g in sigs:
        if g["t"] < busy or g["t"] < cd: continue
        on, size, sid = C.win(g["t"])
        if not on: continue
        dk = sday(g["t"])
        if dayR.get(dk, 0) <= -3 or stops.get(sid, 0) >= 2: continue
        if g.get("s2") and ent.get((sid, g["coin"]), 0) >= 2: continue
        D = M[g["coin"]]; s = g["side"]
        if not D["trend"]["1h4h"].ok(g["t"], s): continue
        if g.get("s2") and not D["trend"]["1d"].ok(g["t"], s): continue
        B = D["B"]; done = False
        for tp, e, stop, tgt, nb, away in g["tries"]:
            if tp < busy or not gate(e, stop, tgt): continue
            pl = calc.plan("hyperliquid", "long" if s > 0 else "short", e, stop, tgt, C.snap(g["coin"]), S_, now=1.0, limits=dict(max_leverage=3, risk_pct_per_stop=0.015))
            if not pl["ok"]: continue
            i = int(np.searchsorted(B["t"], tp)); ok, j = fill(B, i, s, e, int(nb), away)
            if not ok: continue
            hold = int(g["hold_min"]) if "hold_min" in g else max(1, int((g["exit_t"] - B["t"][j]) // MIN))
            px, k, kind = C.walk(B, j, s, stop, tgt, hold)
            r = calc.exit_r("hyperliquid", "long" if s > 0 else "short", e, stop, px, kind, C.snap(g["coin"]), S_)
            T.append(dict(t=int(B["t"][j]), coin=g["coin"], side=s, kind=kind, r=float(r), stopf=abs(e - stop) / e))
            busy = int(B["t"][k]) + MIN; dayR[dk] = dayR.get(dk, 0) + r; ent[(sid, g["coin"])] = ent.get((sid, g["coin"]), 0) + 1
            if kind == "stop": stops[sid] = stops.get(sid, 0) + 1; cd = int(B["t"][k]) + 30 * MIN
            done = True; break
    return T

def main():
    t_start = time.time(); S_ = readers.settings(); M = {}
    for c in C.COINS:
        B = C.load(c); M[c] = dict(B=B, trend={k: C.Trend(B, k) for k in ("1h4h", "1d")}, K={5: C.agg(B, 5)})
    t0 = int(min(M[c]["B"]["t"][0] for c in C.COINS)); t1 = int(max(M[c]["B"]["t"][-1] for c in C.COINS)); cut = t0 + (t1 - t0) * 2 / 3
    res = {}
    for name, fn in (("S1 orb-maker", s1), ("S2 trend pullback maker", s2), ("S3 Asia range break-retest", s3)):
        per = {c: fn(M, c) for c in C.COINS}
        for scope, coins in (("BTC", ["BTC"]), ("BTC+ETH+SOL", list(C.COINS))):
            sigs = sorted([dict(g, o=C.COINS.index(g["coin"])) for c in coins for g in per[c]], key=lambda g: (g["t"], g["o"]))
            T = simulate(M, sigs, S_); a = C.st([x for x in T if x["t"] < cut]); b = C.st([x for x in T if x["t"] >= cut])
            ok = bool(a["n"] >= 40 and b["n"] >= 40 and a["avgR"] > 0 and b["avgR"] > 0)
            ex = {k: sum(x["kind"] == k for x in T) for k in ("target", "stop", "time")}
            res[f"{name}|{scope}"] = dict(all=C.st(T), IS=a, OOS=b, passes=ok, exits=ex, signals=len(sigs), per_day=round(len(T) / ((t1 - t0) / C.DAY), 3),
                                          per_coin={c: C.st([x for x in T if x["coin"] == c]) for c in coins},
                                          compound=dict(full=C.compound(T, t0, t1), oos=C.compound([x for x in T if x["t"] >= cut], int(cut), t1)))
            print(name, scope, res[f"{name}|{scope}"]["all"], "IS", a, "OOS", b, "PASS" if ok else "no", ex, flush=True)
    p = os.path.join(HERE, "chartcanon-results.json"); R = json.load(open(p)); R["pro"] = res; R["pro_tested"] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    json.dump(R, open(p, "w"), indent=1, default=str); print("runtime", round(time.time() - t_start), "s")

if __name__ == "__main__": main()
