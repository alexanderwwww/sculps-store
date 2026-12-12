# TOURNEY · the forward paper tournament (Alex 25 Nov 2026, 02:32 Athens: "Trade the next 1000 memes on pump.fun starting 02:32,
# paper. Try 10 different systems on each one of them.")
#
# Every pump.fun launch from START (00:32:00 UTC = 02:32 Athens) is enrolled until 1,000 coins. Ten systems watch every one of them
# side by side, one trade per coin per system, 0.1 SOL each, entry at the first chain price 9 s after the signal, exit at the first
# price 9 s after the exit decision, 7% round trip on every trade (the live journal's measured cost). Every coin is followed to its
# end: rug (price under 10% of its peak), stall (no trade for 15 min) or the 3 h cap; an open trade at the end sells at the last price.
#
# Two processes, so a restart never loses the result:
#   tourney.py --record   writes the chain (creates, every trade of an enrolled coin, graduations, Grok plays, heartbeats with the
#                         feed counters) to DATA/tourney-feed.jsonl, plain JSON lines flushed every second. Feed: Helius
#                         logsSubscribe on the pump program (key in /root/.helius_key, never printed), metered at Helius's own
#                         2 credits per 0.1 MB and capped (settings tourney.helius_credits); PumpSwap trades of graduates come from
#                         the existing node (stream.py: Chainstack file, else the public node). Past the cap, or if Helius fails 3
#                         times in a row, the pump program also moves to that node, and the feed lines say so (coverage).
#   tourney.py            the systems. Re-reads the feed from line 1 on every start (deterministic: the same feed gives the same
#                         trades), then follows it live. Journal rows are written once per (system, coin), so a restart never
#                         double-counts. Leaderboard: /tmp/tourney-status.json every 10 s.
#   The 00:32-to-recorder-start window comes from DATA/tourney-safety.jsonl.gz (stream.py --record, started 00:32:45 UTC).
import asyncio, collections, gzip, json, math, os, re, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import stream as ST
from xs import xscalper
import snipe as SN

A = sys.argv[1:]
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
DATA = os.environ.get("SNIPE_DATA", "/home/user/degen-rec")
FEED = arg("--feed", os.path.join(DATA, "tourney-feed.jsonl"))
SAFETY = os.path.join(DATA, "tourney-safety.jsonl.gz")
JOURNAL = arg("--journal", os.path.join(SN.ROOT, ".claude", "skills", "trading-why", "tourney-journal.jsonl"))
STATUS = arg("--status-file", "/tmp/tourney-status.json")
START = float(arg("--start", 1795566720))  # 2026-11-25 00:32:00 UTC = 02:32 Athens
N_COINS = int(arg("--coins", 1000))
MIN_AGE = float(arg("--min-age", 60))
ONLY = set(x for x in arg("--only", "").split(",") if x)
DUMPGATE = "--dumpgate" in A  # research/dumpgate-25nov.md: adds smart_pb_dev (smart_pb that skips dev-sold-out / serial-dev coins); off by default
SIZE, COST, LAG_IN, LAG_OUT = float(arg("--size", 0.1)), float(arg("--cost", 0.07)), 9.0, 9.0  # Alex 25 Nov 12:30: every trade 0.5 SOL
CAP_S, STALL_S, RUG_FRAC = 3 * 3600, 900, 0.10
OUTAGE_S = 60  # no feed line at all (the recorder writes a heartbeat every 10 s) for this long = our outage, not the market's
def log(m): print(time.strftime("%H:%M:%S"), m, flush=True)

# ============================================================== the recorder
def non_sol_pools(pools):
    """Round 7: M lines written before the quote fix may name a pool quoted in another token (NIO MAN, 432vV3..). Each pool of the
    feed is read once on the recorder's start (the configured node, then the public one) -> [(pool, mint)] not quoted in SOL."""
    import base64; out = []; P = list(pools.items())
    for i in range(0, len(P), 100):
        for url in list(dict.fromkeys((ST.RPC_HTTP, "https://api.mainnet-beta.solana.com"))) * 3:
            try:
                V = ST.http_json(url, {"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts", "params": [[p for p, _ in P[i:i + 100]], {"encoding": "base64", "dataSlice": {"offset": 43, "length": 64}}]})["result"]["value"]
                for (p, m), v in zip(P[i:i + 100], V):
                    if not v: continue
                    b = base64.b64decode(v["data"][0])
                    if ST.b58(b[32:64]) != ST.WSOL or ST.b58(b[0:32]) != m: out.append((p, m))
                break
            except Exception as e: err = e; time.sleep(2)
        else: log(f"pool check: {min(100, len(P) - i)} pools unread ({SN.clean(err)[:60]}): they stay on")
    return out
def record():
    S = json.load(open(os.path.join(HERE, "settings.json"))).get("tourney", {})
    cap = float(S.get("helius_credits", 300000))
    meter = SN.Meter(1e12, os.path.join(DATA, "helius-credits.json"))
    f = open(FEED, "a", buffering=1)
    enrolled, t_rec, seen_play0 = set(), time.time(), set()
    pools0, mayhem0, bad0 = {}, set(), set()
    try:
        for l in open(FEED):
            try: a = json.loads(l)
            except ValueError: continue
            if a[0] == "C": enrolled.add(a[2])
            elif a[0] == "P": seen_play0.add(a[2])
            elif a[0] == "M": pools0[a[3]] = a[2]
            elif a[0] == "X": bad0.add(a[2])
            elif a[0] == "T" and a[12]: mayhem0.add(a[2])
    except OSError: pass
    # inspector 25 Nov: "the first 15 min: every trade" and the safety backfill were meant for the very first start (coins born
    # before the recorder). They ran after EVERY restart (about hourly): 24,686 of tourney2-feed's 157k trade lines (5 of 34 MB)
    # were coins never enrolled, and the tournament ignores them. Only a fresh feed (nothing enrolled yet) gets them now.
    fresh = not enrolled
    st = {"node": ST.RPC_NAME, "helius_bytes": 0, "helius_credits": 0.0, "pump_on": "helius", "gaps_s": 0.0, "last_ev": time.time(), "lines": 0, "trades_all": 0}
    try:  # the cap covers the whole test, not one process: carry the credits already spent across restarts
        done_c = done_b = last_c = last_b = 0.0  # each recorder run counted from its own start before this fix: sum each run's last value
        for l in open(FEED):
            if l.startswith('["H"'):
                h = json.loads(l)[2]; c, b = h.get("helius_credits", 0.0), h.get("helius_bytes", 0)
                if c < last_c: done_c += last_c; done_b += last_b
                last_c, last_b = c, b
        st["helius_credits"], st["helius_bytes"] = done_c + last_c, int(done_b + last_b)
    except (OSError, ValueError): pass
    lock = threading.Lock()
    def w(a):
        with lock: f.write(json.dumps(a, separators=(",", ":")) + "\n"); st["lines"] += 1
    def emit(kind, o):
        now = time.time()
        if now - st["last_ev"] > 3: st["gaps_s"] += now - st["last_ev"]
        st["last_ev"] = now
        if kind == "create":
            if o["t"] >= START and len(enrolled) < N_COINS + 150 and o["mint"] not in enrolled:
                enrolled.add(o["mint"]); w(ST.pack("create", o))
        elif kind == "trade":
            st["trades_all"] += 1
            if o["mint"] in enrolled or (fresh and now - t_rec < 900): w(ST.pack("trade", o))  # first 15 min: every trade (coins born before the recorder)
        elif kind == "complete" and o["mint"] in enrolled: w(ST.pack("complete", o))
        elif kind == "migrated" and o["mint"] in enrolled:
            # round 7: a graduate whose pool is not quoted in SOL gets an X line (the tournament drops the coin), never an M line
            if o.get("ok", True): w(["M", round(o["t"], 3), o["mint"], o["pool"]])
            elif o["mint"] not in bad0: bad0.add(o["mint"]); w(["X", round(o["t"], 3), o["mint"], o["pool"], "pool not quoted in SOL"])
    cs = ST.ChainStream(emit, log)  # its on_logs decodes, dedupes signatures, keeps the pool -> mint map
    # inspector 25 Nov (round 6): the pool -> mint map lived only in memory, so every recorder restart (11:18, 11:49, 11:58) cut off
    # the PumpSwap trades of every coin that had already graduated (all 25 graduates' last AMM line sat just before a restart);
    # the pool reads that should have found them again got 403 from the private node. The feed's own M lines rebuild it.
    cs.pool_mint.update({p: ("" if m in bad0 else m) for p, m in pools0.items()}); cs.mayhem |= mayhem0; cs.badq |= bad0
    def check_pools0():
        for p, m in non_sol_pools({p: m for p, m in pools0.items() if m not in bad0}):
            cs.pool_mint[p] = ""; cs.badq.add(m); bad0.add(m); w(["X", round(time.time(), 3), m, p, "pool not quoted in SOL"]); log(f"pool {p[:6]} of {m[:6]}: not quoted in SOL, off")
    threading.Thread(target=check_pools0, daemon=True).start()
    PUBLIC = "wss://api.mainnet-beta.solana.com"
    async def sock(url, progs, name, is_helius):
        fails = 0
        while True:
            if not is_helius and fails >= 3 and url != PUBLIC:
                log(f"feed: {name} gave nothing 3 times (quota?), moving to the public node"); url, name, fails = PUBLIC, name.replace(ST.RPC_NAME, "public"), 0
                st["node"] = "public"
            if is_helius and (st["helius_credits"] >= cap or fails >= 3):
                st["pump_on"] = "node"; log(f"helius off ({'cap' if fails < 3 else '3 failures'}): pump program moves to the {ST.RPC_NAME} node"); return
            got = 0
            try:
                async with __import__("websockets").connect(url, ping_interval=20, ping_timeout=30, max_size=2 ** 24) as ws:
                    for i, p in enumerate(progs):
                        await ws.send(json.dumps({"jsonrpc": "2.0", "id": i + 1, "method": "logsSubscribe", "params": [{"mentions": [p]}, {"commitment": "processed"}]}))
                    log(f"feed: {name} subscribed ({len(progs)} program{'s' if len(progs) > 1 else ''})"); acc = 0
                    while True:
                        raw = await asyncio.wait_for(ws.recv(), 20)
                        if is_helius:
                            acc += len(raw)
                            if acc >= 100000:
                                c = 2 * acc / 100000; st["helius_credits"] += c; st["helius_bytes"] += acc; meter.add(c, bytes_=acc); acc = 0
                                if st["helius_credits"] >= cap: raise RuntimeError("credit cap reached")
                        j = json.loads(raw); p = j.get("params")
                        if not p: continue
                        got += 1; fails = 0; res = p["result"]; cs.on_logs(res["value"], res["context"]["slot"])
            except Exception as e:
                fails = fails + 1 if not got else 0
                log(f"feed: {name} dropped ({SN.clean(e)[:80]})"); await asyncio.sleep(2)
    async def main():
        hk = SN.HKEY
        tasks = [asyncio.create_task(sock(ST.RPC_WSS, [ST.AMM], f"{ST.RPC_NAME} node (PumpSwap)", False))]
        async def pump():
            if hk: await sock(f"wss://mainnet.helius-rpc.com/?api-key={hk}", [ST.PUMP], "Helius (pump)", True)
            st["pump_on"] = "node"
            await sock(ST.RPC_WSS, [ST.PUMP], f"{ST.RPC_NAME} node (pump)", False)
        tasks.append(asyncio.create_task(pump()))
        async def side():
            seen_play = set(seen_play0); last_safety = 0; last_sol = 0
            while True:
                await asyncio.sleep(10)
                if time.time() - last_sol > 600:
                    u = await asyncio.to_thread(ST.sol_usd); last_sol = time.time() if u else time.time() - 570  # failed: again in 30 s
                    if u: w(ST.pack("sol", {"t": time.time(), "usd": u}))
                if cs.pending: threading.Thread(target=cs.resolve_pools, daemon=True).start()
                w(["H", round(time.time(), 3), {k: (round(v, 1) if isinstance(v, float) else v) for k, v in st.items() if k != "last_ev"}, len(enrolled)])
                try:  # Grok's plays on enrolled coins become feed lines, so a replay sees them at the same moment
                    P = json.load(open(SN.GROK_PLAY))
                    for m, L in P.items():
                        if m in enrolled and m not in seen_play and L: seen_play.add(m); w(["P", round(time.time(), 3), m, L[-1].get("cmd")])
                except (OSError, ValueError): pass
                if fresh and time.time() - last_safety > 60 and time.time() - t_rec < 1500:  # coins born 00:32 -> recorder start, from the safety file
                    last_safety = time.time()
                    try:
                        for k, o in ST.read_rec(SAFETY):
                            if k == "create" and o["t"] >= START and o["mint"] not in enrolled and len(enrolled) < N_COINS + 150: enrolled.add(o["mint"])
                    except Exception: pass
        tasks.append(asyncio.create_task(side()))
        await asyncio.gather(*tasks)
    log(f"tourney recorder -> {FEED}: {len(enrolled)} coins already enrolled, Helius cap {cap:,.0f} credits")
    asyncio.run(main())

# ============================================================== the coin and the systems
class Coin:
    def __init__(s, mint, t, creator, idx):
        s.mint, s.born, s.creator, s.idx = mint, t, creator, idx
        s.tr = collections.deque()  # (t, buy, sol, px, user) last 300 s
        s.b1 = []                   # 1m bars [t, o, h, l, c, v]
        s.base = None; s.peak = 0.0; s.peak_t = None; s.px = None; s.last_t = t; s.grad_t = None; s.kol = {}; s.grok_t = None
        s.ended = None; s.n = 0; s.last_eval = 0.0; s.leg_low = None; s.mayhem = False; s.imp = collections.deque()
        s.bal = {}; s.holders = 0; s.hh = collections.deque(); s.hh_floor = 0  # wallets holding > 1 token, and its last 300 s
        s.dev_bought = 0.0; s.dev_prev = 0  # tokens the creator bought; the creator's earlier coins in this run (dump gate)
        s.idle_from = t; s.new_peak = False  # stall clock (shifted past our own feed outages); this trade set a new peak
        s.hold = None  # round 8: stalled with an open trade while our feed was blind since its last trade: held to the next print
    def slip(s, size=None):
        """Our own 0.1 SOL against this coin's measured impact: the average fill moves exp(k * size / 2) against us, k = the median
        impact per SOL of its last 50 trades. On a normal curve coin ~0.1-0.3% a side (inside the 7%); on a thin mayhem coin it is real."""
        if not s.imp: return 1.0
        k = sorted(s.imp)[len(s.imp) // 2]
        return math.exp(min(k * (SIZE if size is None else size) / 2, 1.0))
    def on_trade(s, t, buy, sol, px, user):
        s.new_peak = False
        if px <= 0: return
        if s.px and sol >= 0.02:  # each print is the curve/pool price AFTER that trade: ln(px/prev) / SOL = this coin's own impact per SOL
            s.imp.append(abs(math.log(px / s.px)) / sol)
            if len(s.imp) > 50: s.imp.popleft()
        s.n += 1; s.px = px; s.last_t = t; s.idle_from = max(s.idle_from, t)
        if s.base is None: s.base = px
        if px > s.peak: s.peak, s.peak_t, s.leg_low, s.new_peak = px, t, None, True
        elif s.leg_low is None or px < s.leg_low: s.leg_low = px
        s.tr.append((t, buy, sol, px, user))
        while s.tr and s.tr[0][0] < t - 300: s.tr.popleft()
        k = int(t // 60) * 60
        if s.b1 and s.b1[-1][0] == k: b = s.b1[-1]; b[2] = max(b[2], px); b[3] = min(b[3], px); b[4] = px; b[5] += sol
        else:
            if s.b1:
                last = s.b1[-1]; j = last[0] + 60
                while j < k and len(s.b1) < 400: s.b1.append([j, last[4], last[4], last[4], last[4], 0.0]); j += 60
            s.b1.append([k, s.b1[-1][4] if s.b1 else px, px, px, px, sol]); s.b1[-1][2] = max(s.b1[-1][2], s.b1[-1][1]); s.b1[-1][3] = min(s.b1[-1][3], s.b1[-1][1])
            if len(s.b1) > 240: del s.b1[:len(s.b1) - 240]
            return "bar"  # a 1m bar just closed
    def w(s, t, sec):
        x = [r for r in s.tr if r[0] >= t - sec]
        bs = sum(r[2] for r in x if r[1]); ss = sum(r[2] for r in x if not r[1])
        return {"vol": bs + ss, "buy_sol": bs, "sell_sol": ss, "buys": sum(1 for r in x if r[1]), "sells": sum(1 for r in x if not r[1]),
                "buyers": len({r[4] for r in x if r[1]}), "px0": x[0][3] if x else s.px}
    def hi(s, t, sec): return max([r[3] for r in s.tr if r[0] >= t - sec] or [s.px or 0])
    def on_holder(s, t, buy, tok, user):
        s.last_tok = tok or 0.0  # tokens of the trade just appended to s.tr (final_stretch_rug reads it: top-10 seller's share of supply)
        if user is not None and tok:
            b0 = s.bal.get(user, 0.0); b1 = b0 + (tok if buy else -tok); s.bal[user] = b1; s.holders += (b1 > 1) - (b0 > 1)
        s.hh.append((t, s.holders))
        while len(s.hh) > 1 and s.hh[0][0] < t - 300: s.hh_floor = s.hh.popleft()[1]
    def holders_at(s, t):
        """Holders after the last trade at or before t (the count a human saw on the holder tab then)."""
        h = s.hh_floor
        for tt, v in s.hh:
            if tt > t: break
            h = v
        return h

class Trade:
    """One system's paper trade on one coin: fills at the first chain price >= signal + 9 s / decision + 9 s."""
    def __init__(s, sysname, coin, t_sig, why, exits, tc=None):
        s.sys, s.mint, s.t_sig, s.why, s.ex = sysname, coin.mint, t_sig, why, exits
        s.entry = s.t_in = None; s.exit_dec = None; s.exit_why = None; s.done = None; s.peak = None; s.slip_in = 1.0; s.t_out = 0.0
        s.half_dec = s.half_px = s.half_so = None
        s.prev = (t_sig if tc is None else tc, coin.px) if getattr(coin, "px", None) else None  # (chain time, price) of the last print seen
        s.ladder = SN.Position(coin.mint, {**SN.DEFAULTS, "entry_lag_s": LAG_IN, "exit_lag_s": LAG_OUT, "cost_round_trip": COST, "size_sol": SIZE}, t_sig) if exits.get("ladder") else None
        if s.ladder and s.prev: s.ladder.prev = s.prev  # the price in effect at the signal (bug hunt 26 Nov: the ladder fills like the rest)
    # Forensic review 26 Nov 2026 (1,070 live paper trades of 25-26 Nov, 3,976 slots timed with getBlockTime): the fills were "the
    # first print RECEIVED at or after signal + 9 s". Two errors in that: (1) the feed receives prints a median 1-4 s (p90 5-9 s, up
    # to 12 s) after the chain, so that print was the chain state d s BEFORE a real order sent at the signal lands; (2) on a quiet
    # coin the next print came seconds to minutes later (entry lag p90 16.9 s, p99 141 s; 28 of 1,070 entries over 60 s), and its
    # price (after someone else's trade) was booked. A real order fills at the curve/pool state at signal + 9 s on the wall clock:
    # the last print whose CHAIN time (stream.SlotClock) is at or before that moment. Same for every exit (decision + 9 s) and for
    # the time exits, decided at their deadline instead of at the next print. Frozen systems keep their rules; only the fill is fixed.
    def _due(s, T, t, tc, px):
        """The price in effect at wall time T when a print at chain time tc arrives, or None while T is still ahead of the tape."""
        if tc < T: return None
        if tc == T or s.prev is None: return px
        return s.prev[1]
    def on_price(s, t, px, coin, tc=None):
        if s.done: return
        tc = t if tc is None else tc
        if s.ladder:
            if s.ladder.entry is None and tc >= s.t_sig + LAG_IN: s.slip_in = coin.slip()
            # bug hunt 26 Nov: the forensic fix (fill at the CHAIN moment signal + 9 s) skipped the ladder ("snipe", in tournament 2):
            # it still took the first print RECEIVED after the lag. It gets the chain time now, and fills at the price in effect.
            if s.ladder.on_price(tc, px): s._ladder_done(coin, s.ladder.fills[-1][3] if s.ladder.fills else "?")
            return
        if s.entry is None:
            p = s._due(s.t_sig + LAG_IN, t, tc, px)
            if p is None: s.prev = (tc, px); return
            s.entry, s.t_in, s.peak, s.slip_in = p, s.t_sig + LAG_IN, p, coin.slip()
            # this print is already after the fill: it goes on to the exits below
        # the half sell decided earlier fills at the price in effect at its decision + lag, even when the full exit was decided inside
        # that lag (25 Nov review: 2 of 22 half trades lost their half this way and sold everything at the later, lower price)
        if s.half_dec is not None and s.half_px is None:
            p = s._due(s.half_dec + LAG_OUT, t, tc, px)
            if p is not None: s.half_px, s.half_so = p, coin.slip(SIZE / 2)
        E = s.ex
        if s.exit_dec is None and "hold" in E and "half" not in E and t >= s.t_in + E["hold"]:
            s.exit_dec, s.exit_why = s.t_in + E["hold"], f"time {E['hold']:.0f} s"  # decided at the deadline, not at this later print
        if s.exit_dec is not None:
            p = s._due(s.exit_dec + LAG_OUT, t, tc, px)
            if p is not None: s._fill(p, s.exit_dec + LAG_OUT, coin)
            else: s.prev = (tc, px); s.peak = max(s.peak, px)
            return
        s.peak = max(s.peak, px); s.prev = (tc, px)
        r = px / s.entry - 1
        # Alex 25 Nov 13:00 ("crazy narratives: take 50% when it goes up, leave the other and find the best time to take it"):
        # "half": at +half the first 50% is sold (filled LAG_OUT later); the rest rides a trail (default 25% under its peak),
        # never below the entry, up to "hold".
        if "half" in E:
            if s.half_dec is None and r >= E["half"]: s.half_dec = t
            if s.half_px is not None:
                why = None
                if px <= s.peak * (1 - E.get("trail", 0.25)): why = f"rest: trail {E.get('trail', 0.25):.0%} under the peak"
                elif r <= 0: why = "rest: back to the entry"
                elif "hold" in E and t - s.t_in >= E["hold"]: why = f"rest: time {E['hold']:.0f} s"
                elif "tp2" in E and r >= E["tp2"]: why = f"rest: tp2 +{E['tp2']:.0%}"
                if why: s.exit_dec, s.exit_why = t, why
                return
        why = None
        if "tp" in E and r >= E["tp"]: why = f"tp +{E['tp']:.0%}"
        elif "sl" in E and r <= E["sl"]: why = f"sl {E['sl']:.0%}"
        elif "stop_px" in E and px <= E["stop_px"]: why = "stop at the sweep low"
        elif "target_px" in E and px >= E["target_px"]: why = "target: far side of the range"
        elif "hold" in E and t - s.t_in >= E["hold"]: why = f"time {E['hold']:.0f} s"
        elif E.get("exit_fn") and E["exit_fn"](coin, t): why = E.get("exit_name", "system exit")
        if why: s.exit_dec, s.exit_why = t, why
    def end(s, t, px, why, coin):
        if s.done: return
        if s.ladder:
            if s.ladder.entry is None: s.done = "cancel"; return
            s.ladder.force_exit(t, why)
            s.ladder.pending = [(t, f, w) for _, f, w in s.ladder.pending]; s.ladder.on_price(t, px)
            s._ladder_done(coin, why); return
        if s.entry is None:
            # the order went out at the signal and its fill moment passed with no print after it (the coin went quiet): it filled
            # at the price in effect then. Ended before that moment: never sent.
            if s.prev is None or t < s.t_sig + LAG_IN: s.done = "cancel"; return
            s.entry, s.t_in, s.peak, s.slip_in = s.prev[1], s.t_sig + LAG_IN, s.prev[1], coin.slip()
        E = s.ex
        if s.exit_dec is None and "hold" in E and "half" not in E and t >= s.t_in + E["hold"]:
            # bug hunt 26 Nov: the time exit is decided on a print, so a coin that went silent past the deadline was journaled
            # "stall"/"time cap" with hold_s = 15 min+ (kol_15: 10 min rule, 26 min held). Nothing printed since, so the price is the
            # same: the deadline decided it, it filled LAG_OUT later.
            s.exit_dec, s.exit_why = s.t_in + E["hold"], f"time {E['hold']:.0f} s"
        if s.exit_dec is None: s.exit_why = why
        if s.half_dec is not None and s.half_px is None: s.half_px, s.half_so = px, coin.slip(SIZE / 2)  # a decided half sells at the end too
        # an exit decided earlier and due before this end, with no print since: it filled at its due moment (same price)
        # (not across our own outage: that one fills at the first print after it, round 8)
        held = getattr(coin, "hold", None) is not None
        s._fill(px, min(t, s.exit_dec + LAG_OUT) if s.exit_dec is not None and not held else t, coin)
    def _ladder_done(s, coin, why):
        L = s.ladder; s.t_out = L.fills[-1][0] if L.fills else coin.last_t; so = coin.slip(); e = L.entry * s.slip_in
        # bug hunt 26 Nov: every rung paid the impact of selling the WHOLE size (exp(k x SIZE / 2)); a rung sells f of it, so its own
        # order moves the price exp(k x f x SIZE / 2), as _fill already does for a half
        g = sum(f * (px / coin.slip(f * SIZE) / e - 1) for _, f, px, _ in L.fills)
        s.done = {"gross": round(g, 4), "net": round(g - COST, 4), "pnl_sol": round((g - COST) * SIZE, 5), "hold_s": int(L.fills[-1][0] - L.t_in),
                  "peak": round(L.peak / L.entry - 1, 4), "why_out": why, "slip_in": round(s.slip_in - 1, 4), "slip_out": round(so - 1, 4),
                  "rungs": [w for _, _, _, w in L.fills]}
    def _fill(s, px, t, coin):
        # half sold earlier: the trade is the average of the two halves, each sized SIZE/2 and slipped at its own fill
        s.t_out = t; so = coin.slip(SIZE / 2 if s.half_px is not None else SIZE); g = (px / so) / (s.entry * s.slip_in) - 1
        if s.half_px is not None: g = 0.5 * ((s.half_px / s.half_so) / (s.entry * s.slip_in) - 1) + 0.5 * g
        s.done = {"gross": round(g, 4), "net": round(g - COST, 4), "pnl_sol": round((g - COST) * SIZE, 5), "hold_s": int(t - s.t_in),
                  "peak": round(s.peak / s.entry - 1, 4), "why_out": s.exit_why, "slip_in": round(s.slip_in - 1, 4), "slip_out": round(so - 1, 4)}
        if s.half_px is not None: s.done["half_ret"] = round(s.half_px / s.entry - 1, 4)

def _xs_flip(coin, side):
    if len(coin.b1) < 22: return False
    bars = [{"t": b[0], "o": b[1], "h": b[2], "l": b[3], "c": b[4], "v": b[5]} for b in coin.b1[:-1]]  # closed bars only
    sig = xscalper(bars)["signals"]
    return bool(sig) and sig[-1]["i"] == len(bars) - 1 and sig[-1]["side"] == side

SYSTEMS = {}
def system(name, desc):
    def deco(fn): SYSTEMS[name] = (fn, desc); return fn
    return deco
# each returns (why, exits) when it fires on this coin now, else None. sol_usd from the feed.
@system("cupsey", "first-60 s momentum: <=90 s old, +30% in 60 s, 20+ buyers, buyers >= 60% of SOL, cap <= $20K; TP +30%, SL -20%, out at 45 s")
def s_cupsey(c, t, U, bar):
    # inspector 25 Nov (round 7): caps are px x the mint's REAL supply (2e9 on a mayhem coin, stream.supply); px x 1e9 read them half
    if t - c.born > 90 or c.px * ST.supply(c.mayhem) * U > 20000: return None
    w = c.w(t, 60)
    if w["px0"] and c.px / w["px0"] - 1 >= 0.30 and w["buyers"] >= 20 and w["vol"] and w["buy_sol"] / w["vol"] >= 0.6:
        return f"+{c.px / w['px0'] - 1:.0%} in 60 s, {w['buyers']} buyers", {"tp": 0.30, "sl": -0.20, "hold": 45}
@system("dip", "dip buy (the old scalp rule): up 1.5x+ from launch, 15-30% under the 5-min high, buyers ahead in 60 s; TP +15%, SL -8%, 90 s")
def s_dip(c, t, U, bar):
    if t - c.born < 60 or not c.base or c.px / c.base < 1.5: return None
    h = c.hi(t, 300); dd = c.px / h - 1; w = c.w(t, 60)
    if -0.30 <= dd <= -0.15 and w["buy_sol"] > w["sell_sol"] and w["vol"] >= 2:
        return f"{dd:.0%} from the 5-min high, net buys {w['buy_sol'] - w['sell_sol']:+.1f} SOL", {"tp": 0.15, "sl": -0.08, "hold": 90}
@system("r4", "R4 (winning-wallet study, our best rule): the dip rule + the 5-min high <= 30 s old + 20+ buyers in 60 s; TP +60%, SL -25%, 120 s")
def s_r4(c, t, U, bar):
    if t - c.born < 60 or not c.base or c.px / c.base < 1.5: return None
    R = [r for r in c.tr if r[0] >= t - 300]
    if not R: return None
    top = max(R, key=lambda r: r[3]); dd = c.px / top[3] - 1; w = c.w(t, 60)
    if -0.30 <= dd <= -0.15 and t - top[0] <= 30 and w["buyers"] >= 20 and w["buy_sol"] > w["sell_sol"] and w["vol"] >= 2:
        return f"{dd:.0%} off a {t - top[0]:.0f} s old high, {w['buyers']} buyers", {"tp": 0.60, "sl": -0.25, "hold": 120}
@system("older_dip", "older-coin dip (structures study, 71-74% on 24 Nov): 10+ min old, $20-100K, 20-45% under the 30-min high, 20+ buyers in 60 s; TP +25%, SL -35%, 10 min")
def s_older(c, t, U, bar):
    mc = c.px * ST.supply(c.mayhem) * U
    if t - c.born < 600 or not (20000 <= mc <= 100000): return None
    hi30 = max([b[2] for b in c.b1[-30:]] or [c.px]); dd = c.px / hi30 - 1; w = c.w(t, 60)
    if -0.45 <= dd <= -0.20 and w["buyers"] >= 20:
        return f"{dd:.0%} under the 30-min high, {w['buyers']} buyers", {"tp": 0.25, "sl": -0.35, "hold": 600}
@system("breakout", "volume breakout at the high: 30+ SOL in 60 s, buys >= sells, within 3% of the 5-min high, +10% in 60 s; SL -15%, out at 180 s")
def s_breakout(c, t, U, bar):
    w = c.w(t, 60)
    if w["vol"] >= 30 and w["buys"] >= w["sells"] and c.px >= 0.97 * c.hi(t, 300) and w["px0"] and c.px / w["px0"] - 1 >= 0.10:
        return f"{w['vol']:.0f} SOL in 60 s at the high", {"sl": -0.15, "hold": 180}
@system("second_leg", "second leg: first leg 2x+ from launch, a 15-35% pullback that held, back at the high with 10+ SOL in 60 s; TP +50%, SL -20%, 10 min")
def s_second(c, t, U, bar):
    if not c.base or not c.new_peak or getattr(c, "_pb", None) is None or c._leg1 < 2: return None
    pb = c._pb; w = c.w(t, 60)
    if 0.15 <= pb <= 0.35 and w["vol"] >= 10: return f"leg 1 {c._leg1:.1f}x, pullback {pb:.0%}, new high", {"tp": 0.50, "sl": -0.20, "hold": 600}
@system("kol_cluster", "KOL cluster: 2+ kolscan wallets (kols.json + the top 40 by weekly profit) bought within 15 min; TP +50%, SL -30%, 30 min")
def s_kol(c, t, U, bar):
    k = [w for w, tt in c.kol.items() if t - tt <= 900]
    if len(k) >= 2: return f"{len(k)} KOL wallets in 15 min: {', '.join(KOLN.get(x, x[:5]) for x in k[:4])}", {"tp": 0.50, "sl": -0.30, "hold": 1800}
# Alex 25 Nov 12:40: "follow the smart wallets and do the second leg and go out fast ... out on 10% or 15%, it's all profit".
# The two rules that led tournament 2, same entries, fast exits (stop -10%).
for _tp in (0.10, 0.15):
    def _mk2(tp):
        def f(c, t, U, bar):
            r = s_second(c, t, U, bar)
            return (r[0], {"tp": tp, "sl": -0.10, "hold": 300}) if r else None
        return f
    def _mkk(tp):
        def f(c, t, U, bar):
            r = s_kol(c, t, U, bar)
            return (r[0], {"tp": tp, "sl": -0.10, "hold": 600}) if r else None
        return f
    system(f"second_leg_{int(_tp*100)}", f"second leg, out fast: TP +{int(_tp*100)}%, SL -10%, 5 min")(_mk2(_tp))
    system(f"kol_{int(_tp*100)}", f"smart wallets (2+ KOLs in 15 min), out fast: TP +{int(_tp*100)}%, SL -10%, 10 min")(_mkk(_tp))
# Alex 25 Nov 12:45: "for the loss you don't wait 10% down, 5% down and you are out". Stop -5% on both, fast TP and big TP.
for _tp in (0.15, 0.50):
    def _mk2s(tp):
        def f(c, t, U, bar):
            r = s_second(c, t, U, bar)
            return (r[0], {"tp": tp, "sl": -0.05, "hold": 300 if tp < 0.3 else 600}) if r else None
        return f
    def _mkks(tp):
        def f(c, t, U, bar):
            r = s_kol(c, t, U, bar)
            return (r[0], {"tp": tp, "sl": -0.05, "hold": 600 if tp < 0.3 else 1800}) if r else None
        return f
    system(f"second_leg_{int(_tp*100)}_sl5", f"second leg, TP +{int(_tp*100)}%, stop -5%")(_mk2s(_tp))
    system(f"kol_{int(_tp*100)}_sl5", f"smart wallets, TP +{int(_tp*100)}%, stop -5%")(_mkks(_tp))
def _half(fn):
    def f(c, t, U, bar):
        r = fn(c, t, U, bar)
        return (r[0], {"half": 0.30, "trail": 0.25, "sl": -0.25, "hold": 10800}) if r else None
    return f
system("second_leg_half", "second leg, half out at +30%, the rest trails 25% under its peak (never under the entry), up to 3 h")(_half(s_second))
# PRE-REGISTERED 25 Nov 2026 (scalp skill, "Grok calls on the tape"), frozen as found, judged on 26 Nov+ only. Grok's FIRST "play"
# on the coin (c.grok_t), in at the call + 9 s: TP +15%, SL -25%, out at 30 min. Found on every Grok play ever logged (86 calls,
# 31 coins) replayed on the recorded tape at 9 s / 7%: first call per coin n13, 69% win, +3.9%/trade, but -7%/trade without its best
# 3, and every play event (repeats included) n20 55% win -1.7%. n13 is anecdote: this is the forward test, not proof.
# Before: golden ladder, stop -35%, 3 h (2 trades on 25 Nov, both rugs, -0.50 SOL at 0.5).
@system("grok_play", "PRE-REGISTERED 25 Nov: Grok's first FRESH/HOT/MEME 'play' on the coin; TP +15%, SL -25%, out at 30 min")
def s_grok(c, t, U, bar):
    if c.grok_t is not None and t >= c.grok_t: return "Grok: play", {"tp": 0.15, "sl": -0.25, "hold": 1800}
@system("migration", "migration play: 30 s after the graduation to PumpSwap; TP +60%, SL -25%, 30 min")
def s_migr(c, t, U, bar):
    if c.grad_t is not None and t >= c.grad_t + 30: return "graduated 30 s ago", {"tp": 0.60, "sl": -0.25, "hold": 1800}
@system("xscalper", "X Scalper BUY flip on closed 1m bars (20+ bars); out on the SELL flip, SL -15%, 30 min")
def s_xs(c, t, U, bar):
    if bar and _xs_flip(c, "BUY"): return "X Scalper BUY flip (1m)", {"sl": -0.15, "hold": 1800, "exit_fn": lambda cc, tt: _xs_flip(cc, "SELL"), "exit_name": "X Scalper SELL flip"}
@system("crt", "CRT sweep: the last closed 1m bar swept under the 5-bar range low and closed back inside, range >= 21% (3x cost); target the range high, stop the sweep low, 15 min")
def s_crt(c, t, U, bar):
    if not bar or len(c.b1) < 8: return None
    blk, cur = c.b1[-7:-2], c.b1[-2]
    H, L = max(b[2] for b in blk), min(b[3] for b in blk)
    if L > 0 and H / L - 1 >= 0.21 and cur[3] < L and L < cur[4] < H:
        return f"swept {cur[3] / L - 1:.0%} under the range, closed back inside", {"target_px": H, "stop_px": cur[3], "hold": 900}
@system("snipe", "research-score snipe: 15+ min old, the tape part of snipe.score >= 45 with no failed check; golden ladder, stop -35%, 3 h")
def s_snipe(c, t, U, bar):
    if t - c.born < 900 or t - c.last_eval < 15: return None
    c.last_eval = t
    sc, pts, fails = SN.tape_score(TAPE, c.mint, t, c.born) if c.mint in TAPE.tr else (0, [], ["no tape"])
    if not fails and sc >= 45: return f"tape score {sc}: " + "; ".join(w for _, w in pts[:3]), {"ladder": True}
@system("crowd_dip", "crowd dip (hypotheses 25 Nov, H21): cap >= 100 SOL, 20-45% under the 5-min high, 5-min volume >= half the cap, 10+ new holders in 60 s; TP +15%, no stop, out at 30 min")
def s_crowd_dip(c, t, U, bar):
    mc = c.px * ST.supply(c.mayhem)  # SOL (px is SOL per whole token x the mint's supply)
    if c.mayhem or mc < 100: return None
    dd = c.px / c.hi(t, 300) - 1
    if not -0.45 <= dd <= -0.20: return None
    v = c.w(t, 300)["vol"]; g = c.holders - c.holders_at(t - 60)
    if v >= 0.5 * mc and g >= 10:
        return f"{dd:.0%} under the 5-min high, {v:.0f} SOL in 5 min on a {mc:.0f} SOL cap, +{g} holders in 60 s", {"tp": 0.15, "hold": 1800}
system("crowd_dip_half", "crowd dip, half out at +30%, the rest trails 25% under its peak (never under the entry), stop -25%, up to 3 h")(_half(s_crowd_dip))
# Big-loser study 25 Nov (research/biglosers-25nov.md): crowd_dip's -30%+ losers were mostly coins whose 5-min volume was only
# 0.5-1.4x the cap (11 of 14). Picked on 24 Nov + 25 Nov night (n22, 82%, +0.67 SOL), tested on 25 Nov 08:38-13:04 UTC:
# n28, 79% win, +1.59 SOL at 0.5 SOL / 6% (+1.31 without its best trade); ungated there n55, 67%, -0.08. Neighbours 1.2-1.8x hold.
@system("crowd_dip_safe", "crowd dip with the volume gate (biglosers 25 Nov): crowd_dip, but 5-min volume >= 1.4x the cap; TP +15%, no stop, out at 30 min")
def s_crowd_dip_safe(c, t, U, bar):
    # a GATE on crowd_dip's own first signal (as tested): when that signal fails the volume test the coin is skipped for good,
    # never re-entered later at a weaker moment (firing on the first moment all four conditions hold gave 41 trades, 73%, +0.67 SOL)
    if c.__dict__.get("_cds_dead"): return None
    r = s_crowd_dip(c, t, U, bar)
    if not r: return None
    if c.w(t, 300)["vol"] >= 1.4 * c.px * ST.supply(c.mayhem): return r
    c._cds_dead = True; return None
# PRE-REGISTERED 25 Nov (research/cds, scalp SKILL): crowd_dip_safe's own signal, taken only when it fires 08:00-15:59 Athens,
# plus a -25% stop. Frozen as found; judged on 26 Nov+ only. A first signal outside the window skips the coin for good.
import datetime
from zoneinfo import ZoneInfo as _ZI
_ATH = _ZI("Europe/Athens")
@system("crowd_dip_morning", "PRE-REGISTERED 25 Nov: crowd_dip_safe signal only 08:00-16:00 Athens; TP +15%, stop -25%, out at 30 min")
def s_crowd_dip_morning(c, t, U, bar):
    if c.__dict__.get("_cdm_dead"): return None
    r = s_crowd_dip_safe(c, t, U, bar)
    if not r: return None
    c._cdm_dead = True  # one decision per coin, like crowd_dip_safe
    if 8 <= datetime.datetime.fromtimestamp(t, _ATH).hour < 16: return r[0], {"tp": 0.15, "sl": -0.25, "hold": 1800}
    return None

# Smart-wallet study 25 Nov (research/smartwallets-25nov.md). The list is built from the chain itself (smartwallets.json, 552 wallets,
# trained only on data before 25 Nov 11:39 Athens): wallets whose first buy, followed 9 s late at 6% cost, made money. The rule:
# 2+ of them make their FIRST buy on the coin within 60 s, the coin is >= 120 s old and >= 60 SOL cap at that moment; then wait for
# the first print 10% under the highest print since (inside 180 s) and buy that pullback. TP +15%, stop -50%, 10 min.
# Out of sample (25 Nov 11:39-12:40): 29 trades, 76% win, +8.4% net each at 6%; this file replayed on tournament 2's first feed:
# 25 trades, 68% win, +2.71 SOL at 0.5 SOL. BOTH carry one +5x gap (CFJ2xJ, a 57 SOL buy inside the exit delay); without it -1.8%
# per trade at 6%, +1.2% at 3%. FRAGILE: its neighbours (age 60, pullback 20%, 3 wallets, other lists) lose on the same data, and
# the strict pick on earlier data lost. A forward paper test, nothing more.
try: SMART = set(json.load(open(os.path.join(HERE, "smartwallets.json")))["wallets"])
except (OSError, ValueError, KeyError): SMART = set()
@system("smart_pb", "smart wallets (smartwallets.json): 2+ first buys in 60 s, coin >= 120 s and >= 60 SOL cap, buy the first 10% pullback inside 180 s; TP +15%, SL -50%, 10 min")
def s_smart_pb(c, t, U, bar): return _smart_core(c, "_smart")
def _smart_core(c, key):
    st = c.__dict__.setdefault(key, {"n": 0, "first": {}, "ts": None, "mx": 0.0, "dead": False})
    if st["dead"] or not SMART: return None
    new = c.n - st["n"]; st["n"] = c.n
    rows = list(c.tr)[-new:] if 0 < new <= len(c.tr) else (list(c.tr) if new > 0 else [])  # first call: the whole tape since birth (300 s)
    for tt, buy, sol, px, user in rows:
        if buy and user in SMART and user not in st["first"]: st["first"][user] = tt
        if st["ts"] is None:
            if tt - c.born >= 120 and sum(1 for v in st["first"].values() if tt - 60 <= v <= tt) >= 2:
                if px * ST.supply(c.mayhem) < 60: st["dead"] = True; return None
                st["ts"], st["mx"] = tt, px
        else:
            if tt > st["ts"] + 180: st["dead"] = True; return None
            st["mx"] = max(st["mx"], px)
            if px <= 0.9 * st["mx"]:
                st["dead"] = True
                return f"{sum(1 for v in st['first'].values() if v <= st['ts'])} smart wallets, pullback {px / st['mx'] - 1:.0%} {tt - st['ts']:.0f} s after", {"tp": 0.15, "sl": -0.50, "hold": 600}
    return None

# Dump gate (research/dumpgate-25nov.md, 25 Nov): at the signal, skip the coin when its dev already sold everything they bought, or
# the dev launched an earlier coin in this run. The only entry filter of 14 tested that held on both halves: smart_pb 80% -> 85%
# (24 Nov + 25 Nov night, n27) and 58% -> 65% (25 Nov 08:38-11:47, n43). FRAGILE: without its one +5x trade the late half is -5%.
def dump_flag(c):
    # inspector round 10: token amounts are 2-decimal rounded in the feed and summed as floats, so a dev who sold everything is
    # often left on +0.01 or +1e-9 (260 of 1,983 sold-out devs in tourney2-feed): "<= 0" read them as still holding. Same line as a
    # holder (> 1 token of a 1e9 supply).
    if c.dev_bought > 0 and c.bal.get(c.creator, 0.0) <= 1: return "dev sold out"
    if c.dev_prev >= 1: return "serial dev"
    return None
if DUMPGATE:
    @system("smart_pb_dev", "smart_pb with the dump gate (--dumpgate): skip when the dev sold everything or launched an earlier coin in this run")
    def s_smart_pb_dev(c, t, U, bar):
        r = _smart_core(c, "_smart_dev")  # its own state: sharing smart_pb's would make the second caller see no new rows
        return r if r and not dump_flag(c) else None

# Low-cap pump study 25 Nov (.claude/skills/scalp/SKILL.md, "Low-cap pump start"; research/lp_cap.py + lp_eval.py). Alex: "Take the coin that seems like it's gonna pump, low cap. You take it and
# you're out." The start of a pump as a human meme trader reads it: cap <= $15K, not mayhem, 3+ NEW unique buyers in 30 s, buys >= 65%
# of the 30 s SOL, 60 s volume >= 1.5x the minute before, the price above its high of 30-300 s ago (a fresh high), no dev or top-10
# holder selling in 30 s, dev not sold out; TP +10%, SL -5%, out at 60 s. REJECTED in replay at 9 s / 6% / 0.5 SOL: train (24 Nov +
# 25 Nov to 12:36 UTC) 182 trades 24% win -12.7%/trade; test (25 Nov 12:36-19:44) 67 trades 27% win -8.0%/trade, -2.66 SOL. Of
# 23,296 threshold x exit cells not one was positive on train; still -5% at 0 s lag and 2% cost. Forward paper test only, so the
# idea is seen live beside crowd_dip_safe.
def _lp_state(c):
    st = c.__dict__.setdefault("_lp", {"n": 0, "seen": set(), "first": collections.deque()})
    new = c.n - st["n"]; st["n"] = c.n
    rows = list(c.tr)[-new:] if 0 < new <= len(c.tr) else (list(c.tr) if new > 0 else [])
    for tt, buy, sol, px, user in rows:
        if buy and user not in st["seen"]: st["seen"].add(user); st["first"].append(tt)
    return st
@system("lowcap_pump", "low-cap pump start (scalp SKILL 25 Nov, REJECTED in replay: test 67 trades 27% win -8%/trade): cap <= $15K, 3+ new buyers in 30 s, buys >= 65%, 60 s volume >= 1.5x the minute before, fresh 5-min high, no dev/top-10 selling; TP +10%, SL -5%, out at 60 s")
def s_lowcap_pump(c, t, U, bar):
    st = _lp_state(c)  # every call, so the first-buyer list sees every trade
    if c.mayhem or c.px * ST.supply(c.mayhem) * U > 15000: return None
    w30 = c.w(t, 30)
    if w30["vol"] < 0.3 or w30["buyers"] < 3 or w30["buy_sol"] < 0.65 * w30["vol"] or c.px < 0.97 * c.hi(t, 60): return None
    new30 = sum(1 for v in st["first"] if v >= t - 30)
    if new30 < 3: return None
    tr = list(c.tr)
    v60 = sum(r[2] for r in tr if r[0] >= t - 60); vprev = sum(r[2] for r in tr if t - 120 <= r[0] < t - 60)
    if v60 < 1.5 * max(vprev, 0.5): return None
    pre = [r[3] for r in tr if t - 300 <= r[0] < t - 30]
    if pre and c.px < max(pre): return None
    sellers = {r[4] for r in tr if r[0] >= t - 30 and not r[1]}
    top = sorted(((b, w) for w, b in c.bal.items() if b > 1), reverse=True)[:10]
    top_sold = sum(r[2] for r in tr if r[0] >= t - 30 and not r[1] and r[4] in {w for _, w in top})
    if (c.creator and c.creator in sellers) or (c.dev_bought > 0 and c.bal.get(c.creator, 0.0) <= 1) or top_sold > 0.3: return None
    return f"{new30} new buyers in 30 s, buys {w30['buy_sol'] / w30['vol']:.0%}, vol 60 s {v60:.1f} vs {vprev:.1f} SOL, fresh high", {"tp": 0.10, "sl": -0.05, "hold": 60}

# PRE-REGISTERED 25 Nov 23:50 Athens (scalp/learned-from-humans.md), frozen as found, judged on 26 Nov+ only. "Final stretch"
# (solanatools "pre-graduation 50-80%", fomo, Vladify): the trade where the coin's pump.fun curve FIRST reaches 70% (real SOL in the
# curve = 0.7 x 85: virtual SOL 30 + 59.5, price = vSOL^2 / (30 x 1.073e9)), with >= 10 SOL traded in the 60 s up to it. One decision
# per coin: a coin that crossed before --min-age, or fails the volume test at the crossing, is skipped for good. Not mayhem (2B supply).
# Research replay (hum.py, 9 s / 6% / 0.5 SOL): train 71% win -4.5%/trade (n65), test 75% win +1.6% (n48), -0.56 SOL without its best 3.
FS_PX = (30 + 0.7 * 85) ** 2 / (30 * 1.073e9)
def _final_stretch(c, t):
    if c.__dict__.get("_fs_dead") or c.mayhem or not c.base or c.px < FS_PX: return False
    c._fs_dead = True  # first call at or over 70%: this is the only decision
    prev_peak = c._leg1 * c.base  # the coin's peak before this trade
    return prev_peak < FS_PX and c.w(t, 60)["vol"] >= 10
@system("final_stretch", "PRE-REGISTERED 25 Nov: curve first crosses 70% with >= 10 SOL in 60 s; TP +15%, no stop, out at 30 min")
def s_final_stretch(c, t, U, bar):
    if _final_stretch(c, t): return f"curve 70% with {c.w(t, 60)['vol']:.0f} SOL in 60 s", {"tp": 0.15, "hold": 1800}
@system("final_stretch_sl", "PRE-REGISTERED 25 Nov: final_stretch entry plus a -30% stop; TP +15%, SL -30%, out at 30 min")
def s_final_stretch_sl(c, t, U, bar):
    st = c.__dict__.setdefault("_fs2", {})  # its own one-decision flag (final_stretch's _fs_dead is set by the other system first)
    if st.get("dead") or c.mayhem or not c.base or c.px < FS_PX: return None
    st["dead"] = True
    if c._leg1 * c.base < FS_PX and c.w(t, 60)["vol"] >= 10:
        return f"curve 70% with {c.w(t, 60)['vol']:.0f} SOL in 60 s", {"tp": 0.15, "sl": -0.30, "hold": 1800}

# Alex 27 Nov: "use these 2 systems, 0.45 SOL, stop loss 16%, find a good take profit like 15-20%, do 3000 paper ones".
# smart_pb and final_stretch entries unchanged (each with its own state), stop -16%, TP +15 / +18 / +20%, same holds.
def _mk_s16_smart(tp):
    def f(c, t, U, bar):
        r = _smart_core(c, f"_smart16_{int(tp*100)}")
        return (r[0], {"tp": tp, "sl": -0.16, "hold": 600}) if r else None
    return f
def _mk_s16_fs(tp):
    def f(c, t, U, bar):
        st = c.__dict__.setdefault(f"_fs16_{int(tp*100)}", {})
        if st.get("dead") or c.mayhem or not c.base or c.px < FS_PX: return None
        st["dead"] = True
        if c._leg1 * c.base < FS_PX and c.w(t, 60)["vol"] >= 10:
            return f"curve 70% with {c.w(t, 60)['vol']:.0f} SOL in 60 s", {"tp": tp, "sl": -0.16, "hold": 1800}
    return f
# Alex 27 Nov: "take profit must be 2 times so you win lucky trades as well ... do what is winning but protect the real money".
# Grid over both entries: stop none / -16 / -30 / -50%, exit TP +15/+18/+20% or "x2": half out at +18%, the rest out at +100% (2x),
# back to the entry, or the hold. Names: <entry>_g_<stop>_<exit>.
def _mk_grid(entry, sl, ex):
    def f(c, t, U, bar):
        if entry == "smart":
            r = _smart_core(c, f"_sg_{sl}_{ex}"); hold = 600
        else:
            st = c.__dict__.setdefault(f"_fg_{sl}_{ex}", {}); r = None; hold = 1800
            if not (st.get("dead") or c.mayhem or not c.base or c.px < FS_PX):
                st["dead"] = True
                if c._leg1 * c.base < FS_PX and c.w(t, 60)["vol"] >= 10: r = (f"curve 70% with {c.w(t, 60)['vol']:.0f} SOL in 60 s", None)
        if not r: return None
        E = {"hold": hold}
        if sl: E["sl"] = -sl / 100
        if ex == "x2": E.update(half=0.18, tp2=1.0, trail=0.99)
        else: E["tp"] = int(ex) / 100
        return r[0], E
    return f
for _en in ("smart", "fs"):
    for _sl in (0, 16, 30, 50):
        for _ex in ("15", "18", "20", "x2"):
            system(f"{_en}_g_{_sl}_{_ex}", f"{_en} entry, stop {'none' if not _sl else '-%d%%' % _sl}, exit {'half +18%, rest 2x' if _ex == 'x2' else 'TP +' + _ex + '%'}")(_mk_grid(_en, _sl, _ex))
# Alex 27 Nov: "fuck my 16% stop ... final stretch, find a way to not lose so much: be there, when you see it's going bad and
# it's gonna go down, read the chart and take it out". final_stretch entry, TP +15%, no fixed stop, out at 30 min, plus a
# chart-reading exit read on every print since the entry (px0 = price at the signal, pk = highest print since):
#   flow: below the entry by 8%+ and the last 30 s sold >= 1.5x what was bought (>= 3 SOL sold): sellers in control
#   trail: 20% under the highest print since the entry
#   stall: below the entry and under 2 SOL traded in the last 120 s: the coin is dying
#   whale: one sell >= 5 SOL while below the entry
READS = {
    "flow": lambda c, t, S: c.px < S["px0"] * 0.92 and (lambda w: w["sell_sol"] >= 3 and w["sell_sol"] >= 1.5 * w["buy_sol"])(c.w(t, 30)),
    "trail": lambda c, t, S: c.px < S["pk"] * 0.80,
    "stall": lambda c, t, S: c.px < S["px0"] and t - S["t0"] > 120 and c.w(t, 120)["vol"] < 2,
    "whale": lambda c, t, S: c.px < S["px0"] and any((not r[1]) and r[2] >= 5 for r in c.tr if r[0] >= t - 5),
}
def _mk_read(names):
    def f(c, t, U, bar):
        st = c.__dict__.setdefault("_fr_" + "_".join(names), {})
        if st.get("dead") or c.mayhem or not c.base or c.px < FS_PX: return None
        st["dead"] = True
        if not (c._leg1 * c.base < FS_PX and c.w(t, 60)["vol"] >= 10): return None
        S = {"px0": c.px, "pk": c.px, "t0": t}
        def ex(cc, tt):
            S["pk"] = max(S["pk"], cc.px)
            hit = [n for n in names if READS[n](cc, tt, S)]
            if hit: E["exit_name"] = "read: " + "+".join(hit)
            return bool(hit)
        E = {"tp": 0.15, "hold": 1800, "exit_fn": ex, "exit_name": "read"}
        return f"curve 70% with {c.w(t, 60)['vol']:.0f} SOL in 60 s", E
    return f
for _r in (("flow",), ("trail",), ("stall",), ("whale",), ("flow", "stall"), ("flow", "whale"), ("flow", "stall", "whale"), ("flow", "trail", "stall", "whale")):
    system("fs_read_" + "_".join(_r), "final_stretch, TP +15%, no stop, 30 min, out when the chart reads " + " or ".join(_r))(_mk_read(_r))
for _tp in (0.15, 0.18, 0.20):
    system(f"smart_pb_s16_tp{int(_tp*100)}", f"smart_pb entry; TP +{int(_tp*100)}%, SL -16%, 10 min")(_mk_s16_smart(_tp))
    system(f"final_stretch_s16_tp{int(_tp*100)}", f"final_stretch entry; TP +{int(_tp*100)}%, SL -16%, out at 30 min")(_mk_s16_fs(_tp))
# final_stretch_rug (26 Nov, Alex "you put stops always"): final_stretch's entry and TP, NO price stop, out at once only on a rug
# signal on the trade just printed: the dev wallet selling, a top-10 holder (by its balance before the sell) selling >= X of the
# supply in one trade, or one sell >= Y SOL. Fields the feed carries per trade: buy/sell, SOL, tokens, price, wallet, creator; pump.fun
# curves cannot pull liquidity and PumpSwap LP removals are not in the feed, so there is no liquidity signal. The decision fills at
# the first price >= decision + 9 s like every exit. X and Y: fs_rug_tune.py (research/), see the scalp skill (26 Nov).
def rug_signal(c, X, Y, dev):
    if not c.tr: return None
    tt, buy, sol, px, user = c.tr[-1]
    if buy or user is None: return None
    if dev and c.creator and user == c.creator: return "rug: the dev sold"
    if Y and sol >= Y: return f"rug: one sell of {sol:.1f} SOL"
    if X:
        tok = getattr(c, "last_tok", 0.0); pre = c.bal.get(user, 0.0) + tok
        if tok >= X * ST.supply(c.mayhem) and sum(1 for b in c.bal.values() if b > pre) < 10:
            return f"rug: a top-10 holder sold {tok / ST.supply(c.mayhem):.1%} of the supply"
    return None
def fs_rug(key, X, Y, dev):
    def f(c, t, U, bar):
        st = c.__dict__.setdefault(key, {})  # its own one-decision flag, like final_stretch_sl
        if st.get("dead") or c.mayhem or not c.base or c.px < FS_PX: return None
        st["dead"] = True
        if c._leg1 * c.base < FS_PX and c.w(t, 60)["vol"] >= 10:
            E = {"tp": 0.15, "hold": 1800, "exit_name": "rug signal"}
            def ex(cc, tt):
                why = rug_signal(cc, X, Y, dev)
                if why: E["exit_name"] = why
                return bool(why)
            E["exit_fn"] = ex
            return f"curve 70% with {c.w(t, 60)['vol']:.0f} SOL in 60 s", E
    return f
# PRE-REGISTERED 26 Nov 2026 (scalp SKILL "final_stretch_rug"), frozen as found, judged on live signals after 26 Nov 02:40 Athens
# only. Tune (research/fs_rug_tune.py, the merged tape through this file's own code, 9 s / 6% / 0.5 SOL): 84 cells, dev x X in
# {off, .5, 1, 2, 3, 5%} x Y in {off, 1, 2, 3, 5, 8, 12 SOL}. Pick rule, set before the test half was read: all three signals on,
# best TRAIN win %, ties by train net. Train n62: 64.5% win, -2.60 SOL (final_stretch 66.1%, -2.46). Test n46: 76.1% win, +0.46 SOL,
# -0.49 without its best 3 (final_stretch 76.1%, +0.50, -0.45). Every tighter cell cut the win rate (one sell >= 2 SOL: 35% train).
FS_RUG = {"X": 0.05, "Y": 12.0, "dev": True}
system("final_stretch_rug", "PRE-REGISTERED 26 Nov: final_stretch entry, TP +15%, NO price stop, out on a rug signal (dev sells, a top-10 holder sells >= 5% of supply, or one sell >= 12 SOL), out at 30 min")(
    fs_rug("_fsr", FS_RUG["X"], FS_RUG["Y"], FS_RUG["dev"]))

KOLN = {}
TAPE = None

# ============================================================== the tournament
class Tourney:
    def __init__(s):
        global TAPE, KOLN
        s.caught_up = False  # True once the feed file is read to its end (live closes only toast after that)
        # inspector 25 Nov: the kolscan top 40 is re-fetched once its 6 h cache is old (2 of 40 wallets had changed 4.3 h later),
        # and smartwallets.json can be rebuilt by a study. Every restart replays the feed from line 1, so a new list would re-decide
        # coins already traded under the old one. The lists of the run's first start are kept beside the journal and reused.
        global SMART
        pin = f"{JOURNAL}.lists-{int(START)}.json"
        try: P = json.load(open(pin)); KOLN, SMART = dict(P["kol"]), set(P["smart"])
        except (OSError, ValueError, KeyError):
            KOLN = dict(json.load(open(os.path.join(HERE, "kols.json")))["wallets"])
            top = SN.load_top(SN.load_settings())
            KOLN.update({w: v[0] for w, v in top.items()})
            try: json.dump({"kol": KOLN, "smart": sorted(SMART), "at_utc": time.time()}, open(pin, "w"))
            except OSError: pass
        s.by_creator = collections.Counter()  # creator -> coins enrolled so far (dump gate)
        s.coins = {}; s.open = {}; s.done_keys = set(); s.rows = []; s.U = 70.0; s.t = 0.0; s.feed = {}; s.enroll_order = []
        s.errors = collections.Counter(); s.outages = []  # system exceptions by name (logged once each); our feed outages [(at, s)]
        s.blind = 0.0  # round 8: the last moment our feed came back from a recorder restart or outage
        s.clock = ST.SlotClock()  # chain time of each print (forensic review 26 Nov: fills are priced at the chain moment, not our receive moment)
        TAPE = SN.Tape({**SN.DEFAULTS["cand"], "track_from_usd": 0}, KOLN); s.tape = TAPE
        # 25 Nov inspector: tourney2-journal.jsonl held 609 rows when the 0.5 SOL board was read, and only 39 were trades of THIS run's
        # rules: 243 at 0.1 SOL / 7% (before 12:30), 316 from systems --only switched off, 185 entered under --min-age. All of them were
        # summed into the board, the toasts' "total" and the halves. The auto-chain (up.sh) also keeps one journal file for every
        # 3,000-coin run. A row counts (board AND dedup) only when it was made by this run: signal after --start, same size, same
        # cost, a system --only lets trade, entered at --min-age or older. Anything else is replayed from the feed under today's rules.
        # round 7: coins whose PumpSwap pool is quoted in another token (X lines of the recorder): their "SOL" prices are not SOL
        s.bad = set()
        try:
            for l in open(FEED):
                if l.startswith('["X"'): s.bad.add(json.loads(l)[2])
        except (OSError, ValueError): pass
        def mine(r):
            return (r["mint"] not in s.bad and r.get("signal_utc", 0) >= START - 1 and abs(r.get("size_sol", 0.1) - SIZE) < 1e-9 and abs(r.get("cost", 0.07) - COST) < 1e-9
                    and (not ONLY or r["system"] in ONLY) and r.get("age_s", 0) >= MIN_AGE
                    and not (r.get("why_out", "").startswith("stall") and not r.get("v8")))  # round 8: stall rows before the outage hold are replayed
        s.skipped = 0; s.n_blind = 0
        try:
            for l in open(JOURNAL):
                try: r = json.loads(l)
                except ValueError: continue
                if not mine(r): s.skipped += 1; continue
                s.done_keys.add((r["system"], r["mint"]))
                if r.get("blind"): s.n_blind += 1
                else: s.rows.append(r)
        except OSError: pass
        s.jf = open(JOURNAL, "a", buffering=1)
    def on(s, k, o):
        if k == "sol": s.U = o["usd"]; s.tape.sol_usd = o["usd"]; return
        if k == "bad":  # round 7: not a SOL coin after all: its trades leave the board, open ones are dropped unjournaled
            s.bad.add(o["mint"]); s.rows = [r for r in s.rows if r["mint"] != o["mint"]]
            for key in [k2 for k2 in s.open if k2[1] == o["mint"]]: s.open.pop(key); s.done_keys.add(key)
            c = s.coins.get(o["mint"])
            if c and not c.ended: c.ended = "pool not quoted in SOL"; s.tape.tr.pop(c.mint, None); c.tr.clear()
            return
        if k == "trade": s.clock.see(o["t"], o.get("slot"))
        if k == "create":
            if o["t"] >= START and o["mint"] not in s.coins and len(s.coins) < N_COINS:
                s.coins[o["mint"]] = Coin(o["mint"], o["t"], o.get("creator"), len(s.coins)); s.tape.on_create(o)
                if o["mint"] in s.bad: s.coins[o["mint"]].ended = "pool not quoted in SOL"  # keeps its slot (same coin numbers), never trades
                if o.get("creator"): s.coins[o["mint"]].dev_prev = s.by_creator[o["creator"]]; s.by_creator[o["creator"]] += 1
            return
        c = s.coins.get(o.get("mint"))
        if c is None or c.ended: return
        if k == "complete" or k == "migrated": c.grad_t = c.grad_t or o["t"]; return
        if k == "play":  # the first play counts: a recorder restart used to write it again and push the entry later
            if c.grok_t is None: c.grok_t = o["t"]
            return
        if k != "trade" or not o.get("px", 0) > 0: return  # a 0 price would become an entry and divide by zero
        t = o["t"]; s.t = max(s.t, t)
        if not s.tape.on_trade(o, force=True): return  # duplicate signature
        if o.get("mayhem"): c.mayhem = True  # pump.fun mayhem mode (the agent wallet BwWK1.. trades it): ~2/3 of launches on 25 Nov
        prev_peak, prev_low = c.peak, c.leg_low
        gap = t - c.last_t
        bar = c.on_trade(t, o["buy"], o["sol"], o["px"], o.get("user"))
        if c.hold is not None:  # round 8: the stall exit fills at the first real price after our outage, not the one before it
            s.end(c, t, f"stall across our feed outage: sold at the first print after it ({gap:.0f} s without prints)"); return
        c.on_holder(t, o["buy"], o.get("tok") or 0.0, o.get("user"))
        if o["buy"] and c.creator and o.get("user") == c.creator: c.dev_bought += o.get("tok") or 0.0
        c._pb = (1 - prev_low / prev_peak) if (c.new_peak and prev_low and prev_peak) else None  # peak_t == t also held for later trades in the same slot
        c._leg1 = prev_peak / c.base if c.base and prev_peak else 0
        if o["buy"] and o.get("user") in KOLN and o["user"] not in c.kol: c.kol[o["user"]] = t
        tc = s.clock.at(o.get("slot"), t)
        for key in [k2 for k2 in s.open if k2[1] == c.mint]:
            s.open[key].on_price(t, o["px"], c, tc)
            if s.open[key].done: s._close(key)
        for name, (fn, _) in SYSTEMS.items():
            key = (name, c.mint)
            if key in s.open or key in s.done_keys: continue
            # Alex 25 Nov 12:55 "you lose too much, fix it": in tournament 2, coins under 30 s old gave 150 of 322 trades, -10.2 SOL
            # of the loss and 53 of the 84 losses over 30%; on 25 Nov morning (tournament 1) coins under 60 s: 160 trades, -17% each.
            # No system enters a coin younger than --min-age (60 s).
            if t - c.born < MIN_AGE: continue
            if ONLY and name not in ONLY: continue  # 25 Nov 12:40: only the systems still worth watching trade (the losers off)
            try: r = fn(c, t, s.U, bar == "bar")
            except Exception as e:  # never silent: counted on the board, the first one per system logged with its line
                r = None; s.errors[name] += 1
                if s.errors[name] == 1: import traceback; log(f"system {name} raised: {traceback.format_exc()[-400:]}")
            if r: s.open[key] = Trade(name, c, t, r[0], r[1], tc)
        if c.base and c.peak > 0 and c.px <= RUG_FRAC * c.peak and t - c.born > 120: s.end(c, t, "rug: under 10% of its peak")
    def end(s, c, t, why):
        c.ended = why
        for key in [k2 for k2 in s.open if k2[1] == c.mint]:
            s.open[key].end(t, c.px or 0, why, c); s._close(key)
        s.tape.tr.pop(c.mint, None); c.tr.clear()
    def sweep(s, now):
        s.tape.prune(now)
        for c in s.coins.values():
            if c.ended: continue
            if now - c.born >= CAP_S: s.end(c, now, "time cap 3 h" + (" (no print since our feed outage: last price before it)" if c.hold is not None else ""))
            elif c.hold is None and now - c.idle_from >= STALL_S:
                # inspector 25 Nov (round 8): 9 of tournament 2's 25 stall exits were coins whose last print sat at a recorder restart
                # (16-335 s gaps, the H line counter starts again); the recorders before round 6 lost graduates' PumpSwap trades
                # for 80 min after a restart. They were sold at the price from before it: 5EmvWDiz at -8% (kol) when its next print,
                # 4,828 s later, was 32x; 6RryiZ4B, 29Eyv9En, 5sje2Cct at -6..+16% when it was 0.03-0.04x. A coin whose silence
                # may be ours keeps its open trade until its next print (or the 3 h cap).
                if s.blind > c.last_t and any(k2[1] == c.mint for k2 in s.open): c.hold = now
                else: s.end(c, now, "stall: no trade for 15 min")
    def came_back(s, t): s.blind = max(s.blind, t)
    def outage(s, at, gap):
        """The feed itself was silent for gap s (recorder down): that is not the coins going quiet. Tournament 1 lost 518 of its 1,000
        coins and 31 trades to 'stall' at three recorder outages (978, 1,987 and 3,291 s)."""
        s.outages.append((round(at, 1), round(gap, 1))); s.came_back(at + gap)
        for c in s.coins.values():
            if not c.ended: c.idle_from += gap
    def _close(s, key):
        tr = s.open.pop(key); s.done_keys.add(key)
        if tr.done == "cancel" or not tr.done: return
        c = s.coins[tr.mint]
        # round 8: a trade held through our own blind spot is kept for the record but off the board: what the coin did while we saw
        # nothing is unknown (5EmvWDiz's first print after 3,790 s was 32x, 6RryiZ4B's 0.03x; their rules' own TP/SL never got a price)
        blind = {"blind": True} if c.hold is not None else {}
        r = {**blind, "system": tr.sys, "mint": tr.mint, "coin_no": c.idx + 1, "half": 1 if c.idx < N_COINS // 2 else 2, "signal_utc": round(tr.t_sig, 1),
             "signal_athens": SN.athens(tr.t_sig), "age_s": int(tr.t_sig - c.born), "mayhem": c.mayhem, "why_in": tr.why, **tr.done, "size_sol": SIZE, "cost": COST, "v8": 1}
        s.jf.write(json.dumps(r) + "\n")
        if blind: s.n_blind += 1; return
        s.rows.append(r)
        # 25 Nov inspector: the gate was the SIGNAL time, so a live close of a trade held over 2 min (kol 30 min, second_leg 10 min)
        # never toasted: 10 of the 40 real closes of tournament 2. The close's own time is the gate; the replay still never toasts.
        if "--show" in A and time.time() - tr.t_out < 120 and s.caught_up:  # 25 Nov 13:20: a restart re-toasted 10 min of old trades (Alex saw a wall of losses)  # a live close (not the replay of the feed at start): a side toast for Alex
            tot = sum(x["pnl_sol"] for x in s.rows); u = r["pnl_sol"]; sg = "+" if u >= 0 else "−"
            def go(t=f"{sg}{abs(u):.4f} SOL", col="#5fd35f" if u >= 0 else "#ff4d5e", sub=f"{'PAID' if u >= 0 else 'STOPPED'} · {tr.sys} · test #{len(s.rows)} · total {tot:+.2f} SOL"):
                try:
                    sys.path.insert(0, os.path.dirname(HERE)); import toast; r = toast.toast(t, col, sub)
                    if isinstance(r, str) and r.startswith("toast failed"): log(r)  # toast() never raises: a failure was silent
                except Exception as e: log(f"toast: {e}")
            threading.Thread(target=go, daemon=True).start()
    def status(s, live):
        def part(R):
            n = len(R); w = sum(1 for r in R if r["net"] > 0)
            return {"trades": n, "win_pct": round(100 * w / n, 1) if n else None, "net_sol": round(sum(r["pnl_sol"] for r in R), 4),
                    "mean_net": round(sum(r["net"] for r in R) / n, 4) if n else None,
                    "net_sol_wo_best3": round(sum(r["pnl_sol"] for r in sorted(R, key=lambda r: r["pnl_sol"])[:-3]), 4) if n > 3 else None}
        board = {}
        for name, (_, desc) in SYSTEMS.items():
            if ONLY and name not in ONLY: continue  # a switched-off system is not on the board (its old rows are not this run's)
            R = [r for r in s.rows if r["system"] == name]
            board[name] = {**part(R), "h1": part([r for r in R if r["coin_no"] <= N_COINS // 2]), "h2": part([r for r in R if r["coin_no"] > N_COINS // 2]),
                           "normal": part([r for r in R if not r.get("mayhem")]), "mayhem": part([r for r in R if r.get("mayhem")]),
                           "open": sum(1 for k in s.open if k[0] == name), "rule": desc}
        order = sorted(board, key=lambda n: -board[n]["net_sol"])
        st = {"at_athens": SN.athens(time.time()), "feed_time_athens": SN.athens(s.t) if s.t else None, "start_athens": SN.athens(START),
              "coins_enrolled": len(s.coins), "coins_mayhem": sum(1 for c in s.coins.values() if c.mayhem), "coins_ended": sum(1 for c in s.coins.values() if c.ended), "coins_target": N_COINS,
              "mode": "PAPER (no orders)", "size_sol": SIZE, "cost_round_trip": COST, "lag_in_s": LAG_IN, "lag_out_s": LAG_OUT,
              "leaderboard": [{"system": n, **board[n]} for n in order], "feed": s.feed, "caught_up": live,
              "journal_rows_not_this_run": s.skipped, "trades_blind_off_board": s.n_blind, "system_errors": dict(s.errors), "feed_outages": s.outages[-20:], "min_age_s": MIN_AGE, "only": sorted(ONLY) or "all"}
        try: json.dump(st, open(STATUS + ".tmp", "w"), indent=1); os.replace(STATUS + ".tmp", STATUS)
        except OSError: pass
        return st

def follow(path, start_pos=0):
    """Yield parsed lines of a growing file forever (the recorder appends; a half-written last line waits for its end)."""
    with open(path) as f:
        f.seek(start_pos); buf = ""
        while True:
            l = f.readline()
            if not l: yield None; time.sleep(0.5); continue
            buf += l
            if not buf.endswith("\n"): continue
            try: yield json.loads(buf)
            except ValueError: pass
            buf = ""

def run():
    T = Tourney(); last_st = last_sw = 0
    # 1. the 00:32 -> recorder-start window from the safety recording (only what was born after START)
    first_feed_t = None
    try:
        for l in open(FEED):
            a = json.loads(l)
            if a[0] in ("T", "C"): first_feed_t = a[1]; break
    except (OSError, ValueError): pass
    n_s = 0
    if first_feed_t and os.path.exists(SAFETY):
        for k, o in ST.read_rec(SAFETY):
            if o.get("t", 0) >= first_feed_t: break
            T.on(k, o); n_s += 1
    log(f"tourney: {n_s:,} safety lines before the feed began ({SN.athens(first_feed_t) if first_feed_t else 'no feed yet'}), {len(T.coins)} coins so far, {len(T.rows)} trades of this run already journaled ({T.skipped} journal rows from other runs/rules left out)")
    while not os.path.exists(FEED): time.sleep(2)
    live = False; prev_line_t = None
    # The clock is the feed's own (trades + the recorder's 10 s heartbeats), live and in replay alike: a live sweep on the wall clock
    # ended every coin as "stall" whenever the recorder was down, and a replay of the same feed did not.
    for a in follow(FEED):
        now = time.time()
        if a is None:
            live = True; T.caught_up = True
            if T.t: T.sweep(T.t)
        else:
            k = a[0]; ta = a[1] if len(a) > 1 and isinstance(a[1], (int, float)) else None
            if ta is not None:
                if prev_line_t is not None and ta - prev_line_t > OUTAGE_S:
                    T.outage(prev_line_t, ta - prev_line_t); log(f"feed outage {ta - prev_line_t:.0f} s before {SN.athens(ta)}: not counted as stall")
                prev_line_t = ta if prev_line_t is None else max(prev_line_t, ta)
            if k == "H":
                if T.feed and a[2].get("lines", 0) < T.feed.get("lines", 0): T.came_back(a[1])  # a new recorder process: its counters start again
                T.feed = {**a[2], "enrolled_by_recorder": a[3], "at_athens": SN.athens(a[1])}; T.t = max(T.t, a[1])
            elif k == "M": T.on("migrated", {"t": a[1], "mint": a[2]})
            elif k == "P": T.on("play", {"t": a[1], "mint": a[2]})
            elif k == "X": T.on("bad", {"t": a[1], "mint": a[2]})
            else:
                if first_feed_t is None and k in ("T", "C"): first_feed_t = a[1]
                u = ST.unpack(a)
                if u: T.on(*u)
            if T.t - last_sw > 30: last_sw = T.t; T.sweep(T.t)
        if now - last_st > 10:
            last_st = now; st = T.status(live)
            if int(now) % 600 < 10:
                top = st["leaderboard"][:3]
                log(f"coins {st['coins_enrolled']}/{N_COINS} ({st['coins_ended']} ended), feed at {st['feed_time_athens']}: " +
                    ", ".join(f"{x['system']} {x['trades']}t {x['net_sol']:+.3f}" for x in top))
        if len(T.coins) >= N_COINS and all(c.ended for c in T.coins.values()) and not T.open:
            st = T.status(True); log(f"tourney finished: all {N_COINS:,} coins ended"); open(STATUS.replace(".json", "-final.json"), "w").write(json.dumps(st, indent=1))
            # 25 Nov inspector: "the next 3,000 start at once" lived only in up.sh, which runs at a container restart, so a finished run
            # sat idle until the next restart (up to an hour). The finished run calls up.sh itself, after this process has exited.
            if "--chain" in A:
                import subprocess
                subprocess.Popen(["bash", "-c", f"sleep 5; bash {os.path.join(HERE, 'up.sh')} >> /tmp/up.log 2>&1"], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return

if __name__ == "__main__":
    if "--record" in A: record()
    else: run()
