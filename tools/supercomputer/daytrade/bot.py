# daytrade: PAPER day-trading of Nasdaq with order-flow footprint candles (Alex, 27 Nov 2026).
#
# Order flow: Hyperliquid's public websocket "trades" for xyz:XYZ100 (the Nasdaq-100 perp on the xyz builder dex), the same coin
# name x/crthl.py and chartread read with candleSnapshot. Each print has side ("B" = taker bought, "A" = taker sold), px, sz.
# From it: 1m and 5m footprint candles (volume per price split buy/sell, delta, session cumulative delta, imbalances, stacks).
# Seven frozen systems (systems.py, FROZEN_AT) each paper-trade their own book in MNQ points 1:1 (XYZ100 ~ NQ; the basis to
# Yahoo's NQ=F is measured and shown, not assumed). Fills: entry = next print after the signal + 0.25, stop = 1 tick worse,
# target = traded through. $ for 1 and 2 MNQ after $1.80/contract round trip.
#
# PAPER ONLY. This file imports no exchange client that can sign or send an order. Optional mirror (--tv): one system's entry
# at a time placed as 1 MNQZ2026 on Alex's TradingView PAPER account through the cursor (tvpaper.py), halted by
# /tmp/daytrade-tv-halt; it never touches a row that is not exactly the one it placed.
#
#   python3 -u bot.py                 live (log /tmp/daytrade.log via nohup, status /tmp/daytrade-status.json)
#   python3 -u bot.py --tv            live + the TradingView paper mirror
#   python3 bot.py --replay FILE      run recorded prints (jsonl of [t, px, sz, side, tid]) through the same engine, print trades
# Stop: touch /tmp/daytrade-off and kill it (up.sh then leaves it down).
import gzip, json, os, queue, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import footprint as F, systems as S, paper as P

COIN = "xyz:XYZ100"
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
JOURNAL = os.environ.get("DAYTRADE_JOURNAL", os.path.join(REPO, ".claude/skills/trading-why/daytrade-journal.jsonl"))
STATUS = os.environ.get("DAYTRADE_STATUS", "/tmp/daytrade-status.json")
STATE = os.environ.get("DAYTRADE_STATE", "/tmp/daytrade-state.json")
REC_DIR = os.environ.get("DAYTRADE_REC", "/home/user/degen-rec")


def log(*a): print(time.strftime("%H:%M:%S", time.localtime()), P.ahm(int(time.time() * 1000)) + " Athens |", *a, flush=True)


class Engine:
    """Prints in -> footprint candles -> frozen systems -> paper books -> journal rows. No clock of its own: time is the prints'
    time (or tick(now)), so a replay and the live feed run exactly the same code."""

    def __init__(s, journal=None, on_event=None):
        s.fb = F.Builder((1, 5)); s.books = {n: P.Book(n) for n in S.SYSTEMS}; s.sess = None; s.ctx = None
        s.journal = journal or (lambda row: None); s.on_event = on_event or (lambda ev: None); s.last_px = None; s.last_t = None
        s.prev1 = []; s.prints = 0; s.signals = 0; s.opened = None; s.summed = None

    # -- session handling --
    def _session(s, t, live=True):
        se = P.session_for(t)
        if not se: return
        if s.sess is None or s.sess.day != se.day:
            if s.sess is not None and s.opened == s.sess.day and s.summed != s.sess.day: s.day_summary()
            s.sess = se; s.ctx = S.Context(se.open); s.books = {n: P.Book(n) for n in S.SYSTEMS}
        if t >= se.open and s.opened != se.day:
            s.opened = se.day
            if live: s.journal(dict(event="session", **se.info(), frozen_at=S.FROZEN_AT, systems=list(S.SYSTEMS)))
        if t >= se.close and s.opened == se.day and s.summed != se.day and live: s.day_summary()

    def day_summary(s):
        s.summed = s.sess.day
        tot = {k: round(sum(b.stats()[k] for b in s.books.values()), 2) for k in ("trades", "wins", "pts", "usd_1mnq", "usd_2mnq", "R")}
        s.journal(dict(event="day", date=str(s.sess.day), per_system={n: {k: v for k, v in b.stats().items() if k != "open"} for n, b in s.books.items()}, total=tot))

    def _emit(s, ev):
        if ev.get("event") in ("entry", "exit", "skip"): s.journal(ev)
        s.on_event(ev)

    # -- candles --
    def _bar1(s, b, live):
        if s.ctx is None or s.sess is None: s.prev1.append(b); return
        c = s.ctx.judge(b, s.prev1)
        if live and s.sess and s.sess.entry_from <= b.t0 and b.t1 <= s.sess.entry_to and b.t0 >= s.sess.open:
            for name, fn in S.SYSTEMS.items():
                try: sig = fn(b, c)
                except Exception as e: s._emit(dict(event="error", system=name, why=f"{type(e).__name__}: {e}")); continue
                if sig:
                    s.signals += 1
                    r = s.books[name].signal(sig, b, b.t1)
                    if r: s._emit(dict(system=name, **r))
        s.ctx.add(b, c); s.prev1.append(b)
        if len(s.prev1) > 600: del s.prev1[:200]

    def process(s, t, px, sz, side, live=True):
        s.prints += 1; s._session(t, live)
        for b in s.fb.add(t, px, sz, side):
            if b.tf == 1: s._bar1(b, live)
        s.last_px, s.last_t = px, t
        if not live: return
        for bk in s.books.values():
            if s.sess and t >= s.sess.flat and (bk.pos or bk.pending):
                for ev in bk.flat(t, px, f"session flat at {P.athens(s.sess.flat).strftime('%H:%M')} Athens (US close {P.athens(s.sess.close).strftime('%H:%M')})"): s._emit(ev)
                continue
            for ev in bk.on_print(t, px): s._emit(ev)

    def tick(s, now, live=True):
        for b in s.fb.tick(now):
            if b.tf == 1: s._bar1(b, live)

    def status(s):
        st = {n: b.stats() for n, b in s.books.items()}
        tot = {k: round(sum(v[k] for v in st.values()), 2) for k in ("trades", "wins", "losses", "pts", "usd_1mnq", "usd_2mnq", "R")}
        last1 = [b.summary() for b in s.fb.closed[1][-5:]]; last5 = [b.summary() for b in s.fb.closed[5][-2:]]
        cur = s.fb.cur[1]
        return dict(session=s.sess.info() if s.sess else None, systems=st, total=tot, prints=s.prints, signals=s.signals,
                    candles_1m=len(s.fb.closed[1]), candles_5m=len(s.fb.closed[5]), last_1m=last1, last_5m=last5,
                    forming_1m=cur.summary() if cur else None, last_px=s.last_px,
                    levels=s.ctx and dict(session_high=s.ctx.SH, session_low=s.ctx.SL, session_cvd=round(s.ctx.cvd, 3)))

    def dump(s): return dict(day=str(s.sess.day) if s.sess else None, books={n: b.dump() for n, b in s.books.items()})

    def restore(s, d):
        if s.sess and d.get("day") == str(s.sess.day) and P.session_for(int(time.time() * 1000)) and s.last_t and s.last_t >= s.sess.open:
            s.books = {n: P.Book.load(b) for n, b in d["books"].items() if n in S.SYSTEMS}
            for n in S.SYSTEMS: s.books.setdefault(n, P.Book(n))
            return True
        return False


# ---------------- live plumbing ----------------
class Feed:
    """Hyperliquid public websocket trades for one coin (SDK WebsocketManager, subscription {"type": "trades", "coin": ...} as in
    hyperliquid/websocket_manager.py + utils/types.py). Reconnects itself after 90 s of silence. Dedupes by tid."""

    def __init__(s, coin):
        s.coin = coin; s.q = queue.Queue(); s.ws = None; s.alive = time.time(); s.seen = set(); s.order = []; s.reconnects = 0
        s.connect()

    def connect(s):
        from hyperliquid.websocket_manager import WebsocketManager
        from hyperliquid.utils.constants import MAINNET_API_URL
        if s.ws:
            try: s.ws.stop()
            except Exception: pass
        s.ws = WebsocketManager(MAINNET_API_URL); s.ws.start()
        s.ws.subscribe({"type": "trades", "coin": s.coin}, s._on); s.alive = time.time()

    def _on(s, m):
        s.alive = time.time()
        for x in sorted(m.get("data", []), key=lambda x: x["time"]):
            tid = x.get("tid")
            if tid in s.seen: continue
            s.seen.add(tid); s.order.append(tid)
            if len(s.order) > 20000: [s.seen.discard(i) for i in s.order[:10000]]; del s.order[:10000]
            s.q.put((int(x["time"]), float(x["px"]), float(x["sz"]), x["side"], tid))

    def get(s, timeout=1.0):
        try: return s.q.get(timeout=timeout)
        except queue.Empty:
            if time.time() - s.alive > 90:
                s.reconnects += 1; log(f"feed silent {time.time() - s.alive:.0f} s: reconnecting ({s.reconnects})"); s.connect()
            return None


class Basis:
    """XYZ100 vs CME NQ (Yahoo NQ=F 1m, can lag): basis = NQ close - XYZ100 close on the SAME minute. Every 5 min."""

    def __init__(s, eng): s.eng = eng; s.v = None; threading.Thread(target=s.run, daemon=True).start()

    def run(s):
        while True:
            try:
                y = json.load(urllib.request.urlopen(urllib.request.Request("https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval=1m&range=1d", headers={"User-Agent": "Mozilla/5.0"}), timeout=20))
                r = y["chart"]["result"][0]; ts = r["timestamp"]; cl = r["indicators"]["quote"][0]["close"]
                bars = {b.t0: b for b in list(s.eng.fb.closed[1])[-400:]}; best = None
                for t, c in zip(reversed(ts), reversed(cl)):
                    if c and t * 1000 in bars: best = (t, c, bars[t * 1000].c); break
                if best: s.v = dict(nq=best[1], xyz100=best[2], basis=round(best[1] - best[2], 2), minute_athens=P.ahm(best[0] * 1000)[:5], age_min=round((time.time() - best[0]) / 60, 1), source="Yahoo NQ=F 1m vs our XYZ100 1m close, same minute")
                else: s.v = dict(note="no common minute yet (Yahoo NQ=F lags or CME closed)", nq_last=next((c for c in reversed(cl) if c), None))
            except Exception as e: s.v = dict(error=str(e)[:120])
            time.sleep(300)


class TVBridge:
    """The TradingView PAPER mirror: one system's trade at a time, 1 MNQZ2026, its own thread so the feed never waits."""

    def __init__(s, journal):
        import tvpaper
        s.tvp = tvpaper; s.journal = journal; s.q = queue.Queue(); s.owner = None; s.mine = None; s.state = "idle"; s.last = None
        threading.Thread(target=s.run, daemon=True).start()

    def halted(s): return os.path.exists(s.tvp.HALT)

    def on_event(s, ev):
        if ev.get("event") == "entry" and s.owner is None and not s.halted():
            s.owner = ev["system"]; s.q.put(("place", ev))
        elif ev.get("event") == "exit" and ev.get("system") == s.owner:
            s.q.put(("close", ev))

    def run(s):
        while True:
            kind, ev = s.q.get()
            try:
                with s.tvp.TV(log=lambda m: log("TV", m)) as tv:
                    if kind == "place":
                        s.state = "placing"; side = ev["side"]; R = ev["R_pts"]
                        r = tv.place(side, 1, round(S.TARGET_R * R, 2), R)
                        if r.get("ok"):
                            s.mine = dict(side="long" if side > 0 else "short", qty=1, avg=r["avg"])
                            s.journal(dict(event="tv_entry", system=ev["system"], tv_fill=r["avg"], tv_tp=r["tp"], tv_sl=r["sl"], tv_quote=r["tv_px"],
                                           hl_fill=ev["entry"], fill_gap_pts=round(r["avg"] - ev["entry"], 2), note="TradingView chart is 10 min delayed (no real-time CME on the plan)"))
                            s.state = "open"
                        else:
                            s.journal(dict(event="tv_error", system=ev["system"], why=r.get("why"), row=r.get("row"))); s.owner = None; s.state = "halted"
                    elif kind == "close":
                        r = tv.close_ours(s.mine); row = None
                        s.journal(dict(event="tv_exit", system=ev["system"], result=r, hl_exit=ev["exit"], hl_kind=ev["exit_kind"]))
                        s.owner = None; s.mine = None; s.state = "idle" if r.get("ok") else "halted"
            except Exception as e:
                s.journal(dict(event="tv_error", system=ev.get("system"), why=f"{type(e).__name__}: {e}"[:300]))
                if kind == "place": s.owner = None
                s.state = "error: " + str(e)[:120]
            s.last = time.time()

    def status(s): return dict(state=s.state, owner=s.owner, mine=s.mine, halted=open(s.tvp.HALT).read()[:300] if s.halted() else None)


def rec_path(t): return os.path.join(REC_DIR, time.strftime("xyz100-trades-%Y%m%d.jsonl", time.gmtime(t / 1000)))


def warm(eng):
    """After a restart: rebuild today's candles from the prints recorded since the session's New York date began (no signals)."""
    n = 0; now = int(time.time() * 1000)
    for p in sorted({rec_path(now - 86_400_000), rec_path(now)}):
        if not os.path.exists(p): continue
        for line in open(p):
            try: t, px, sz, side, _ = json.loads(line)
            except Exception: continue
            if now - t < 12 * 3600_000: eng.process(t, px, sz, side, live=False); n += 1
    return n


def live(tv=False):
    os.makedirs(os.path.dirname(JOURNAL), exist_ok=True); os.makedirs(REC_DIR, exist_ok=True)
    jf = open(JOURNAL, "a")
    def journal(row):
        row = dict(at=P.athens(int(time.time() * 1000)).strftime("%Y-%m-%d %H:%M:%S"), **row)
        jf.write(json.dumps(row, separators=(",", ":")) + "\n"); jf.flush()
        if row.get("event") in ("entry", "exit", "skip", "session", "day") or row["event"].startswith("tv_"):
            log(row["event"], row.get("system", ""), {k: row.get(k) for k in ("side", "entry", "stop", "target", "exit", "exit_kind", "pts", "usd_1", "usd_2", "R", "why", "why_in", "why_out", "tv_fill", "hl_fill") if row.get(k) is not None})
    bridge = [None]
    eng = Engine(journal, on_event=lambda ev: bridge[0] and bridge[0].on_event(ev))
    n = warm(eng); log(f"warm: {n} recorded prints -> {len(eng.fb.closed[1])} 1m candles")
    try:
        if eng.restore(json.load(open(STATE))): log("books restored from", STATE)
    except Exception: pass
    if tv: bridge[0] = TVBridge(journal); log("TradingView paper mirror on", "(HALTED: " + open("/tmp/daytrade-tv-halt").read()[:160] + ")" if os.path.exists("/tmp/daytrade-tv-halt") else "")
    feed = Feed(COIN); basis = Basis(eng); log(f"live: {COIN} trades websocket, systems {list(S.SYSTEMS)} frozen {S.FROZEN_AT}")
    rf = None; rfp = None; last_status = 0; last_state = ""
    while True:
        if os.path.exists("/tmp/daytrade-off"): log("off by request"); break
        x = feed.get(1.0); now = int(time.time() * 1000)
        if x:
            t, px, sz, side, tid = x
            p = rec_path(t)
            if p != rfp: rf and rf.close(); rf = open(p, "a"); rfp = p
            rf.write(json.dumps([t, px, sz, side, tid]) + "\n")
            eng.process(t, px, sz, side)
        else: eng.tick(now)
        if time.time() - last_status >= 2:
            last_status = time.time(); rf and rf.flush()
            st = dict(updated_athens=P.athens(now).strftime("%Y-%m-%d %H:%M:%S"), paper_only=True, coin=COIN, frozen_at=S.FROZEN_AT,
                      rules=dict(target_R=S.TARGET_R, stop_pts=[S.MIN_STOP, S.MAX_STOP], time_exit_min=S.TIME_EXIT_MIN, slip_pts=S.SLIP,
                                 commission_rt=S.COMMISSION_RT, day_stop_usd_per_system=S.DAY_STOP_USD, max_contracts=S.MAX_CONTRACTS),
                      feed=dict(last_print_age_s=round(time.time() - feed.alive, 1), reconnects=feed.reconnects),
                      basis_nq_minus_xyz100=basis.v, tradingview=bridge[0].status() if bridge[0] else "off", **eng.status())
            tmp = STATUS + ".tmp"; json.dump(st, open(tmp, "w"), indent=1, default=str); os.replace(tmp, STATUS)
            d = json.dumps(eng.dump(), default=str)
            if d != last_state: open(STATE + ".tmp", "w").write(d); os.replace(STATE + ".tmp", STATE); last_state = d


def replay(path):
    rows = []
    eng = Engine(rows.append)
    op = gzip.open if path.endswith(".gz") else open
    for line in op(path, "rt"):
        t, px, sz, side, *_ = json.loads(line)
        eng.process(t, px, sz, side)
    if eng.sess and eng.opened == eng.sess.day and eng.summed != eng.sess.day: eng.day_summary()
    for r in rows:
        if r["event"] in ("exit", "day"): print(json.dumps({k: v for k, v in r.items() if k != "bar"})[:600])
    print(json.dumps(eng.status()["total"]), f"candles 1m {len(eng.fb.closed[1])}")
    return eng, rows


if __name__ == "__main__":
    if "--replay" in sys.argv: replay(sys.argv[sys.argv.index("--replay") + 1])
    else: live(tv="--tv" in sys.argv)
