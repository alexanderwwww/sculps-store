# LEARN: X keeps looking for money on crypto by itself (Alex, 24 Nov 2026: "Scrape stuff, but scrape it good. You're always
# learning."). Once a day, with public read-only data only:
#   1. COLLECT ideas: proven-whale fills (side vs the daily trend, hold time, maker share), funding + open interest snapshots,
#      liquidation-cascade candles on the BTC/ETH/SOL tape, and the repo's own notes (trading-lab, library, edge-lab) mapped to
#      rule templates. Raw collections go to x/data/*.jsonl so data-hungry ideas grow day by day.
#   2. TEST every idea as a concrete rule on 2 years of 15m/1d bars with real fees and Hyperliquid's hourly funding, fills the way
#      the cursor gets them: a maker limit fills fully only when price trades THROUGH it by more than 0.02%, a touch fills 30%
#      (queue position), no touch = no fill; stop = taker + slippage, target = maker.
#   3. PROMOTE to paper only if BOTH halves are positive after fees and funding (and n >= min_backtest_trades); paper -> live
#      after learn.paper_trades_to_live paper exits with a positive sum; live -> paper when the last learn.demote_last_n live exits
#      sum below zero. Every change is journaled with its numbers; the ledger is trading-why/x-ledger.json (the council reads it).
#   python3 x/learn.py [--once] [--ideas file.json] [--bars synthetic.json]
import glob, json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import core, marketdata as M
TAKER, MAKER, SLIP = 0.00045, 0.00015, 0.0002
H = 3_600_000; Q = 15 * M.MIN
CORE = ("daily_trend:BTC", "daily_trend:ETH", "daily_trend:SOL", "orb_btc:hyperliquid", "orb_btc:kraken", "mnq_first5:tvpaper")

def ledger_path(): return os.path.join(core.jdir(), "x-ledger.json")
def load():
    try: return json.load(open(ledger_path()))
    except Exception: return {"rules": {}, "updated": None}
def save(L): L["updated"] = core.athens().strftime("%Y-%m-%d %H:%M"); os.makedirs(core.jdir(), exist_ok=True); json.dump(L, open(ledger_path(), "w"), indent=1)
def status_of(rule):
    S = core.settings()
    if rule in S.get("live_override", []): return "live"
    return load()["rules"].get(rule, {}).get("status", "paper" if rule.split(":")[0] in ("daily_trend", "orb_btc", "mnq_first5") else "off")

# ---------------- rule templates: each yields (i, side, limit px, stop, target, max_hold_bars) on 15m bars ----------------
def _daily_index(B15, D):
    j = 0; idx = []
    for b in B15:
        while j + 1 < len(D) and D[j + 1][0] + M.DAY <= b[0]: j += 1
        idx.append(j if D[j][0] + M.DAY <= b[0] else -1)
    return idx
def t_trend_ma(B15, D, F, p):
    """Daily close vs its n-day average; enter on a 15m dip to the EMA20 that closes back with the trend (the core, any n)."""
    cl = [d[4] for d in D]; ma = M.sma(cl, p["n"]); at = M.atr(D, 14); e = M.ema([b[4] for b in B15], 20); di = _daily_index(B15, D)
    for i in range(21, len(B15)):
        k = di[i]
        if k < 0 or ma[k] is None or at[k] is None: continue
        s = 1 if cl[k] > ma[k] else -1; b = B15[i]
        if p.get("funding_cap") and F:
            fr = sum(F.get(b[0] - b[0] % H - h * H, 0) for h in range(24)) * 365  # 24h sum x 365 = yearly rate
            if s * fr > p["funding_cap"]: continue  # crowded on our side: skip
        if (b[3] <= e[i] < b[4]) if s > 0 else (b[2] >= e[i] > b[4]):
            d = 2 * at[k]; yield (i, s, b[4], b[4] - s * d, b[4] + s * p.get("r", 3) * d, 96 * 5)
def t_funding_fade(B15, D, F, p):
    """Crowded funding mean-reverts: 24h funding at an extreme (yearly rate beyond `cap`) -> fade it for `hold` hours."""
    last = -10 ** 9; at = M.atr(D, 14); di = _daily_index(B15, D)
    for i in range(1, len(B15)):
        b = B15[i]
        if b[0] % H or i - last < p["hold"] * 4 or di[i] < 0 or at[di[i]] is None: continue
        fr = sum(F.get(b[0] - h * H, 0) for h in range(24)) * 365
        if abs(fr) < p["cap"]: continue
        s = -1 if fr > 0 else 1; d = 1.5 * at[di[i]]; last = i
        yield (i, s, b[4], b[4] - s * d, b[4] + s * 2 * d, p["hold"] * 4)
def t_cascade(B15, D, F, p):
    """Liquidation-cascade candle (range > k x 15m ATR and volume > v x its 20-bar average): fade (dir -1) or follow (+1) it."""
    tr = [b[2] - b[3] for b in B15]; a = M.sma(tr, 48); vv = M.sma([b[5] for b in B15], 20)
    for i in range(49, len(B15)):
        b = B15[i]
        if a[i - 1] is None or vv[i - 1] is None or tr[i] < p["k"] * a[i - 1] or b[5] < p["v"] * vv[i - 1] or b[4] == b[1]: continue
        mv = 1 if b[4] > b[1] else -1; s = mv * p["dir"]; d = tr[i] * 0.6
        px = b[4] - mv * tr[i] * 0.25 if p["dir"] < 0 else b[4]
        yield (i, s, px, px - s * d, px + s * 1.5 * d, 16)
def t_donchian(B15, D, F, p):
    """Daily close beyond the n-day high/low: enter with it on the next 15m dip (Donchian / breakout notes)."""
    di = _daily_index(B15, D); at = M.atr(D, 14); prev = None
    for i in range(1, len(B15)):
        k = di[i]
        if k < p["n"] or at[k] is None or k == prev: continue
        hi = max(x[2] for x in D[k - p["n"]:k]); lo = min(x[3] for x in D[k - p["n"]:k]); c = D[k][4]
        s = 1 if c > hi else -1 if c < lo else 0
        if not s: continue
        prev = k; d = 2 * at[k]; b = B15[i]; yield (i, s, b[4], b[4] - s * d, b[4] + s * 3 * d, 96 * 5)
TEMPLATES = {"trend_ma": t_trend_ma, "funding_fade": t_funding_fade, "cascade": t_cascade, "donchian": t_donchian}

# ---------------- the cursor-style simulator ----------------
def simulate(B15, sigs, F, wait=6):
    T = []; busy = -1
    for i, s, px, sl, tp, hold in sigs:
        if i <= busy: continue
        fill = 0.0; f = None
        for j in range(i + 1, min(len(B15), i + 1 + wait)):
            b = B15[j]; through = (b[3] < px * (1 - 0.0002)) if s > 0 else (b[2] > px * (1 + 0.0002))
            touch = (b[3] <= px) if s > 0 else (b[2] >= px)
            if through: fill = 1.0; f = j; break
            if touch and fill == 0: fill = 0.3; f = j; break
        if not f: continue
        d = abs(px - sl); out = None
        for k in range(f, min(len(B15), f + hold)):
            b = B15[k]
            if (b[3] <= sl) if s > 0 else (b[2] >= sl): out = (sl, TAKER + SLIP, k); break
            if (b[2] > tp) if s > 0 else (b[3] < tp): out = (tp, MAKER, k); break
        if out is None: k = min(len(B15) - 1, f + hold - 1); out = (B15[k][4], TAKER + SLIP, k)
        x, fee, k = out
        fund = sum(F.get(B15[f][0] - B15[f][0] % H + h * H, 0) for h in range(1, (B15[k][0] - B15[f][0]) // H + 1)) * s * px if F else 0
        R = ((x - px) * s - px * MAKER - x * fee - fund) / d
        T.append((B15[i][0], R * fill, fill)); busy = k
    return T

def grade(T, need):
    if len(T) < need: return dict(n=len(T), verdict="too few trades")
    m = len(T) // 2; h1 = sum(r for _, r, _ in T[:m]); h2 = sum(r for _, r, _ in T[m:])
    return dict(n=len(T), avgR=round(sum(r for _, r, _ in T) / len(T), 3), win=round(sum(r > 0 for _, r, _ in T) / len(T), 2),
                first_half_R=round(h1, 2), second_half_R=round(h2, 2), partial_fills=sum(f < 1 for *_, f in T), verdict="both halves positive" if h1 > 0 and h2 > 0 else "fails a half")

# ---------------- 1. collect ----------------
NOTE_MAP = {r"funding": "funding_fade", r"liquidat|cascade|sweep": "cascade", r"donchian|breakout|52.week|new high": "donchian", r"trend|moving average|\bma\b|sma|ema": "trend_ma"}
def collect_notes():
    """Which templates the repo's own notes talk about (trading-lab reels, library/, edge-lab): the idea's source line."""
    found = {}
    for pat in (".claude/skills/trading-lab/**/*.md", "tools/supercomputer/library/**/*", ".claude/skills/edge-lab/SKILL.md"):
        for f in glob.glob(core.rootpath(pat), recursive=True):
            if not os.path.isfile(f) or os.path.getsize(f) > 2_000_000: continue
            try: t = open(f, errors="ignore").read().lower()
            except Exception: continue
            for rx, tpl in NOTE_MAP.items():
                if re.search(rx, t): found.setdefault(tpl, []).append(os.path.relpath(f, core.ROOT))
    return {k: sorted(set(v))[:5] for k, v in found.items()}
def collect_market(S):
    """Funding, open interest and premium for every perp right now (metaAndAssetCtxs), plus the proven whales' last-day fills."""
    os.makedirs(M.DATA, exist_ok=True); out = {}
    try:
        meta, ctx = M.info({"type": "metaAndAssetCtxs"})
        snap = {u["name"]: dict(funding=float(c.get("funding") or 0), oi=float(c.get("openInterest") or 0), premium=float(c.get("premium") or 0)) for u, c in zip(meta["universe"], ctx) if u["name"] in ("BTC", "ETH", "SOL")}
        with open(os.path.join(M.DATA, "ctx-days.jsonl"), "a") as f: f.write(json.dumps(dict(t=core.now_s(), ctx=snap)) + "\n")
        out["ctx"] = snap
    except Exception as e: out["ctx_error"] = str(e)
    try:
        import spy; W = list(spy.wallets(S))[:12]; since = core.now_ms() - M.DAY; st = dict(fills=0, maker=0, with_trend=0, wallets=0)
        D = {c: M.candles(c, "1d", core.now_ms() - 40 * M.DAY) for c in ("BTC", "ETH", "SOL")}
        side = {c: (1 if d[-2][4] > sum(x[4] for x in d[-22:-2]) / 20 else -1) for c, d in D.items() if len(d) > 22}
        for a in W:
            fl = M.info({"type": "userFillsByTime", "user": a, "startTime": since}); st["wallets"] += 1
            for x in fl:
                if x["coin"] not in side or not x.get("dir", "").startswith("Open"): continue
                st["fills"] += 1; st["maker"] += not x.get("crossed", True)
                st["with_trend"] += (1 if "Long" in x["dir"] else -1) == side[x["coin"]]
        with open(os.path.join(M.DATA, "whale-days.jsonl"), "a") as f: f.write(json.dumps(dict(t=core.now_s(), **st)) + "\n")
        out["whales"] = st
    except Exception as e: out["whales_error"] = str(e)
    return out
def ideas_from(notes, market):
    """Concrete, testable rules. Each idea names where it came from."""
    I = []
    for c in ("BTC", "ETH", "SOL"):
        for n in (10, 50): I.append(dict(id=f"trend_ma:{c}:n{n}", template="trend_ma", coin=c, params=dict(n=n), source="core variant; " + ", ".join(notes.get("trend_ma", [])[:2])))
        I.append(dict(id=f"trend_ma:{c}:n20:fcap0.3", template="trend_ma", coin=c, params=dict(n=20, funding_cap=0.3), source="funding veto idea (edge-lab rule B3)"))
        for cap in (0.3, 0.6): I.append(dict(id=f"funding_fade:{c}:cap{cap}", template="funding_fade", coin=c, params=dict(cap=cap, hold=24), source="funding/OI collection; " + ", ".join(notes.get("funding_fade", [])[:2])))
        for d in (-1, 1): I.append(dict(id=f"cascade:{c}:{'fade' if d < 0 else 'follow'}", template="cascade", coin=c, params=dict(k=3, v=4, dir=d), source="liquidation clusters (cascade candles); " + ", ".join(notes.get("cascade", [])[:2])))
        I.append(dict(id=f"donchian:{c}:n20", template="donchian", coin=c, params=dict(n=20), source=", ".join(notes.get("donchian", [])[:2]) or "breakout notes"))
    w = market.get("whales") or {}
    if w.get("fills", 0) >= 20:
        I.append(dict(id="whale_trend_agree", template=None, coin="BTC", params={}, source=f"proven whales: {w['with_trend']}/{w['fills']} opens with the daily trend, {w['maker']} maker",
                      collecting="needs >= 60 days of whale-days.jsonl before it can be tested"))
    return I

# ---------------- 2+3. test, promote, demote ----------------
def journal_exits(rule, mode):
    return [r for r in core.read_journal() if r.get("event") == "exit" and r.get("rule") == rule and r.get("mode") == mode and isinstance(r.get("R"), (int, float))]
def change(L, rule, new, why, **nums):
    old = L["rules"].get(rule, {}).get("status")
    if old == new: return
    L["rules"].setdefault(rule, {})["status"] = new
    L["rules"][rule].setdefault("history", []).append(dict(at=core.athens().strftime("%Y-%m-%d %H:%M"), frm=old, to=new, why=why, **nums))
    core.journal("learn", "promote" if (old, new) in ((None, "paper"), ("rejected", "paper"), ("paper", "live")) else "demote" if new in ("paper", "rejected") and old in ("live", "paper") else "status", rule=rule, frm=old, to=new, why=why, **nums)
def lifecycle(L, S):
    """paper -> live after N confirming paper exits; live -> paper when the last N live exits sum below zero."""
    N = S["learn"]["paper_trades_to_live"]; K = S["learn"]["demote_last_n"]
    for rule, r in L["rules"].items():
        if r.get("status") == "paper" and not r.get("hold_paper"):
            ex = journal_exits(rule, "paper"); tot = round(sum(x["R"] for x in ex), 3)
            r["paper"] = dict(n=len(ex), sumR=tot)
            if len(ex) >= N and tot > 0: change(L, rule, "live", f"{len(ex)} paper trades confirm it", paper_n=len(ex), paper_sumR=tot)
        elif r.get("status") == "live":
            ex = journal_exits(rule, "live")[-K:]; tot = round(sum(x["R"] for x in ex), 3); r["live"] = dict(n=len(ex), sumR=tot)
            if len(ex) >= K and tot < 0: change(L, rule, "paper", f"last {K} live trades sum {tot}R < 0", live_n=len(ex), live_sumR=tot)
def seed_core(L):
    """The council's rules, graded by their own tests (x/data/daily-trend-report.json, hlscalp/params.json)."""
    rep = os.path.join(M.DATA, "daily-trend-report.json")
    try: dt_rep = json.load(open(rep))["coins"]
    except Exception: dt_rep = {}
    for c in ("BTC", "ETH", "SOL"):
        rid = f"daily_trend:{c}"
        if rid in L["rules"]: continue
        x = dt_rep.get(c, {}).get("x_3R", {}); h = x.get("halves", [None, None]); ok = h[0] is not None and h[0] > 0 and h[1] > 0
        L["rules"][rid] = dict(core=True, backtest=x, hold_paper=not ok, note=None if ok else "core rule: first half negative after fees+funding, so it stays PAPER until Alex puts it in live_override")
        change(L, rid, "paper", "core rule (council 24 Nov); backtest halves " + str(h), halves=h)
    try: p = json.load(open(os.path.join(core.SC, "hlscalp", "params.json")))
    except Exception: p = {}
    for v in ("hyperliquid", "kraken"):
        rid = f"orb_btc:{v}"
        if rid not in L["rules"]:
            L["rules"][rid] = dict(core=True, backtest=dict(IS=p.get("IS"), OOS=p.get("OOS")))
            change(L, rid, "paper", "core rule (council): 24-month test IS/OOS both positive (thin)", IS=(p.get("IS") or {}).get("avgR"), OOS=(p.get("OOS") or {}).get("avgR"))
    if "mnq_first5:tvpaper" not in L["rules"]:
        L["rules"]["mnq_first5:tvpaper"] = dict(core=True, hold_paper=True, note="TradingView paper IS the venue; funded live needs FundedNext connected")
        change(L, "mnq_first5:tvpaper", "paper", "core rule: 60 days of data only (thin)")

def run_once(S, ideas=None, bars=None):
    L = load(); seed_core(L)
    notes = collect_notes() if ideas is None else {}
    market = collect_market(S) if ideas is None else {}
    I = ideas if ideas is not None else ideas_from(notes, market)
    data = {}
    for idea in I:
        rid = idea["id"]; r = L["rules"].setdefault(rid, dict(template=idea.get("template"), coin=idea.get("coin"), params=idea.get("params"), source=idea.get("source")))
        if r.get("core"): continue
        if idea.get("collecting"): r["collecting"] = idea["collecting"]; change(L, rid, "collecting", idea["collecting"]); continue
        if r.get("status") in ("paper", "live") and r.get("tested") == idea.get("params"): continue
        c = idea["coin"]
        if c not in data:
            if bars: B15 = [tuple(b) for b in bars[c]["15m"]]; D = [tuple(b) for b in bars[c]["1d"]]; F = {int(k): v for k, v in bars[c].get("funding", {}).items()}
            else:
                m1 = M.hist1m(c); B15 = M.agg(m1, 15); D = M.agg(m1, 1440); F = {t - t % H: x for t, x in M.funding(c, D[0][0])}
            data[c] = (B15, D, F)
        B15, D, F = data[c]
        g = grade(simulate(B15, list(TEMPLATES[idea["template"]](B15, D, F, idea["params"])), F), S["learn"]["min_backtest_trades"])
        r["backtest"] = g; r["tested"] = idea.get("params"); r["tested_at"] = core.athens().strftime("%Y-%m-%d %H:%M")
        if g.get("verdict") == "both halves positive": change(L, rid, "paper", "both halves positive after fees + funding", **{k: g[k] for k in ("n", "avgR", "first_half_R", "second_half_R")})
        else: change(L, rid, "rejected", g.get("verdict"), **{k: g.get(k) for k in ("n", "avgR", "first_half_R", "second_half_R")})
    lifecycle(L, S); L["last_collect"] = dict(notes=notes, market=market); save(L)
    st = {}
    for r in L["rules"].values(): st[r.get("status")] = st.get(r.get("status"), 0) + 1
    return core.status("learn", ", ".join(f"{v} {k}" for k, v in sorted(st.items(), key=lambda x: str(x[0]))))

if __name__ == "__main__":
    a = sys.argv[1:]
    ideas = json.load(open(a[a.index("--ideas") + 1])) if "--ideas" in a else None
    bars = json.load(open(a[a.index("--bars") + 1])) if "--bars" in a else None
    print(run_once(core.settings(), ideas, bars))
