# ΑΠΟΛΛΩΝ
# The meme autopilot (Alex, 23 Nov 2026, 04:05 Athens: "go into more and bigger position, 0.16 SOL, and make some fast scalps …
# you always wait for the validation entry and then you go, but don't wait on one coin all night, this is memes, so go on").
# Loop: Trenches watcher finds a coin that is moving -> research gate (memetrade --dry) -> wait at most 15 minutes for Alex's
# break + retest on the 1m chart -> memetrade buys 0.1618 SOL and sells fast. Then the next coin. Every coin seen is skipped after.
#   python3 memeauto.py [--hours 1.9]
import json, os, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); A = sys.argv[1:]; HOURS = float(A[A.index("--hours") + 1]) if "--hours" in A else 1.9
LOG = os.path.join(HERE, "..", "..", ".claude", "skills", "drifting", "scalp-log.md")
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"accept": "application/json", "user-agent": "memeauto"}), timeout=20))
def log(s): print(time.strftime("%H:%M:%S"), s, flush=True)
def feed(kind, sym, text, chg=None):  # the Symbiote crystal in the office radar room reads this (daytrader /memes)
    try: urllib.request.urlopen(urllib.request.Request("https://daytrader.gardenbuddystore.workers.dev/memes", data=json.dumps({"kind": kind, "sym": sym, "text": text, "chg": chg}).encode(), headers={"content-type": "application/json", "user-agent": "memeauto"}), timeout=10)
    except Exception: pass
def candles(pool):
    o = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=1&limit=40")
    return sorted(o["data"]["attributes"]["ohlcv_list"])[:-1]  # closed candles only: [t, o, h, l, c, v]
def level(C):
    """The breakout level: the high of the range the coin sat in before its first close above that range (10-candle range)."""
    for i in range(10, len(C)):
        hi = max(x[2] for x in C[i - 10:i])
        if C[i][4] > hi * 1.03: return hi, i
    return None, None
def unlock():
    try: os.remove("/tmp/gmgn-trade.lock")
    except OSError: pass
QUEUE = "/tmp/symbiote-movers.jsonl"  # Symbiote (symbiote.py) watches every launch and appends its movers here; touched every sweep
def from_queue(skip, max_age_s=900):
    """Newest unhandled mover from Symbiote's queue. None = queue stale (> 3 min, Symbiote down): use trenches.py.
    {} = Symbiote alive but nothing new. Flags older than 15 minutes are history, not a move."""
    try:
        if time.time() - os.path.getmtime(QUEUE) > 180: return None
        L = open(QUEUE).read().splitlines()
    except OSError: return None
    for l in reversed(L):
        try: x = json.loads(l)
        except ValueError: continue
        if x.get("ca") and x["ca"] not in skip and time.time() - x.get("at", time.time()) <= max_age_s: return x
    return {}
skip = set(); t0 = time.time()
while time.time() - t0 < HOURS * 3600:
    c = from_queue(skip)
    if c == {}: time.sleep(15); continue
    if c is None:
        r = subprocess.run([sys.executable, os.path.join(HERE, "trenches.py"), "--max-min", "30", "--skip", ",".join(skip) or "x"], capture_output=True, text=True)
        hit = [l for l in r.stdout.splitlines() if l.startswith("{")]
        if not hit: log("symbiote queue stale; trenches: nothing moved (" + (r.stderr.strip().splitlines() or ["no output"])[-1][:120] + ")"); continue
        c = json.loads(hit[-1])
        feed("seen", c["sym"], f"{c['sym']} moving: mc ${c['mc'] / 1e3:,.0f}K, liq ${c['liq'] / 1e3:,.0f}K", c.get("m5"))  # Symbiote already posted its own flags
    ca = c["ca"]; skip.add(ca); log(f"moving ({'symbiote' if 'at' in c else 'trenches'}): {c['sym']} mc ${c['mc']:,.0f} liq ${c['liq']:,.0f}")
    try: g = subprocess.run([sys.executable, os.path.join(HERE, "memetrade.py"), ca, "--dry"], capture_output=True, text=True, timeout=170)
    except subprocess.TimeoutExpired:  # a killed memetrade never runs its atexit, and its lock would freeze trenches.py for an hour
        unlock(); log(f"{c['sym']}: gate timed out, next coin"); continue
    log("gate: " + " | ".join(l[9:] for l in g.stdout.splitlines() if "research" in l or "REFUSED" in l)[:300])
    why = next((l.split("REFUSED:")[1].strip() for l in g.stdout.splitlines() if "REFUSED:" in l), "")
    if g.returncode != 0 and "REFUSED: younger than 20 min" not in g.stdout: feed("refused", c["sym"], why or "filter said no"); continue  # anything but youth is a hard no
    feed("passed", c["sym"], "filter passed" if g.returncode == 0 else "clean, waiting until 20 min old")
    young = "younger than 20 min" in g.stdout
    pool = c.get("pair") or c["url"].rstrip("/").split("/")[-1]  # pairAddress: the DexScreener url is lowercased and GeckoTerminal 404s on it
    t1 = time.time(); bought = False
    while time.time() - t1 < 15 * 60:
        time.sleep(30)
        try: C = candles(pool)
        except Exception as e: log(f"{c['sym']}: candles failed ({str(e)[:60]})"); continue
        lv, i = level(C)
        if not lv: continue
        k = C[-1]
        if k[4] < lv * 0.93: log(f"{c['sym']}: lost the breakout level, next coin"); break
        if young:  # re-check the gate once it is old enough
            try: g = subprocess.run([sys.executable, os.path.join(HERE, "memetrade.py"), ca, "--dry"], capture_output=True, text=True, timeout=170)
            except subprocess.TimeoutExpired: unlock(); continue
            if g.returncode == 0: young = False
            elif "younger than 20 min" not in g.stdout: log(f"{c['sym']}: gate refused later, next coin"); break
            else: continue
        retest_ok = len(C) - 1 > i and k[3] <= lv * 1.08 and k[4] > lv and k[4] > k[1]
        # Memes may also be scalped on momentum when there is space (Alex, 23 Nov 04:45: "the meme coins you can even scrape them
        # perfectly for profits if you see there is space"): still close to the breakout (<= +35%), last two 1m candles green,
        # buyers 1.3x sellers over 5m. Stable markets (BTC, ETH, SOL, gold) keep the strict break + retest.
        try:
            Pq = max(get("https://api.dexscreener.com/latest/dex/tokens/" + ca).get("pairs") or [], key=lambda x: (x.get("liquidity") or {}).get("usd", 0))
            t5 = (Pq.get("txns") or {}).get("m5", {}); b5, s5 = t5.get("buys", 0), t5.get("sells", 0)
        except Exception: b5 = s5 = 0
        space_ok = lv < k[4] <= lv * 1.35 and k[4] > k[1] and C[-2][4] > C[-2][1] and b5 >= 1.3 * max(s5, 1)
        space_ok = False  # Alex, 23 Nov 05:25: "buy only on proven position retest … only when prices drop, never the top" (momentum entries off)
        if retest_ok:
            log(f"{c['sym']}: {'retest held' if retest_ok else f'momentum with space (buys/sells {b5}/{s5})'} at {k[4]:.8g} (level {lv:.8g}), BUY")
            feed("call", c["sym"], "retest held, BUY" if retest_ok else "momentum with space, BUY")
            try: b = subprocess.run([sys.executable, os.path.join(HERE, "memetrade.py"), ca], capture_output=True, text=True, timeout=1500)
            except subprocess.TimeoutExpired as ex: b = subprocess.CompletedProcess(ex.cmd, 1, (ex.stdout or b"").decode() if isinstance(ex.stdout, bytes) else (ex.stdout or ""), ""); log("trade timed out, check the wallet")
            out = b.stdout.strip().splitlines(); log(" / ".join(out[-4:])); bought = True
            import re as _re
            mv = _re.search(r"move ([+-][\d.]+)%", b.stdout); bt = "bought" in b.stdout
            if bt: feed("buy", c["sym"], "bought 0.1618 SOL")
            if mv: feed("result", c["sym"], out[-1][-90:], float(mv.group(1)))
            if mv:  # the GTA money pop-up on whatever Alex is watching, no tab switch (24 Nov)
                try:
                    from gtapop import pop
                    solp = float(next((x["priceUsd"] for x in (get("https://api.dexscreener.com/latest/dex/tokens/So11111111111111111111111111111111111111112").get("pairs") or []) if (x.get("quoteToken") or {}).get("symbol") in ("USDC", "USDT")), 0))
                    usd = 0.1618 * float(mv.group(1)) / 100 * solp
                    pop(("+" if usd >= 0 else "−") + f"${abs(usd):,.2f}", "#5fd35f" if usd >= 0 else "#ff4d5e", ("PAID · " if usd >= 0 else "STOPPED OUT · ") + c["sym"])
                except Exception as ex: log(f"popup: {ex}")
            open(LOG, "a").write(f"- {time.strftime('%Y-%m-%d %H:%M')} UTC · autopilot {c['sym']} ({ca[:6]}…) · " + " / ".join(out[-3:]) + "\n")
            break
    if not bought: log(f"{c['sym']}: no clean retest in 15 min, next coin")
log("autopilot stopped (time limit)")
