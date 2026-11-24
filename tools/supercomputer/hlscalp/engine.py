# hlscalp engine: Hyperliquid scalper on the websocket feed, orders through the API agent wallet. reborn's 7 checks are code below.
#   python3 engine.py                 dry (default): live public feed, PaperBroker, signs NOTHING, sends no order anywhere
#   python3 engine.py --live          real orders. Refuses to start unless: params.json exists (the backtest wrote it because the rule
#                                     survived out-of-sample after fees), .keys.json holds an agent key, and Hyperliquid lists that
#                                     agent as approved for the account.
#   options: --delay 15 (seconds the WHY waits before placing; touch /tmp/hl-stop to cancel) --hours 8 --coins BTC,ETH,SOL
# Every step goes to .claude/skills/trading-why/hlscalp-journal.jsonl.
import argparse, datetime as dt, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rules, calc, strats, readers
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
JOURNAL = os.path.join(ROOT, ".claude", "skills", "trading-why", "hlscalp-journal.jsonl")
TIERS = os.path.join(ROOT, ".claude", "skills", "btc-whales")
MIN = 60_000
LEADERS = ["BTC", "ETH", "SOL"]

def whales_btc_net(max_age=7200):
    """reborn check 5 input: the proven whales' net BTC position in $ (btc-whales/tiers.json, refreshed by tiers.py from public data)."""
    f = os.path.join(TIERS, "tiers.json")
    if not os.path.exists(f) or time.time() - os.path.getmtime(f) > max_age:
        try: subprocess.run([sys.executable, "tiers.py"], cwd=TIERS, capture_output=True, timeout=300)
        except Exception: pass
    if not os.path.exists(f) or time.time() - os.path.getmtime(f) > max_age: return None
    net = 0.0
    for w in json.load(open(f))["whales"]:
        for c, q, v, *_ in w["pos"]:
            if c == "BTC": net += abs(v) if q > 0 else -abs(v)
    return net

def athens(t_ms): return dt.datetime.fromtimestamp(t_ms / 1000, rules.schedule.TZ).strftime("%Y-%m-%d %H:%M:%S")

class Engine:
    def __init__(s, broker, P, reader, coins=LEADERS, hist=None, htf=None, delay=15, why_file="/tmp/hl-why-next.txt", stop_file="/tmp/hl-stop",
                 journal=JOURNAL, whales=whales_btc_net, market="CRYPTO", live=False, out=print, settings=None):
        s.b = broker; s.P = dict(P, family=P.get("family", "bnr")); P = s.P; s.rd = reader; s.S = settings or readers.settings(); s.coins = [c for c in LEADERS if c in coins]; s.delay = delay; s.why_file = why_file; s.stop_file = stop_file
        s.jpath = journal; s.whales = whales; s.market = market; s.live = live; s.out = out
        s.m1 = {c: list((hist or {}).get(c, [])) for c in s.coins}
        s.seed = {c: (htf or {}).get(c, ([], [])) for c in s.coins}  # (lower, higher) trend bars from candleSnapshot
        s.bbo = {}; s.state = "idle"; s.trade = None; s.cands = {}; s.seen = {}; s.halted = False; s.now = 0; s.retries = 0
        s.spans = {"1h4h": (60, 240), "4h1d": (240, 1440)}[P.get("trend", "1h4h")]

    # ---------------- journal / why ----------------
    def j(s, ev, **kw):
        row = dict(t=s.now, athens=athens(s.now) if s.now else None, event=ev, live=s.live, **kw)
        os.makedirs(os.path.dirname(s.jpath), exist_ok=True)
        with open(s.jpath, "a") as f: f.write(json.dumps(row, default=str) + "\n")
        s.out(f"{row['athens']} {ev} " + json.dumps(kw, default=str)[:300])
        return row

    # ---------------- data ----------------
    def trend(s, c):
        out = []
        for k, span in enumerate(s.spans):
            live = rules.agg(s.m1[c], span)
            first = live[0][0] if live else float("inf")
            out.append([b for b in s.seed[c][k] if b[0] < first] + live)
        return rules.Trend(out[0], out[1], s.spans)

    # ---------------- the seven checks ----------------
    def checks(s, c, sg, t):
        w = rules.window(t, s.market); tr = s.trend(c)
        net = s.whales() if s.whales else None
        ck = {}
        ck["0 schedule"] = (w["on"], w["name"])
        ck["1 trend"] = (tr.ok(t, sg["side"]), tr.detail(t, sg["side"]))
        ck["2 setup"] = (True, f"{strats.tag(s.P)}: level {sg['edge']:.6g} (bar/range {sg['lo']:.6g}-{sg['hi']:.6g}) held")
        ck["3 not late"] = (not sg["late"], f"entry {sg['e']:.6g} vs edge {sg['edge']:.6g}, target {sg['tgt']:.6g}")
        ck["4 leader"] = (c in LEADERS, f"{c} is a leader; BTC > ETH > SOL on the same candle")
        if net is None: ck["5 whales"] = (False, "whale data unavailable (fail closed)")
        else: ck["5 whales"] = (not ((sg["side"] == "long" and net <= -100e6) or (sg["side"] == "short" and net >= 100e6)), f"proven whales BTC net {net / 1e6:+.0f}M")
        return ck, w

    # ---------------- events ----------------
    def run(s, feed, until_ms=None):
        for ev in feed:
            s.on(ev)
            if until_ms and s.now >= until_ms: break
            if s.halted and s.state == "idle": break
        s.flush(force=True)

    def on(s, ev):
        kind = ev[0]
        if kind == "bar":
            _, c, bar = ev; bar = tuple(bar)
            if c not in s.m1: return
            if s.m1[c] and bar[0] <= s.m1[c][-1][0]: return
            s.m1[c].append(bar); s.m1[c] = s.m1[c][-3000:]
            s.now = max(s.now, bar[0] + MIN)
            if hasattr(s.b, "on_bar"): s.b.on_bar(c, bar)
            s.manage(c, bar)
            s.seen.setdefault(bar[0] + MIN, set()).add(c)
            if (bar[0] + MIN) % (s.P["tf"] * MIN) == 0: s.scan(c, bar[0] + MIN)
            s.flush()
        elif kind == "bbo":
            _, c, bid, ask, t = ev; s.bbo[c] = (bid, ask); s.now = max(s.now, t); s.manage(c, None); s.flush()
        elif kind == "tick":
            s.now = max(s.now, ev[2]); s.manage(None, None); s.flush()

    def scan(s, c, t):
        k = s.m1[c] if s.P["tf"] == 1 else rules.agg(s.m1[c], s.P["tf"])
        if not k or k[-1][0] + s.P["tf"] * MIN != t: return
        if s.P["family"] == "bnr":
            sg, why = rules.scan_last(k, s.P)
            if sg: sg.update(wait_min=s.P["alo_secs"] / 60, away=s.P["alo_away"], hold_min=s.P["max_hold_min"])
        else:  # same generator as the backtest, on the recent bars; only a signal on THIS candle counts
            sg = next((x for x in strats.FAMILIES[s.P["family"]](rules.Bars(k[-600:]), s.P, dict(anchor="utc")) if x["t"] == t), None)
        if sg: s.cands.setdefault(t, []).append((c, sg))

    def flush(s, force=False):
        """Decide a candle's candidates once every coin has reported that minute (or time moved on): leaders first (check 4)."""
        for t in sorted(list(s.cands)):
            if not force and s.seen.get(t, set()) < set(s.coins) and s.now < t + 10_000: continue
            cs = sorted(s.cands.pop(t), key=lambda x: LEADERS.index(x[0]))
            for i, (c, sg) in enumerate(cs):
                ck, w = s.checks(c, sg, t)
                if i > 0 and cs[0][1]["side"] == sg["side"]: ck["4 leader"] = (False, f"{cs[0][0]} is in the same move: trade the leader")
                s.consider(c, sg, ck, w, t)
        for t in [t for t in s.seen if t < s.now - 600_000]: s.seen.pop(t, None)

    def consider(s, c, sg, ck, w, t):
        bad = [k for k, (ok, _) in ck.items() if not ok]
        base = dict(coin=c, side=sg["side"], e=sg["e"], stop=sg["stop"], tgt=sg["tgt"], checks={k: v[1] for k, v in ck.items()})
        if s.halted: s.j("skip", reason="engine halted", **base); return
        if bad: s.j("skip", reason="failed " + ", ".join(bad), **base); return
        if s.state != "idle": s.j("skip", reason=f"one trade at a time ({s.state})", **base); return
        if os.path.exists(s.stop_file): s.j("stopped", reason=f"{s.stop_file} exists", **base); return
        if s.live and s.b.open_orders(c): s.j("skip", reason="old orders still open on this coin", **base); return
        try: snap = s.rd.snapshot(c)  # the account, its fee tier and the coin's specs, read NOW
        except Exception as ex: s.j("skip", reason=f"failed 6 size: cannot read the account live ({ex})", **base); return
        eq = snap["equity"]
        pl = calc.plan("hyperliquid", sg["side"], sg["e"], sg["stop"], sg["tgt"], snap, s.S, size_factor=w["size"])
        ck["6 size"] = (pl["ok"], pl["reason"] if not pl["ok"] else f"{pl['size']} {c} = ${pl['notional']:.2f} at {pl['leverage']:g}x, risk ${pl['risk_usd']:.2f} of ${eq:.2f} ({w['name']} x{w['size']}), fees maker {snap['maker']:.4%} taker {snap['taker']:.4%}")
        if not pl["ok"]: s.j("skip", reason="failed 6 size: " + pl["reason"], **base); return
        ck["7 TP/SL"] = (True, "on the order (normalTpsl), read back after the fill")
        lines = [f"{sg['side'].upper()} {c} @ {sg['e']:.6g}  stop {sg['stop']:.6g}  target {sg['tgt']:.6g}  risk ${pl['risk_usd']:.2f}  fees ${pl['fees_target']:.3f}  net {pl['net_r_target']:+.2f}R",
                 *[f"{k}: yes, {v[1]}" for k, v in ck.items()], f"places in {s.delay} s unless {s.stop_file} exists"]
        with open(s.why_file, "w") as f: f.write("\n".join(lines) + "\n")
        s.trade = dict(coin=c, side=sg["side"], e=sg["e"], stop=sg["stop"], tgt=sg["tgt"], plan=pl, snap=snap, at=s.now + s.delay * 1000, signal_t=t,
                       checks=base["checks"], wait_min=sg["wait_min"], away=sg["away"], hold_min=sg["hold_min"], limit=s.P["family"] == "vwap_limit")
        s.state = "why"; s.retries = 0
        s.j("why", why=lines, plan=pl, **base)

    # ---------------- the order life cycle ----------------
    def px_now(s, c, side):
        T = s.trade
        if T and T.get("limit"): return T["e"]  # a resting bid/ask AT the level (vwap_limit), not at the touch
        bb = s.bbo.get(c)
        if bb: return bb[0] if side == "long" else bb[1]  # ALO at the best bid (long) / best ask (short)
        return s.m1[c][-1][4]

    def manage(s, c, bar):
        T = s.trade
        if not T: return
        if s.state == "why" and s.now >= T["at"]:
            if os.path.exists(s.stop_file): s.j("stopped", coin=T["coin"], reason=f"{s.stop_file} appeared during the WHY wait, not placed"); s.idle(); return
            if not rules.window(s.now, s.market)["on"]: s.j("skip", coin=T["coin"], reason="window closed during the WHY wait"); s.idle(); return
            s.place()
        elif s.state == "resting":
            c = T["coin"]; mid = None
            if c in s.bbo: mid = sum(s.bbo[c]) / 2
            elif s.m1[c]: mid = s.m1[c][-1][4]
            aw = T["away"]
            away = aw is not None and mid is not None and ((mid > T["px"] * (1 + aw)) if T["side"] == "long" else (mid < T["px"] * (1 - aw)))
            st = s.b.status(T["oid"])
            if st["state"] == "filled": s.opened(st["filled"]); return
            if away or s.now >= T["deadline"]:
                s.b.cancel(c, T["oid"]); st = s.b.status(T["oid"])
                pos, _ = s.b.position(c)
                filled = max(st["filled"], abs(pos))
                if filled <= 0: s.j("missed", coin=c, reason=f"price ran {aw:.2%} away" if away else f"not filled in {T['wait_min']:g} min", oid=T["oid"]); s.idle(); return
                s.opened(filled)
        elif s.state == "open" and (bar is not None and c == T["coin"] or c is None):
            s.watch_open(bar)

    def place(s):
        T = s.trade; c = T["coin"]
        try: snap = s.rd.snapshot(c)  # read again right before the order: nothing placed on a stale read
        except Exception as ex: s.j("skip", coin=c, reason=f"cannot read the account live ({ex})"); s.idle(); return
        d = snap["sz_decimals"]; px = rules.px_round(s.px_now(c, T["side"]), d)
        pl = calc.plan("hyperliquid", T["side"], px, T["stop"], T["tgt"], snap, s.S, size_factor=rules.window(s.now, s.market)["size"])
        if not pl["ok"]: s.j("skip", coin=c, reason="at the live price: " + pl["reason"]); s.idle(); return
        T["snap"] = snap; lev = int(pl["leverage"])
        ok, r = s.b.set_leverage(c, lev)
        if not ok: s.j("rejected", coin=c, reason=f"leverage {lev}x refused: {r}"); s.idle(); return
        tp = rules.px_round(T["tgt"], d); sl = rules.px_round(T["stop"], d)
        res = s.b.bracket(c, T["side"], pl["size"], px, tp, sl)
        if not res["ok"]:
            s.retries += 1
            s.j("reject", coin=c, error=res["error"], attempt=s.retries, px=px)
            if s.retries >= 3: s.j("rejected", coin=c, reason="3 post-only rejects, not chasing with a market order"); s.idle()
            return  # next event re-posts at the fresh best bid/ask
        T.update(px=px, sz=pl["size"], tp=tp, sl=sl, oid=res["oid"], deadline=s.now + int(T["wait_min"] * MIN), plan=pl)
        s.state = "resting"; s.j("placed", coin=c, side=T["side"], px=px, sz=pl["size"], tp=tp, sl=sl, lev=lev, oid=res["oid"])

    def opened(s, filled):
        T = s.trade; c = T["coin"]; pos, entry = s.b.position(c)
        T.update(filled=abs(pos) or filled, entry=entry or T["px"], filled_at=s.now)
        s.j("filled" if abs(T["filled"]) >= T["sz"] - 1e-12 else "partial", coin=c, filled=T["filled"], of=T["sz"], entry=T["entry"], position=pos)
        # reborn check 7, on the exchange: TP and SL must exist and cover the whole position
        pr = s.b.protections(c, T["side"], T["entry"])
        cover = lambda L: sum(o["sz"] for o in L) >= T["filled"] * 0.999
        if not (pr["tp"] and pr["sl"] and cover(pr["tp"]) and cover(pr["sl"])):
            s.j("protect", coin=c, reason="TP/SL missing or short after the fill, placing them again", seen=pr)
            s.b.place_protection(c, T["side"], T["filled"], T["tp"], T["sl"]); pr = s.b.protections(c, T["side"], T["entry"])
            if not (pr["tp"] and pr["sl"] and cover(pr["tp"]) and cover(pr["sl"])):
                s.b.close(c); s.b.cleanup(c); s.halted = True
                s.j("flattened", coin=c, reason="no TP/SL on the exchange after two tries: closed at market and halted"); s.idle(); return
        s.j("protected", coin=c, tp=[o["px"] for o in pr["tp"]], sl=[o["px"] for o in pr["sl"]])
        ok, r = s.b.tp_alo(c, T["side"], T["filled"], T["tp"])  # maker take-profit beside the trigger TP
        s.j("tp_maker", coin=c, ok=ok, detail=str(r)[:120]); s.state = "open"

    def watch_open(s, bar):
        T = s.trade; c = T["coin"]; pos, _ = s.b.position(c)
        if abs(pos) < 1e-12:
            last = bar or (s.m1[c][-1] if s.m1[c] else None)
            kind = "target" if last and ((last[2] >= T["tp"]) if T["side"] == "long" else (last[3] <= T["tp"])) else "stop"
            px = T["tp"] if kind == "target" else T["sl"]
            r = calc.exit_r("hyperliquid", T["side"], T["entry"], T["stop"], px, kind, T["snap"], s.S)
            real = None
            if s.live:  # the exchange's own numbers: closed P&L and fees of the fills since the entry
                try:
                    f = s.b.fills_since(c, T["filled_at"] - MIN)
                    real = dict(pnl=round(sum(float(x["closedPnl"]) for x in f), 4), fees=round(sum(float(x["fee"]) for x in f), 4), fills=len(f))
                except Exception as ex: real = dict(error=str(ex))
            s.b.cleanup(c); s.j("exit", coin=c, kind=kind, px=px, R=round(r, 3), usd=round(r * T["plan"]["risk_usd"] * T["filled"] / T["sz"], 4), exchange=real); s.idle(); return
        if s.now - T["filled_at"] >= T["hold_min"] * MIN:
            s.b.close(c); s.b.cleanup(c); last = s.m1[c][-1][4]
            r = calc.exit_r("hyperliquid", T["side"], T["entry"], T["stop"], last, "time", T["snap"], s.S)
            s.j("exit", coin=c, kind="time", px=last, R=round(r, 3)); s.idle()

    def idle(s): s.state = "idle"; s.trade = None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--live", action="store_true"); ap.add_argument("--delay", type=int, default=15)
    ap.add_argument("--hours", type=float, default=8); ap.add_argument("--coins", default="BTC,ETH,SOL"); ap.add_argument("--params", default=os.path.join(HERE, "params.json"))
    a = ap.parse_args(); coins = a.coins.split(",")
    import broker as B, feed as F, keys as K
    if a.live:
        if not os.path.exists(a.params): sys.exit("NOT LIVE: no params.json. The backtest found no rule that stays positive out-of-sample after fees (see backtest-report.txt).")
        try: k = K.load()
        except ValueError as e: sys.exit(f"NOT LIVE: {e}")
        br = B.LiveBroker(k)
        if not br.agent_approved(): sys.exit(f"NOT LIVE: Hyperliquid does not list agent {k['agent_address']} as approved for {k['account_address']}")
        P = dict(rules.DEFAULT, **json.load(open(a.params))); rd = readers.HyperliquidReader(k["account_address"])
        ok_setups = readers.settings()["hyperliquid"]["allowed_setups"]
        if P.get("family", "bnr") not in ok_setups: sys.exit(f"NOT LIVE: the surviving rule is {P.get('rule', P.get('family'))}; settings.json hyperliquid.allowed_setups is {ok_setups} (reborn check 2). Alex adds it there if he wants it.")
    else:
        P = dict(rules.DEFAULT, **json.load(open(a.params))) if os.path.exists(a.params) else dict(rules.DEFAULT)
        rd = readers.HyperliquidReader(K.MAIN); pub = B.PublicAccount(K.MAIN)
        br = B.PaperBroker(equity=rd.snapshot("BTC")["equity"], meta={c: pub.meta(c) for c in coins})
    spans = {"1h4h": ("1h", "4h"), "4h1d": ("4h", "1d")}[P.get("trend", "1h4h")]
    hist = {c: F.history(c) for c in coins}; htf = {c: (F.history_tf(c, spans[0], 40), F.history_tf(c, spans[1], 60)) for c in coins}
    e = Engine(br, P, rd, coins, hist, htf, delay=a.delay, live=a.live)
    e.now = int(time.time() * 1000)
    e.j("start", mode="LIVE" if a.live else "dry (paper, signs nothing)", params=P, equity=br.equity())
    fd = F.WsFeed(coins)
    try: e.run(fd, until_ms=int((time.time() + a.hours * 3600) * 1000))
    finally: fd.stop(); e.j("stop")

if __name__ == "__main__": main()
