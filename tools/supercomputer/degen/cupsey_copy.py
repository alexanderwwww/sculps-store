# CUPSEY COPY: a PAPER copy of the pump.fun trader Cupsey, in its own book (Alex's "second wallet"). PAPER ONLY: this file
# never signs, never sends a transaction, never opens a browser tab. It only reads the public chain stream and, read-only,
# the copied wallet's token balance (getTokenAccountsByOwner) after a blind spell.
#
# Alex 26 Nov 2026: "copy Cupsey, paper, 1 SOL a trade, 9 s late, his sell plus 9 s, real cost".
#   wallet: kolscan.io/leaderboard names 2fg5QD1eD7rzNNCsvnhmXFm5hqNgwTTG8p7kQ6f3rx6f "Cupsey" (x.com/Cupseyy), the only address
#   credited to him (uwuu.ai/trader/2fg5..: "Cupsey's tracked wallet"). Bubblemaps (9 Nov 2026) says ~30 side wallets, unnamed.
#   Read the skill note first: .claude/skills/scalp/cupsey.md
#
# Rules of the book (each a number below, none hidden):
#   - his FIRST buy of a coin opens one 1 SOL paper buy at the first print >= his buy + 9 s (his adds while we hold are counted,
#     not copied: 1 SOL per trade). Filled at that print x our own impact (1 SOL into the coin's recent depth, as tourney/sim.py).
#   - his first sell of that coin closes it at the first print >= his sell + 9 s (/ impact). No print within 60 s: the last print.
#   - cost on top of the fills: bonding curve 6% round trip (GMGN 1%/side + pump.fun ~1.25%/side + priority/tip, scalp/SKILL.md);
#     PumpSwap by cap (research/deep table): < 2,000 SOL 5.6%, < 10,000 SOL 4.7%, else 3.0%. Gross capped at +300%.
#   - he never sells within 24 h: closed at the last print, why "timeout" (Nov: his 1 SOL buys were often never sold).
#   - restarts: open/pending positions live in STATE and are resumed. Any spell where the stream could have missed his sell
#     (process down, socket dropped) marks the open positions blind; each is then checked against his real token balance on
#     chain. Balance 0 = he sold while we were blind: closed at the first print >= now + 9 s, "blind": true. Unknown balance: kept
#     open, rechecked every 60 s. Blind closes are on the board but counted apart.
#
#   python3 -u cupsey_copy.py --show                       live (up.sh job "cupsey"), toasts on Alex's tab
#   python3 cupsey_copy.py --replay F.jsonl.gz [F2 ...] [--wallets W1,W2] [--journal J] [--state S] [--status ST] [--gap-at T0:T1]
#        same book on a recording (event time = recorded time; no toasts). --gap-at drops the tape between two unix times to
#        test a blind spell (the balance check is answered from the tape itself).
import asyncio, collections, datetime as dt, json, math, os, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stream as ST

A = sys.argv[1:]
def arg(k, d=None): return A[A.index(k) + 1] if k in A and A.index(k) + 1 < len(A) else d
CUPSEY = ["2fg5QD1eD7rzNNCsvnhmXFm5hqNgwTTG8p7kQ6f3rx6f"]  # kolscan "Cupsey"; checked on chain 26 Nov (see the skill note)
WALLETS = set((arg("--wallets") or ",".join(CUPSEY)).split(","))
SIZE = float(arg("--size", 1.0)); LAG = float(arg("--lag", 9.0))
MIN_BUY = 0.01; NOFILL = 60.0; MAX_HOLD = 24 * 3600.0; CAP = 3.0
REC = "/home/user/degen-rec"
JOURNAL = arg("--journal", f"{REC}/cupsey-paper.jsonl")
STATE = arg("--state", f"{REC}/cupsey-paper-state.json")
STATUS = arg("--status", "/tmp/cupsey-status.json")
if "--replay" in A or WALLETS != set(CUPSEY):  # a replay or a test on other wallets never writes the live book (inspector 26 Nov:
    # the default paths were the live journal/state/board, so a test run would have mixed into Cupsey's book)
    if os.path.abspath(JOURNAL) == f"{REC}/cupsey-paper.jsonl": JOURNAL = "/tmp/cupsey-replay.jsonl"
    if os.path.abspath(STATE) == f"{REC}/cupsey-paper-state.json": STATE = "/tmp/cupsey-replay-state.json"
    if os.path.abspath(STATUS) == "/tmp/cupsey-status.json": STATUS = "/tmp/cupsey-replay-status.json"
REPLAY = "--replay" in A
SHOW = "--show" in A and not REPLAY
# Inspector 26 Nov 05:00: the 150 s "live" test on three OTHER wallets (--wallets, scratchpad journal) popped "CUPSEY COPY" toasts on
# Alex's screen, and Book.toast never read SHOW (a live run without --show toasted too). Fake toasts mislead Alex, so a toast needs
# ALL of: the live() loop is running (TOASTS_ON, set only there), --show, no --replay, the real Cupsey wallet only, the real journal.
LIVE_JOURNAL = f"{REC}/cupsey-paper.jsonl"; LIVE_STATE = f"{REC}/cupsey-paper-state.json"
TOASTS_ON = False
def may_toast():
    return TOASTS_ON and SHOW and not REPLAY and WALLETS == set(CUPSEY) and os.path.abspath(JOURNAL) == LIVE_JOURNAL
try:
    from zoneinfo import ZoneInfo; ATH = ZoneInfo("Europe/Athens")
except Exception: ATH = None
def athens(t): return dt.datetime.fromtimestamp(t, ATH).strftime("%Y-%m-%d %H:%M:%S") if ATH else time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))
def log(m): print(time.strftime("%H:%M:%S"), m, file=sys.stderr, flush=True)

def cost_rt(amm, mc_sol):
    if not amm: return 0.06
    return 0.056 if mc_sol < 2000 else 0.047 if mc_sol < 10000 else 0.03

class Coin:  # the recent prints of one coin: price for the fills, depth for our own impact
    __slots__ = ("px", "t", "amm", "mc", "imp", "last")
    def __init__(s): s.px = s.t = 0.0; s.amm = False; s.mc = 0.0; s.imp = collections.deque(maxlen=50); s.last = 0.0
    def see(s, o):
        if s.px > 0 and o["sol"] >= 0.02 and o["px"] > 0: s.imp.append(abs(math.log(o["px"] / s.px)) / o["sol"])
        s.px, s.t, s.amm, s.mc, s.last = o["px"], o["t"], o["src"] == "amm", o["mc_sol"], o["t"]
    def slip(s):  # sim.py / tourney.Coin.slip: exp(k * SIZE / 2), k = median |ln move| per SOL of the last 50 prints
        if not s.imp: return 1.0
        v = sorted(s.imp)[len(s.imp) // 2]; return math.exp(min(v * SIZE / 2, 1.0))

class Book:
    def __init__(s, journal, state, status, now):
        s.jpath, s.spath, s.stpath = journal, state, status
        s.coins = {}; s.pos = {}; s.closed = []; s.n_seen = collections.Counter(); s.lock = threading.RLock()
        s.blind_since = None; s.last_event = now; s.started = now; s.outages = []
        s.clock = ST.SlotClock()  # chain time of each print (the forensic fill fix of engine/tourney, 26 Nov)
        s.load(now)
    # ---------- persistence ----------
    def load(s, now):
        try:
            for l in open(s.jpath):
                try: r = json.loads(l)
                except Exception: continue
                if r.get("ev") == "close": s.closed.append(r)
        except FileNotFoundError: pass
        try: st = json.load(open(s.spath))
        except Exception: st = {}
        s.pos = st.get("pos") or {}
        last = st.get("last_event") or now
        # bug hunt 26 Nov: a copy still waiting for its buy (pending_in) whose fill moment (his buy + 9 s) passed while we were down
        # was filled at the first print after the restart, minutes late. Its price at the real moment was never seen: skipped.
        for m, p in list(s.pos.items()):
            if p.get("state") == "pending_in" and p["his_t"] + LAG < now:
                del s.pos[m]; s.jwrite({"ev": "skip", "mint": m, "why": "fill moment fell in a restart", "his_t": p["his_t"], "at_athens": athens(now)})
        if s.pos:
            # every restart is a spell the stream did not see: his sell may be in it
            for p in s.pos.values(): p["blind"] = True; p["resumed"] = p.get("resumed", 0) + 1; p["recheck"] = 0
            s.outages.append({"from": athens(last), "to": athens(now), "s": round(now - last, 1), "why": "restart"})
            log(f"resumed {len(s.pos)} open/pending position(s) from {s.spath}, blind since {athens(last)} (Athens)")
    def save(s):
        st = {"pos": s.pos, "last_event": s.last_event, "saved_athens": athens(time.time())}
        try:
            with open(s.spath + ".tmp", "w") as f: json.dump(st, f)
            os.replace(s.spath + ".tmp", s.spath)
        except OSError as e: log(f"state: {e}")
    def jwrite(s, r):
        with open(s.jpath, "a") as f: f.write(json.dumps(r) + "\n")
    # ---------- the tape ----------
    def on_trade(s, o, live=False):
        with s.lock:
            m = o["mint"]; c = s.coins.get(m)
            if c is None: c = s.coins[m] = Coin()
            # bug hunt 26 Nov: the copy filled at the first print RECEIVED >= his trade + 9 s, i.e. after someone else's later trade
            # and at the chain state 1-4 s (p90 6 s) before a real order would land (the error engine and tourney fixed on 26 Nov).
            # Now: the price in effect at that moment on the CHAIN clock, the last print at or before it.
            s.clock.see(o["t"], o.get("slot")); tc = s.clock.at(o.get("slot"), o["t"]); prev = c.px if c.px > 0 else None
            c.see(o); s.last_event = o["t"]
            p = s.pos.get(m)
            if p is not None: s.advance(p, c, o["t"], live, tc, prev)
            if o["user"] in WALLETS:
                s.n_seen["buy" if o["buy"] else "sell"] += 1
                p = s.pos.get(m)
                if o["buy"]:
                    if p is None and o["sol"] < MIN_BUY: pass  # live test 26 Nov: 0.000 SOL "buys" (dust/fee events) are not his trades
                    elif p is None:
                        p = s.pos[m] = {"mint": m, "wallet": o["user"], "his_t": o["t"], "his_sol": round(o["sol"], 4), "his_px": o["px"],
                                        "his_mc": round(o["mc_sol"], 2), "adds": 0, "state": "pending_in", "blind": False}
                        log(f"his BUY {m[:8]} {o['sol']:.3f} SOL at mc {o['mc_sol']:.0f} SOL: paper buy at the first print >= +{LAG:g} s")
                        s.save()
                    else: p["adds"] += 1
                elif p is not None and p["state"] in ("pending_in", "open") and "exit_dec" not in p:
                    # a sell inside our 9 s lag does not cancel the copy: the buy was already on its way, it fills and then sells
                    p["exit_dec"] = o["t"]; p["his_sell_px"] = o["px"]; p["why"] = "mirror"
                    s.save()
                if p is not None: s.advance(p, c, o["t"], live)
    def advance(s, p, c, t, live, tc=None, prev=None):
        """tc: the chain time of the print just seen (None: a clock tick, no print); prev: the price before that print."""
        m = p["mint"]; tc = t if tc is None else tc
        eff = lambda due: c.px if tc <= due or prev is None else prev  # the price in effect at `due`
        if p["state"] == "pending_in" and (tc >= p["his_t"] + LAG or t >= p["his_t"] + NOFILL):
            due = p["his_t"] + LAG; t_in = min(t, due) if tc >= due else t
            si = c.slip(); p.update(state="open", t_in=t_in, px_in=eff(due) * si, slip_in=round(si - 1, 4), amm_in=int(c.amm), mc_in=round(c.mc, 2),
                                    cost=cost_rt(c.amm, c.mc), lag_in=round(t_in - p["his_t"], 2))
            s.jwrite({"ev": "open", **{k: p[k] for k in ("mint", "wallet", "his_t", "his_sol", "his_mc", "t_in", "px_in", "slip_in", "amm_in", "mc_in", "cost", "lag_in")},
                      "size_sol": SIZE, "at_athens": athens(t)})
            s.save()
            if live: s.toast(f"COPY BUY {SIZE:g} SOL", "#4da3ff", f"CUPSEY COPY · {m[:6]} · mc {p['mc_in']:.0f} SOL · +{p['lag_in']:.0f} s after him")
            # no return: when his sell came inside our lag and this one print is past both moments, the sell fills on it too (it
            # waited for a later print before, at that print's price)
        if p["state"] == "open" and "exit_dec" in p and tc >= p["exit_dec"] + LAG:
            due = p["exit_dec"] + LAG; s.close(p, c, min(t, due), live, px=eff(due))
    def tick(s, now, live=False):
        """Clock-driven: fills for coins that went quiet, timeouts, balance checks after a blind spell."""
        # bug hunt 26 Nov: the balance read (two HTTP calls, up to 10 s each) ran under the book lock, which the stream thread needs
        # for every print: the socket stalled (pings unanswered -> drop -> mark_blind -> another balance read). Read outside it.
        with s.lock:
            ask = [(m, p["wallet"]) for m, p in s.pos.items() if p.get("blind") and p["state"] == "open" and "exit_dec" not in p
                   and now >= p.get("recheck", 0) and now - p["his_t"] > 20]
            for m, _ in ask: s.pos[m]["recheck"] = now + 60
        got = {m: s.balance(w, m) for m, w in ask}
        with s.lock:
            for m, p in list(s.pos.items()):
                c = s.coins.get(m)
                if p["state"] == "pending_in" and now >= p["his_t"] + NOFILL:
                    if c is None or c.px <= 0 or p.get("blind"):  # no price, or the fill moment fell in a blind spell / restart
                        del s.pos[m]; s.jwrite({"ev": "skip", "mint": m, "why": "no print to fill on", "his_t": p["his_t"], "at_athens": athens(now)}); s.save(); continue
                    s.advance(p, c, now, live); continue
                if p["state"] == "open":
                    if "exit_dec" in p and now >= p["exit_dec"] + NOFILL and c is not None and c.px > 0: s.close(p, c, now, live, stale=True); continue
                    if "exit_dec" not in p and now - p["t_in"] >= MAX_HOLD:
                        p["exit_dec"] = now - LAG; p["why"] = "timeout"
                        if c is not None and c.px > 0: s.close(p, c, now, live, stale=True)
                        continue
                # processed commitment + 20 s of age: a buy that is seconds old must not read as "balance 0" (not yet finalized)
                if m in got and p.get("blind") and "exit_dec" not in p:
                    bal = got[m]
                    if bal is None: continue  # unknown: keep it open and blind, ask again in 60 s
                    if bal <= 0:
                        p["exit_dec"] = now; p["why"] = "blind"; log(f"blind close {m[:8]}: his balance is 0, he sold while we could not see")
                    else: p["blind"] = False; log(f"{m[:8]}: he still holds it after the blind spell, copy stays open")
                    s.save()
            if len(s.coins) > 5000:  # forget quiet coins we do not hold
                for m in [m for m, c in s.coins.items() if now - c.last > 1800 and m not in s.pos]: del s.coins[m]
    def close(s, p, c, t, live, stale=False, px=None):
        so = c.slip(); px_out = (px or c.px) / so; g = min(px_out / p["px_in"] - 1, CAP); net = g - p["cost"]
        r = {"ev": "close", "mint": p["mint"], "wallet": p["wallet"], "his_t": p["his_t"], "t_in": p["t_in"], "t_out": t, "hold_s": round(t - p["t_in"], 1), "his_sell_t": p.get("exit_dec"),
             "px_in": p["px_in"], "px_out": px_out, "slip_out": round(so - 1, 4), "gross": round(g, 4), "cost": p["cost"], "net": round(net, 4),
             "pnl_sol": round(net * SIZE, 4), "size_sol": SIZE, "why": p.get("why", "end"), "blind": p.get("why") == "blind" or bool(p.get("blind")),
             "stale_fill": stale, "his_adds": p["adds"], "his_sol": p["his_sol"], "his_mc": p["his_mc"], "mc_in": p["mc_in"], "amm_in": p["amm_in"],
             "resumed": p.get("resumed", 0), "at_athens": athens(t)}
        s.jwrite(r); s.closed.append(r); del s.pos[p["mint"]]; s.save()
        log(f"CLOSE {p['mint'][:8]} {r['why']} net {net * 100:+.1f}% = {r['pnl_sol']:+.4f} SOL (book {sum(x['pnl_sol'] for x in s.closed):+.3f})")
        if live:
            tot = sum(x["pnl_sol"] for x in s.closed); u = r["pnl_sol"]; sg = "+" if u >= 0 else "−"
            s.toast(f"{sg}{abs(u):.4f} SOL", "#5fd35f" if u >= 0 else "#ff4d5e",
                    f"CUPSEY COPY · {'PAID' if u >= 0 else 'STOPPED'} · {p['mint'][:6]}{' · blind' if r['blind'] else ''} · book {tot:+.2f} SOL")
    # ---------- blind spells ----------
    def mark_blind(s, t0, t1, why):
        with s.lock:
            s.outages.append({"from": athens(t0), "to": athens(t1), "s": round(t1 - t0, 1), "why": why}); s.outages = s.outages[-50:]
            for m, p in list(s.pos.items()):
                if p["state"] == "open" and "exit_dec" not in p: p["blind"] = True; p["recheck"] = 0
                # bug hunt 26 Nov: a buy whose fill moment fell inside the spell was filled at the first print after it
                elif p["state"] == "pending_in" and p["his_t"] + LAG <= t1:
                    del s.pos[m]; s.jwrite({"ev": "skip", "mint": m, "why": f"fill moment fell in a blind spell ({why})", "his_t": p["his_t"], "at_athens": athens(t1)})
            s.save()
    def balance(s, wallet, mint):  # read-only, his token balance of one mint (None = could not read)
        for url in dict.fromkeys((ST.RPC_HTTP, "https://api.mainnet-beta.solana.com")):
            try:
                r = ST.http_json(url, {"jsonrpc": "2.0", "id": 1, "method": "getTokenAccountsByOwner", "params": [wallet, {"mint": mint}, {"encoding": "jsonParsed", "commitment": "processed"}]}, timeout=10)
                if "result" not in r: continue
                return sum(float(a["account"]["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0) for a in r["result"]["value"])
            except Exception: continue
        return None
    # ---------- out ----------
    def toast(s, t, col, sub):
        if not may_toast(): log(f"(no toast, not the live Cupsey book) {t} | {sub}"); return
        def go():
            try:
                sys.path.insert(0, os.path.dirname(HERE)); import toast; r = toast.toast(t, col, sub)
                if isinstance(r, str) and r.startswith("toast failed"): log(r)
            except Exception as e: log(f"toast: {e}")
        threading.Thread(target=go, daemon=True).start()
    def status(s, feed):
        with s.lock: return s._status(feed)  # bug hunt 26 Nov: it iterated s.pos while the stream thread added and closed copies
    def _status(s, feed):
        R = s.closed; n = len(R); sight = [r for r in R if not r.get("blind")]
        def part(X):
            k = len(X); w = sum(1 for r in X if r["net"] > 0)
            return {"trades": k, "win_pct": round(100 * w / k, 1) if k else None, "net_sol": round(sum(r["pnl_sol"] for r in X), 4),
                    "mean_net_pct": round(100 * sum(r["net"] for r in X) / k, 2) if k else None,
                    "net_sol_wo_best3": round(sum(r["pnl_sol"] for r in sorted(X, key=lambda r: r["pnl_sol"])[:-3]), 4) if k > 3 else None}
        st = {"book": "CUPSEY COPY (second wallet, PAPER: no orders)", "at_athens": athens(time.time()), "wallets": sorted(WALLETS),
              "size_sol": SIZE, "lag_s": LAG, "cost": "curve 6% rt; PumpSwap 5.6/4.7/3.0% by cap; + own impact", "all": part(R), "seen_by_stream": part(sight),
              "blind_closes": sum(1 for r in R if r.get("blind")), "open": [{k: p.get(k) for k in ("mint", "state", "his_t", "t_in", "px_in", "blind", "adds")} for p in s.pos.values()],
              "his_trades_seen": dict(s.n_seen), "feed": feed, "outages": s.outages[-20:], "last_event_athens": athens(s.last_event)}
        try:
            with open(s.stpath + ".tmp", "w") as f: json.dump(st, f, indent=1)
            os.replace(s.stpath + ".tmp", s.stpath)
        except OSError: pass
        return st

def replay(files):
    gap = [float(x) for x in arg("--gap-at").split(":")] if arg("--gap-at") else None
    t_from = float(arg("--from", 0)); t_until = float(arg("--until", 1e18))  # restart test: stop at --until, resume a later run --from
    B = None; held = collections.defaultdict(float); in_gap = False; tlast = None
    t = None
    def bal(wallet, mint): return max(held[(wallet, mint)], 0.0)  # the tape answers the balance check
    for fn in files:
        for x in ST.read_rec(fn):  # files in time order; tourney feeds carry other line kinds (unpack -> None)
            if not x or x[0] != "trade": continue
            k, o = x
            t = o["t"]
            if B is None and t >= t_from:
                B = Book(JOURNAL, STATE, STATUS, t); B.balance = bal
            if t >= t_until: break
            if o["user"] in WALLETS: held[(o["user"], o["mint"])] += o["tok"] if o["buy"] else -o["tok"]
            if t < t_from: continue  # the process was down: the book does not see it (his holdings still move)
            if gap and gap[0] <= t < gap[1]:
                in_gap = True; continue  # the book does not see this part of the tape (his holdings still move)
            if in_gap:
                in_gap = False; B.mark_blind(gap[0], t, "test gap")
            if tlast is None or t - tlast >= 1.0: B.tick(t); tlast = t
            B.on_trade(o)
        if t is not None and t >= t_until: break
    if B is None: print("no trades"); return
    if t_until > 1e17: B.tick(B.last_event + NOFILL + 1)  # end of tape: fill what is due (not on a simulated crash)
    else: B.save()
    print(json.dumps(B.status({"mode": "replay", "files": [os.path.basename(f) for f in files]}), indent=1))

def live():
    global TOASTS_ON
    if WALLETS != set(CUPSEY) or os.path.abspath(JOURNAL) != LIVE_JOURNAL or os.path.abspath(STATE) != LIVE_STATE:
        log(f"test run (wallets {sorted(WALLETS)}, journal {JOURNAL}): no toasts")
    else: TOASTS_ON = True
    B = Book(JOURNAL, STATE, STATUS, time.time())
    feed = {"node": ST.RPC_NAME, "reconnects": 0}
    log(f"CUPSEY COPY live, PAPER, wallets {sorted(WALLETS)}, {SIZE:g} SOL, lag {LAG:g} s, node {ST.RPC_NAME}, journal {JOURNAL}")
    cs = ST.ChainStream(lambda k, o: B.on_trade(o, live=True) if k == "trade" else None, log)
    def clock():
        st = {"rc": 0, "quiet": None}
        def step(now):
            # a dropped socket or 20 s of silence: his sell may be in that spell
            if cs.n["reconnects"] != st["rc"]:
                st["rc"] = cs.n["reconnects"]; B.mark_blind(B.last_event, now, "stream dropped")
            if now - B.last_event > 20 and st["quiet"] is None: st["quiet"] = B.last_event
            elif st["quiet"] is not None and now - B.last_event < 5: B.mark_blind(st["quiet"], now, "stream silent"); st["quiet"] = None
            B.tick(now, live=True)
            if int(now) % 10 == 0:
                feed.update(node=ST.RPC_NAME, reconnects=cs.n["reconnects"], trades=cs.n["trade"], amm=cs.n["amm"]); B.status(feed)
        while True:
            time.sleep(1)
            try: step(time.time())
            except Exception as e: log(f"clock error: {e}")  # bug hunt 26 Nov: one exception ended this thread for good (no fills
            # for quiet coins, no timeouts, no blind marks, a frozen board) while the stream kept running
    threading.Thread(target=clock, daemon=True).start()
    asyncio.run(cs.run())

if __name__ == "__main__":
    if REPLAY:
        files = []
        for x in A[A.index("--replay") + 1:]:
            if x.startswith("--"): break
            files.append(x)
        replay(files)
        sys.exit(0)
    else: live()
