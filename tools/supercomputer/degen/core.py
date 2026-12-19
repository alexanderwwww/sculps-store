# DEGEN · the brain: one Book of every coin the stream shows, 15 s and 1 m candles built locally from its trades, the flow
# numbers (buyers, sellers, volume, unique wallets, dev sells, early-slot buyers, holder concentration), the entry score every
# second, and the exits. Pure logic, no network: the live engine, the replay and the tests all run this same code.
import collections, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xs import xscalper

SUPPLY = 1_000_000_000

class Coin:
    __slots__ = ("mint", "sym", "born", "born_slot", "creator", "seen_from_birth", "src", "prog", "grad_t", "mayhem", "px", "mc_sol", "last_t",
                 "c15", "c1m", "recent", "bal", "early", "dev_sold", "dev_sold_t", "n", "xs15", "xs1m", "xs15_at", "xs1m_at", "hi", "cool", "last_flip15")
    def __init__(s, mint, t):
        s.mint = mint; s.sym = None; s.born = None; s.born_slot = None; s.creator = None; s.seen_from_birth = False; s.src = "curve"; s.prog = None
        s.grad_t = None; s.mayhem = False; s.px = 0.0; s.mc_sol = 0.0; s.last_t = t
        s.c15 = []; s.c1m = []          # candles [t0, o, h, l, c, v_sol, buys, sells]
        s.recent = collections.deque()  # (t, buy, sol, user, px) of the last 5 minutes
        s.bal = {}                      # wallet -> net tokens (only meaningful when seen_from_birth)
        s.early = set()                 # wallets that bought in the creation slot or the 2 after it (bundles / snipers)
        s.dev_sold = 0.0; s.dev_sold_t = None; s.n = 0
        s.xs15 = None; s.xs1m = None; s.xs15_at = -1; s.xs1m_at = -1; s.hi = collections.deque(); s.cool = 0.0; s.last_flip15 = None

def _bar(lst, t, px, sol, buy, sec, keep):
    t0 = int(t // sec) * sec
    if lst and lst[-1][0] == t0:
        b = lst[-1]; b[2] = max(b[2], px); b[3] = min(b[3], px); b[4] = px; b[5] += sol; b[6 if buy else 7] += 1
    else:
        if lst:  # fill quiet intervals with flat candles so the indicator sees time, not only trades
            last = lst[-1]; k = last[0] + sec; gap = 0
            while k < t0 and gap < 40: lst.append([k, last[4], last[4], last[4], last[4], 0.0, 0, 0]); k += sec; gap += 1
        o = lst[-1][4] if lst else px
        lst.append([t0, o, max(o, px), min(o, px), px, sol, 1 if buy else 0, 0 if buy else 1])
        if len(lst) > keep: del lst[:len(lst) - keep]

class Book:
    def __init__(s, S):
        s.S = S; s.coins = {}; s.sol_usd = S.get("sol_usd_default", 140.0); s.now = 0.0; s.last_ev = 0.0; s.gap_until = 0.0; s.gaps = 0
    def usd(s, mc_sol): return mc_sol * s.sol_usd
    def on_create(s, o):
        c = s.coins.get(o["mint"]) or s.coins.setdefault(o["mint"], Coin(o["mint"], o["t"]))
        c.sym = o.get("sym"); c.born = o["t"]; c.born_slot = o.get("slot"); c.creator = o.get("creator"); c.seen_from_birth = c.n == 0
    def on_complete(s, o):
        c = s.coins.get(o["mint"])
        if c: c.grad_t = o["t"]; c.prog = 1.0
    def on_trade(s, o):
        t = o["t"]
        # a hole in the stream (the public node drops the socket every few minutes; ~0.7% of the time measured 24 Nov): candles and
        # flow are incomplete for a moment; settings gap_hold_s can hold new entries after one (0 = off, Alex 24 Nov)
        if s.last_ev and t - s.last_ev > 3: s.gap_until = t + s.S.get("gap_hold_s", 0); s.gaps += 1  # hold off (Alex: no pauses he did not ask for)
        s.last_ev = t
        s.now = max(s.now, t); c = s.coins.get(o["mint"])
        if c is None:
            if s.usd(o["mc_sol"]) < s.S["track_from_usd"]: return None  # small coins are not followed until they matter
            c = s.coins[o["mint"]] = Coin(o["mint"], t)
        c.n += 1; c.last_t = t; px = o["px"]
        if px <= 0: return c
        c.mayhem = c.mayhem or o.get("mayhem", False); c.px = px
        # inspector 25 Nov (round 7): a PumpSwap print of a mayhem coin whose curve the stream did not see (restart) came with px x 1e9
        c.mc_sol = px * 2 * SUPPLY if c.mayhem else o["mc_sol"]
        if o["src"] == "amm":
            if c.src == "curve" and c.grad_t is None: c.grad_t = t
            c.src = "amm"; c.prog = 1.0
        else: c.prog = o.get("prog")
        if o.get("creator") and not c.creator: c.creator = o["creator"]
        u = o.get("user"); buy = o["buy"]; sol = o["sol"]
        if c.seen_from_birth and u:
            c.bal[u] = c.bal.get(u, 0.0) + (o["tok"] if buy else -o["tok"])
            if buy and c.born_slot is not None and o.get("slot") is not None and o["slot"] - c.born_slot <= 2 and u != c.creator: c.early.add(u)
        if u and c.creator and u == c.creator and not buy: c.dev_sold += sol; c.dev_sold_t = t
        c.recent.append((t, buy, sol, u, px))
        while c.recent and t - c.recent[0][0] > 300: c.recent.popleft()
        c.hi.append((t, px))
        while c.hi and t - c.hi[0][0] > 300: c.hi.popleft()
        _bar(c.c15, t, px, sol, buy, 15, 240); _bar(c.c1m, t, px, sol, buy, 60, 120)
        return c
    def gc(s, keep_s=1800):
        for m in [m for m, c in s.coins.items() if s.now - c.last_t > keep_s]: del s.coins[m]

def _closed(bars, now, sec):  # only candles whose time is over (X Scalper never sees a half-built bar)
    return bars[:-1] if bars and now < bars[-1][0] + sec else bars

def xs_state(c, now):
    """X Scalper on the closed 15 s and 1 m candles; recomputed only when a new candle has closed."""
    b15 = _closed(c.c15, now, 15)
    if b15 and b15[-1][0] != c.xs15_at and len(b15) >= 12:
        r = xscalper([{"t": b[0], "o": b[1], "h": b[2], "l": b[3], "c": b[4], "v": b[5]} for b in b15[-120:]])
        n = len(r["dir"]); sig = r["signals"][-1] if r["signals"] else None
        c.xs15 = {"dir": r["dir"][-1], "buy_age": (n - 1 - sig["i"]) if sig and sig["side"] == "BUY" else None, "sell_now": bool(sig and sig["side"] == "SELL" and sig["i"] == n - 1),
                  "tp_now": any(m["kind"] == "TP" and m["side"] == "up" and m["i"] == n - 1 for m in r["marks"])}
        c.xs15_at = b15[-1][0]
    b1 = _closed(c.c1m, now, 60)
    if b1 and b1[-1][0] != c.xs1m_at and len(b1) >= 10:
        r = xscalper([{"t": b[0], "o": b[1], "h": b[2], "l": b[3], "c": b[4], "v": b[5]} for b in b1[-120:]])
        c.xs1m = {"dir": r["dir"][-1]}; c.xs1m_at = b1[-1][0]
    return c.xs15, c.xs1m

def phase(c, now, book=None):
    """Where the coin is in its pump-and-dump life, from the stream alone (Alex: "meme coins are pump and dump. You will not
    buy the top"): 'dead' | 'distribution' | 'pump' | 'accumulation', and why.
      dead         no trade for 60 s, or price under 40% of its 10-minute peak
      distribution after the peak: the dev sold, or the biggest buyer of the last 5 min is selling (>= half of it in 60 s),
                   or two lower 15 s swing highs while sell SOL rises (last 60 s over the 60 s before) and beats buy SOL
      pump         a run of >= 25% from the 10-minute low to a peak inside the last 5 minutes, and not distribution
      accumulation anything else (a range)"""
    from systems import bars15  # local import: systems imports core
    if now - c.last_t > 60: return "dead", "no trades for 60 s"
    B = bars15(c, now)[-40:]
    if len(B) < 6: return "accumulation", "young"
    P = max(range(len(B)), key=lambda i: B[i][2]); peak = B[P][2]
    if c.px < 0.4 * peak: return "dead", "under 40% of the peak"
    if c.dev_sold_t and now - c.dev_sold_t < 600: return "distribution", "the dev sold"
    R = c.recent; buys = collections.Counter(); sells60 = collections.Counter()
    for t, b, sol, u, _ in R:
        if b: buys[u] += sol
        elif now - t <= 60: sells60[u] += sol
    if buys:
        w, v = buys.most_common(1)[0]
        if v >= 1.0 and sells60.get(w, 0) >= 0.5 * v: return "distribution", "the biggest buyer is selling"
    s60 = sum(r[2] for r in R if not r[1] and now - r[0] <= 60); s120 = sum(r[2] for r in R if not r[1] and 60 < now - r[0] <= 120)
    b60 = sum(r[2] for r in R if r[1] and now - r[0] <= 60)
    sw = [B[i][2] for i in range(max(P, 1), len(B) - 1) if B[i][2] >= B[i - 1][2] and B[i][2] >= B[i + 1][2]]
    lower_highs = sum(1 for i in range(1, len(sw)) if sw[i] < sw[i - 1])
    if lower_highs >= 2 and s60 > s120 and s60 > b60: return "distribution", "lower highs, sellers rising"
    L = min(range(0, P + 1), key=lambda i: B[i][3]); low = B[L][3]
    if low > 0 and peak / low - 1 >= 0.25 and len(B) - 1 - P <= 20: return "pump", f"+{peak / low - 1:.0%} run, peak {(len(B) - 1 - P) * 15} s ago"
    return "accumulation", "range"

def features(c, now):
    R = c.recent; f = {}
    def px_at(ago):
        p = None
        for t, _, _, _, x in R:
            if t <= now - ago: p = x
            else: break
        return p
    p60, p15 = px_at(60), px_at(15)
    f["ret60"] = c.px / p60 - 1 if p60 else None
    f["ret15"] = c.px / p15 - 1 if p15 else None
    b60 = [r for r in R if now - r[0] <= 60]; b120 = [r for r in R if now - r[0] <= 120]
    bs = sum(r[2] for r in b60 if r[1]); ss = sum(r[2] for r in b60 if not r[1])
    f["vol60"] = bs + ss; f["buy_share60"] = bs / (bs + ss) if bs + ss else 0; f["net60"] = bs - ss; f["n60"] = len(b60)
    buyers = collections.Counter();
    for r in b120:
        if r[1] and r[3]: buyers[r[3]] += r[2]
    f["uniq_buyers120"] = len(buyers); tb = sum(buyers.values())
    f["top_wallet_share120"] = max(buyers.values()) / tb if tb else 0
    hi = max((x for _, x in c.hi), default=c.px); lo = max(1e-18, min((x for _, x in c.hi), default=c.px))
    f["from_hi5m"] = c.px / hi - 1; f["run5m"] = hi / lo - 1
    b15 = _closed(c.c15, now, 15)[-8:]
    f["atr15"] = sum((b[2] - b[3]) / b[4] for b in b15) / len(b15) if b15 else 0
    f["mc_usd"] = None
    # risk from the stream
    f["dev_sold"] = c.dev_sold
    if c.seen_from_birth and c.bal:
        hold = sorted((v for k, v in c.bal.items() if v > 0), reverse=True)
        sup = SUPPLY * (2 if c.mayhem else 1)  # inspector 25 Nov (round 7): a mayhem mint holds 2e9 tokens; /1e9 doubled every share (false 'dev holds' refusals)
        f["top10_pct"] = 100 * sum(hold[:10]) / sup
        f["dev_pct"] = 100 * max(0.0, c.bal.get(c.creator, 0.0)) / sup if c.creator else None
        f["early_pct"] = 100 * sum(max(0.0, c.bal.get(w, 0.0)) for w in c.early) / sup
    else: f["top10_pct"] = f["dev_pct"] = f["early_pct"] = None
    K = KOLS.get("set") or set()  # the public scalpers (degen/kols.json) buying this coin in the last 5 minutes
    f["kol_buyers5m"] = len({r[3] for r in R if r[1] and r[3] in K})
    return f
KOLS = {}
def load_kols(path):
    import json
    try: KOLS["set"] = set(json.load(open(path))["wallets"])
    except Exception: KOLS["set"] = set()

def risk(c, now, book, S, cool=True):
    """The hard refusals every entry system shares: range, rug signs from the stream (dev sold, dev / bundle / top-10 holdings,
    one wallet doing the buying), thin flow, and the cost check (the coin's normal range must cover the round trip twice).
    -> (refusal or None, features)"""
    E, K = S["entry"], S["risk"]
    mc = book.usd(c.mc_sol)
    if not (S["mc_min_usd"] <= mc <= S["mc_max_usd"]): return "out of range", None
    nx = str(E.get("filters", "")).startswith("nx_")  # the 25 Nov research families (engine.nx_entry); mayhem only if nx_mayhem
    if c.mayhem and E.get("filters") not in ("tourney_dip", "win70") and not (nx and E.get("nx_mayhem")): return "mayhem coin", None  # the tested dip rule made its money on mayhem coins (25 Nov)
    if cool and now < c.cool: return "cooldown", None
    if now - c.last_t > 30: return "quiet", None
    if now < book.gap_until: return "stream gap (30 s after a hole)", None
    f = features(c, now); f["mc_usd"] = round(mc)
    # Desk 25 Nov (Alex: "you lose a tiny scalp ... as long as it's not a rug"): entry.filters "rug_only" keeps ONLY the rug
    # refusal the stream can see (the dev selling); every flow/quiet/cost/dip/volume filter is skipped. Default "full".
    if E.get("filters") == "rug_only":
        return (f"dev sold {c.dev_sold:.2f} SOL" if c.dev_sold > K["dev_sell_sol_max"] else None), f
    if E.get("filters") in ("tourney_dip", "win70") or nx:  # no flow filters (as tested); 25 Nov 07:40, night paper: two exits filled -39% / -45% after a
        # rug inside the 8 s exit: the stream's rug signs (dev sold or holding, bundles, top 10, one wallet buying) now refuse too
        if c.dev_sold > K["dev_sell_sol_max"]: return f"dev sold {c.dev_sold:.2f} SOL", f
        if E.get("td_rug_gate", True):
            if f["dev_pct"] is not None and f["dev_pct"] > K["max_dev_pct"]: return f"dev holds {f['dev_pct']:.1f}%", f
            if f["early_pct"] is not None and f["early_pct"] > K["max_early_pct"]: return f"bundle/snipers hold {f['early_pct']:.1f}%", f
            if f["top10_pct"] is not None and f["top10_pct"] > K["max_top10_pct"]: return f"top 10 hold {f['top10_pct']:.1f}%", f
            if f["top_wallet_share120"] > K["max_wallet_share"] and f["uniq_buyers120"] < 20: return f"one wallet is {f['top_wallet_share120']:.0%} of the buying", f
        return None, f
    # Alex, 24 Nov: "get 10% and go" — a coin is NOT refused only because it may rug later. The rug signs (dev holding, bundles,
    # top-10, one wallet doing the buying) are features for the calculated decision and triggers for the instant exit; only a
    # dump happening NOW (core.phase "distribution") blocks an entry. risk.hard_rug_refusals true brings the old refusals back.
    if K.get("hard_rug_refusals"):
        if c.dev_sold > K["dev_sell_sol_max"]: return f"dev sold {c.dev_sold:.2f} SOL", f
        if f["dev_pct"] is not None and f["dev_pct"] > K["max_dev_pct"]: return f"dev holds {f['dev_pct']:.1f}%", f
        if f["early_pct"] is not None and f["early_pct"] > K["max_early_pct"]: return f"bundle/snipers hold {f['early_pct']:.1f}%", f
        if f["top10_pct"] is not None and f["top10_pct"] > K["max_top10_pct"]: return f"top 10 hold {f['top10_pct']:.1f}%", f
        if f["top_wallet_share120"] > K["max_wallet_share"] and f["uniq_buyers120"] < 20: return f"one wallet is {f['top_wallet_share120']:.0%} of the buying", f
    if f["n60"] < E["min_trades60"] or f["uniq_buyers120"] < E["min_buyers120"]: return "thin flow", f
    # cost-aware: the coin's normal 15 s range, scaled to the holding time, must cover the round trip twice
    exp_move = f["atr15"] * math.sqrt(max(1, S["exit"]["max_hold_s"] / 15)) * 0.5
    f["exp_move"] = round(exp_move, 4)
    if exp_move < E["min_move_x_cost"] * S["cost_round_trip"]: return f"too quiet to beat the {S['cost_round_trip']:.0%} cost", f
    if f["buy_share60"] < E.get("min_buy_share60", 0): return "sellers ahead in the last 60 s", f  # momentum must still be rising
    return None, f

def score(c, now, book, S, f=None):
    """-> (score 0-100, refusal reason or None, features): the shared refusals, then the momentum score (one of the systems)."""
    E = S["entry"]
    if f is None:
        why, f = risk(c, now, book, S)
        if why: return 0, why, f
    if f["run5m"] > E["late_run5m"] and f["from_hi5m"] > -0.03: return 0, f"late: +{f['run5m']:.0%} in 5 min, at the high", f
    x15, x1 = xs_state(c, now); sc = 0
    if x15:
        if x15["buy_age"] is not None and x15["buy_age"] <= E["xs_fresh_bars"]: sc += 30
        elif x15["dir"] == 1: sc += 10
    if x1 and x1["dir"] == 1: sc += 15
    r60 = f["ret60"] or 0
    if E["ret60_min"] <= r60 <= E["ret60_max"]: sc += 15
    if f["buy_share60"] >= 0.7: sc += 15
    elif f["buy_share60"] >= 0.6: sc += 10
    if f["net60"] >= E["net60_sol"]: sc += 10
    if f["uniq_buyers120"] >= 12: sc += 10
    if -0.15 <= f["from_hi5m"] <= -0.02: sc += 5
    if c.src == "curve" and c.prog is not None and 0.4 <= c.prog <= 0.97: sc += 5
    if c.src == "amm" and c.grad_t and now - c.grad_t < 1800: sc += 5
    if x15 and x15["dir"] != 1: sc = min(sc, 69)  # never above the momentum bar (70) against the 15 s X Scalper
    f["xs15"] = x15; f["xs1m"] = x1
    return sc, None, f

class Position:
    def __init__(s, mint, sym, t, px, size_sol, why):
        s.mint, s.sym, s.t, s.px, s.size, s.why = mint, sym, t, px, size_sol, why; s.best = px; s.exit_reason = None; s.exit_px = None; s.exit_t = None; s.state = "open"
def exit_check(p, c, now, S):
    """The exit on every trade and every second: TP, stop, trail, X Scalper SELL on 15 s, dev sell, sellers taking over, time."""
    X = S["exit"]; g = c.px / p.px - 1; p.best = max(p.best, c.px); b = p.best / p.px - 1
    if g >= X["tp"]: return f"take profit {g:+.1%}"
    if g <= X["sl"]: return f"stop {g:+.1%}"
    if b >= X["trail_arm"] and c.px <= p.best * (1 - X["trail"]): return f"trail {g:+.1%} (best {b:+.1%})"
    if X.get("dev_sell_exit", True) and c.dev_sold_t and c.dev_sold_t > p.t: return f"dev sold, out {g:+.1%}"
    # the first sign of a rug, on the stream: a sell burst (10 s of sells >= 3x the buys and >= 0.5 SOL), or the biggest buyer
    # of the last 5 minutes dumping half of it since we came in
    R10 = [r for r in c.recent if now - r[0] <= 10 and r[0] > p.t]; b10 = sum(r[2] for r in R10 if r[1]); s10 = sum(r[2] for r in R10 if not r[1])  # only sells AFTER our entry
    if X.get("burst_exit", True) and s10 >= 0.5 and s10 >= 3 * max(b10, 0.05) and g < X["tp"] * 0.5: return f"sell burst ({b10:.1f}/{s10:.1f} SOL in 10 s) {g:+.1%}"
    if X.get("whale_exit", True):
        bb = collections.Counter(); ss_ = collections.Counter()
        for t, buy, sol, u, _ in c.recent:
            if buy: bb[u] += sol
            elif t >= p.t: ss_[u] += sol
        if bb:
            w, v = bb.most_common(1)[0]
            if v >= 1.0 and ss_.get(w, 0) >= 0.5 * v: return f"biggest buyer dumping, out {g:+.1%}"
    x15, _ = xs_state(c, now)
    if X.get("xs_sell_15s", True) and x15 and x15["sell_now"] and now - p.t > 15: return f"X Scalper SELL {g:+.1%}"
    if X.get("xs_tp_exit", True) and g > 0.03 and x15 and x15["tp_now"]: return f"X Scalper TP {g:+.1%}"  # off = let a trail run
    R = [r for r in c.recent if now - r[0] <= 30]; bs = sum(r[2] for r in R if r[1]); ss = sum(r[2] for r in R if not r[1])
    if now - p.t > 20 and ss > X["sellers_x"] * max(bs, 0.05) and ss >= 1.0: return f"sellers took over ({bs:.1f}/{ss:.1f} SOL in 30 s) {g:+.1%}"
    if now - p.t > X["max_hold_s"]: return f"time {g:+.1%}"
    return None
