# DEGEN · the real-time memecoin scalper (Alex, 24 Nov 2026: "I want you to go on every coin. You are waiting 10, 20 minutes on
# a right call. Scalping is different. Everything has to be calculated. We have so many tools, build it to happen in reality.")
#
# Every pump.fun trade and every PumpSwap trade, live from the chain (degen/stream.py), builds 15 s and 1 m candles for every
# coin in range locally; every second each $20K-100K coin gets a calculated score (X Scalper flip on 15 s + 1 m trend,
# momentum, buy pressure, unique buyers, distance from the 5-minute high, bonding progress, dev / bundle / holder risk from the
# stream, and a cost check: its normal range must beat the ~5% round trip). Entries and exits go through the cursor on GMGN in
# background tabs (degen/gmgn.py), up to max_concurrent at once; exits watch every trade (TP, stop, trail, X Scalper SELL, dev
# sell, sellers taking over, time). GTA pop-up per close, one journal line per trade.
#
#   python3 degen/engine.py                 dry: the live stream, paper fills (nothing is clicked)
#   python3 degen/engine.py --live          trades with Alex's preset button through the cursor on GMGN
#   python3 degen/engine.py --replay FILE.jsonl.gz [--report out.json]   the recorded stream, paper fills, honest numbers
#   options: --settings FILE  --hours H  --journal FILE
#   stop new entries at any time: touch /tmp/degen-stop        the reason of the next buy: /tmp/degen-why-next.txt
import asyncio, datetime as dt, json, math, os, queue, re, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import stream as ST
from core import Book, Position, risk, score, exit_check
from systems import valid_dip, fires
from core import phase, _closed
A = sys.argv[1:]
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
LIVE, REPLAY = "--live" in A, arg("--replay")
S = json.load(open(arg("--settings", os.path.join(HERE, "settings.json"))))
JOURNAL = arg("--journal", os.environ.get("DEGEN_JOURNAL", os.path.join(HERE, "..", "..", "..", ".claude", "skills", "trading-why", "degen-journal.jsonl")))
TMP = os.environ.get("DEGEN_TMP", "/tmp")
STOP, WHY, STATUS = os.path.join(TMP, "degen-stop"), os.path.join(TMP, "degen-why-next.txt"), os.path.join(TMP, "degen-status.json")
# 25 Nov bug hunt: the paper variants run with DEGEN_TMP=/tmp/pv-<name>, so they read a veto file grokworker never writes
# (/tmp/pv-*/degen-grok-veto.json did not exist) and queued asks nobody read: they traded with no Grok veto at all.
GROK_DIR = os.environ.get("DEGEN_GROK_DIR", TMP)
OPEN = os.path.join(TMP, "degen-open.json")  # this book's open positions, so a container restart does not lose them
try:  # review 25 Nov: a fixed +2 h made every Athens day, journal "at" and day P&L one hour off from 29 Mar 2027 (EEST)
    from zoneinfo import ZoneInfo; ATHENS = ZoneInfo("Europe/Athens")
except Exception: ATHENS = dt.timezone(dt.timedelta(hours=2))
def athens(t): return dt.datetime.fromtimestamp(t, ATHENS).strftime("%Y-%m-%d %H:%M:%S")
def log(m): print(time.strftime("%H:%M:%S"), m, flush=True)

# ---------- 25 Nov research families (entry.filters "nx_*"; research/systems-25nov.md has the rules and the numbers) ----------
# The dip lost in 48 variants, so these buy strength instead. Each one reads only the stream (no network) and every number is an
# entry setting with the default below. None of them is the live rule: settings.json keeps "tourney_dip" until one passes.
def _flow(R, now, a, b=0):
    """buy SOL, sell SOL, unique buyers in the window (now - a, now - b]"""
    bs = ss = 0.0; ub = set()
    for r in R:
        if b <= now - r[0] < a:
            if r[1]: bs += r[2]; ub.add(r[3])
            else: ss += r[2]
    return bs, ss, len(ub)
def nx_entry(fl, c, now, E, born):
    """-> (True, info) to buy, or (False, refusal)"""
    R = c.recent
    if not R: return False, "nx: no tape"
    b60, s60, u60 = _flow(R, now, 60); v60 = b60 + s60
    if fl == "nx_brk":  # (a) volume breakout through the 5-min high, buyers ahead over 5 min, more unique buyers than the minute before
        if now - born < E.get("bk_min_age_s", 120) or now - R[0][0] < E.get("bk_span_s", 120): return False, "nx_brk: too young"
        H = max((r[4] for r in R if now - r[0] > E.get("bk_lb_s", 20)), default=0); lo = min(r[4] for r in R)
        if not H or c.px < H * (1 + E.get("bk_eps", 0.0)): return False, "nx_brk: not through the 5-min high"
        if c.px > H * (1 + E.get("bk_chase", 0.10)): return False, "nx_brk: too far above the high"
        if lo and c.px / lo - 1 > E.get("bk_max_run", 3.0): return False, "nx_brk: ran too far in 5 min"
        b5, s5, _ = _flow(R, now, 300)
        if v60 < E.get("bk_vol60", 3) or b5 < E.get("bk_bs5", 1.6) * max(s5, 1e-9): return False, "nx_brk: flow"
        _, _, up = _flow(R, now, 120, 60)
        if u60 < E.get("bk_ub_x", 1.0) * up or u60 < E.get("bk_ub_min", 5): return False, "nx_brk: buyers not rising"
        return True, {"hi5": H, "vol60": round(v60, 2), "bs5": round(b5 / max(s5, 1e-9), 2), "ub60": u60, "ub_prev": up}
    if fl == "nx_leg2":  # (b) second leg: a first leg of leg_x, a pullback that held (no new low for l2_hold bars), then the leg high breaks
        B = _closed(c.c15, now, 15)[-E.get("l2_bars", 40):]
        if len(B) < 12: return False, "nx_leg2: young"
        P = max(range(len(B)), key=lambda i: B[i][2]); ph = B[P][2]
        if len(B) - 1 - P < E.get("l2_min_pb_bars", 3) or P < 2: return False, "nx_leg2: no pullback after the leg"
        L0 = min(b[3] for b in B[:P + 1]); Li = min(range(P + 1, len(B)), key=lambda i: B[i][3]); L1 = B[Li][3]
        if L0 <= 0 or ph / L0 - 1 < E.get("l2_leg", 1.0): return False, "nx_leg2: first leg too small"
        dp = 1 - L1 / ph
        if not (E.get("l2_pb_min", 0.15) <= dp <= E.get("l2_pb_max", 0.50)): return False, "nx_leg2: pullback depth"
        if (L1 - L0) / (ph - L0) < E.get("l2_hold_fib", 0.382): return False, "nx_leg2: gave back too much of the leg"
        if len(B) - 1 - Li < E.get("l2_hold", 2): return False, "nx_leg2: low not held yet"
        if c.px <= ph * (1 + E.get("l2_eps", 0.0)): return False, "nx_leg2: leg high not broken"
        if v60 < E.get("l2_vol60", 2) or b60 < E.get("l2_bs60", 1.2) * max(s60, 1e-9): return False, "nx_leg2: flow"
        return True, {"leg": round(ph / L0 - 1, 3), "pullback": round(dp, 3), "vol60": round(v60, 2)}
    if fl == "nx_grad":  # (c) PumpSwap migration momentum: gr_min..gr_max s after graduation, above the graduation price, rising, buyers ahead
        if c.src != "amm" or not c.grad_t: return False, "nx_grad: not graduated"
        a = now - c.grad_t
        if not (E.get("gr_min_s", 30) <= a <= E.get("gr_max_s", 900)): return False, "nx_grad: outside the window"
        g = next((b[4] for b in reversed(c.c1m) if b[0] <= c.grad_t), None)
        if not g or c.px < g * (1 + E.get("gr_up", 0.0)): return False, "nx_grad: under the graduation price"
        p60 = next((r[4] for r in reversed(R) if now - r[0] >= 60), None)
        if not p60 or c.px / p60 - 1 < E.get("gr_ret60", 0.05): return False, "nx_grad: not rising"
        if v60 < E.get("gr_vol60", 5) or b60 < E.get("gr_bs60", 1.2) * max(s60, 1e-9): return False, "nx_grad: flow"
        hi = max(r[4] for r in R)
        if c.px < hi * (1 - E.get("gr_off_hi", 0.03)): return False, "nx_grad: not at the high"
        return True, {"since_grad_s": round(a), "vs_grad": round(c.px / g - 1, 3), "vol60": round(v60, 2)}
    if fl == "nx_stair":  # (d) the staircase: st_n rising 1-min lows (higher lows, slow structure survives 8 s), break of the last 1-min high
        M = _closed(c.c1m, now, 60); n = E.get("st_n", 3)
        if len(M) < n + 1: return False, "nx_stair: young"
        K = M[-n:]
        if not all(K[i][3] > K[i - 1][3] for i in range(1, n)) or K[-1][4] <= K[-1][1]: return False, "nx_stair: no higher lows"
        if c.px <= K[-1][2] * (1 + E.get("st_eps", 0.0)): return False, "nx_stair: last 1-min high not broken"
        if K[0][3] <= 0 or c.px / K[0][3] - 1 > E.get("st_max_run", 1.0): return False, "nx_stair: ran too far"
        b5, s5, _ = _flow(R, now, 300)
        if v60 < E.get("st_vol60", 2) or b5 < E.get("st_bs5", 1.6) * max(s5, 1e-9): return False, "nx_stair: flow"
        return True, {"run": round(c.px / K[0][3] - 1, 3), "vol60": round(v60, 2), "bs5": round(b5 / max(s5, 1e-9), 2)}
    return False, "nx: unknown family"

class Engine:
    def __init__(s, S, hands=None, journal=JOURNAL, mode="dry"):
        s.S, s.hands, s.journal, s.mode = S, hands, journal, mode
        s.book = Book(S); s.first_seen = {}; s.pos = {}; s.pending = {}; s.closed = []; s.refusals = {}; s.jobs = []; s.lock = threading.RLock()
        s.day = None; s.day_pnl = 0.0; s.last_tick = 0; s.armed = {}; s.n_events = 0; s.asked = set(); s.lost_today = set(); s.stopped_logged = False
        s.orphans = []  # live positions from before a restart that no slot could take: kept in the open file, never forgotten
        s.clock = ST.SlotClock()  # chain time of each print (forensic review 26 Nov: paper fills at the chain moment, not our receive moment)
        import core; core.load_kols(os.path.join(HERE, "kols.json"))  # public scalpers buying a coin is one of the features
        s.M = None
        if S["entry_system"] == "calc":  # the model brings its own exit plan, the one it was tested with
            s.M = json.load(open(os.path.join(HERE, "model.json"))); S["exit"] = {**S["exit"], **s.M["exit"]}
    # ---------- the stream ----------
    def on_event(s, kind, o):
        s.n_events += 1
        if kind == "sol": s.book.sol_usd = o["usd"]; return
        if kind == "create": s.book.on_create(o); return
        if kind == "complete": s.book.on_complete(o); return
        if kind != "trade": return
        s.clock.see(o["t"], o.get("slot"))
        c = s.book.on_trade(o)
        if not c: return
        now = o["t"]; tc = s.clock.at(o.get("slot"), now)
        s.first_seen.setdefault(c.mint, now)  # review 25 Nov: was set in tick only once a coin passed core.risk, so a coin refused for
        # minutes (one wallet buying, cooldown) looked newborn when it passed and was refused "under 60 s old" again
        with s.lock:
            # paper: the order fills at the price in effect when it lands, signal + latency on the wall clock: the last print whose
            # CHAIN time is at or before that moment. Forensic review 26 Nov (296 night-book fills matched to the recorder and timed
            # with getBlockTime): this process receives prints a median 1.6 s (p90 6.4 s) after the chain, so "the first trade
            # received after the latency" was the chain state that much before a real order would land.
            p = s.pending.get(c.mint)
            if p:
                if tc < p["due"]: p["px_eff"] = c.px
                else: s._paper_fill(p, c, now, c.px if tc == p["due"] else p.get("px_eff"))
            q = s.pos.get(c.mint)
            # a position restored after a restart has no real price until its first print after it (inspector round 9): that print is it
            first = q is not None and getattr(q, "restored_t", None) is not None and not getattr(q, "printed", False)
            if first: q.printed = True
            if q and q.state == "closing" and not s.hands and getattr(q, "exit_due", None) is not None and not getattr(q, "exit_ready", False):
                if tc <= q.exit_due or first: q.exit_eff = c.px
                if tc >= q.exit_due: q.exit_ready = True
            if q and q.state == "open":
                why = exit_check(q, c, now, s.S)
                if why: s._exit(q, c, now, why)
    # ---------- every second ----------
    def tick(s, now):
        if now - s.last_tick < 1: return
        s.last_tick = now; d = athens(now)[:10]
        if d != s.day:  # audit 24 Nov 14:10: this reset the day to 0 on EVERY start (day None -> today), so a restart forgot the
            # day's losses (daily floor) and the coins lost on (JD9LQ3 lost at 11:34, the engine restarted, it tried JD9LQ3 again at 11:53)
            s.day = d; s.day_pnl, s.lost_today = s._day_from_journal(d); s.stopped_logged = False
            if s.mode != "replay" and (s.day_pnl or s.lost_today): log(f"today (Athens {d}) from the journal: {s.day_pnl:+.4f} SOL, no re-entry into {len(s.lost_today)} coin(s) lost on")
        with s.lock:
            for m, p in list(s.pending.items()):  # a paper order with no later trade fills at the last price after 30 s
                if now > p["due"] + 30: s._paper_fill(p, s.book.coins.get(m), now)
            for q in list(s.pos.values()):
                c = s.book.coins.get(q.mint)
                if q.state == "open" and c:
                    why = exit_check(q, c, now, s.S)
                    if why: s._exit(q, c, now, why)
        if int(now) % 60 == 0: s.book.gc()
        s._warm(now)
        cands = []; system = s.S["entry_system"]
        for c in list(s.book.coins.values()):
            if now - c.last_t > 30 or c.mint in s.pos or c.mint in s.pending: continue
            mc = s.book.usd(c.mc_sol)
            if not (s.S["mc_min_usd"] <= mc <= s.S["mc_max_usd"]): continue
            # review 25 Nov: a coin lost on today was only refused in _enter, AFTER every filter and the chain holder read, so each
            # one cost a Helius read every 5 min (while the node answers 429) only to be refused anyway
            if c.mint in s.lost_today: s.refusals["lost on it today"] = s.refusals.get("lost on it today", 0) + 1; continue
            why, f = risk(c, now, s.book, s.S)
            if why:  # review 25 Nov: the first word only ("one", "dev", "top") merged "dev sold" with "dev holds" and hid what blocked
                k = re.sub(r"\s*[-+]?\d[\d.,]*%?", "", why).strip(); s.refusals[k] = s.refusals.get(k, 0) + 1; continue
            ctx = {"sol_usd": s.book.sol_usd}; sc = ctx["score"] = score(c, now, s.book, s.S, f)[0]
            if (s.hands or s.mode == "dry") and c.mint not in s.asked and now - getattr(s, "grok_t", 0) > s.S.get("grok_every_s", 120):
                # Grok answers in ~3 min (grokworker log 24 Nov: 12:27, 12:30, 12:33), and a dip is bought within ~1 min of forming,
                # so asking at the pullback was always too late. Ask when the coin is in a live pump in range, one coin per 2 min
                # (his pace), so the verdict is cached before the dip. Never waited on: the entry only reads the cache.
                ctx["phase"] = phase(c, now)
                if ctx["phase"][0] == "pump": s.grok_t = now; s._ask_grok(c.mint)
            # Alex 25 Nov 05:30: "you buy the dips... keep doing that... go on GMGN". The tournament's dip rule, exactly as tested
            # (tourney.py s_dip): 60 s+ old, 1.5x+ from launch, 15-30% under the 5-min high, net buys and 2+ SOL in 60 s.
            fl = s.S["entry"].get("filters")
            if isinstance(fl, str) and fl.startswith("nx_"):  # the 25 Nov research families (nx_entry above); live arming is not wired for them
                fs = s.first_seen.setdefault(c.mint, now); ok, info = nx_entry(fl, c, now, s.S["entry"], c.born or fs)
                if not ok: s.refusals[info] = s.refusals.get(info, 0) + 1; continue
                f["nx"] = info; f["system"] = fl; f["dip"] = None; cands.append((sc, c, f)); continue
            if fl in ("tourney_dip", "win70"):  # "win70" = tourney_dip + w70_mc_max_sol (research/win70-25nov.md); tourney_dip unchanged
                R = c.recent; w = [r for r in R if now - r[0] <= 60]
                bs = sum(r[2] for r in w if r[1]); ss = sum(r[2] for r in w if not r[1])
                hi5 = max([r[4] for r in R if now - r[0] <= 300] or [c.px]); dd = c.px / hi5 - 1 if hi5 else 0
                E3 = s.S["entry"]  # the tested values are the defaults; degen/sweep.py tries others
                # 25 Nov 07:10, night paper 0 trades in an hour: 2144 of 2219 refusals were "birth not seen". The public node drops
                # every ~30 s and a create log in the gap is lost, so most coins never got a birth time. Age is then counted from
                # the first trade this engine saw on the coin (a coin is at least that old).
                fs = s.first_seen.setdefault(c.mint, now); born = c.born or fs
                # 25 Nov 08:40 (Alex: "enter super fast"): a pullback forming (5%+ under the 5-min high) gets the ONE GMGN tab switched
                # to the coin and its gate read now, so the buy is only the clicks (measured live: switch + gate ~2.9 of the 5.8 s).
                if s.hands and dd <= -0.05 and c.mint not in s.armed and s.S.get("arm_pages"): s._arm(c)
                # "up 1.5x" is a PRICE multiple of the launch (px x 1e9 = 28 SOL at birth on every curve); mc_sol is 2x that on a mayhem coin
                if not (now - born >= E3.get("td_min_age_s", 60) and c.px * 1e9 >= E3.get("td_launch_x", 1.5) * E3.get("launch_mc_sol", 28)
                        and -E3.get("td_depth_max", 0.30) <= dd <= -E3.get("td_depth_min", 0.15) and bs - ss > E3.get("td_net60", 0) and bs + ss >= E3.get("td_vol60", 2)):
                    k = ("td: under 60 s old" if now - born < E3.get("td_min_age_s", 60) else
                         "td: not up 1.5x" if c.px * 1e9 < E3.get("td_launch_x", 1.5) * E3.get("launch_mc_sol", 28) else
                         "td: not 15-30% under the 5-min high" if not (-E3.get("td_depth_max", 0.30) <= dd <= -E3.get("td_depth_min", 0.15)) else "td: flow")
                    s.refusals[k] = s.refusals.get(k, 0) + 1; continue
                # Alex 25 Nov 05:50: "you have to watch the coin a bit to enter the dip, not just enter wild dip". Watched: since the
                # 5-min high, no new low for dip_confirm_s, price back dip_bounce above that low, buyers ahead in the last 10 s.
                # 25 Nov 08:10, the chart pictures of the 4 worst and 4 best replay trades: every loser was bought inside a run of red
                # 15 s candles (a falling knife), every winner while green candles were lifting it. td_green: the last CLOSED 15 s
                # candle is green and closes above the high of the one before it.
                # 25 Nov 09:00, the -$7 paper rug (5oCbWP): top 07:44, lower highs, red volume growing for 5 min, and the bot bought the
                # bounce two seconds before it went to zero. An experienced trader never buys into distribution: core.phase reads it.
                if E3.get("td_phase"):
                    ph = phase(c, now)
                    if ph[0] in ("distribution", "dead"):
                        s.refusals["td: " + ph[0]] = s.refusals.get("td: " + ph[0], 0) + 1; continue
                # 25 Nov 09:10, research (skills/scalp/research/youtube-25nov.md): buy/sell >= 1.6 over 5 min; dip only on a higher low.
                if E3.get("td_bs5"):
                    b5 = sum(r[2] for r in R if r[1] and now - r[0] <= 300); s5 = sum(r[2] for r in R if not r[1] and now - r[0] <= 300)
                    if b5 < E3["td_bs5"] * max(s5, 1e-9):
                        s.refusals["td: buy/sell 5m low"] = s.refusals.get("td: buy/sell 5m low", 0) + 1; continue
                if E3.get("td_higher_low"):
                    k = [b for b in c.c15 if b[0] + 15 <= now and b[0] >= (th[0] if (th := max((r for r in R if now - r[0] <= 300), key=lambda r: r[4], default=None)) else now) - 15]
                    if len(k) < 6 or not (min(b[3] for b in k[-4:]) > min(b[3] for b in k[:-4])):
                        s.refusals["td: no higher low"] = s.refusals.get("td: no higher low", 0) + 1; continue
                # 25 Nov 10:10, R4 from the winning-wallet study (research/winners-25nov.md): winners buy the FIRST pullback, 18-29 s
                # after the high, while 30+ wallets are buying. td_hi_age_max: the 5-min high is at most this many s old;
                # td_buyers60: at least this many different buyers in the last 60 s.
                if E3.get("td_hi_age_max") or E3.get("td_buyers60"):
                    th2 = max((r for r in R if now - r[0] <= 300), key=lambda r: r[4], default=None)
                    nb = len({r[3] for r in R if r[1] and now - r[0] <= 60})
                    if (E3.get("td_hi_age_max") and (not th2 or now - th2[0] > E3["td_hi_age_max"])) or nb < E3.get("td_buyers60", 0):
                        s.refusals["td: not a fresh crowded pullback"] = s.refusals.get("td: not a fresh crowded pullback", 0) + 1; continue
                if E3.get("td_green"):
                    k = [b for b in c.c15 if b[0] + 15 <= now][-2:]
                    if len(k) < 2 or not (k[1][4] > k[1][1] and k[1][4] > k[0][2]):
                        s.refusals["td: no green turn"] = s.refusals.get("td: no green turn", 0) + 1; continue
                cs = s.S["entry"].get("dip_confirm_s", 0)
                if cs:
                    th = max((r for r in R if now - r[0] <= 300), key=lambda r: r[4], default=None)
                    after = [r for r in R if th and r[0] >= th[0]]
                    lo = min((r[4] for r in after), default=c.px); old = [r[4] for r in after if now - r[0] > cs]
                    b10 = sum(r[2] for r in R if r[1] and now - r[0] <= 10); s10 = sum(r[2] for r in R if not r[1] and now - r[0] <= 10)
                    if not (old and min(old) <= lo and c.px >= lo * (1 + s.S["entry"].get("dip_bounce", 0.02)) and b10 > s10):
                        s.refusals["dip not settled yet"] = s.refusals.get("dip not settled yet", 0) + 1; continue
                # 25 Nov 08:50 (Alex: "when you get rugged, see why"): 5oCbWP filled -103% (stop at -28%, then to zero inside the 8 s
                # exit). Its holders were unknown: the stream sees holdings only for coins watched from birth (dev/top10 None on 7 of 8
                # night trades). So the chain is asked: the 20 largest accounts, the biggest (curve / pool) left out; the other top 10
                # holding more than td_top10_max of the supply is a rug setup -> refused. Cached 5 min a coin.
                h = s._holders_bg(c.mint, now)
                if h == -2.0: s.refusals["td: holders pending"] = s.refusals.get("td: holders pending", 0) + 1; continue
                if h == -1.0: s.refusals["td: holders unreadable (let through)"] = s.refusals.get("td: holders unreadable (let through)", 0) + 1; h = None  # 25 Nov 13:40: Helius AND the public node answer 429 to every getTokenLargestAccounts, so refusing on a failed read stopped ALL trades; the stream rug checks still apply
                if h is not None and h > E3.get("td_top10_max", 0.30):
                    s.refusals["td: top 10 wallets hold %d%%+" % int(E3.get("td_top10_max", 0.30) * 100)] = s.refusals.get("td: top 10 wallets hold %d%%+" % int(E3.get("td_top10_max", 0.30) * 100), 0) + 1; continue
                f["top10_chain"] = h
                if fl == "win70" and c.mc_sol > E3.get("w70_mc_max_sol", 1000):  # 25 Nov win70 study: above 1000 SOL mc the fresh crowded pullback stopped winning
                    s.refusals["win70: mc over the cap"] = s.refusals.get("win70: mc over the cap", 0) + 1; continue
                f["dip"] = {"from_5m_high": round(dd, 3), "net60": round(bs - ss, 2), "vol60": round(bs + ss, 2)}; f["system"] = fl
                cands.append((sc, c, f)); continue
            # THE LAW (Alex, 24 Nov: "only on a VALID price drop"): no valid dip, no trade, whatever the system says
            rug_only = s.S["entry"].get("filters") == "rug_only"  # Desk 25 Nov: take every signal, rug vetoes only (core.risk)
            if not valid_dip(c, now, ctx) and not rug_only:
                d = ctx.get("dip")  # a pullback is forming after a real move: get its GMGN page ready
                if s.hands and d and d["depth"] >= 0.05 and c.mint not in s.armed: s._arm(c)
                s.refusals["no valid dip"] = s.refusals.get("no valid dip", 0) + 1; continue
            # Alex 24 Nov 15:40 after ANvsL4 (-15%): "you go on stupid coins, you don't go on the good volume". ANvsL4 had run 10x,
            # was 43% off its top (a dump, not a dip), buyers only 50% and +0.07 SOL net in the last minute. So, all from settings:
            E2 = s.S["entry"]; d = ctx.get("dip") or {}
            why_no = ("volume too thin" if f.get("vol60", 0) < E2.get("min_vol60_sol", 5) else
                      "buyers not ahead" if f.get("buy_share60", 0) < E2.get("min_buy_share60", 0.6) else
                      "no money flowing in" if f.get("net60", 0) < E2.get("min_net60_sol", 0.5) else
                      "a dump, not a dip" if d.get("depth", 0) > E2.get("dip_max_depth", 0.30) else
                      "already ran too far" if d.get("low") and d["peak"] / d["low"] > E2.get("dip_max_run", 4.0) else None)
            if rug_only: why_no = None
            if why_no: s.refusals[why_no] = s.refusals.get(why_no, 0) + 1; continue
            if system == "calc":  # the calculated decision (degen/model.py): P(this scalp ends net positive) from every feature
                import model as MD, numpy as np
                fv = MD.featvec(c, now, f, ctx, s.book); pr = float(MD.prob(s.M["model"], np.array([[fv[k] for k in s.M["feats"]]], float))[0])
                f["p_win"] = round(pr, 3)
                if pr < s.M["thr"]: s.refusals["model said no"] = s.refusals.get("model said no", 0) + 1; continue
            elif system != "valid_dip" and not rug_only and not fires(system, c, now, ctx): s.refusals["system said no"] = s.refusals.get("system said no", 0) + 1; continue
            f["dip"] = {k: (round(v, 10) if isinstance(v, float) else v) for k, v in (ctx.get("dip") or {}).items() if k not in ("B", "P")}; f["system"] = system
            cands.append((sc, c, f))
        cands.sort(key=lambda x: -x[0])
        for sc, c, f in cands: s._enter(c, now, sc, f)
    def _save_open(s):
        """The open paper/live positions on disk (DEGEN_TMP/degen-open.json): 25 Nov bug hunt, the container restarts about
        hourly and every restart dropped what was open (night book Rockstar at 05:37; wide book 3 positions at 07:59 and 3 at
        08:33 UTC): never closed, never journaled, never in the day P&L. Live, that is tokens held with nothing selling them."""
        if s.mode not in ("dry", "live"): return
        L = [{"mint": q.mint, "sym": q.sym, "t": q.t, "px": q.px, "size": q.size, "why": q.why, "best": q.best, "state": q.state,
              "last_px": (s.book.coins[q.mint].px if q.mint in s.book.coins else q.px), "mc_sol": (s.book.coins[q.mint].mc_sol if q.mint in s.book.coins else None),
              # inspector round 5: live also needs what the sell and the P&L read (tokens held, the $ on the Buy, the wallet before)
              "tokens": getattr(q, "tokens", None), "buy_usd": getattr(q, "buy_usd", None), "bal_before": getattr(q, "bal_before", None), "fill_px": getattr(q, "fill_px", None), "pslip_in": getattr(q, "pslip_in", None)}
             for q in list(s.pos.values()) if q.state != "closed"] + list(s.orphans)
        try: json.dump(L, open(OPEN + ".tmp", "w"), default=str); os.replace(OPEN + ".tmp", OPEN)
        except OSError: pass
    def restore_open(s, now):
        """At start: the positions the last run left open. Paper: back in the book, exits run on the next trades (the honest
        result: still holding, so the price after the restart is the price we get). Live: logged and journaled as held tokens."""
        try: L = json.load(open(OPEN))
        except (OSError, ValueError): return
        for o in L:
            sl = None
            if s.mode == "live":
                # inspector round 5 (sim): a live position open at a restart was only logged, no exit watched the tokens, and the
                # next _save_open wrote [] so the second restart forgot it entirely. It now gets a slot (a GMGN tab) and the
                # normal exits; the sell reads the holding on the coin's page. Only if no slot is free is it kept as an orphan.
                sl = s.hands.free(o["mint"]) if s.hands else None
                if not sl:
                    log(f"STILL HOLDING from before the restart: {o.get('sym') or o['mint'][:6]} ({o['mint']}), entry {o['px']:.4g}: no free GMGN slot, no exit watches it")
                    s.orphans.append(o); s._write({"event": "orphan", "at": athens(now), "mint": o["mint"], "sym": o.get("sym"), "entry_at": athens(o["t"]), "mode": s.mode}); continue
            q = Position(o["mint"], o.get("sym"), o["t"], o["px"], o.get("size", s.S["size_sol"]), o.get("why") or {}); q.best = o.get("best", o["px"]); q.state = "open"; q.restored = True; q.pslip_in = o.get("pslip_in")
            # inspector round 9: the paper exit fills at the first print after the exit latency, or after 30 s at the last price.
            # A restored coin is a stub carrying the price from BEFORE the restart (and a graduate's pool is unknown again until
            # read), so 3vL8VT and G9UUj2 (wide book, 09:40 and 11:58) closed 38 s after the restart at that old price, no print
            # seen since. restored_t marks the restart: the 30 s fallback waits for a print after it (settle_paper).
            q.restored_t = now
            if sl:
                sl.busy = True; q.slot = sl; q.tokens = o.get("tokens"); sl.have = q.tokens or None
                for k in ("buy_usd", "bal_before", "fill_px"): setattr(q, k, o.get(k))
                s._write({"event": "resumed", "at": athens(now), "mint": q.mint, "sym": q.sym, "entry_at": athens(q.t), "tokens": q.tokens, "tab": sl.tab, "mode": s.mode})
            c = s.book.coins.get(q.mint)
            if c is None:  # a stub until the coin trades again (it may be under track_from_usd now), so the time exit still runs
                from core import Coin
                c = s.book.coins[q.mint] = Coin(q.mint, now); c.sym = q.sym; c.px = o.get("last_px") or q.px; c.mc_sol = o.get("mc_sol") or 0.0
            s.pos[q.mint] = q
            log(f"restored open {'LIVE' if sl else 'paper'} position {q.sym or q.mint[:6]} from before the restart (entry {athens(q.t)}): the exits watch it")
        if s.mode == "live": s._save_open()
    def _day_from_journal(s, d):
        """The day's P&L and the coins lost on, from this mode's journal lines of Athens day d: they survive a restart."""
        pnl, lost = 0.0, set()
        try:
            with open(s.journal) as fh:
                for l in fh:
                    try: r = json.loads(l)
                    except ValueError: continue
                    if r.get("event") == "trade" and r.get("mode") == s.mode and str(r.get("at", "")).startswith(d) and not r.get("blind"):
                        pnl += r.get("pnl_sol") or 0.0
                        if (r.get("net") or 0) < 0: lost.add(r.get("mint"))
        except OSError: pass
        return pnl, lost
    # ---------- entries ----------
    def _holders_bg(s, mint, now):
        """25 Nov 12:35: the holder read (with 429 retries and the shared pace: up to ~4 s) ran INSIDE the tick, under the lock, so
        a busy Helius could hold up every coin's check and the exits. Now a read runs in a background thread; the coin waits
        ("pending") and is judged on a later tick from the cache. At most 3 reads at once."""
        # review 25 Nov: _holders answers None in a replay WITHOUT caching it, so every replayed coin stayed "holders pending"
        # forever and every tourney_dip replay made 0 trades (rec2: 117 pending, 0 trades). A replay has no holder read.
        if s.mode == "replay": return None
        H = s.__dict__.setdefault("hold_cache", {})
        if mint in H and now - H[mint][0] < 300: return H[mint][1]
        F = s.__dict__.setdefault("hold_flight", set())
        if mint not in F and len(F) < 3:
            F.add(mint)
            def run():
                try: s._holders(mint, now)
                finally: F.discard(mint)
            threading.Thread(target=run, daemon=True).start()
        return -2.0
    def _holders(s, mint, now):
        """Share of the supply held by the 10 largest accounts after the biggest one (the curve or the pool), from the RPC."""
        if s.mode == "replay": return None  # today's holders say nothing about a recorded moment
        H = s.__dict__.setdefault("hold_cache", {})
        if mint in H and now - H[mint][0] < 300: return H[mint][1]
        # 25 Nov 10:00 inspector: three paper books asking Helius for the same coins hit 429 (5 in 2 min), and a failed read let
        # the coin through unchecked. The books share one cache file now, and a 429 is retried once after 0.7 s.
        SH = "/tmp/degen-holders.json"
        try:
            C = json.load(open(SH)); c0 = C.get(mint)
            if c0 and time.time() - c0[0] < 300: H[mint] = (now, c0[1]); return c0[1]
        except (OSError, ValueError): C = {}
        try:
            import stream as STR
            # 25 Nov 12:25: three books still hit 429 (66 refusals in 4 min). All books now share one pace: one holder read per
            # 0.4 s across processes (a timestamp file), and a 429 is retried 3 times with a growing wait.
            PACE = "/tmp/degen-holders-pace"
            for k in range(4):
                try:
                    w = 0.4 - (time.time() - os.path.getmtime(PACE)) if os.path.exists(PACE) else 0
                    if w > 0: time.sleep(w)
                    open(PACE, "w").close()
                    v = STR.http_json(STR.RPC_HTTP, {"jsonrpc": "2.0", "id": 1, "method": "getTokenLargestAccounts", "params": [mint]})["result"]["value"]; break
                except Exception as e:
                    if k < 3 and "429" in str(e): time.sleep(0.6 * (k + 1)); continue
                    raise
            a = sorted((x.get("uiAmount") or 0 for x in v), reverse=True)
            c0 = s.book.coins.get(mint); sup = STR.supply(bool(c0 and c0.mayhem))  # inspector 25 Nov: a mayhem mint holds 2e9 tokens, not 1e9
            h = round(sum(a[1:11]) / max(sup, sum(a)), 4)  # pump.fun supply is 1e9 tokens (stream.SUPPLY); a non-pump mint can be larger
        except Exception as e: log(f"holders {mint[:6]}: {e}"); h = -1.0  # -1 = the read failed: the entry is refused (inspector 25 Nov 11:00)
        # review 25 Nov: a failure was popped from the cache and read again on the next tick (4 calls each with the 429 retries):
        # CFJ2xJ was read 136 times in 33 min while the node answered 429. A failure is now kept 30 s, then read again.
        H[mint] = (now - 270 if h == -1.0 else now, h)
        if h is not None and h >= 0:
            try:
                C = {k: v for k, v in C.items() if time.time() - v[0] < 600}; C[mint] = (time.time(), h)
                json.dump(C, open(SH + f".{os.getpid()}", "w")); os.replace(SH + f".{os.getpid()}", SH)
            except OSError: pass
        return h
    def _mem(s):
        if not hasattr(s, "memory"):
            import memory as MM; s.MM = MM; s.memory = MM.Memory.load() if s.mode != "replay" else MM.Memory()
        return s.memory
    def _recall(s, why):
        try: return s._mem().recall(s.MM.vec(why))
        except Exception as e: log(f"memory recall: {e}"); return None
    def _learn(s, rec):
        try: s._mem().learn(s.MM.vec(rec["in"]), rec["net"], s.MM.MEM if s.mode in ("dry", "live") else None)
        except Exception as e: log(f"memory learn: {e}")
    def _can_enter(s):
        if os.path.exists(STOP): return "kill switch /tmp/degen-stop"
        if s.book.now < getattr(s, "wallet_hold", 0): return "wallet short: re-checked every 2 min"
        if s.day_pnl <= -s.S["daily_loss_sol"]:
            if not s.stopped_logged:
                s.stopped_logged = True; log(f"DAILY STOP: {s.day_pnl:+.4f} SOL today (limit -{s.S['daily_loss_sol']} SOL). No new trades until tomorrow (Athens).")
                s._write({"event": "daily_stop", "at": athens(s.book.now), "day_pnl_sol": round(s.day_pnl, 5), "limit_sol": s.S["daily_loss_sol"], "mode": s.mode})
            return f"daily stop: {s.day_pnl:+.3f} SOL today"
        if len(s.pos) + len(s.pending) >= s.S["max_concurrent"]: return "all slots full"
        return None
    def _grok(s, mint):
        """Grok's X-side verdict (MEME <CA>: play / wait / avoid), a SLOW veto read from a cache file that a Grok worker fills
        (grok-supercomputer skill); never on the hot path. Asks are queued for coins armed or lost on."""
        # bug hunt 26 Nov: a replay read the live verdict file against the wall clock, so a recorded coin was refused on a verdict
        # Grok gave hours AFTER the recorded moment (look-ahead; the same replay traded differently on another day). A verdict
        # counts from its own time on, for 6 h, on the clock of the stream (the wall clock live, the recorded one in a replay).
        now = s.book.now if s.mode == "replay" else time.time()
        try:
            V = json.load(open(s.S.get("grok_veto_file", os.path.join(GROK_DIR, "degen-grok-veto.json"))))
            v = V.get(mint)
            if v and 0 <= now - v.get("at", 0) < 6 * 3600: return v.get("verdict")
        except (OSError, ValueError): pass
        return None
    def _ask_grok(s, mint):
        if mint in s.asked: return
        s.asked.add(mint)
        try: open(os.path.join(GROK_DIR, "degen-grok-ask.txt"), "a").write(mint + "\n")
        except OSError: pass
    def _enter(s, c, now, sc, f):
        if c.mint in s.lost_today: s.refusals["lost on it today"] = s.refusals.get("lost on it today", 0) + 1; return  # Alex: no re-entry into a loser
        if s.S.get("grok_veto", True) and s._grok(c.mint) == "avoid":
            s.refusals["grok avoid"] = s.refusals.get("grok avoid", 0) + 1; return
        no = s._can_enter()
        if no: s.refusals[no.split(":")[0]] = s.refusals.get(no.split(":")[0], 0) + 1; return
        why = {"score": sc, "mc_usd": f["mc_usd"], "ret60": f["ret60"], "buy_share60": round(f["buy_share60"], 2), "net60_sol": round(f["net60"], 2), "buyers120": f["uniq_buyers120"],
               "from_hi5m": round(f["from_hi5m"], 3), "exp_move": f.get("exp_move"), "xs15": f.get("xs15"), "xs1m": f.get("xs1m"), "prog": c.prog, "src": c.src,
               "dev_pct": f["dev_pct"], "top10_pct": f["top10_pct"], "early_pct": f["early_pct"], "system": f.get("system"), "dip": f.get("dip"), "p_win": f.get("p_win"), "kol_buyers5m": f.get("kol_buyers5m"),
               "px_sig": c.px, "nx": f.get("nx"), "top10_chain": f.get("top10_chain")}
        mr = s._recall(why)  # muscle memory: how did the most similar past entries end? (logged; gates only with memory_gate)
        if mr:
            why["memory"] = {"exp_net": round(mr[0], 4), "win": round(mr[1], 2), "k": mr[2]}
            if s.S.get("memory_gate") and mr[0] < s.S.get("memory_thr", 0.0):
                s.refusals["memory says no"] = s.refusals.get("memory says no", 0) + 1; return
        # review 25 Nov: the cooldown was set BEFORE the memory gate, so a coin the memory refused was then counted as "cooldown"
        # for 5-10 min (the real block hidden) and skipped even when the memory would have let it through a minute later
        c.cool = now + s.S["entry"]["cooldown_s"]
        try: open(WHY, "w").write(json.dumps({"at": athens(now), "mint": c.mint, "sym": c.sym, "why": why}, default=str) + "\n")
        except OSError: pass
        if not s.hands:  # paper
            s.pending[c.mint] = {"mint": c.mint, "sym": c.sym, "due": now + s.S["entry_latency_s"], "why": why, "t": now, "px_eff": c.px}
            if s.mode == "dry": log(f"PAPER BUY {c.sym or c.mint[:6]} mc ${f['mc_usd']:,} {f.get('dip')}")
            return
        sl = s.hands.free(c.mint)
        if not sl: s.refusals["slot busy"] = s.refusals.get("slot busy", 0) + 1; return
        sl.busy = True; s.pending[c.mint] = {"mint": c.mint, "sym": c.sym, "due": 1e18, "why": why, "t": now}
        log(f"BUY {c.sym or c.mint[:6]} score {sc} mc ${f['mc_usd']:,} (tab {sl.tab})")
        t_wall = time.time(); s._job(lambda: s._live_buy(sl, c, why, t_wall))
    def _live_buy(s, sl, c, why, t_sig):
        G = s.S["gate"]
        try:
            px0 = c.px; mx = s.S["entry"].get("max_chase", 0.03)
            chase = lambda: (f"price ran {c.px / px0 - 1:+.1%} since the signal (max {mx:.0%}): not chasing" if px0 and c.px / px0 - 1 > mx else None)
            try: have, sol, busd = sl.buy(c.mint, s.S["pick"], G, check=chase)
            except Exception as e:
                # inspector round 5 (sim): a buy that landed after buy()'s 30 s wait (or whose holding read kept failing) was logged
                # "NOT bought" and dropped, with the tokens in the wallet and nothing selling them. After the Buy press the coin's
                # holding is read again for up to DEGEN_LATE_S; tokens found there are a position like any other.
                if "buy_pressed" not in sl.T: raise
                log(f"  {c.sym or c.mint[:6]}: no holding after the Buy press ({str(e)[:120]}): reading the wallet for a late fill")
                have = sl.late_holding(c.mint, float(os.environ.get("DEGEN_LATE_S", 90)))
                if not have: raise
                sol, busd = sl.buy_sol, sl.last_buy_usd
                s._write({"event": "late_fill", "at": athens(s.book.now), "mint": c.mint, "sym": c.sym, "tokens": have, "after_s": round(time.time() - sl.T["buy_pressed"], 1), "mode": s.mode})
            with s.lock:
                s.pending.pop(c.mint, None); p = Position(c.mint, c.sym, s.book.now, c.px, sol, why); p.tokens = have; p.slot = sl; p.state = "open"; p.buy_usd = busd; s.pos[c.mint] = p; s._save_open()
                # where the seconds went (s from the signal) and what the wait cost: the stream price at the signal vs now, and
                # the real fill (SOL paid / tokens held: GMGN fee, slippage and the wait, all in) vs the stream price now
                p.lat = {k: round(v - t_sig, 1) for k, v in sl.T.items()}; p.bal_before = sl.last_balance
                p.fill_px = sol / have if have else None; px_sig = why.get("px_sig")
                p.drift = round(c.px / px_sig - 1, 4) if px_sig else None; p.slip_in = round(p.fill_px / c.px - 1, 4) if p.fill_px and c.px else None
                if p.fill_px and c.px and not (0.5 < p.fill_px / c.px < 2): p.slip_in = None  # a holding read wrong (K/M), not a price
            log(f"  bought {c.sym or c.mint[:6]}: {have:g} tokens for {sol:g} SOL at ~{c.px:.4g} (signal to holding confirmed {time.time() - t_sig:.1f} s: {p.lat}; price moved {p.drift if p.drift is not None else '?'} since the signal, fill vs stream {p.slip_in})")
            s._job(sl.prep_sell)  # Sell tab + 100% pressed now, so the exit is one read and one click
        except Exception as e:
            with s.lock: s.pending.pop(c.mint, None)
            sl.busy = False; why_no = str(e)[:300]; log(f"  NOT bought {c.sym or c.mint[:6]}: {why_no}")
            sl.idle(close="did not load" in why_no or "could not open" in why_no)  # a stuck page is closed; a good warm tab is kept
            # audit 24 Nov 14:10: a refused coin was tried again the next second (4pf9 13 times in 11 s, 6fgDx 5 times), and each
            # try opens GMGN in a tab on Alex's laptop and loads it. A refused coin rests: the gate (holders, top 10...) 10 min,
            # anything else 1 min; a short wallet holds all buys 2 min (GMGN cannot buy anything until it is topped up).
            E = s.S["entry"]; cd = E.get("cooldown_gate_s", 600) if why_no.startswith("gate") else E.get("cooldown_refused_s", 60)
            with s.lock:
                c.cool = max(c.cool, s.book.now + cd)
                if why_no.startswith("wallet"): s.wallet_hold = s.book.now + 120
            s._write({"event": "refused", "at": athens(s.book.now), "mint": c.mint, "sym": c.sym, "why": why_no, "mode": s.mode})
    def _warm(s, now):
        """Keep ONE warm GMGN tab (gmgn.Slot.idle explains why): load it on a live coin at the start, and again 2 min after a
        failure. Never during a trade, never a second tab."""
        if not s.hands or now < getattr(s, "warm_next", 0): return
        import gmgn
        if not gmgn.KEEP: return
        if s.pos or s.pending: return
        live = [c for c in s.book.coins.values() if now - c.last_t < 10 and s.S["mc_min_usd"] <= s.book.usd(c.mc_sol) <= s.S["mc_max_usd"]]
        if not live: return
        c = max(live, key=lambda c: c.last_t)
        sl = next((x for x in s.hands.slots if x.tab is None and not x.busy), None)
        if sl:
            s.warm_next = now + 120; sl.busy = True; log(f"warming the GMGN tab on {c.sym or c.mint[:6]} (one cold load, then coins switch in the page)")
            def run():
                try: took = sl.warm(c.mint); log(f"  GMGN tab {sl.tab} warm in {took} s")
                except Exception as e: log(f"  GMGN warm-up failed: {str(e)[:160]} (again in 2 min)")
                finally: sl.busy = False
            s._job(run); return
        old = [x for x in s.hands.slots if x.tab is not None and not x.busy and now - getattr(x, "fresh_t", now) > s.S.get("tab_refresh_s", 180)]
        for x in old[:1]:  # one quiet coin switch every 3 min keeps the page's live data flowing (see gmgn.Slot.refresh)
            x.busy = True; x.fresh_t = now
            def run(x=x):
                try: x.refresh(c.mint)
                except Exception as e: log(f"  GMGN tab refresh failed: {str(e)[:120]}"); x.idle(close=True)
                finally: x.busy = False
            s._job(run)
        for x in s.hands.slots:
            if x.tab is not None and not hasattr(x, "fresh_t"): x.fresh_t = now
    def _arm(s, c):
        if s.hands and not s.S.get("arm_pages", False): s._ask_grok(c.mint); return  # 24 Nov: pre-loading coin pages lagged the laptop; the page loads at the buy
        s.armed = {m: t for m, t in s.armed.items() if s.book.now - t < 600}  # audit: armed never emptied -> arming stopped for good after 21
        sl = s.hands.free(None) if s.hands else None
        if not sl or len(s.armed) > 20: return
        s.armed[c.mint] = s.book.now; sl.busy = True; s._ask_grok(c.mint)
        def run():
            try: g = sl.arm(c.mint, s.S["gate"]); log(f"  armed {c.sym or c.mint[:6]} on tab {sl.tab}: {g['bad'] or 'gate clean'}"); (sl.undrawn() if not s.pos else None)
            except Exception as e: log(f"  arm {c.mint[:6]} failed: {e}")
            finally: sl.busy = False
        s._job(run)
    def _slip(s, c, size):
        """Our own order against this coin's measured impact, the tournament's model (tourney.Coin.slip): the average fill moves
        exp(k * size / 2) against us, k = the median |ln(px / previous px)| per SOL of its last 50 prints of >= 0.02 SOL. On a curve
        coin that is the exact constant-product slippage (tournament fills vs the curve formula: ratio 1.02 over 918 entries).
        Forensic review 26 Nov: the night books booked 0.5 SOL at the bare stream price, 0.5-0.9% a round trip too good."""
        R = list(c.recent)[-51:]; K = []
        for a, b in zip(R, R[1:]):
            if b[2] >= 0.02 and a[4] and b[4]: K.append(abs(math.log(b[4] / a[4])) / b[2])
        # inspector 26 Nov 05:00: no print of >= 0.02 SOL in the last 5 min (a coin restored after a restart is an empty stub, a
        # quiet coin) booked 0.0% for 0.8 SOL: 3 of the first 30 slipped fills. None here; _close then uses the other leg's slip.
        if not K: return None
        k = sorted(K)[len(K) // 2]
        return math.exp(min(k * size / 2, 1.0))
    def _paper_fill(s, p, c, now, px=None):
        s.pending.pop(p["mint"], None)
        if not c or not c.px: return
        px = px or p.get("px_eff") or c.px
        # 25 Nov bug hunt: live refuses the click when the price ran more than max_chase since the signal (_live_buy); paper filled
        # anyway, so 13 of 62 main-book paper trades (7/31 loose, 13/47 wide) were buys the live engine would never have made.
        px0, mx = (p.get("why") or {}).get("px_sig"), s.S["entry"].get("max_chase", 0.03)
        if px0 and px / px0 - 1 > mx:
            k = "paper: price ran past max_chase"; s.refusals[k] = s.refusals.get(k, 0) + 1
            c.cool = max(c.cool, now + s.S["entry"].get("cooldown_refused_s", 60))
            s._write({"event": "refused", "at": athens(now), "mint": c.mint, "sym": c.sym, "why": f"price ran {px / px0 - 1:+.1%} since the signal (max {mx:.0%}): not chasing", "mode": s.mode})
            return
        # the position starts at the moment the order landed (signal + latency), at the price then; the rules (TP/SL) read that
        # price, the P&L also pays our own slippage on it (pslip_in)
        q = Position(p["mint"], p["sym"], min(now, p.get("due", now)), px, s.S["size_sol"], p["why"]); q.state = "open"; q.pslip_in = s._slip(c, s.S["size_sol"]); s.pos[p["mint"]] = q; s._save_open()
        # review 25 Nov: the BUY toast popped at the signal, so Alex also saw buys the book then refused (price ran past max_chase:
        # 6 in the wide book). It pops at the paper fill now.
        if s.mode == "dry" and "--show" in A:  # Alex 25 Nov 12:10: "I don't see any notifications": every paper buy pops too
            def popbuy(n=c.sym or c.mint[:6], sz=s.S["pick"], mc=(p.get("why") or {}).get("mc_usd") or 0):
                try:
                    import gtapop, gmgn, toast; gtapop.AG = gmgn.AG
                    toast.toast(f"BUY {n}", "#4da3ff", f"{arg('--variant') or 'r4'} · {sz:g} SOL · MC ${mc:,}")
                except Exception as e: log(f"popup buy: {e}")
            s._job(popbuy)
    # ---------- exits ----------
    def _exit(s, q, c, now, why):
        q.state = "closing"; q.exit_reason = why
        if not s.hands:
            q.exit_due = now + s.S["exit_latency_s"]; q.exit_eff = c.px; q.exit_ready = False
            def fill():  # paper: the price in effect when the sell lands (decision + latency, chain time), else the last price
                # bug hunt 26 Nov: with no print after the due moment (the 30 s fallback) the price is the same last print, but the
                # exit was stamped 30 s+ later (hold_s, the journal "at" and its Athens day, the cooldown). It landed at its due moment.
                q.exit_px = q.exit_eff if q.exit_ready else c.px
                q.exit_t = q.exit_due if q.exit_ready or not getattr(q, "blind", False) else s.book.now
                q.pslip_out = s._slip(c, q.size); s._close(q)
            s._after(q, c, fill); return
        log(f"SELL {q.sym or q.mint[:6]}: {why}"); t_dec = time.time()
        def run():
            try:
                q.slot.last_sell_usd = None; ok = q.slot.sell(q.mint); q.sell_usd = q.slot.last_sell_usd
                with s.lock: q.exit_px = c.px; q.exit_t = s.book.now
                T = q.slot.T; q.lat_sell = {"to_click": round(T["sell_clicked"] - t_dec, 1) if T.get("sell_clicked") else None, "to_sold": round(time.time() - t_dec, 1)}
                log(f"  sold {q.sym or q.mint[:6]}: decision to Sell click {q.lat_sell['to_click']} s, to sold {q.lat_sell['to_sold']} s")
                q.bal_after = q.slot.wallet_after(getattr(q, "bal_before", None)) if ok and getattr(q, "bal_before", None) is not None else None
                with s.lock:
                    if not ok:  # 25 Nov bug hunt: this booked a close at the stream price and dropped the position while the
                        # tokens were still in the wallet with no exit watching them. Now it stays open and the exit fires again.
                        log(f"  STILL HOLDING {q.sym or q.mint[:6]} after 5 min of sell attempts: the exit tries again")
                        s._write({"event": "sell_failed", "at": athens(s.book.now), "mint": q.mint, "sym": q.sym, "why": q.exit_reason, "mode": s.mode})
                        q.state = "open"; q.exit_reason = None; q.exit_px = None; q.exit_t = None; return
                    s._close(q)
            except Exception as e:
                log(f"  sell error {q.mint[:6]}: {e}: the exit tries again")
                with s.lock:  # inspector round 5: this left the position "closing" for good (exit_check only runs on "open")
                    if q.state == "closing" and q.mint in s.pos: q.state = "open"; q.exit_reason = None; q.exit_px = None; q.exit_t = None
            finally:
                # inspector round 5 (sim): the tab was freed after a FAILED sell too, so a new buy (or the arming) took the tab that
                # still held this coin and drove it to another coin while the next sell attempt drove it back: one tab, two
                # coins, Buy and Sell clicks interleaved. The slot is released only when the position is closed.
                if q.state == "closed": q.slot.busy = False; q.slot.idle()
        s._job(run)
    def _after(s, q, c, fill):
        s._waiting = getattr(s, "_waiting", []); s._waiting.append((q, c, fill))
    def settle_paper(s, now):
        w = getattr(s, "_waiting", [])
        for item in list(w):
            q, c, fill = item
            # restored position, nothing printed since the restart: wait up to 10 min for a real price, then close at the old one,
            # journaled "blind" (what it did while we were down is unknown)
            blind = getattr(q, "restored_t", None) is not None and c.last_t <= q.restored_t
            if now >= q.exit_due and (getattr(q, "exit_ready", c.last_t >= q.exit_due) or now >= q.exit_due + (600 if blind else 30)): q.blind = blind; fill(); w.remove(item)
    def _close(s, q):
        s.pos.pop(q.mint, None); s._save_open()
        if getattr(q, "restored", False): q.exit_reason += " (held across a restart)"
        psi, pso = getattr(q, "pslip_in", None), getattr(q, "pslip_out", None)  # paper only: our own slippage on both legs
        if not s.hands:  # paper: a leg with no measured impact pays the other leg's (same coin, same size: the two agree within 0.1-0.5%)
            if psi is None and pso: psi = q.pslip_in = pso
            if pso is None and psi: pso = q.pslip_out = psi
        gross = (q.exit_px / (pso or 1.0)) / (q.px * (psi or 1.0)) - 1; net = gross - s.S["cost_round_trip"]; pnl = q.size * net
        src = "stream prices - slippage - cost" if psi or pso else "stream prices - cost"
        bu, su = getattr(q, "buy_usd", None), getattr(q, "sell_usd", None)
        if bu and su is not None and s.book.sol_usd:  # live: the dollars GMGN showed on the Buy and the Sell actually pressed
            pnl = (su - bu) / s.book.sol_usd; net = (su - bu) / bu; src = "GMGN Buy/Sell buttons"
        wb, wa = getattr(q, "bal_before", None), getattr(q, "bal_after", None); pnl_w = round(wa - wb, 5) if wb is not None and wa is not None else None
        # the wallet's SOL before the buy and after the sell is the real result (fees, tip, tax, slippage on both legs); the
        # button $ are quotes (the Sell $ is tokens x price before the sell's own fee). Used when it agrees with the buttons within
        # 30% of the size (another trade on the same wallet in between would not)
        if pnl_w is not None and s.S["max_concurrent"] == 1 and abs(pnl_w - pnl) <= 0.3 * q.size: pnl = pnl_w; net = pnl_w / q.size; src = "GMGN wallet SOL before/after"
        # inspector round 10: a blind close (restored paper position, no print since the restart) is priced at the pre-restart
        # price, so its result is unknown. It was still added to the day P&L, the toast's total, the coins-lost list and the muscle
        # memory (memory.jsonl, which the loose book's gate reads). Like the tournament's blind rows: journaled, nothing else.
        blind = getattr(q, "blind", False)
        if not blind: s.day_pnl += pnl
        q.state = "closed"; s.closed.append(q)
        c = s.book.coins.get(q.mint)  # a coin that just cost money is left alone longer (inspector: DXkCsX traded 7 times in 25 min)
        if c: c.cool = max(c.cool, (q.exit_t or s.book.now) + (s.S["entry"]["cooldown_loss_s"] if net < 0 else s.S["entry"]["cooldown_s"]))
        if net < 0 and not blind: s.lost_today.add(q.mint)
        if net < 0 and s.mode != "replay" and not blind: s._ask_grok(q.mint)  # before any re-entry, Grok reads X on this coin
        rec = {"event": "trade", "at": athens(q.exit_t), "mint": q.mint, "sym": q.sym, "mode": s.mode, "entry_at": athens(q.t), "hold_s": round(q.exit_t - q.t),
               "entry_px": q.px, "exit_px": q.exit_px, "gross": round(gross, 4), "net": round(net, 4), "sol": q.size, "pnl_sol": round(pnl, 5),
               "pnl_usd": round(pnl * s.book.sol_usd, 2), "pnl_from": src, "buy_usd": bu, "sell_usd": su, "sol_usd": s.book.sol_usd, "out": q.exit_reason, "in": q.why, "day_pnl_sol": round(s.day_pnl, 5),
               "lat_buy_s": getattr(q, "lat", None), "lat_sell_s": getattr(q, "lat_sell", None), "drift_sig_to_hold": getattr(q, "drift", None), "fill_px": getattr(q, "fill_px", None),
               "slip_in": getattr(q, "slip_in", None), "paper_slip": [round(psi - 1, 4) if psi else None, round(pso - 1, 4) if pso else None], "wallet_before": wb, "wallet_after": wa, "pnl_wallet_sol": pnl_w}
        if blind: rec["blind"] = True; q.exit_reason += " (blind: no print since the restart)"; rec["out"] = q.exit_reason
        s._write(rec)
        if blind:
            if s.mode != "replay": log(f"CLOSED {q.sym or q.mint[:6]} {q.exit_reason}: off the day P&L, the toasts and the memory")
            return
        s._learn(rec)  # muscle memory (degen/memory.py): every real close is remembered
        # review 25 Nov: the toast is an HTTP call to the agent line (up to 35 s) and ran inline: in paper it stalled the stream loop
        # and every other open position's exit; live it ran under s.lock from the sell thread. A background job now.
        if s.hands or (s.mode == "dry" and "--show" in A): s._job(lambda r=rec: s._popup(r))  # Alex 25 Nov: paper trades on his screen too
        if s.mode != "replay": log(f"CLOSED {q.sym or q.mint[:6]} {q.exit_reason}: net {net:+.1%} = {pnl:+.4f} SOL (${rec['pnl_usd']:+.2f}), today {s.day_pnl:+.4f} SOL")
    def _popup(s, rec):
        try:
            import gtapop, gmgn
            gtapop.AG = gmgn.AG  # the same line the hands use (the simulation's local line in tests)
            if "SOL count-up" not in gtapop.POPUP:  # the shared pop-up counts up one $ figure; SOL + $ count up together here
                anchor = "if (money) {"
                if anchor not in gtapop.POPUP: raise RuntimeError("gtapop pop-up changed: no money anchor")
                gtapop.POPUP = gtapop.POPUP.replace(anchor, "if (money && /SOL/.test(t)) { /* SOL count-up */ const t0 = performance.now(); const tick = (n) => { const k = Math.min(1, (n - t0) / 1100); big.textContent = t.replace(/\\d[\\d,]*\\.?\\d*/g, (m) => (parseFloat(m.replace(/,/g, '')) * k).toFixed((m.split('.')[1] || '').length)); if (k < 1) requestAnimationFrame(tick); }; requestAnimationFrame(tick); } else " + anchor, 1)
            u, sol = rec["pnl_usd"], rec["pnl_sol"]; name = rec["sym"] or rec["mint"][:6]; sg = "+" if u >= 0 else "−"
            # Alex: SOL and dollars together, on whatever he watches (gtapop attaches inside the full-screen element)
            # Alex 25 Nov 12:30: "1,000 trades = 1,000 notifications; smaller and on the side, like the timer": a side toast (toast.py)
            import toast
            book = arg("--variant") or ("r4" if s.mode == "dry" else "LIVE")
            r = toast.toast(f"{sg}{abs(sol):.4f} SOL · {sg}${abs(u):,.2f}", "#5fd35f" if u >= 0 else "#ff4d5e", ("PAID · " if u >= 0 else "STOPPED · ") + name
                # bug hunt 26 Nov: the toast runs as a background job, so s.day_pnl read here already held the closes made since
                # (5 positions at once in the night books) or was reset by the Athens day turn: the total of THIS close is in rec
                + f" · {book} · total {'+' if rec['day_pnl_sol'] >= 0 else '−'}{abs(rec['day_pnl_sol']):.3f} SOL")
            if isinstance(r, str) and r.startswith("toast failed"): log(r)
            if isinstance(r, str) and r.startswith("popup failed"): log(r)
        except Exception as e: log(f"popup: {e}")
    def _write(s, rec):
        try:
            with open(s.journal, "a") as f: f.write(json.dumps(rec, default=str) + "\n")
        except OSError as e: log(f"journal: {e}")
    # ---------- background jobs (the cursor takes seconds; the stream never waits for it, except in a replay) ----------
    # review 25 Nov: _job runs from worker threads too (the sell thread's _close queues the toast) while busy() rebuilt the list
    # on the main thread, so a job appended in between was dropped and the replay could end (killing it) before it ran
    _jl = threading.Lock()
    def _job(s, fn):
        th = threading.Thread(target=fn, daemon=True); th.start()
        with s._jl: s.jobs.append(th)
    def busy(s):
        with s._jl: s.jobs = [j for j in s.jobs if j.is_alive()]; return bool(s.jobs)
    def status(s, extra=None):
        with s.lock: return s._status(extra)  # bug hunt 26 Nov: live, the buy/sell threads change s.pos under the lock while this
        # iterated it bare ("dictionary changed size during iteration"); status() is outside run_live's try, so that ended the engine
    def _status(s, extra=None):
        st = {"at": athens(time.time()), "mode": s.mode, "coins": len(s.book.coins), "in_range": sum(1 for c in s.book.coins.values() if s.S["mc_min_usd"] <= s.book.usd(c.mc_sol) <= s.S["mc_max_usd"]),
              "open": [{"sym": q.sym, "mint": q.mint, "entry": q.px, "now": (s.book.coins.get(q.mint).px if s.book.coins.get(q.mint) else None), "state": q.state} for q in s.pos.values()],
              "closed": len(s.closed), "day_pnl_sol": round(s.day_pnl, 5), "refusals": s.refusals, "sol_usd": s.book.sol_usd, **(extra or {})}
        if s.pos: s._save_open()
        try: json.dump(st, open(STATUS + ".tmp", "w"), default=str); os.replace(STATUS + ".tmp", STATUS)
        except OSError: pass
        return st

def report(E):
    T = E.closed
    def part(L):
        if not L: return {"trades": 0}
        n = [(q.exit_px / (getattr(q, "pslip_out", None) or 1.0)) / (q.px * (getattr(q, "pslip_in", None) or 1.0)) - 1 - E.S["cost_round_trip"] for q in L]  # as _close books it
        return {"trades": len(L), "win_rate": round(sum(1 for x in n if x > 0) / len(L), 3), "avg_net": round(sum(n) / len(n), 4), "median_net": round(sorted(n)[len(n) // 2], 4),
                "sum_sol_at_size": round(sum(n) * E.S["size_sol"], 4), "avg_hold_s": round(sum(q.exit_t - q.t for q in L) / len(L)),
                "exits": {k: sum(1 for q in L if q.exit_reason.split(" ")[0] == k) for k in sorted({q.exit_reason.split(" ")[0] for q in L})}}
    h = len(T) // 2
    import proof
    return {"all": part(T), "first_half": part(T[:h]), "second_half": part(T[h:]), "refusals": E.refusals, "events": E.n_events, "cost_round_trip": E.S["cost_round_trip"], "settings_sha": proof.settings_sha(E.S)}

def run_replay(path, S, journal, hands=None, mode="replay"):
    E = Engine(S, hands, journal, mode); last = None
    for kind, o in ST.read_rec(path):
        t = o["t"]
        if last is None: last = t
        while last + 1 <= t:  # every second of stream time
            last += 1; E.book.now = max(E.book.now, last); E.tick(last); E.settle_paper(last)
            while hands and E.busy(): time.sleep(0.05)  # the cursor works in real seconds; the recorded stream waits for it
        E.on_event(kind, o); E.settle_paper(t)
        while hands and E.busy(): time.sleep(0.05)
    while hands and E.busy(): time.sleep(0.05)
    return E

def run_live(S, hands, mode, hours):
    q = queue.Queue(maxsize=200000); t0 = time.time()
    def emit(k, o):
        try: q.put_nowait((k, o))
        except queue.Full: pass
    src = ST.PumpPortalStream(emit, S["pumpportal_key"], log) if S.get("source") == "pumpportal" and S.get("pumpportal_key") else ST.ChainStream(emit, log)
    threading.Thread(target=lambda: asyncio.run(src.run(lambda: hours and time.time() - t0 > hours * 3600)), daemon=True).start()
    E = Engine(S, hands, JOURNAL, mode); last_sol = 0; last_st = 0; last_ping = 0
    E.restore_open(time.time())
    def ping():  # measured 24 Nov: the first line call after a quiet spell took 4.7 s, the next ones 0.33 s; keep it warm
        try: import gmgn; gmgn.line({"type": "ping"}, 8)
        except Exception: pass
    log(f"degen {mode}: {'chain' if isinstance(src, ST.ChainStream) else 'pumpportal'} stream, ${S['mc_min_usd']:,}-${S['mc_max_usd']:,}, max {S['max_concurrent']} at once, daily stop {S['daily_loss_sol']} SOL")
    while not hours or time.time() - t0 < hours * 3600:
        if time.time() - last_sol > 600:
            u = ST.sol_usd(); last_sol = time.time() if u else time.time() - 570  # bug hunt 26 Nov: a failed read left the
            if u: E.book.sol_usd = u  # default $140 (SOL is ~$71) on every mc filter and $ figure for 10 min; it is asked again in 30 s
        try:
            k, o = q.get(timeout=0.2); o["t"] = time.time() if k == "trade" else o.get("t", time.time())
            E.on_event(k, o)
        except queue.Empty: pass
        except Exception as e: log(f"event error: {e}")  # audit: one stray error ended the live engine
        now = time.time(); E.book.now = max(E.book.now, now)
        if hands and now - last_ping > 20: last_ping = now; threading.Thread(target=ping, daemon=True).start()
        try: E.tick(now); E.settle_paper(now)
        except Exception as e: log(f"tick error: {e}")
        if now - last_st > 10:
            last_st = now; st = E.status({"stream": src.n, "queue": q.qsize()})
            if int(now) % 300 < 10: log(f"status: {st['coins']} coins, {st['in_range']} in range, open {len(st['open'])}, closed {st['closed']}, today {st['day_pnl_sol']:+.4f} SOL, stream {src.n}")

if __name__ == "__main__":
    if REPLAY:
        # review 25 Nov: S.update replaced a whole section, so --override '{"entry": {"td_buyers60": 0}}' dropped every other entry
        # key (filters fell back to "full" and crashed on min_trades60). Sections merge one level, like the paper variants.
        for k, v in json.loads(arg("--override", "{}")).items(): S[k] = {**S[k], **v} if isinstance(v, dict) and isinstance(S.get(k), dict) else v
        jr = arg("--journal", os.path.join(TMP, "degen-replay-journal.jsonl"))
        if os.path.exists(jr) and "--keep-journal" not in A: os.remove(jr)
        hands = None
        if "--live" in A:  # the simulation: the recorded stream, the real cursor code, on stand-in pages through a local line
            # 25 Nov 05:36: run without the stand-ins, this bought 3 OLD recorded coins on Alex's REAL GMGN wallet. Never again:
            # the simulation runs only when both lines point at this machine (test/sim.mjs sets them).
            if not all(re.match(r"https?://(127\.0\.0\.1|localhost)[:/]", os.environ.get(k, "")) for k in ("AGENT_LINE", "DEGEN_GMGN_BASE")):
                log("SIM REFUSED: AGENT_LINE and DEGEN_GMGN_BASE must point at 127.0.0.1 stand-ins (run it through test/sim.mjs)"); sys.exit(2)
            import gmgn; hands = gmgn.Hands(S["max_concurrent"] + S.get("spare_tabs", 0), log)  # spare tabs pre-load the coin page + gate, so a buy is clicks only (24 Nov: 61 s signal->holding lost 29%)
        E = run_replay(REPLAY, S, jr, hands, "sim" if hands else "replay")
        R = report(E); print(json.dumps(R, indent=1))
        if arg("--report"): json.dump(R, open(arg("--report"), "w"), indent=1)
        sys.exit(0)
    hands = None
    if LIVE:  # the live gate (degen/proof.py, audit 24 Nov): no real SOL on an unverified assumption
        import proof
        ok, why = proof.check(S, JOURNAL, arg("--proof", os.path.join(HERE, "reports", "live-proof.json")))
        if not ok:
            order = arg("--alex-order")
            if not order:
                log("LIVE REFUSED, not proven: " + "; ".join(why) + ' (only Alex can override: --alex-order "<his words>")'); sys.exit(2)
            rec = {"event": "live_without_proof", "at": athens(time.time()), "alex": order, "why": why, "mode": "live"}
            with open(JOURNAL, "a") as f: f.write(json.dumps(rec) + "\n")
            log(f"live WITHOUT proof on Alex's order: {order!r}; unproven: " + "; ".join(why))
        import gmgn; hands = gmgn.Hands(S["max_concurrent"] + S.get("spare_tabs", 0), log)  # spare tabs pre-load the coin page + gate, so a buy is clicks only (24 Nov: 61 s signal->holding lost 29%)
    if not LIVE and "--night" in A:  # Alex 25 Nov 06:00: "all night ... fake money ... show me on my screen". Paper at the real numbers
        # measured live (signal to holding 7.9 s, sell 7-8 s, ~7% round trip at 0.1 SOL), several coins at once, no day stop.
        # 25 Nov inspector: only "pick" was set, but a paper fill books s.S["size_sol"] (0.1), so the books said "0.5 SOL" and
        # journaled every trade, the day P&L and the toasts at 0.1 SOL ("sol": 0.1 in paper-wide.jsonl). The paper size is the pick.
        S.update({"pick": S.get("night_pick", 0.1), "size_sol": S.get("night_pick", 0.1), "max_concurrent": 5, "daily_loss_sol": 99, "entry_latency_s": 8, "exit_latency_s": 8, "cost_round_trip": S.get("night_cost", 0.07)})
        log(f"NIGHT PAPER: {S['pick']} SOL, 5 coins at once, 8 s in / 8 s out, {S['cost_round_trip']:.0%} cost, no orders")
        # Alex 25 Nov 10:00: "you have so many strict rules that you cannot trade ... find the golden spot ... keep training".
        # Several paper books run side by side, each with its own rules (--variant NAME: settings "paper_variants"), own journal
        # and status (DEGEN_TMP / DEGEN_JOURNAL set by up.sh); all of them teach the one muscle memory.
        vn = arg("--variant")
        if vn:
            V = S.get("paper_variants", {}).get(vn, {})
            for k, v in V.items():
                if isinstance(v, dict) and isinstance(S.get(k), dict): S[k] = {**S[k], **v}
                else: S[k] = v
            log(f"PAPER VARIANT {vn}: {json.dumps(V)}")
        # inspector round 9: the log said only size and cost, so which rule set a book ran (R4 or a variant) could not be read from it
        E0, X0 = S["entry"], S["exit"]
        log(f"RULES: {E0.get('filters')}, 5-min high <= {E0.get('td_hi_age_max') or 'any'} s old, {E0.get('td_buyers60') or 0}+ buyers in 60 s, "
            f"{E0.get('td_depth_min', 0.15):.0%}-{E0.get('td_depth_max', 0.30):.0%} under the high; exit TP {X0['tp']:+.0%} / SL {X0['sl']:+.0%} / {X0['max_hold_s']} s; "
            f"memory gate {'on at ' + format(S.get('memory_thr', 0.0), '+.0%') if S.get('memory_gate') else 'off'}")
    run_live(S, hands, "live" if LIVE else "dry", float(arg("--hours", 0)))
