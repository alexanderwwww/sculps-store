# Fit, check and freeze the level-radar touch model, then backtest the frozen radar signal on the held-out days. PAPER research.
#
# Data (Yahoo chart API, the same URL hlscalp/backtest.py and bot.Basis read): NQ=F 1h for 730 days and 5m for 60 days, cached in
# /home/user/degen-rec/radar/. 1h sessions are approximate (the 09:00 bar straddles the 09:30 open, no opening range) and are used
# only for TRAINING; the 5m sessions are exact. Train = every 1h session before the first 5m day + the first half of the 5m days;
# test = the later half of the 5m days (calibration table and backtest). The main backtest runs the live 1m rule on Yahoo 1m
# candles (the last ~30 days, fetched 7 days at a time), all inside the held-out half.
#
#   python3 radar_fit.py            fit + freeze radar_model.json (only if it does not exist) + report radar_report.txt
#   python3 radar_fit.py --refit    overwrite the frozen model (a NEW freeze: say so in the skill)
import datetime as dt, json, math, os, sys, time, urllib.request
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import radar as RD, systems as S, paper as P

CACHE = os.environ.get("RADAR_CACHE", "/home/user/degen-rec/radar")
MIN = 60_000


def yahoo(iv, rng, live=False):
    """Cached Yahoo NQ=F candles. The fit reads the frozen cache; live=True (the bot's ATR) keeps its own copy, refetched after 6 h."""
    path = os.path.join(CACHE, f"yh_NQ_{iv}{'_live' if live else ''}.json")
    if not os.path.exists(path) or (live and time.time() - os.path.getmtime(path) > 6 * 3600):
        os.makedirs(CACHE, exist_ok=True)
        raw = urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval={iv}&range={rng}", headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
        open(path, "wb").write(raw)
    r = json.load(open(path))["chart"]["result"][0]; q = r["indicators"]["quote"][0]; out = []
    step = {"1h": 3600, "5m": 300, "1m": 60}[iv]; now = time.time()
    for i, t in enumerate(r["timestamp"]):
        if None in (q["open"][i], q["high"][i], q["low"][i], q["close"][i]) or t + step > now: continue
        out.append((t * 1000, q["open"][i], q["high"][i], q["low"][i], q["close"][i]))
    return out


def yahoo_1m_30d():
    """Yahoo serves 1m for the last ~30 days, at most 7 days per request: four period1/period2 windows, merged."""
    path = os.path.join(CACHE, "yh_NQ_1m_30d.json")
    if not os.path.exists(path):
        now = int(time.time()); out = {}
        for k in range(4):
            p2 = now - k * 7 * 86400; p1 = p2 - 7 * 86400
            r = json.load(urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval=1m&period1={p1}&period2={p2}", headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            for i, t in enumerate(r.get("timestamp") or []):
                if None not in (q["open"][i], q["high"][i], q["low"][i], q["close"][i]): out[t] = (t * 1000, q["open"][i], q["high"][i], q["low"][i], q["close"][i])
        json.dump(sorted(out.values()), open(path, "w"))
    return [tuple(x) for x in json.load(open(path))]


def rows_for(sessions, i, eval_every=None):
    """Training/test rows for session i: one per level per evaluation time (every bar close from open+15 min (5m) / 10:00 (1h)
    to close-5 min). y = price touches the level AFTER t and before the close."""
    s = sessions[i]; prev = sessions[s["prev"]] if s["prev"] is not None else None
    atr = RD.atr_of(sessions, i)
    if not prev or not atr: return []
    bm = s["bar_min"]; rth = s["rth"]
    orb = [b for b in rth if b[0] < s["open"] + 15 * MIN] if bm < 60 else []
    L = RD.levels_for(s, prev, s["on"], orb)
    out = []
    first = s["open"] + (15 if bm < 60 else 30) * MIN
    for j, b in enumerate(rth):
        t = b[0] + bm * MIN
        if t < first or t > s["close"] - 5 * MIN: continue
        px = b[4]; fut = rth[j + 1:]
        if not fut: continue
        fh = max(x[2] for x in fut); fl = min(x[3] for x in fut)
        for k, lv in L.items():
            since = s["open"] + 15 * MIN if k in ("ORH", "ORL") else rth[0][0]
            touched = any(x[3] <= lv <= x[2] for x in rth[:j + 1] if x[0] >= since)
            y = (fh >= lv) if lv >= px else (fl <= lv)
            out.append(dict(day=str(s["day"]), t=t, kind=k, f=RD.features(k, lv, px, t, s["open"], s["close"], atr, touched), y=1.0 if y else 0.0,
                            w=bm / 5.0, touched=touched, bucket=RD.bucket(t, s["open"])))
    return out


def fit(rows, lam=1.0, iters=50):
    X = np.array([r["f"] for r in rows]); y = np.array([r["y"] for r in rows]); w = np.array([r["w"] for r in rows])
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        g = X.T @ (w * (p - y)) + lam * np.r_[0, b[1:]]
        H = (X * (w * p * (1 - p))[:, None]).T @ X + lam * np.diag(np.r_[0, np.ones(len(b) - 1)])
        step = np.linalg.solve(H, g); b -= step
        if np.abs(step).max() < 1e-8: break
    return b


def reliability(rows, pred, sel=lambda r: True):
    bins = [[0, 0.0, 0.0] for _ in range(10)]
    for r, p in zip(rows, pred):
        if not sel(r): continue
        k = min(9, int(p * 10)); bins[k][0] += 1; bins[k][1] += p; bins[k][2] += r["y"]
    return [dict(bin=f"{10 * k}-{10 * k + 10}%", n=n, predicted=round(sp / n, 3), actual=round(sy / n, 3)) for k, (n, sp, sy) in enumerate(bins) if n]


def brier(rows, pred): return round(sum((p - r["y"]) ** 2 for r, p in zip(rows, pred)) / max(1, len(rows)), 4)


# ---------------- backtest of the frozen signal on candles ----------------
def backtest(sessions5, idxs, model, bars_of, label):
    """bars_of(i) -> the RTH bars to trade on for session i (5m bars, or 1m bars). Same signal() as live with footprint=False:
    candle colour stands in for delta. Entry next bar open + 0.25; stop/target checked on each later bar (both in one bar ->
    the stop, the worse case); flat at close-5 min at that bar's close - 0.25."""
    trades = []
    for i in idxs:
        s = sessions5[i]; prev = sessions5[s["prev"]] if s["prev"] is not None else None; atr = RD.atr_of(sessions5, i)
        bars = bars_of(i)
        if not prev or not atr or not bars: continue
        bm = (bars[1][0] - bars[0][0]) // MIN if len(bars) > 1 else 1
        orb = [b for b in s["rth"] if b[0] < s["open"] + 15 * MIN]
        L = RD.levels_for(s, prev, s["on"], orb); touched = {}; used = set(); pos = None
        hist = []
        for j, b in enumerate(bars):
            t_end = b[0] + bm * MIN
            if pos:  # manage on this bar
                side = pos["side"]; hit_stop = (b[3] <= pos["stop"]) if side > 0 else (b[2] >= pos["stop"])
                hit_tgt = (b[2] >= pos["level"]) if side > 0 else (b[3] <= pos["level"])
                ex = None
                if hit_stop: ex = (min(pos["stop"], b[1]) if side > 0 else max(pos["stop"], b[1])) - side * S.SLIP, "stop"
                elif hit_tgt: ex = pos["level"] - side * S.SLIP, "target"
                elif t_end >= s["close"] - 5 * MIN: ex = b[4] - side * S.SLIP, "session"
                if ex:
                    pts = side * (ex[0] - pos["entry"]); n = pos["contracts"]
                    trades.append(dict(day=str(s["day"]), kind=pos["kind"], side=side, odds=pos["odds"], kind_exit=ex[1], pts=round(pts, 2),
                                       R=round(pts / pos["risk"], 2), usd_2=RD.money(pts, 2), usd_n=RD.money(pts, n), R_net_plan=pos["R_net"]))
                    pos = None
            for k, lv in L.items():
                since = s["open"] + 15 * MIN if k in ("ORH", "ORL") else s["open"]
                if k not in touched and b[0] >= since and b[3] <= lv <= b[2]: touched[k] = t_end
            hist.append(dict(t0=b[0], o=b[1], h=b[2], l=b[3], c=b[4]))
            if pos or t_end < s["open"] + 15 * MIN or t_end > s["close"] - 30 * MIN or j + 1 >= len(bars): continue
            odds = {k: (lv, model.p(RD.features(k, lv, b[4], t_end, s["open"], s["close"], atr, k in touched))) for k, lv in L.items()}
            sig = RD.signal(hist, odds, {k for k in L if k not in touched}, used, footprint=False)
            if not sig: continue
            nb = bars[j + 1]; side = sig["side"]; entry = nb[1] + side * S.SLIP
            pl = RD.plan(side, entry, sig["stop"], sig["level"])
            used.add(sig["kind"])
            if not pl or pl["R_net"] < RD.MIN_R_NET or not pl["contracts"]: continue
            pos = dict(side=side, entry=entry, stop=sig["stop"], level=sig["level"], kind=sig["kind"], odds=sig["odds"],
                       risk=pl["risk_pts"], R_net=pl["R_net"], contracts=pl["contracts"])
    n = len(trades); w = sum(1 for t in trades if t["pts"] > 0)
    summ = dict(label=label, trades=n, wins=w, win_rate=round(w / n, 3) if n else None, pts=round(sum(t["pts"] for t in trades), 2),
                R=round(sum(t["R"] for t in trades), 2), usd_2mnq=round(sum(t["usd_2"] for t in trades), 2),
                usd_at_size=round(sum(t["usd_n"] for t in trades), 2), exits={k: sum(1 for t in trades if t["kind_exit"] == k) for k in ("target", "stop", "session")},
                days=len({t["day"] for t in trades}))
    return summ, trades


def main():
    h1 = yahoo("1h", "730d"); m5 = yahoo("5m", "60d"); m1 = yahoo_1m_30d()
    s5 = RD.build_sessions(m5, 5); first5 = s5[0]["day"]
    s1h = [x for x in RD.build_sessions(h1, 60)]
    # 1h sessions only before the 5m window (so no day is used twice)
    keep1h = [i for i, x in enumerate(s1h) if x["day"] < first5]
    usable5 = [i for i in range(len(s5)) if s5[i]["prev"] is not None and RD.atr_of(s5, i)]
    half = len(usable5) // 2; tr5, te5 = usable5[:half], usable5[half:]
    train = [r for i in keep1h for r in rows_for(s1h, i)] + [r for i in tr5 for r in rows_for(s5, i)]
    test = [r for i in te5 for r in rows_for(s5, i)]
    w = fit(train)
    model_path = RD.MODEL_PATH
    refit = "--refit" in sys.argv
    meta = dict(features=RD.FEATURE_NAMES, weights=[round(float(x), 6) for x in w],
                frozen_at=time.strftime("%Y-%m-%d %H:%M", time.localtime()) + " " + P.athens(int(time.time() * 1000)).strftime("(%H:%M Athens)"),
                frozen_at_athens=P.athens(int(time.time() * 1000)).strftime("%Y-%m-%d %H:%M Athens"),
                train=dict(sessions_1h_approx=len(keep1h), first_1h=str(s1h[keep1h[0]]["day"]), last_1h=str(s1h[keep1h[-1]]["day"]),
                           sessions_5m=len(tr5), first_5m=str(s5[tr5[0]]["day"]), last_5m=str(s5[tr5[-1]]["day"]), rows=len(train)),
                test=dict(sessions_5m=len(te5), first=str(s5[te5[0]]["day"]), last=str(s5[te5[-1]]["day"]), rows=len(test)),
                source="Yahoo NQ=F chart API 1h (730d) + 5m (60d); RTH 09:30-16:00 NY (13:15 on early closes)")
    if os.path.exists(model_path) and not refit:
        frozen = json.load(open(model_path)); print("model already frozen at", frozen["frozen_at_athens"], "- using it (pass --refit for a new freeze)")
    else:
        json.dump(meta, open(model_path, "w"), indent=1); frozen = meta; print("froze", model_path, meta["frozen_at_athens"])
    model = RD.Model(model_path)
    pt = [model.p(r["f"]) for r in test]; ptr = [model.p(r["f"]) for r in train]
    base = sum(r["y"] for r in train) / len(train)
    rep = dict(model_frozen_at=frozen["frozen_at_athens"], train=frozen["train"], test=frozen["test"],
               brier_test=brier(test, pt), brier_test_baserate=brier(test, [base] * len(test)), base_rate_train=round(base, 3),
               reliability_test_all=reliability(test, pt),
               reliability_test_untouched=reliability(test, pt, lambda r: not r["touched"]),
               reliability_test_first_hour=reliability(test, pt, lambda r: r["bucket"] <= 1),
               reliability_test_after_first_hour=reliability(test, pt, lambda r: r["bucket"] >= 2),
               reliability_train_all=reliability(train, ptr),
               per_level_test={k: dict(n=sum(1 for r in test if r["kind"] == k), predicted=round(sum(p for r, p in zip(test, pt) if r["kind"] == k) / max(1, sum(1 for r in test if r["kind"] == k)), 3),
                                       actual=round(sum(r["y"] for r in test if r["kind"] == k) / max(1, sum(1 for r in test if r["kind"] == k)), 3)) for k in RD.LEVELS})
    # backtests of the frozen signal (candles only)
    s1 = RD.build_sessions(m1, 1); by_day1 = {x["day"]: x["rth"] for x in s1}
    bt5, tr5_trades = backtest(s5, te5, model, lambda i: s5[i]["rth"], "held-out 5m days, 5m candles (swing over 10 x 5m)")
    days1 = [i for i in te5 if s5[i]["day"] in by_day1]
    bt1, tr1_trades = backtest(s5, days1, model, lambda i: by_day1.get(s5[i]["day"]), "held-out days with 1m candles (Yahoo 1m, last ~30 days) = the live rule's own timeframe")
    bt5tr, _ = backtest(s5, tr5, model, lambda i: s5[i]["rth"], "training-half 5m days (in-sample, for contrast)")
    rep["signal_rule"] = RD.rule_text(); rep["backtest"] = [bt5, bt1, bt5tr]; rep["trades_5m"] = tr5_trades; rep["trades_1m"] = tr1_trades
    json.dump(rep, open(os.path.join(HERE, "radar_report.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k not in ("trades_5m", "trades_1m", "reliability_train_all")}, indent=1))


if __name__ == "__main__":
    main()
