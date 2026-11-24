# Hyperliquid on its own (Alex 23 Nov: "on Hyperliquid you can trade anything ... try to upgrade the balance. Not bullshit trades.
# On Bitcoin there is no future ... trade something else ... you are the computer").
# Same calls as Kraken, nothing looser: a 15m break of the range, a retest that holds, and the proven whales (>= $5M) on the same
# side. BTC is left out on Hyperliquid (his words). On a call: switch to the Hyperliquid tab, place it through hltrade.py with the
# TP/SL on the order, read back the fill. One open trade at a time. Risk per trade = 10% of the account at the stop.
#   python3 hlauto.py [--hours 6] [--dry]
import os as _o, sys as _s  # RETIRED 24 Nov 2026 (council): Supercomputer X (tools/supercomputer/x/run.py) trades this account now;
if _o.environ.get("X_OLD_BOT") != "1": _s.exit("retired: Supercomputer X trades this account (python3 tools/supercomputer/x/run.py). X_OLD_BOT=1 runs the old bot.")  # one bot per account
import fcntl, json, math, os, subprocess, sys, time, urllib.request
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import schedule
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "krakenscan.py")).read().split("t0 = time.time()")[0]
_argv = sys.argv; sys.argv = [sys.argv[0]]; exec(src); sys.argv = _argv  # bars(), retest(), whales(), MK from the scanner itself
A = sys.argv[1:]; HRS = float(A[A.index("--hours") + 1]) if "--hours" in A else 6; DRY = "--dry" in A
ADDR = "0x654A6C36ac8f61057b8bC0f8cf1508210F9F259a"
SKIP = {"DOGE", "TRUMP"}  # BTC back in: trade the leaders first (Alex 24 Nov, about WLD vs BTC)  # BTC: Alex 23 Nov; DOGE: never (his standing rule)
def info(body):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=json.dumps(body).encode(), headers={"content-type": "application/json"}), timeout=15))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(3 * (i + 1))
    raise RuntimeError("hyperliquid 429")
META = {u["name"]: u for u in info({"type": "meta"})["universe"]}
def htf(coin, side):  # 4h AND daily close on the trade's side of their 20-bar average (never-again 24 Nov)
    now = int(time.time() * 1000)
    for iv, back in (("4h", 6 * 86400000), ("1d", 40 * 86400000)):
        try: cl = [float(x["c"]) for x in info({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": now - back, "endTime": now}})][-21:-1]
        except Exception: return False
        if len(cl) < 20 or (side == "long") != (cl[-1] > sum(cl) / len(cl)): return False
    return True
def top_coins(n=25):  # Hyperliquid's busiest perps right now (read live, never a fixed list)
    m, ctx = info({"type": "metaAndAssetCtxs"})
    v = sorted(((float(c["dayNtlVlm"]), u["name"]) for u, c in zip(m["universe"], ctx) if not u.get("isDelisted")), reverse=True)
    return [c for _, c in v if c not in SKIP][:n]
def hlbars(coin):  # closed 15m candles from Hyperliquid itself, same shape as the Kraken scanner's bars()
    now = int(time.time() * 1000)
    c = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": "15m", "startTime": now - 30 * 3600 * 1000, "endTime": now}})
    return [(x["t"], float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"])) for x in c if x["T"] < now]
def px(p, d=0):  # Hyperliquid perp prices: at most 5 significant figures AND at most 6 - szDecimals decimals (ACE, FARTCOIN broke the second)
    return f"{round(float(f'{p:.5g}'), 6 - d):f}".rstrip("0").rstrip(".")
def account():
    c = info({"type": "clearinghouseState", "user": ADDR}); sp = info({"type": "spotClearinghouseState", "user": ADDR})
    usdc = sum(float(b["total"]) for b in sp.get("balances", []) if b["coin"] == "USDC")
    pos = [p["position"]["coin"] for p in c.get("assetPositions", []) if float(p["position"]["szi"])]
    return usdc, pos  # unified account: the USDC is the margin
JOURNAL = os.path.join(HERE, "..", "..", ".claude", "skills", "trading-why", "hl-journal.jsonl")
def journal(r):  # one row per setup (same breakout = same stop/target), also across restarts, so the grades are not counted twice
    k = lambda x: (x["coin"], x["side"], round(x["stop"], 8), round(x["tgt"], 8), x["sure"])
    if os.path.exists(JOURNAL) and any(l.strip() and k(json.loads(l)) == k(r) for l in open(JOURNAL)): return
    open(JOURNAL, "a").write(json.dumps(r) + "\n")
def grade():  # "you must learn to earn": every signal, taken or not, is graded later by what price did first (target or stop)
    if not os.path.exists(JOURNAL): return
    rows = [json.loads(l) for l in open(JOURNAL) if l.strip()]; ch = False
    for r in rows:
        if "result" in r or time.time() - r["t"] < 1800: continue
        c = info({"type": "candleSnapshot", "req": {"coin": r["coin"], "interval": "5m", "startTime": r["t"] * 1000, "endTime": int(time.time() * 1000)}})
        L = r["side"] == "long"
        for x in c:
            hit_s = float(x["l"]) <= r["stop"] if L else float(x["h"]) >= r["stop"]; hit_t = float(x["h"]) >= r["tgt"] if L else float(x["l"]) <= r["tgt"]
            if hit_s or hit_t: r["result"] = "stop" if hit_s else "target"; ch = True; break
        if "result" not in r and time.time() - r["t"] > 12 * 3600: r["result"] = "neither"; ch = True
    if ch:
        open(JOURNAL, "w").write("".join(json.dumps(r) + "\n" for r in rows))
        g = [r for r in rows if r.get("result") in ("stop", "target")]
        for v in (True, False):
            s_ = [r for r in g if bool(r.get("fib_h")) == v and "fib_h" in r]
            if s_: print(f"  learn: fib zone={v}: {sum(r['result'] == 'target' for r in s_)}/{len(s_)} hit target first", flush=True)
        for k in ("sure", "trend", "busy"):
            for v in (True, False):
                s_ = [r for r in g if r.get(k) == v]
                if s_: print(f"  learn: {k}={v}: {sum(r['result'] == 'target' for r in s_)}/{len(s_)} hit target first", flush=True)
done = set(); t0 = time.time()
print(time.strftime("%H:%M"), "hlauto on", "(dry)" if DRY else "", flush=True)
while time.time() - t0 < HRS * 3600:
    ts = time.time(); errs = []
    try:
        eq, open_ = account()
        try: grade()
        except Exception as ex: print("grade", ex, flush=True)
        if open_: time.sleep(60); continue  # one trade at a time; its TP/SL are on the exchange
        net = whales()
        busy_coins = {o["coin"] for o in info({"type": "frontendOpenOrders", "user": ADDR})}  # once per scan, not 25 calls (429 risk)
        # reborn check 4: the leaders first; while BTC/ETH/SOL are in the same move, the copying alts are not taken this scan
        order = ["BTC", "ETH", "SOL"] + [c for c in top_coins() if c not in ("BTC", "ETH", "SOL")]
        leader_sides = set()
        for coin in order:
            if coin not in META: continue
            # a TP or SL left from an earlier trade on this coin would cut a new one (they are separate orders, 23 Nov inspector)
            if coin in busy_coins: continue
            try: K = hlbars(coin); sig = retest(K)
            except Exception as ex: errs.append(f"{coin}: {ex}"); continue
            if not sig: continue
            side, e, stop, tgt, hi, lo = sig; wn = net.get(coin, 0)
            if coin in ("BTC", "ETH", "SOL"): leader_sides.add(side)
            elif side in leader_sides: print(time.strftime("%H:%M"), coin, side, "skip: a leader is in the same move (reborn 4)", flush=True); continue
            # reborn check 3: not late. Skip if price already ran more than half of the way from the edge to the target.
            edge = hi if side == "long" else lo
            if abs(e - edge) > 0.5 * abs(tgt - edge): print(time.strftime("%H:%M"), coin, side, "skip: late, already ran past half (reborn 3)", flush=True); continue
            # Alex 23 Nov 09:30: "there is more stuff to trade ... what are you waiting". On Hyperliquid the break+retest is the
            # entry; the whales only veto (>= $1M against). Kraken Prop keeps the strict rule (whales >= $5M with us).
            agree = not ((wn > 0) != (side == "long") and abs(wn) >= 1e6)
            # Alex 24 Nov 00:50, after the WLD stop: "don't ever trade like that on Hyperliquid". No trade against the market's
            # whales: if the proven whales are net short BTC by $100M or more, no alt longs (and net long $100M+, no alt shorts).
            bw = net.get("BTC", 0)
            if (side == "long" and bw <= -100e6) or (side == "short" and bw >= 100e6): agree = False
            key = (coin, side, round(e, 6))
            if key in done: continue
            # "Only go when you are sure" (Alex 23 Nov 13:40): at this size every check must agree, not just the retest.
            #   trend: the 24h average (96 x 15m) is on our side;  push: the last hour traded >= 1.3x the day's average volume;
            #   hours: the busy windows 15-19 and 22-01 Athens, where the break+retest research found its only edge.
            sma = sum(x[4] for x in K[-96:]) / len(K[-96:]); trend = (e > sma) if side == "long" else (e < sma)
            vol = sum(x[5] for x in K[-4:]) / 4 / max(1e-9, sum(x[5] for x in K[-96:]) / len(K[-96:])); push = vol >= 1.3
            busy = schedule.size() > 0  # Alex's schedule (schedule.py): 16:30-18:30 full, 22:00-01:00 half, Mon-Fri only
            # edge-lab (23 Nov, 3 tests, both halves of the data): busy hours carry the edge; trend and volume lost out-of-sample in
            # 2 of 3 tests, so they are logged in the journal but no longer block a trade.
            # 24 Nov (edge-lab mtf test: with the 4h AND daily trend 61% win +0.32R, against -0.21R): required, plus busy hours.
            sure = agree and busy and htf(coin, side)
            # Fibonacci on several scales (Alex 23 Nov): is the entry inside the 0.5-0.786 pullback of the last 6h / 12h / 24h swing?
            # Logged with every signal; it becomes a filter only once the graded journal / edge-lab proves it.
            # edge-lab library test (23 Nov): retests in mid volatility (15m ATR percentile 25-75) did +0.21R, high (>75) did -0.03R.
            # Logged here so live grades decide whether it becomes a filter.
            trs = [max(x[2] - x[3], abs(x[2] - K[i - 1][4]), abs(x[3] - K[i - 1][4])) for i, x in enumerate(K) if i]
            atrs = [sum(trs[j - 14:j]) / 14 for j in range(14, len(trs) + 1)]
            atrp = round(100 * sum(a_ <= atrs[-1] for a_ in atrs) / len(atrs)) if atrs else None
            fibz = []
            for nb in (24, 48, 96):
                W = K[-nb:]; H_, L_ = max(x[2] for x in W), min(x[3] for x in W)
                if H_ > L_:
                    r = (H_ - e) / (H_ - L_) if side == "long" else (e - L_) / (H_ - L_)
                    if 0.5 <= r <= 0.786: fibz.append(nb // 4)
            journal({"t": int(time.time()), "coin": coin, "side": side, "e": e, "stop": stop, "tgt": tgt, "whales": round(wn), "trend": trend,
                     "vol": round(vol, 2), "busy": busy, "sure": sure, "fib_h": fibz, "atr_pct": atrp})
            agree = sure
            print(time.strftime("%H:%M"), coin, side, "at", e, "stop", round(stop, 6), "target", round(tgt, 6), f"whales ${wn / 1e6:+.1f}M", "AGREE" if agree else "skip", flush=True)
            if not agree: done.add(key); continue
            d = META[coin]["szDecimals"]; lev = META[coin]["maxLeverage"]
            # Alex 23 Nov 13:36: "go 70 percent, full leverage". 70% of the account as margin at the coin's maximum leverage.
            # Safety that cannot be skipped: the stop must sit well inside the liquidation distance (about 0.93/lev for 70% margin),
            # so the stop fires first. A setup whose stop is further than 0.6/lev away is skipped.
            if abs(e - stop) / e >= 0.6 / min(lev, 5): print(f"  stop {abs(e - stop) / e:.2%} too wide for {lev}x, liquidation would come first, skip", flush=True); done.add(key); continue
            # Size (Alex 24 Nov: "don't ever trade like that"): 70% margin at max leverage cost 18% of the account on one stop.
            # Back to risk-based: a stop costs at most 5% of the account, and never more than 3x the account in notional.
            qty = min(0.05 * eq / abs(e - stop), 3 * eq / e) * (schedule.size() or 1.0)  # half size in the night session
            qty = math.floor(qty * 10 ** d) / 10 ** d
            if qty * e < 10: print("  too small for Hyperliquid's $10 minimum, skip", flush=True); done.add(key); continue
            cmd = [sys.executable, "hltrade.py", coin, side, f"{qty:.{d}f}", px(tgt, d), px(stop, d), "--lev", str(min(lev, 5))] + (["--dry"] if DRY else [])
            # tv.lock is held from the front through the order: TradingView paper jobs (papertrade.py) bring their tab to the
            # front, and a point click on the Hyperliquid ticket needs its tab in front. Released on every path (finally).
            lk = open("/tmp/tv.lock", "w"); fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                line({"type": "front", "host": "app.hyperliquid.xyz"}, 15)  # Alex watches on the TV: show the tab that trades
                # THE WHY BEFORE THE TRADE (Alex 24 Nov: "no explanation why you would do this move before"): the reason goes on the TV
                # and into /tmp/hl-why-next.txt FIRST, then 60 s pass before the order, so Alex sees it and can stop it ("touch /tmp/hl-stop").
                why = (f"{side.upper()} {coin} @ {px(e, d)}  stop {px(stop, d)}  target {px(tgt, d)}  risk ${qty * abs(e - stop):.2f}\n"
                       f"1 trend 4h+1d with me: yes  2 break {px(hi if side == 'long' else lo, d)} + retest held  3 not late  4 leader-first ok\n"
                       f"5 BTC whales {net.get('BTC', 0) / 1e6:+.0f}M ok  6 size {qty * e:.0f}$ @ {min(lev, 5)}x  7 TP/SL on the order")
                open("/tmp/hl-why-next.txt", "w").write(why); print("  WHY:", why.replace("\n", " | "), flush=True)
                try:
                    line({"type": "eval", "host": "app.hyperliquid.xyz", "js": "(()=>{let d=document.getElementById('sc-why');if(!d){d=document.createElement('div');d.id='sc-why';document.body.appendChild(d)};d.style.cssText='position:fixed;left:50%;top:18%;transform:translateX(-50%);z-index:2147483002;background:rgba(10,10,18,.93);color:#fff;padding:22px 30px;border-radius:18px;font:700 26px Inter,sans-serif;white-space:pre;pointer-events:none;border:3px solid #ffd23f';d.textContent='NEXT TRADE IN 60 s\\n'+" + json.dumps(why) + ";setTimeout(()=>d.remove(),62000);return 1})()"}, 10)
                except Exception: pass
                for _ in range(60):
                    if os.path.exists("/tmp/hl-stop"): break
                    time.sleep(1)
                r = None
                if os.path.exists("/tmp/hl-stop"): print("  STOPPED by /tmp/hl-stop, not placed", flush=True); done.add(key)
                else:
                    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=180)
                    print("  "," ".join(cmd[1:]), "->", (r.stdout.strip().splitlines() or ["?"])[-1], r.stderr.strip()[-200:], flush=True)
            finally: lk.close()
            if r is None: continue
            if "FILLED" in r.stdout and "NOT FILLED" not in r.stdout:  # the TV shows WHY this trade exists (Alex: "the visuals")
                json.dump({"coin": coin, "side": side, "entry": e, "stop": stop, "target": tgt,
                           "why": f"BREAK {'ABOVE' if side == 'long' else 'BELOW'} {px(hi if side == 'long' else lo)} + RETEST HELD · TREND {'UP' if side == 'long' else 'DOWN'} · VOLUME {vol:.1f}x"}, open("/tmp/hl-trade.json", "w"))
            done.add(key); break
    except Exception as ex:
        print(time.strftime("%H:%M"), "error", ex, flush=True)
    if errs: print(time.strftime("%H:%M"), f"scan could not read {len(errs)} coins:", "; ".join(errs)[:300], flush=True)
    # A scan takes ~37 s (25 coins + 429 backoff). One that starts just before a 15m close ends after it, and the old sleep then
    # jumped to the NEXT close, so that candle was never scanned (23 Nov: started 13:59:51, the 14:00 close was skipped).
    # If a close passed during the scan, scan again now (20 s after the close at the earliest).
    if int(time.time() // 900) != int(ts // 900): time.sleep(max(0, 20 - time.time() % 900))
    else: time.sleep(900 - time.time() % 900 + 20)  # wake 20 s after each 15m candle closes, when a retest candle is fresh
print("hlauto done", flush=True)
