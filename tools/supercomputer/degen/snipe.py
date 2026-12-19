# SNIPE · conviction memecoin picks with big targets (Alex 25 Nov 2026: "Snipe the coin then, you and Grok, but with extensive research.")
#
# Why: the scalper lost because a ~7% round trip is bigger than a 60 s move (scalp/SKILL.md: outside review, Cupsey, desk, port).
# Few trades, each one researched, each one aimed at +61.8% / +100% / +161.8% (the gmgn-fib golden ladder), so 7% is small
# against the move. PAPER until the paper picks prove it (Alex 25 Nov: "Only on proven data will you trade, otherwise no").
#
# The loop
#   1. CANDIDATES  every pump.fun / PumpSwap trade from the chain (stream.py, the existing firehose node) builds a 60-min tape per
#                  coin; a coin that is fresh but alive (volume, unique buyers, buyers >= sellers, still trading in the last 5 min)
#                  becomes a candidate. Grok's FRESH / HOT plays (grokworker.py -> degen-grok-play.json) are candidates too.
#   2. RESEARCH    a dossier per candidate: DexScreener (age, cap, liquidity, txns), RugCheck (mint/freeze, top holders, insider
#                  networks, risks, LP), pump.fun (the dev's other coins: how they ended), Helius (bundles in the creation slot,
#                  dev wallet age), GeckoTerminal (1m candles -> 1m/5m structure, last 300 trades -> buyers/sellers/KOLs), the
#                  tape (5/15/60 min volume trend, dev sells, KOL wallets from kols.json), Grok on X ("MEME <CA>").
#                  Then hard checks (any one fails = no) and a 0-100 score, every point with its reason.
#   3. ENTRY       score >= settings snipe.min_score and every hard check clean. 0.1 SOL, 1-2 positions, day floor -0.3 SOL.
#   4. EXITS       golden ladder: 38.2% at +61.8%, 23.6% at +100%, 23.6% at +161.8%, the last 14.6% trailed; stop -35% (to break-even
#                  after the first rung, to +61.8% after the second); max hold 3 h; out at once on a dev sell or a Grok "avoid".
#   5. PROOF       paper fills at decision + 9 s from real prices (tape, Helius mint socket, DexScreener), 7% round trip on every
#                  pick. --live refuses until proof.check_paper() passes (>= 10 closed picks, net positive after cost) or Alex
#                  orders it by name (--alex-order "<his words>"). The live executor is NOT wired: a passed gate still exits.
#
#   python3 degen/snipe.py                     paper sniper (no browser, no tab, no order: only HTTP reads and sockets)
#   python3 degen/snipe.py --backtest REC.jsonl.gz [--from-score N]   the tape part of the score + the ladder on a recording
#   python3 degen/snipe.py --status            the paper book so far
#   stop new entries: touch /tmp/snipe-stop     log: /tmp/snipe.log    status: /tmp/snipe-status.json
#
# Helius (key in /root/.helius_key, never printed or logged): measured 25 Nov, the pump firehose is ~450 msg/s, ~800 KB/s, which at
# Helius's 2 credits per 0.1 MB would be ~1.4M credits a day (the free plan is 1M a MONTH). So the firehose never goes through
# Helius. Helius is used for (a) 1-credit RPC reads per dossier and (b) one logsSubscribe per OPEN position (~4 KB/s measured on a
# live coin, ~7K credits a day if held all day). Every call and every byte is counted against settings snipe.helius_daily_credits
# (default 25,000/day = 750K/month); past it, Helius is simply not used until the next UTC day.
import asyncio, collections, concurrent.futures as cf, datetime as dt, json, os, queue, re, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import stream as ST

A = sys.argv[1:]
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SETTINGS = os.path.join(HERE, "settings.json")
JOURNAL = arg("--journal", os.environ.get("SNIPE_JOURNAL", os.path.join(ROOT, ".claude", "skills", "trading-why", "snipe-journal.jsonl")))
TMP = os.environ.get("DEGEN_TMP", "/tmp")
STOP, STATUS = os.path.join(TMP, "snipe-stop"), os.path.join(TMP, "snipe-status.json")
GROK_ASK, GROK_VETO, GROK_PLAY = (os.path.join(TMP, f) for f in ("degen-grok-ask.txt", "degen-grok-veto.json", "degen-grok-play.json"))
DATA = os.environ.get("SNIPE_DATA", "/home/user/degen-rec")
CREDITS = os.path.join(DATA, "helius-credits-snipe.json")  # the tourney recorder meters its own use in helius-credits.json
try:  # bug hunt 26 Nov: a fixed +2 h put every snipe and tournament time (signal_athens, the board, the day floor) one hour
    # off from 28 Mar 2027 (EEST, +3), as engine.py already fixed on 25 Nov
    from zoneinfo import ZoneInfo; ATHENS = ZoneInfo("Europe/Athens")
except Exception: ATHENS = dt.timezone(dt.timedelta(hours=2))
def athens(t): return dt.datetime.fromtimestamp(t, ATHENS).strftime("%Y-%m-%d %H:%M:%S")
def aday(t): return dt.datetime.fromtimestamp(t, ATHENS).strftime("%Y-%m-%d")

DEFAULTS = {
    "size_sol": 0.1, "max_open": 2, "daily_floor_sol": -0.3, "cost_round_trip": 0.07, "entry_lag_s": 9, "exit_lag_s": 9,
    "min_score": 70, "stop": -0.35, "ladder": [[0.618, 0.382], [1.0, 0.236], [1.618, 0.236]], "trail": 0.236, "max_hold_s": 10800,
    "cand": {"mc_min_usd": 30000, "mc_max_usd": 3000000, "vol15_sol": 30, "buyers15": 30, "vol5_sol": 6, "buy_ratio15": 1.0,
             "track_from_usd": 15000, "cooldown_s": 2700, "research_every_s": 30, "grok_play_max_age_s": 1800},
    "age_min_s": 900, "age_max_s": 21600, "grok_wait_s": 480, "recheck_drop": -0.15,
    "helius_daily_credits": 25000, "dexscreener_poll_s": 15,
}
def load_settings(path=SETTINGS):
    try: S = json.load(open(path)).get("snipe", {})
    except (OSError, ValueError): S = {}
    out = json.loads(json.dumps(DEFAULTS)); out.update({k: v for k, v in S.items() if k != "cand"}); out["cand"].update(S.get("cand", {}))
    return out

_log_lock = threading.Lock()
def log(m):
    with _log_lock: print(time.strftime("%H:%M:%S"), m, flush=True)

# ---------------------------------------------------------------- HTTP and the Helius meter
def _key():
    try: return open("/root/.helius_key").read().strip()
    except OSError: return ""
HKEY = _key()
def clean(s):  # nothing that carries the key ever reaches a log or the journal
    s = str(s); return s.replace(HKEY, "***") if HKEY else s

class Meter:
    """Helius credits used today (UTC day, as Helius bills): 1 per RPC call, 2 per 0.1 MB of socket data. Persisted."""
    def __init__(s, cap, path=CREDITS):
        s.cap, s.path, s.lock = cap, path, threading.Lock()
        try: s.d = json.load(open(path))
        except (OSError, ValueError): s.d = {}
    def _today(s): return time.strftime("%Y-%m-%d", time.gmtime())
    def used(s): return s.d.get(s._today(), {}).get("credits", 0.0)
    def ok(s, need=1): return s.used() + need <= s.cap
    def add(s, credits, calls=0, bytes_=0):
        with s.lock:
            r = s.d.setdefault(s._today(), {"credits": 0.0, "calls": 0, "bytes": 0})
            r["credits"] += credits; r["calls"] += calls; r["bytes"] += bytes_
            if r["calls"] % 20 == 0 or bytes_:
                try:
                    os.makedirs(os.path.dirname(s.path), exist_ok=True); json.dump(s.d, open(s.path + ".tmp", "w")); os.replace(s.path + ".tmp", s.path)
                except OSError: pass

def get_json(url, body=None, timeout=15, tries=2):
    last = None
    for i in range(tries):
        try:
            q = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                       headers={"content-type": "application/json", "user-agent": "snipe/1", "accept": "application/json"})
            return json.load(urllib.request.urlopen(q, timeout=timeout))
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503): time.sleep(2 + 3 * i); continue
            raise
        except Exception as e: last = e; time.sleep(1)
    raise last

class Sources:
    """Every outside read a dossier makes. Each returns None (not a guess) when the source did not answer."""
    def __init__(s, meter): s.meter = meter; s.gt_lock = threading.Lock(); s.gt_last = 0.0
    def helius(s, method, params):
        if not HKEY or not s.meter.ok(1): return None
        try:
            r = get_json(f"https://mainnet.helius-rpc.com/?api-key={HKEY}", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
            s.meter.add(1, calls=1); return r.get("result")
        except Exception as e:
            s.meter.add(1, calls=1); log(f"helius {method}: {clean(e)[:80]}"); return None
    def gt(s, path):  # GeckoTerminal free API (30/min on paper, 429s seen at ~25/min 25 Nov): one call every 3 s across all threads
        with s.gt_lock:
            w = 3.0 - (time.time() - s.gt_last)
            if w > 0: time.sleep(w)
            s.gt_last = time.time()
        try: return get_json("https://api.geckoterminal.com/api/v2" + path)
        except Exception as e: log(f"geckoterminal {path[:50]}: {str(e)[:60]}"); return None
    def dexscreener(s, mint):
        try: return (get_json(f"https://api.dexscreener.com/latest/dex/tokens/{mint}") or {}).get("pairs") or []
        except Exception: return None
    def rugcheck(s, mint):
        try: return get_json(f"https://api.rugcheck.xyz/v1/tokens/{mint}/report", timeout=25)
        except Exception as e: log(f"rugcheck: {str(e)[:60]}"); return None
    def dev_coins(s, creator):
        try: return get_json(f"https://frontend-api-v3.pump.fun/coins?creator={creator}&limit=50&offset=0")
        except Exception: return None

# ---------------------------------------------------------------- the tape (pure, no network: live, backtest and tests share it)
class Tape:
    """60 minutes of trades per coin that has mattered (>= track_from_usd once), plus creates (creator, birth slot) and early buyers."""
    def __init__(s, C, kols, sol_usd=140.0):
        s.C, s.kols, s.sol_usd = C, kols, sol_usd
        s.tr = {}       # mint -> deque of (t, buy, sol, px, user, sig)
        s.px = {}       # mint -> (t, px, mc_sol, src)
        s.born = {}     # mint -> (t, creator, slot, sym)
        s.early = {}    # mint -> {slot: n trades} for the first 3 slots after birth
        s.dev_sells = collections.defaultdict(float)
        s.seen = collections.OrderedDict()
        s.first = {}    # mint -> first trade time on this tape
    def on_create(s, o):
        s.born[o["mint"]] = (o["t"], o.get("creator"), o.get("slot"), o.get("sym"))
        if len(s.born) > 200000:
            for k in list(s.born)[:50000]: s.born.pop(k, None)
    def on_trade(s, o, force=False):
        sig = o.get("sig")
        if sig:
            if sig in s.seen: return False  # the same swap from the firehose and the Helius mint socket
            s.seen[sig] = 1
            if len(s.seen) > 50000: s.seen.popitem(last=False)
        m, t = o["mint"], o["t"]
        b = s.born.get(m)
        if b and b[2] is not None and o.get("slot") is not None and 0 <= o["slot"] - b[2] <= 2:
            e = s.early.setdefault(m, {}); e[o["slot"] - b[2]] = e.get(o["slot"] - b[2], 0) + 1
        if b and o.get("user") == b[1] and not o["buy"]: s.dev_sells[m] += o["sol"]
        if o["px"] > 0: s.px[m] = (t, o["px"], o["mc_sol"], o["src"])
        if m not in s.tr:
            if not force and o["mc_sol"] * s.sol_usd < s.C["track_from_usd"]: return True
            s.tr[m] = collections.deque(); s.first[m] = t
        s.tr[m].append((t, o["buy"], o["sol"], o["px"], o.get("user"), sig)); return True
    def prune(s, now, keep=(), age=3600):
        for m in list(s.tr):
            d = s.tr[m]
            while d and d[0][0] < now - age: d.popleft()
            if not d and m not in keep: s.tr.pop(m, None); s.first.pop(m, None)
    def flow(s, m, now, w):
        d = s.tr.get(m) or ()
        x = [r for r in d if r[0] >= now - w]
        bu = {r[4] for r in x if r[1]}; se = {r[4] for r in x if not r[1]}
        return {"vol": sum(r[2] for r in x), "n": len(x), "buys": sum(1 for r in x if r[1]), "sells": sum(1 for r in x if not r[1]),
                "buyers": len(bu), "sellers": len(se), "kols": sorted({s.kols[r[4]] for r in x if r[1] and r[4] in s.kols})}
    def bars(s, m, now, sec=60, n=60):
        d = s.tr.get(m) or (); out = {}
        for r in d:
            if r[0] < now - sec * n or r[3] <= 0: continue
            k = int(r[0] // sec) * sec; b = out.get(k)
            if b is None: out[k] = [k, r[3], r[3], r[3], r[3], r[2]]
            else: b[2] = max(b[2], r[3]); b[3] = min(b[3], r[3]); b[4] = r[3]; b[5] += r[2]
        return [out[k] for k in sorted(out)]
    def candidates(s, now, cool):
        """Fresh but alive: in cap range, real volume and many distinct buyers in 15 min, buyers >= sellers, still trading now."""
        C, out = s.C, []
        for m, d in s.tr.items():
            if m in cool or not d or now - s.first.get(m, now) < 300: continue  # 5 min on this tape before a 15-min read means anything
            p = s.px.get(m)
            if not p or not (C["mc_min_usd"] <= p[2] * s.sol_usd <= C["mc_max_usd"]): continue
            f15 = s.flow(m, now, 900)
            if f15["vol"] < C["vol15_sol"] or f15["buyers"] < C["buyers15"] or f15["buyers"] < C["buy_ratio15"] * f15["sellers"]: continue
            if s.flow(m, now, 300)["vol"] < C["vol5_sol"]: continue
            out.append((f15["vol"], m))
        return [m for _, m in sorted(out, reverse=True)]

# ---------------------------------------------------------------- chart and score (pure)
def chart(b1):
    """1m bars [t,o,h,l,c,v] (any unit) -> structure read: run from the 60m low, distance from the high, 5m higher lows, volume trend."""
    if len(b1) < 10: return None
    lo = min(b[3] for b in b1); hi = max(b[2] for b in b1); c = b1[-1][4]
    b5 = []
    for b in b1:
        k = int(b[0] // 300) * 300
        if b5 and b5[-1][0] == k: x = b5[-1]; x[2] = max(x[2], b[2]); x[3] = min(x[3], b[3]); x[4] = b[4]; x[5] += b[5]
        else: b5.append([k, b[1], b[2], b[3], b[4], b[5]])
    last6 = b5[-7:]
    hl = sum(1 for i in range(1, len(last6)) if last6[i][3] >= last6[i - 1][3])
    t_end = b1[-1][0]
    v = lambda mins: sum(b[5] for b in b1 if b[0] > t_end - mins * 60)
    span = max(1, (t_end - b1[0][0]) / 60 + 1)
    return {"run_from_low": c / lo if lo > 0 else None, "from_high": c / hi - 1 if hi > 0 else None, "hl5": hl, "n5": len(last6) - 1,
            "vol5_rate_vs_60": (v(5) / 5) / (sum(b[5] for b in b1) / span) if sum(b[5] for b in b1) > 0 else 0, "bars": len(b1),
            "ret15": c / next((b[4] for b in b1 if b[0] >= t_end - 15 * 60), c) - 1}

def score(D, S):
    """(score, points [(n, reason)], fails [reason]). D is the dossier. Missing data scores 0, never as a pass."""
    pts, fails = [], []
    def p(n, why): pts.append((n, why))
    rc, ds, fl, ch, dv, gk = D.get("rugcheck") or {}, D.get("market") or {}, D.get("flow") or {}, D.get("chart") or {}, D.get("dev") or {}, D.get("grok") or {}
    # ---- hard checks
    if not rc: fails.append("no RugCheck report (missing data is a no)")
    else:
        if rc.get("mint_authority"): fails.append("mint authority still set")
        if rc.get("freeze_authority"): fails.append("freeze authority still set")
        if rc.get("rugged"): fails.append("RugCheck marks it rugged")
        for r in rc.get("danger") or (): fails.append(f"RugCheck danger: {r}")
        if (rc.get("insider_pct") or 0) > 0.15: fails.append(f"insider networks hold {rc['insider_pct']:.0%}")
        if (rc.get("top10_pct") or 0) > 0.30: fails.append(f"top 10 hold {rc['top10_pct']:.0%}")
        if (rc.get("dev_pct") or 0) > 0.05: fails.append(f"dev holds {rc['dev_pct']:.1%}")
    if D.get("dev_sold_sol", 0) > 0.05: fails.append(f"dev sold {D['dev_sold_sol']:.2f} SOL on the tape")
    if dv.get("rugs", 0) >= 2: fails.append(f"dev has {dv['rugs']} earlier coins that pumped then died")
    if dv.get("coins", 0) >= 5 and dv.get("best_ath_usd", 0) < 100000: fails.append(f"serial deployer: {dv['coins']} coins, none ever over $100K")
    if ((D.get("bundle") or {}).get("slot0_tx") or 0) >= 8: fails.append(f"{D['bundle']['slot0_tx']} transactions in the creation slot (bundle)")
    if gk.get("verdict") == "avoid": fails.append("Grok: avoid")
    age = ds.get("age_s")
    if age is None: fails.append("age unknown")
    elif not (S["age_min_s"] <= age <= S["age_max_s"]): fails.append(f"age {age / 60:.0f} min outside {S['age_min_s'] // 60}-{S['age_max_s'] // 60} min")
    if ds.get("src") == "amm" and (ds.get("liq_usd") or 0) < 15000: fails.append(f"pool liquidity ${ds.get('liq_usd') or 0:,.0f} < $15K")
    if ch:
        if ch.get("from_high") is not None and ch["from_high"] < -0.5: fails.append(f"dumping: {ch['from_high']:.0%} from the 60m high")
        if ch.get("run_from_low") and ch["run_from_low"] > 10: fails.append(f"late: {ch['run_from_low']:.1f}x from the 60m low")
    else: fails.append("no chart (fewer than 10 one-minute bars)")
    # ---- points (max 100)
    tr = ch.get("vol5_rate_vs_60") or 0
    if tr >= 1.5: p(10, f"volume accelerating: last 5 min at {tr:.1f}x the 60-min rate")
    elif tr >= 1.0: p(5, f"volume holding: last 5 min at {tr:.1f}x the 60-min rate")
    br, bu = fl.get("buyers15", 0), fl.get("sellers15", 0)
    if bu and br / bu >= 1.3: p(10, f"{br} buyers vs {bu} sellers in 15 min")
    elif br >= bu and br: p(5, f"{br} buyers vs {bu} sellers in 15 min")
    if br >= 100: p(10, f"{br} distinct buyers in 15 min")
    elif br >= 50: p(6, f"{br} distinct buyers in 15 min")
    elif br >= 25: p(3, f"{br} distinct buyers in 15 min")
    h = rc.get("holders") or 0
    if h >= 500: p(8, f"{h} holders")
    elif h >= 200: p(5, f"{h} holders")
    elif h >= 100: p(2, f"{h} holders")
    if age and h:
        g = h / (age / 60)
        if g >= 5: p(7, f"holders growing {g:.1f}/min since launch")
        elif g >= 2: p(4, f"holders growing {g:.1f}/min since launch")
    if ch.get("n5", 0) >= 3 and ch.get("hl5", 0) >= max(3, ch["n5"] - 2): p(7, f"5m structure: {ch['hl5']}/{ch['n5']} higher lows")
    if ch.get("from_high") is not None and ch["from_high"] >= -0.2: p(6, f"{ch['from_high']:.0%} from the 60m high: trend intact")
    rl = ch.get("run_from_low")
    if rl and 1.5 <= rl <= 4: p(7, f"{rl:.1f}x from the 60m low: early in the trend")
    elif rl and 4 < rl <= 10: p(2, f"{rl:.1f}x from the 60m low: getting late")
    k = fl.get("kols") or []
    if len(k) >= 2: p(10, f"KOL wallets in: {', '.join(k[:4])}")
    elif k: p(5, f"KOL wallet in: {k[0]}")
    v = gk.get("verdict")
    if v == "play": p(15, "Grok: play (real posters on X)")
    elif v == "wait" and re.search(r"organic", gk.get("text", ""), re.I) and not re.search(r"organic or paid:\s*(paid|unknown)", gk.get("text", ""), re.I): p(6, "Grok: wait, X looks organic")
    elif v == "wait": p(3, "Grok: wait")
    if rc:
        if (rc.get("top10_pct") or 1) < 0.15: p(4, f"top 10 hold only {rc['top10_pct']:.0%}")
        if ds.get("src") == "curve" or (rc.get("lp_locked_pct") or 0) >= 99: p(3, "liquidity locked (curve or burned LP)")
        if (rc.get("dev_pct") or 1) < 0.02 and D.get("dev_sold_sol", 0) <= 0.05: p(3, f"dev holds {rc['dev_pct']:.1%} and has not sold on the tape")
    return sum(n for n, _ in pts), pts, fails

def thesis(D, sc, pts, fails):
    m = D.get("market") or {}
    head = f"${D.get('sym') or D['mint'][:6]} ({D['mint'][:6]}..), {m.get('age_s', 0) / 60:.0f} min old, ${m.get('mc_usd', 0):,.0f} cap, {m.get('src', '?')}"
    good = "; ".join(w for _, w in sorted(pts, reverse=True)[:4]) or "nothing in its favour"
    bad = ("Fails: " + "; ".join(fails[:3]) + ".") if fails else "Every hard check is clean."
    return f"{head}. Score {sc}/100. For it: {good}. {bad} Grok: {(D.get('grok') or {}).get('verdict') or 'no answer'}."

# ---------------------------------------------------------------- the paper position: golden ladder, fills 9 s after each decision
class Position:
    def __init__(s, mint, S, t_dec, sym=None):
        s.mint, s.S, s.sym, s.t_dec = mint, S, sym, t_dec
        s.entry = None; s.t_in = None; s.left = 1.0; s.rung = 0; s.peak = None; s.stop = S["stop"]
        s.fills = []        # (t, frac, px, why)
        s.pending = []      # (due_t, frac, why)
        s.closed = False; s.last_px = None; s.tag = "pick"; s.extra = {}
        s.prev = None       # (t, px) of the last print before this one: the price in effect until the next print
    def _eff(s, due, t, px):
        """Bug hunt 26 Nov (the forensic fill fix of tourney.Trade, 26 Nov, never reached the ladder): an order sent at the decision
        fills at the price in effect at decision + lag, i.e. the last print at or before that moment, not the first print after it
        (on a quiet coin that was seconds to minutes later, after someone else's trade)."""
        return px if t == due or s.prev is None else s.prev[1]
    def on_price(s, t, px):
        """Every price this coin prints, in time order. Returns True when the position is fully closed."""
        if px <= 0 or s.closed: return s.closed
        s.last_px = px
        if s.entry is None:
            due = s.t_dec + s.S["entry_lag_s"]
            if t >= due: s.entry, s.t_in = s._eff(due, t, px), due; s.peak = max(s.entry, px)
            s.prev = (t, px)
            return False
        for p in list(s.pending):  # sells fill at the price in effect at decision + lag
            if t >= p[0]:
                s.pending.remove(p); s.fills.append((p[0], p[1], s._eff(p[0], t, px), p[2]))
        s.prev = (t, px)
        s.peak = max(s.peak, px); r = px / s.entry - 1
        if s.left > 1e-9:
            L = s.S["ladder"]
            while s.rung < len(L) and r >= L[s.rung][0] and s.left > 1e-9:
                f = min(L[s.rung][1], s.left); s._sell(t, f, f"rung {s.rung + 1} +{L[s.rung][0]:.1%}"); s.rung += 1
                s.stop = 0.0 if s.rung == 1 else L[s.rung - 2][0]  # after rung 1 -> break-even, after rung 2 -> +61.8%
            if s.left > 1e-9:
                if r <= s.stop: s._sell(t, s.left, f"stop {s.stop:+.1%}" if s.rung else f"stop {s.stop:.0%}")
                elif s.rung >= len(s.S["ladder"]) and px <= s.peak * (1 - s.S["trail"]): s._sell(t, s.left, f"trail -{s.S['trail']:.1%} off the peak")
                elif t - s.t_in >= s.S["max_hold_s"]: s._sell(t, s.left, f"max hold {s.S['max_hold_s'] // 3600} h")
        if s.left <= 1e-9 and not s.pending: s.closed = True
        return s.closed
    KEYS = ("mint", "sym", "t_dec", "entry", "t_in", "left", "rung", "peak", "stop", "fills", "pending", "closed", "last_px", "tag", "extra", "prev")
    def state(s): return {k: getattr(s, k, None) for k in s.KEYS}
    @classmethod
    def from_state(cls, d, S):
        q = cls(d["mint"], S, d["t_dec"], d.get("sym"))
        for k in cls.KEYS:
            if k in d: setattr(q, k, [tuple(x) for x in d[k]] if k in ("fills", "pending") else d[k])
        return q
    def force_exit(s, t, why):
        if s.entry is None: s.closed = True; s.fills = []; return
        if s.left > 1e-9: s._sell(t, s.left, why)
    def _sell(s, t, f, why): s.left -= f; s.pending.append((t + s.S["exit_lag_s"], f, why))
    def result(s):
        if s.entry is None or not s.fills: return None
        gross = sum(f * (px / s.entry - 1) for _, f, px, _ in s.fills)
        net = gross - s.S["cost_round_trip"]
        return {"gross": round(gross, 4), "net": round(net, 4), "pnl_sol": round(net * s.S["size_sol"], 5),
                "hold_s": int(s.fills[-1][0] - s.t_in), "peak": round(s.peak / s.entry - 1, 4),
                "fills": [{"at": athens(t), "frac": round(f, 3), "ret": round(px / s.entry - 1, 4), "why": w} for t, f, px, w in s.fills]}

# ---------------------------------------------------------------- the dossier (network)
def summarize_rugcheck(r):
    if not r: return None
    known = {k for k, v in (r.get("knownAccounts") or {}).items() if v.get("type") in ("AMM", "LOCKER")}
    curve = {m.get("pubkey") for m in r.get("markets") or ()} | {(m.get("liquidityA") or "") for m in r.get("markets") or ()}
    sup = 1e15  # pump.fun: 1e9 tokens x 6 decimals
    try: sup = float((r.get("token") or {}).get("supply") or sup)
    except (TypeError, ValueError): pass
    top = [h for h in r.get("topHolders") or () if h.get("owner") not in known and h.get("address") not in curve and h.get("owner") not in curve]
    ins = sum(float(n.get("currentHolding") or 0) for n in r.get("insiderNetworks") or ()) / sup if sup else 0
    lp = [((m.get("lp") or {}).get("lpLockedPct") or 0) for m in r.get("markets") or ()]
    cr = r.get("creator"); cb = float(r.get("creatorBalance") or 0)
    return {"mint_authority": r.get("mintAuthority"), "freeze_authority": r.get("freezeAuthority"), "rugged": bool(r.get("rugged")),
            "danger": [f"{x.get('name')} {x.get('value') or ''}".strip() for x in r.get("risks") or () if x.get("level") == "danger"],
            "warn": [x.get("name") for x in r.get("risks") or () if x.get("level") != "danger"],
            "top10_pct": round(sum(float(h.get("pct") or 0) for h in top[:10]) / 100, 4), "insider_pct": round(ins, 4),
            "insider_networks": len(r.get("insiderNetworks") or ()), "holders": r.get("totalHolders"), "lp_locked_pct": max(lp) if lp else None,
            "dev_pct": round(cb / sup, 4) if sup else None, "creator": cr, "score_normalised": r.get("score_normalised")}

def summarize_dev(coins, mint, now):
    if coins is None: return None
    other = [c for c in coins if c.get("mint") != mint]
    rugs = [c for c in other if (c.get("ath_market_cap") or 0) >= 50000 and (c.get("usd_market_cap") or 0) < 0.1 * (c.get("ath_market_cap") or 1)]
    return {"coins": len(other), "graduated": sum(1 for c in other if c.get("complete")), "rugs": len(rugs),
            "best_ath_usd": max([c.get("ath_market_cap") or 0 for c in other] or [0]),
            "recent_24h": sum(1 for c in other if (c.get("created_timestamp") or 0) / 1000 > now - 86400)}

def grok_read(mint):
    try:
        v = json.load(open(GROK_VETO)).get(mint)
        if v and time.time() - v.get("at", 0) < 6 * 3600: return {"verdict": v.get("verdict"), "text": v.get("why") or "", "at": athens(v["at"])}
    except (OSError, ValueError): pass
    return None
def grok_ask(mint):
    try:
        have = open(GROK_ASK).read().split() if os.path.exists(GROK_ASK) else []
        if mint not in have: open(GROK_ASK, "a").write(mint + "\n")
    except OSError: pass

class Researcher:
    def __init__(s, src, tape, S, kols): s.src, s.tape, s.S, s.kols = src, tape, S, kols
    def market(s, mint, now):
        pairs = s.src.dexscreener(mint)
        if not pairs: return None, None
        sol = [p for p in pairs if (p.get("quoteToken") or {}).get("address") == ST.WSOL] or pairs
        best = max(sol, key=lambda p: (p.get("volume") or {}).get("h1") or 0)
        born = min((p.get("pairCreatedAt") or 9e15) for p in pairs) / 1000
        b = s.tape.born.get(mint)
        if b: born = min(born, b[0])
        tx = best.get("txns") or {}
        return {"sym": (best.get("baseToken") or {}).get("symbol"), "age_s": int(now - born) if born < 9e12 else None,
                "mc_usd": best.get("marketCap") or best.get("fdv"), "liq_usd": (best.get("liquidity") or {}).get("usd"),
                "src": "curve" if best.get("dexId") == "pumpfun" else "amm", "dex": best.get("dexId"), "pair": best.get("pairAddress"),
                "px_sol": float(best.get("priceNative") or 0), "vol_h1_usd": (best.get("volume") or {}).get("h1"),
                "vol_m5_usd": (best.get("volume") or {}).get("m5"), "tx_m5": tx.get("m5"), "tx_h1": tx.get("h1"),
                "chg": best.get("priceChange"), "socials": [x.get("type") for x in (best.get("info") or {}).get("socials") or ()],
                "sites": len((best.get("info") or {}).get("websites") or ())}, best
    def bundle(s, mint):
        """The creation slot: count of transactions in it and the next 2 (bundles / snipers). From the tape if it saw the birth,
        else Helius getSignaturesForAddress paged back to the oldest (max 3 pages = 3 credits)."""
        e = s.tape.early.get(mint)
        if e is not None: return {"slot0_tx": e.get(0, 0), "slot1_2_tx": e.get(1, 0) + e.get(2, 0), "from": "tape"}
        before, oldest = None, None
        for _ in range(3):
            p = {"limit": 1000, **({"before": before} if before else {})}
            r = s.src.helius("getSignaturesForAddress", [mint, p])
            if r is None: return None
            if not r: break
            oldest = r; before = r[-1]["signature"]
            if len(r) < 1000: break
        else: return {"slot0_tx": None, "from": "helius: more than 3,000 txs, creation not reached"}
        if not oldest: return None
        s0 = min(x["slot"] for x in oldest)
        return {"slot0_tx": sum(1 for x in oldest if x["slot"] == s0) - 1, "slot1_2_tx": sum(1 for x in oldest if 0 < x["slot"] - s0 <= 2), "from": "helius"}
    def gt_flow(s, pair):
        """GeckoTerminal: 1m candles (2 h) and the last 300 trades (buyers / sellers / KOLs in 15 min)."""
        o = s.src.gt(f"/networks/solana/pools/{pair}/ohlcv/minute?aggregate=1&limit=120")
        bars = None
        if o:
            L = ((o.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
            bars = [[int(b[0]), float(b[1]), float(b[2]), float(b[3]), float(b[4]), float(b[5])] for b in sorted(L)]
        t = s.src.gt(f"/networks/solana/pools/{pair}/trades")
        trades = []
        for x in (t or {}).get("data") or ():
            a = x.get("attributes") or {}
            try: ts = dt.datetime.fromisoformat(a["block_timestamp"].replace("Z", "+00:00")).timestamp()
            except Exception: continue
            trades.append((ts, a.get("kind") == "buy", a.get("tx_from_address"), a.get("tx_hash"), float(a.get("volume_in_usd") or 0)))
        return bars, trades
    def run(s, mint, now, why_cand):
        D = {"mint": mint, "at": athens(now), "candidate": why_cand}
        m, best = s.market(mint, now)
        D["market"] = m
        if not m: D["skip"] = "DexScreener has no pair"; return D
        D["sym"] = m["sym"]
        age = m.get("age_s")
        if age is not None and not (s.S["age_min_s"] <= age <= s.S["age_max_s"]): D["skip"] = f"age {age / 60:.0f} min"; return D
        if not (s.S["cand"]["mc_min_usd"] * 0.7 <= (m.get("mc_usd") or 0) <= s.S["cand"]["mc_max_usd"] * 1.5): D["skip"] = f"cap ${m.get('mc_usd') or 0:,.0f}"; return D
        grok_ask(mint)  # Grok works on X while the rest is read
        D["rugcheck"] = summarize_rugcheck(s.src.rugcheck(mint))
        creator = (D["rugcheck"] or {}).get("creator") or (s.tape.born.get(mint) or (0, None))[1]
        D["dev"] = summarize_dev(s.src.dev_coins(creator), mint, now) if creator else None
        if creator:
            sg = s.src.helius("getSignaturesForAddress", [creator, {"limit": 100}])
            if sg:
                D["dev"] = D.get("dev") or {}
                D["dev"].update(wallet_txs_seen=len(sg), wallet_oldest_seen_h=round((now - min(x.get("blockTime") or now for x in sg)) / 3600, 1),
                                wallet_note="one page of 100 read: 100 means at least 100 txs")
        D["dev_sold_sol"] = round(s.tape.dev_sells.get(mint, 0.0), 4)
        D["bundle"] = s.bundle(mint)
        bars, trades = s.gt_flow(m["pair"]) if m.get("pair") else (None, [])
        tb = s.tape.bars(mint, now)
        use = bars if bars and len(bars) >= len(tb) else tb
        D["chart"] = chart(use or []); D["chart_from"] = "geckoterminal 1m" if use is bars else "tape 1m"
        f15 = s.tape.flow(mint, now, 900); f5 = s.tape.flow(mint, now, 300); f60 = s.tape.flow(mint, now, 3600)
        g15 = [x for x in trades if x[0] >= now - 900]
        gb = {x[2] for x in g15 if x[1]}; gs = {x[2] for x in g15 if not x[1]}
        tape_cov = min(3600, now - s.tape.first.get(mint, now))
        buyers = max(f15["buyers"], len(gb)); sellers = max(f15["sellers"], len(gs)) if f15["buyers"] >= len(gb) else len(gs)
        kols = sorted(set(f60["kols"]) | {s.kols[x[2]] for x in trades if x[1] and x[2] in s.kols})
        D["flow"] = {"vol5_sol": round(f5["vol"], 2), "vol15_sol": round(f15["vol"], 2), "vol60_sol": round(f60["vol"], 2), "tape_covers_s": int(tape_cov),
                     "buyers15": buyers, "sellers15": sellers, "buys15": f15["buys"], "sells15": f15["sells"], "kols": kols,
                     "gt_trades_15m": len(g15)}
        g = grok_read(mint); t_end = time.time() + s.S["grok_wait_s"]
        while g is None and time.time() < t_end and not os.path.exists(STOP): time.sleep(10); g = grok_read(mint)
        D["grok"] = g or {"verdict": None, "text": "", "note": f"no answer in {s.S['grok_wait_s']} s"}
        sc, pts, fails = score(D, s.S)
        D["score"], D["points"], D["fails"] = sc, [f"+{n} {w}" for n, w in pts], fails
        D["thesis"] = thesis(D, sc, pts, fails)
        return D

# ---------------------------------------------------------------- signal sources (Alex 25 Nov: "copy Cupsey, but only to look at what he
# buys; he buys everything. And follow the big meme traders, what they do when it's a good call.") Signals only: each one opens a
# SHADOW paper position (entry at signal + 9 s, the same ladder, stop, hold and 7% cost) so every source is measured on its own.
SIGNALS = ("cupsey", "kol2", "tape", "grok")
CUPSEY = "2fg5QD1eD7rzNNCsvnhmXFm5hqNgwTTG8p7kQ6f3rx6f"  # kols.json "Cupsey", studied in research/cupsey/
KOLRANK = os.path.join(DATA, "kol-rank.json")

def load_top(S, fetch=True):
    """kolscan's weekly + daily leaderboards with realized profit (SOL): wallet -> (name, profit, rank). The top N by weekly profit
    are the "big meme traders" whose 2+-wallet buys are the good call. Cached 6 h; falls back to the cache, then to nothing."""
    try:
        c = json.load(open(KOLRANK))
        if time.time() - c["t"] < 6 * 3600 or not fetch: return {w: tuple(v) for w, v in c["top"].items()}
    except (OSError, ValueError, KeyError): c = None
    if fetch:
        try:
            prof = {}
            for tf, wgt in (("?timeframe=weekly", 1.0), ("", 0.5)):
                h = urllib.request.urlopen(urllib.request.Request("https://kolscan.io/leaderboard" + tf, headers={"user-agent": "Mozilla/5.0"}), timeout=30).read().decode("utf8", "replace")
                for m in re.finditer(r'\\"wallet_address\\":\\"([1-9A-HJ-NP-Za-km-z]{32,44})\\",\\"name\\":\\"((?:[^"\\]|\\\\.)*?)\\".*?\\"profit\\":(-?[0-9.]+)', h):
                    w, n, pr = m.group(1), m.group(2), float(m.group(3)); a = prof.setdefault(w, [n, 0.0]); a[1] += wgt * pr
            rk = sorted(((v[1], w, v[0]) for w, v in prof.items() if v[1] > 0), reverse=True)[:S.get("top_kols", 40)]
            top = {w: (n, round(pr, 1), i + 1) for i, (pr, w, n) in enumerate(rk)}
            if top:
                os.makedirs(DATA, exist_ok=True); json.dump({"t": time.time(), "top": top}, open(KOLRANK, "w"))
                return top
        except Exception as e: log(f"kolscan rank: {str(e)[:80]}")
    return {w: tuple(v) for w, v in (c or {}).get("top", {}).items()}

# ---------------------------------------------------------------- the sniper
class Sniper:
    def __init__(s, S, journal=JOURNAL, sources=None, kols=None, clock=time.time):
        s.S, s.journal, s.clock = S, journal, clock
        s.kols = kols if kols is not None else json.load(open(os.path.join(HERE, "kols.json")))["wallets"]
        s.meter = Meter(S["helius_daily_credits"])
        s.src = sources or Sources(s.meter)
        s.tape = Tape(S["cand"], s.kols)
        s.R = Researcher(s.src, s.tape, S, s.kols)
        s.open = {}; s.cool = {}; s.busy = set(); s.lock = threading.RLock()
        s.shadow = {}      # (source, mint) -> Position: every signal's hypothetical entry, same exits, no score gate (the signal study)
        s.kolbuys = collections.defaultdict(dict)  # mint -> {wallet: t of its first buy}
        s.top = load_top(S)  # wallet -> (name, weekly profit SOL, rank) from kolscan
        s.state_path = os.path.join(DATA, "snipe-open.json")
        s.pool = cf.ThreadPoolExecutor(2); s.last_research = 0.0; s.last_ds = {}
        s.day = s._day_from_journal(); s.n = {"dossiers": 0, "picks": 0, "closed": 0, "skips": 0}
        s.pool_mint = {}  # PumpSwap pool -> mint, for the Helius mint socket
    def _day_from_journal(s):
        d = {}
        try:
            for l in open(s.journal):
                try: r = json.loads(l)
                except ValueError: continue
                if r.get("event") == "snipe_close": d[r["day"]] = d.get(r["day"], 0) + r.get("pnl_sol", 0)
                if r.get("event") in ("dossier", "pick", "skip"):  # a restart does not research the same coin again inside the cooldown
                    try: s.cool[r["mint"]] = dt.datetime.strptime(r["at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=ATHENS).timestamp()
                    except (KeyError, ValueError): pass
        except OSError: pass
        return d
    def write(s, rec):
        with s.lock:
            os.makedirs(os.path.dirname(s.journal), exist_ok=True)
            with open(s.journal, "a") as f: f.write(json.dumps(rec, default=str) + "\n")
    # events from the streams
    def on_event(s, k, o):
        if k == "create": s.tape.on_create(o); return
        if k != "trade": return
        with s.lock:
            new = s.tape.on_trade(o, force=o["mint"] in s.open or o["mint"] in s.shadow_mints or (o["buy"] and (o.get("user") in s.kols or o.get("user") in s.top)))
            if new and o["buy"] and (o.get("user") in s.kols or o.get("user") in s.top): s.kol_signal(o)
            if new:
                for src in SIGNALS:
                    q = s.shadow.get((src, o["mint"]))
                    if q is not None and q.on_price(o["t"], o["px"]): s._close_shadow(q)
            p = s.open.get(o["mint"])
            if p and new:
                if s.tape.born.get(o["mint"]) and o.get("user") == s.tape.born[o["mint"]][1] and not o["buy"] and p.entry is not None:
                    p.force_exit(o["t"], "dev sold")
                s._price(p, o["t"], o["px"])
    def _price(s, p, t, px):
        if p.on_price(t, px): s._close(p)
    def _close(s, p):
        s.open.pop(p.mint, None)
        r = p.result()
        if r is None: s.write({"event": "snipe_cancel", "at": athens(s.clock()), "mint": p.mint, "why": "no entry price"}); return
        # bug hunt 26 Nov: keyed by the ENTRY day, a pick bought 23:50 and stopped out 00:20 counted on yesterday, so today's
        # day floor (decide() reads aday(now)) never saw that loss. The floor is today's realised P&L: the close's day.
        day = aday(s.clock()); s.day[day] = s.day.get(day, 0) + r["pnl_sol"]; s.n["closed"] += 1
        s.save_state()  # bug hunt 26 Nov: the state was saved every 30 s only, so a restart inside 30 s of a close restored the
        # closed pick from the older state and closed it a second time (a second snipe_close row in the board and the proof gate)
        rec = {"event": "snipe_close", "mode": "paper", "at": athens(s.clock()), "day": day, "mint": p.mint, "sym": p.sym, "entry_at": athens(p.t_in),
               "entry_px": p.entry, "size_sol": s.S["size_sol"], "cost": s.S["cost_round_trip"], **r, "day_pnl_sol": round(s.day[day], 5)}
        s.write(rec)
        log(f"CLOSE ${p.sym or p.mint[:6]} net {r['net']:+.1%} ({r['pnl_sol']:+.4f} SOL) peak {r['peak']:+.0%} held {r['hold_s'] // 60} min | today {s.day[day]:+.4f} SOL")
    # the main tick
    def tick(s, now):
        with s.lock:
            for m, p in list(s.open.items()):  # time-based exits and pending fills also advance without new trades
                lp = s.tape.px.get(m)
                if lp and lp[1] > 0:
                    if p.entry is None and now >= p.t_dec + s.S["entry_lag_s"] and now - lp[0] < 120: s._price(p, now, lp[1])
                    elif p.entry is not None and (p.pending or now - p.t_in >= s.S["max_hold_s"]): s._price(p, now, lp[1])
                g = grok_read(m)
                if g and g.get("verdict") == "avoid" and p.entry is not None and p.left > 1e-9: p.force_exit(now, "Grok turned avoid")
        if os.path.exists(STOP) or now - s.last_research < s.S["cand"]["research_every_s"] or len(s.busy) >= 2: return
        s.cool = {m: t for m, t in s.cool.items() if now - t < s.S["cand"]["cooldown_s"]}
        cands = [(m, "grok " + w) for m, w in s.grok_plays(now)] + [(m, "tape: fresh and alive") for m in s.tape.candidates(now, s.cool)]
        for m, why in cands:
            if m in s.cool or m in s.busy or m in s.open: continue
            s.cool[m] = now; s.busy.add(m); s.last_research = now
            s.open_shadow("tape" if why.startswith("tape") else "grok", m, now, why)
            s.pool.submit(s._research, m, why); break
    def grok_plays(s, now):
        try: P = json.load(open(GROK_PLAY))
        except (OSError, ValueError): return []
        out = []
        for m, L in P.items():
            last = max(L, key=lambda x: x.get("at", 0)) if L else None
            if last and now - last["at"] < s.S["cand"]["grok_play_max_age_s"] and m not in s.cool: out.append((m, f"{last.get('cmd')} play"))
        return out
    def _research(s, m, why):
        try:
            D = s.R.run(m, s.clock(), why)
            sh = s.shadow.get(("tape" if why.startswith("tape") else "grok", m))
            if sh is not None: sh.extra["research"] = D.get("skip") or "dossier"
            if D.get("skip"):
                s.n["skips"] += 1; log(f"skip {m[:6]}: {D['skip']}")
                s.write({"event": "skip", "at": D["at"], "mint": m, "why": D["skip"], "candidate": why}); return
            s.n["dossiers"] += 1
            if D["market"].get("pair") and D["market"]["src"] == "amm": s.pool_mint[D["market"]["pair"]] = m
            s.decide(D)
        except Exception as e: log(f"research {m[:6]} error: {clean(e)[:120]}")
        finally: s.busy.discard(m)
    def decide(s, D):
        now = s.clock(); m = D["mint"]; d = aday(now)
        why_not = []
        if D["fails"]: why_not.append("hard checks: " + "; ".join(D["fails"][:3]))
        if D["score"] < s.S["min_score"]: why_not.append(f"score {D['score']} < {s.S['min_score']}")
        if s.day.get(d, 0) <= s.S["daily_floor_sol"]: why_not.append(f"day floor hit ({s.day[d]:+.3f} SOL)")
        if len(s.open) >= s.S["max_open"]: why_not.append(f"{len(s.open)} positions open")
        if os.path.exists(STOP): why_not.append("snipe-stop set")
        lp = s.tape.px.get(m); ref = (D.get("market") or {}).get("px_sol")
        if not why_not and lp and ref and lp[1] / ref - 1 < s.S["recheck_drop"]: why_not.append(f"price fell {lp[1] / ref - 1:.0%} while researching")
        D["decision"] = "PICK" if not why_not else "pass"; D["why_not"] = why_not
        sh = s.shadow.get(("tape" if D["candidate"].startswith("tape") else "grok", m))
        if sh is not None: sh.extra.update(score=D["score"], fails=len(D["fails"]), decision=D["decision"])
        s.write({"event": "dossier", **D})
        log(f"dossier ${D.get('sym') or m[:6]} score {D['score']} {D['decision']}" + (f" ({why_not[0][:90]})" if why_not else ""))
        if why_not: return
        with s.lock:
            p = s.open[m] = Position(m, s.S, now, D.get("sym")); lp = s.tape.px.get(m)
            if lp and lp[1] > 0: p.prev = (lp[0], lp[1])  # the price in effect at the decision, until the next print
            s.save_state()  # a journaled pick is in the state at once (a restart inside 30 s lost it: a pick row, never a close)
            s.n["picks"] += 1
        s.write({"event": "pick", "mode": "paper", "at": athens(now), "mint": m, "sym": D.get("sym"), "score": D["score"], "thesis": D["thesis"],
                 "size_sol": s.S["size_sol"], "entry_rule": f"price at decision + {s.S['entry_lag_s']} s"})
        log(f"PICK ${D.get('sym') or m[:6]} score {D['score']}: {D['thesis'][:160]}")
    @property
    def shadow_mints(s): return {m for _, m in s.shadow}
    def features(s, m, now):
        """What the signal looked like at its second: cap, curve/pool, age, flow. Filters are found on these later."""
        lp = s.tape.px.get(m); b = s.tape.born.get(m); f1 = s.tape.flow(m, now, 60); f15 = s.tape.flow(m, now, 900)
        return {"mc_usd": round(lp[2] * s.tape.sol_usd) if lp else None, "venue": lp[3] if lp else None, "age_s": int(now - b[0]) if b else None,
                "vol60s_sol": round(f1["vol"], 2), "buyers60s": f1["buyers"], "vol15_sol": round(f15["vol"], 2), "buyers15": f15["buyers"],
                "sellers15": f15["sellers"], "kols15": len(f15["kols"]), "dev_sold": round(s.tape.dev_sells.get(m, 0.0), 3)}
    def open_shadow(s, src, m, now, why, extra=None):
        with s.lock:
            if (src, m) in s.shadow or len(s.shadow) >= s.S.get("max_shadows", 400): return
            q = Position(m, s.S, now); q.tag = src; q.extra = {"why": why, **s.features(m, now), **(extra or {})}
            lp = s.tape.px.get(m)
            if lp and lp[1] > 0: q.prev = (lp[0], lp[1])
            s.shadow[(src, m)] = q
        s.write({"event": "signal", "src": src, "at": athens(now), "mint": m, "why": why, **q.extra})
    def kol_signal(s, o):
        m, w, t = o["mint"], o["user"], o["t"]
        first = w not in s.kolbuys[m]
        if first: s.kolbuys[m][w] = t
        if w == CUPSEY and first: s.open_shadow("cupsey", m, t, f"Cupsey bought {o['sol']:.2f} SOL")
        tops = {x: tt for x, tt in s.kolbuys[m].items() if x in s.top and t - tt <= s.S.get("kol2_window_s", 900)}
        if len(tops) >= 2 and ("kol2", m) not in s.shadow and first and w in s.top:
            names = [f"{s.top[x][0]}(#{s.top[x][2]})" for x in sorted(tops, key=lambda x: tops[x])]
            s.open_shadow("kol2", m, t, f"{len(tops)} top wallets bought within {s.S.get('kol2_window_s', 900) // 60} min: {', '.join(names[:5])}", {"kol_names": names[:8]})
        if len(s.kolbuys) > 20000:
            for k in list(s.kolbuys)[:5000]: s.kolbuys.pop(k, None)
    def _close_shadow(s, q):
        s.shadow.pop((q.tag, q.mint), None); s.save_state()  # same: no second shadow_close after a restart
        r = q.result()
        if r is None: return
        s.write({"event": "shadow_close", "src": q.tag, "mode": "paper", "at": athens(s.clock()), "mint": q.mint, "signal_at": athens(q.t_dec),
                 "entry_at": athens(q.t_in), "entry_px": q.entry, "cost": s.S["cost_round_trip"], **r, "signal": q.extra})
    def tick_shadows(s, now):
        with s.lock:
            for key, q in list(s.shadow.items()):
                lp = s.tape.px.get(q.mint)
                if q.entry is None and now - q.t_dec > 600: s.shadow.pop(key, None); continue  # never printed a price after the signal
                if lp and lp[1] > 0 and ((q.entry is None and now >= q.t_dec + s.S["entry_lag_s"] and now - lp[0] < 120) or
                                         (q.entry is not None and (q.pending or now - q.t_in >= s.S["max_hold_s"]))):
                    if q.on_price(now, lp[1]): s._close_shadow(q)
    def poll_shadow_prices(s, now):
        """DexScreener's batch endpoint (30 tokens a call) for every shadow and pick whose tape went quiet for 30 s+."""
        with s.lock: allq = list(s.shadow.values()) + list(s.open.values())
        quiet = sorted({q.mint for q in allq if q.entry is not None and
                        now - (s.tape.px.get(q.mint) or (0,))[0] > 30})
        for i in range(0, len(quiet), 30):
            try: pairs = get_json("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(quiet[i:i + 30])) or []
            except Exception: continue
            best = {}
            for p in pairs:
                m = (p.get("baseToken") or {}).get("address")
                if m and ((p.get("volume") or {}).get("h1") or 0) >= ((best.get(m) or {}).get("volume") or {}).get("h1", -1): best[m] = p
            with s.lock:
                for m, p in best.items():
                    px = float(p.get("priceNative") or 0)
                    if px <= 0: continue
                    old = s.tape.px.get(m)  # inspector 25 Nov (round 7): keep the coin's own supply (2e9 on a mayhem coin), not 1e9
                    sup = old[2] / old[1] if old and old[1] > 0 and old[2] > 0 else ST.SUPPLY
                    s.tape.px[m] = (now, px, px * sup, "amm" if p.get("dexId") == "pumpswap" else "curve")
                    for src in SIGNALS:
                        q = s.shadow.get((src, m))
                        if q is not None and q.on_price(now, px): s._close_shadow(q)
                    if m in s.open: s._price(s.open[m], now, px)
    # restart safety (the container restarts about hourly): every open pick and shadow is saved every 30 s and restored on start
    def save_state(s):
        with s.lock:
            st = {"t": time.time(), "open": [q.state() for q in s.open.values()], "shadow": [q.state() for q in s.shadow.values()],
                  "kolbuys": {m: v for m, v in list(s.kolbuys.items())[-3000:]}}
        try:
            # saved from the main loop AND (on a close) from the dexscreener / research threads: one .tmp shared by two writers could
            # be renamed while the other was half-way through it (a cut state file = nothing restored). One tmp per thread.
            tmp = f"{s.state_path}.{threading.get_ident()}.tmp"
            os.makedirs(DATA, exist_ok=True)
            with open(tmp, "w") as f: json.dump(st, f)
            os.replace(tmp, s.state_path)
        except OSError as e: log(f"state save: {e}")
    def restore(s):
        try: st = json.load(open(s.state_path))
        except (OSError, ValueError): return 0
        gap = time.time() - st["t"]
        for x in st.get("open", []): q = Position.from_state(x, s.S); s.open[q.mint] = q
        for x in st.get("shadow", []): q = Position.from_state(x, s.S); s.shadow[(q.tag, q.mint)] = q
        for q in list(s.open.values()) + list(s.shadow.values()): q.extra = {**(q.extra or {}), "restored_gap_s": int(gap)}
        # bug hunt 26 Nov: a pick or shadow not yet filled whose fill moment (decision + lag) has passed was filled at the first
        # print AFTER the restart, minutes late (the price at its real fill moment was never seen). Such an order is cancelled.
        now = s.clock()
        for q in [q for q in list(s.open.values()) + list(s.shadow.values()) if q.entry is None and q.t_dec + s.S["entry_lag_s"] < now]:
            if q.tag == "pick" and s.open.get(q.mint) is q:
                s.open.pop(q.mint); s.write({"event": "snipe_cancel", "at": athens(now), "mint": q.mint, "why": "fill moment fell in a restart"})
            else: s.shadow.pop((q.tag, q.mint), None)
        s.kolbuys.update(st.get("kolbuys", {}))
        log(f"restored {len(s.open)} picks and {len(s.shadow)} shadows from {s.state_path} (down {gap:.0f} s: prices in that gap were not seen)")
        return len(s.open) + len(s.shadow)
    def poll_dexscreener(s, now):
        """Open positions also take DexScreener's price every 15 s, so a quiet tape or a dropped socket never freezes a stop."""
        for m in list(s.open):
            if now - s.last_ds.get(m, 0) < s.S["dexscreener_poll_s"]: continue
            s.last_ds[m] = now
            pairs = s.src.dexscreener(m)
            if not pairs: continue
            best = max(pairs, key=lambda p: (p.get("volume") or {}).get("h1") or 0)
            px = float(best.get("priceNative") or 0)
            if best.get("dexId") == "pumpswap": s.pool_mint[best.get("pairAddress")] = m
            with s.lock:
                p = s.open.get(m); lp = s.tape.px.get(m)
                if p and px > 0 and not (lp and time.time() - lp[0] < s.S["dexscreener_poll_s"]): s._price(p, time.time(), px)
    def status(s):
        closed = []
        with s.lock:  # bug hunt 26 Nov: the dexscreener thread pops shadows (and research adds picks) while this iterated them bare;
            # a "dictionary changed size" here is outside run_paper's try and ended the sniper
            opn = {m: {"sym": p.sym, "entry": p.entry, "now": p.last_px, "left": round(p.left, 3), "rung": p.rung} for m, p in s.open.items()}
            sh_open = collections.Counter(k[0] for k in s.shadow)
        try:
            for l in open(s.journal):
                r = json.loads(l)
                if r.get("event") == "snipe_close": closed.append(r)
        except (OSError, ValueError): pass
        st = {"at": athens(time.time()), "mode": "paper", "open": opn,
              "closed": len(closed), "net_sol": round(sum(r["pnl_sol"] for r in closed), 5), "wins": sum(1 for r in closed if r["net"] > 0),
              "counts": s.n, "shadows_open": sh_open, "study": study(s.journal, s.S)["by_source"], "tape_coins": len(s.tape.tr), "helius_credits_today": round(s.meter.used(), 1), "helius_cap": s.S["helius_daily_credits"]}
        try: json.dump(st, open(STATUS + ".tmp", "w"), indent=1); os.replace(STATUS + ".tmp", STATUS)
        except OSError: pass
        return st

# ---------------------------------------------------------------- the Helius mint socket for open positions
class HeliusMints:
    def __init__(s, sn): s.sn = sn; s.subs = {}; s.n = {"msgs": 0, "bytes": 0, "reconnects": 0}
    async def run(s):
        import websockets
        cs = ST.ChainStream(lambda k, o: s.sn.on_event(k, o))  # its on_logs decodes curve + PumpSwap events exactly as the firehose does
        while True:
            want = set(s.sn.open)
            if not want or not HKEY or not s.sn.meter.ok(50): await asyncio.sleep(3); continue
            try:
                async with websockets.connect(f"wss://mainnet.helius-rpc.com/?api-key={HKEY}", ping_interval=20, ping_timeout=30, max_size=2 ** 24) as ws:
                    subs, ids, nid = {}, {}, 100; acc = 0
                    while True:
                        cs.pool_mint.update(s.sn.pool_mint)
                        want = set(s.sn.open) if s.sn.meter.ok(50) else set()
                        for m in want - set(subs):
                            nid += 1; ids[nid] = m; subs[m] = None
                            await ws.send(json.dumps({"jsonrpc": "2.0", "id": nid, "method": "logsSubscribe", "params": [{"mentions": [m]}, {"commitment": "processed"}]}))
                        for m in set(subs) - want:
                            if subs[m] is not None: await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsUnsubscribe", "params": [subs[m]]}))
                            subs.pop(m)
                        if not subs: break
                        try: raw = await asyncio.wait_for(ws.recv(), 5)
                        except asyncio.TimeoutError: continue
                        acc += len(raw); s.n["bytes"] += len(raw)
                        if acc >= 100000: s.sn.meter.add(2 * acc / 100000, bytes_=acc); acc = 0
                        j = json.loads(raw)
                        if "id" in j and j["id"] in ids and "result" in j: subs[ids[j["id"]]] = j["result"]; continue
                        p = j.get("params")
                        if not p: continue
                        s.n["msgs"] += 1; res = p["result"]
                        v = dict(res["value"]); cs.on_logs(v, res["context"]["slot"])
                    if acc: s.sn.meter.add(2 * acc / 100000, bytes_=acc)
            except Exception as e:
                s.n["reconnects"] += 1; log(f"helius mint socket: {clean(e)[:80]}"); await asyncio.sleep(5)

def study(journal, S, filt=None):
    """The signal study: every closed shadow by source, split in time halves, at the real cost. filt(row) narrows it."""
    rows = []
    try:
        for l in open(journal):
            try: r = json.loads(l)
            except ValueError: continue
            if r.get("event") == "shadow_close" and (filt is None or filt(r)): rows.append(r)
    except OSError: pass
    def part(R):
        R = sorted(R, key=lambda r: r["net"])
        return {"n": len(R), "mean_net": round(sum(r["net"] for r in R) / len(R), 4) if R else None, "sum_sol": round(sum(r["pnl_sol"] for r in R), 4),
                "wins": sum(1 for r in R if r["net"] > 0), "median": R[len(R) // 2]["net"] if R else None,
                "mean_wo_best3": round(sum(r["net"] for r in R[:-3]) / (len(R) - 3), 4) if len(R) > 3 else None}
    out = {}
    for src in SIGNALS:
        R = sorted([r for r in rows if r["src"] == src], key=lambda r: r["signal_at"])
        h = len(R) // 2
        out[src] = {"all": part(R), "first_half": part(R[:h]), "second_half": part(R[h:])}
    return {"by_source": out, "rows": len(rows)}

def run_paper(S, hours=0):
    sn = Sniper(S); sn.restore()
    log(f"top wallets for the good call: {len(sn.top)} (kolscan weekly profit), Cupsey watched as a signal only")
    q = queue.Queue(maxsize=300000); t0 = time.time()
    def emit(k, o):
        try: q.put_nowait((k, o))
        except queue.Full: pass
    fire = ST.ChainStream(emit, log)
    threading.Thread(target=lambda: asyncio.run(fire.run(lambda: hours and time.time() - t0 > hours * 3600)), daemon=True).start()
    hm = HeliusMints(sn); threading.Thread(target=lambda: asyncio.run(hm.run()), daemon=True).start()
    def ds_loop():
        while True:
            try: sn.poll_dexscreener(time.time()); sn.poll_shadow_prices(time.time())
            except Exception as e: log(f"dexscreener poll: {str(e)[:80]}")
            time.sleep(3)
    threading.Thread(target=ds_loop, daemon=True).start()
    log(f"snipe PAPER: firehose via {ST.RPC_NAME} node, Helius for dossiers + open positions (cap {S['helius_daily_credits']:,} credits/day), "
        f"min score {S['min_score']}, ladder {S['ladder']}, stop {S['stop']:.0%}, max {S['max_open']} open, floor {S['daily_floor_sol']} SOL, cost {S['cost_round_trip']:.0%}")
    last_st = last_sol = last_prune = last_save = 0; last_top = time.time()
    while not hours or time.time() - t0 < hours * 3600:
        now = time.time()
        if now - last_sol > 600:
            u = ST.sol_usd(); last_sol = now if u else now - 570  # bug hunt 26 Nov: a failed read kept the $140 default (SOL ~$71,
            if u: sn.tape.sol_usd = u  # every candidate cap 2x) for 10 min: asked again in 30 s
        try:
            k, o = q.get(timeout=0.2)
            if k == "trade": o["t"] = time.time()
            sn.on_event(k, o)
        except queue.Empty: pass
        except Exception as e: log(f"event error: {e}")
        if now - last_prune > 60: last_prune = now; sn.tape.prune(now, keep=set(sn.open) | sn.shadow_mints)
        if now - last_save > 30: last_save = now; sn.save_state()
        if now - last_top > 6 * 3600: last_top = now; sn.top = load_top(S) or sn.top
        try: sn.tick(now); sn.tick_shadows(now)
        except Exception as e: log(f"tick error: {clean(e)}")
        if now - last_st > 30:
            last_st = now; st = sn.status()
            if int(now) % 600 < 30:
                log(f"status: tape {st['tape_coins']} coins, dossiers {sn.n['dossiers']}, skips {sn.n['skips']}, picks {sn.n['picks']}, open {len(sn.open)}, closed {st['closed']} "
                    f"net {st['net_sol']:+.4f} SOL, shadows open {len(sn.shadow)}, helius {st['helius_credits_today']:.0f}/{S['helius_daily_credits']} credits today (mint socket {hm.n}), firehose {fire.n}")

# ---------------------------------------------------------------- backtest: the tape part of the score + the real ladder on a recording
def tape_score(tape, m, now, born_t):
    """Only what a recording carries: flow, 1m/5m structure from the tape, KOLs, dev sells, the creation-slot count. Max 64 of 100."""
    f15, f60 = tape.flow(m, now, 900), tape.flow(m, now, 3600)
    ch = chart(tape.bars(m, now))
    D = {"mint": m, "market": {"age_s": now - born_t, "src": tape.px[m][3], "liq_usd": 1e9}, "chart": ch or {},
         "flow": {"buyers15": f15["buyers"], "sellers15": f15["sellers"], "kols": f60["kols"]}, "dev_sold_sol": tape.dev_sells.get(m, 0.0),
         "bundle": {"slot0_tx": (tape.early.get(m) or {}).get(0, 0)}, "rugcheck": {"holders": None}}
    sc, pts, fails = score(D, {**DEFAULTS, "age_min_s": 900})
    fails = [f for f in fails if "RugCheck" not in f and not f.startswith("age") and "rugcheck" not in f.lower()]
    return sc, pts, fails

def backtest(path, S, from_score=30):
    tape = Tape(S["cand"], json.load(open(os.path.join(HERE, "kols.json")))["wallets"])
    cool, opened, closed, t_first, last_check = {}, {}, [], None, 0
    for k, o in ST.read_rec(path):
        if k == "sol": tape.sol_usd = o["usd"]; continue
        if k == "create": tape.on_create(o); continue
        if k != "trade": continue
        t = o["t"]; t_first = t_first or t
        tape.on_trade(o, force=o["mint"] in opened)
        p = opened.get(o["mint"])
        if p and p.on_price(t, o["px"]): closed.append((p, p.extra)); opened.pop(o["mint"])
        if t - last_check < 15: continue
        last_check = t
        if t - t_first > 60: tape.prune(t, keep=set(opened))
        for m in tape.candidates(t, cool):
            born = tape.born.get(m, (tape.first.get(m, t),))[0]
            if t - born < S["age_min_s"]: continue  # the recording only knows ages it saw (or first-seen as a lower bound)
            cool[m] = t
            sc, pts, fails = tape_score(tape, m, t, born)
            if fails or sc < from_score or len(opened) >= S["max_open"]: continue
            q = Position(m, S, t); q.extra = {"score": sc, "at": t, "pts": [w for _, w in pts]}; opened[m] = q
    for m, p in opened.items():  # the recording ended: sell what is left at the last price (censored)
        if p.entry is None: continue
        lp = tape.px.get(m)
        p.force_exit(lp[0], "recording ended"); p.on_price(lp[0] + 10, lp[1]); closed.append((p, p.extra))
    rows = [(p.extra, p.result()) for p, _ in closed if p.result()]
    t_mid = t_first + (max([e["at"] for e, _ in rows] or [t_first]) - t_first) / 2 if rows else 0
    def part(R):
        return {"n": len(R), "mean_net": round(sum(r["net"] for _, r in R) / len(R), 4) if R else None,
                "sum_sol": round(sum(r["pnl_sol"] for _, r in R), 4), "wins": sum(1 for _, r in R if r["net"] > 0)}
    return {"recording": os.path.basename(path), "from_score": from_score, "all": part(rows),
            "first_half": part([x for x in rows if x[0]["at"] < t_mid]), "second_half": part([x for x in rows if x[0]["at"] >= t_mid]),
            "trades": [{"mint": e.get("mint", "")[:8], "score": e["score"], "net": r["net"], "peak": r["peak"], "hold_min": r["hold_s"] // 60,
                        "exits": [f["why"] for f in r["fills"]]} for e, r in rows]}

if __name__ == "__main__":
    S = load_settings()
    if "--study" in A:
        print(json.dumps(study(JOURNAL, S)["by_source"], indent=1)); sys.exit(0)
    if "--status" in A:
        print(json.dumps(Sniper(S, sources=object()).status(), indent=1)); sys.exit(0)
    if arg("--backtest"):
        print(json.dumps(backtest(arg("--backtest"), S, float(arg("--from-score", 30))), indent=1)); sys.exit(0)
    if "--live" in A:  # the gate (degen/proof.py): no real SOL until the paper picks prove the recipe, or Alex orders it by name
        import proof
        ok, why = proof.check_paper(JOURNAL, S)
        if not ok and not arg("--alex-order"):
            log("LIVE REFUSED, not proven: " + "; ".join(why) + ' (only Alex can override: --alex-order "<his words>")'); sys.exit(2)
        log("gate open, but the live executor is not wired into snipe yet: staying out (no order is ever sent from this file)"); sys.exit(3)
    run_paper(S, float(arg("--hours", 0)))
