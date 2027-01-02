# ΑΠΟΛΛΩΝ
# The validation loop (Alex, 23 Nov 2026: "take some trades on TradingView, then see if it was the right call after validations,
# and then you can go into coins on Kraken"). Every hour: the price machine's calls (/predict). A call is traded on PAPER when the
# price breaks the 12h range, retests the edge and holds (Alex's rule), and the machine leans the same way. Stop on the far side of
# the range, target one range height past the edge. Each call is graded from real Hyperliquid 5m candles (target first,
# stop first, or 8h time-out) into calls.json, so the scoreboard says whether the system has earned real money on Kraken.
#   python3 paperloop.py [--hours 2] [--once]
import json, os, subprocess, sys, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); DB = os.path.join(HERE, "..", "..", ".claude", "skills", "drifting", "paper-calls.json")
TV = {"BTC": "CRYPTO:BTCUSD", "ETH": "CRYPTO:ETHUSD", "SOL": "CRYPTO:SOLUSD"}
A = sys.argv[1:]; HOURS = float(A[A.index("--hours") + 1]) if "--hours" in A else 2; ONCE = "--once" in A
def hl(b):
    # Hyperliquid answers 429 when busy (23 Nov 07:20 and 07:22 UTC: two whole ticks lost, a retest candle can be missed): wait, ask again
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(b).encode(), {"content-type": "application/json"}), timeout=20))
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == 4: raise
            time.sleep(3 + 4 * k)
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"user-agent": "paperloop"}), timeout=20))
def load(): return json.load(open(DB)) if os.path.exists(DB) else []
def save(c): json.dump(c, open(DB, "w"), indent=1)
def grade(calls):
    now = int(time.time() * 1000)
    for c in calls:
        if c.get("result"): continue
        K = hl({"type": "candleSnapshot", "req": {"coin": c["coin"], "interval": "5m", "startTime": c["at"], "endTime": now}})
        s = 1 if c["side"] == "long" else -1
        for k in K:
            hi, lo = float(k["h"]), float(k["l"])
            if (lo <= c["sl"]) if s > 0 else (hi >= c["sl"]): c["result"], c["R"] = "stop", -1.0; break
            if (hi >= c["tp"]) if s > 0 else (lo <= c["tp"]): c["result"], c["R"] = "target", 1.5; break
        else:
            if now - c["at"] > 8 * 3600e3 and K: x = float(K[-1]["c"]); c["result"], c["R"] = "time", round((x - c["e"]) * s / abs(c["e"] - c["sl"]), 2)
    return calls
def board(calls):
    d = [c for c in calls if c.get("result")]; R = sum(c["R"] for c in d)
    return f"paper calls graded {len(d)}, open {len(calls) - len(d)}, wins {sum(1 for c in d if c['R'] > 0)}, total {R:+.1f}R" + (f", avg {R / len(d):+.2f}R" if d else "")
def htf_ok(coin, side):  # Alex 24 Nov: never against the bigger trend. 4h AND daily close on our side of their 20-bar average.
    now = int(time.time() * 1000)
    for iv, back in (("4h", 6 * 86400000), ("1d", 40 * 86400000)):
        try: cl = [float(x["c"]) for x in hl({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": now - back, "endTime": now}})][-21:-1]
        except Exception: return False
        if len(cl) < 20 or (side == "long") != (cl[-1] > sum(cl) / len(cl)): return False
    return True
def retest(coin):
    """Alex's rule on live 15m candles: 12h range inside 3%, a 15m close outside it, then a retest of that edge that closes back
    on the break side. True only when the LAST closed candle is that retest close. Returns (side, entry, stop, target)."""
    now = int(time.time() * 1000)
    K = [(int(k["t"]), float(k["o"]), float(k["h"]), float(k["l"]), float(k["c"])) for k in hl({"type": "candleSnapshot", "req": {"coin": coin, "interval": "15m", "startTime": now - 30 * 3600000, "endTime": now}}) if k["T"] < now]
    for i in range(len(K) - 25, len(K) - 1):
        if i < 48: continue
        w = K[i - 48:i]; hi, lo = max(x[2] for x in w), min(x[3] for x in w)
        if (hi - lo) / lo > 0.03 or not (K[i][4] > hi or K[i][4] < lo): continue
        sd = 1 if K[i][4] > hi else -1; edge = hi if sd > 0 else lo
        for k in range(i + 1, len(K)):
            x = K[k]; touched = (x[3] <= edge * 1.0015) if sd > 0 else (x[2] >= edge * 0.9985)
            held = (x[4] > edge and x[4] > x[1]) if sd > 0 else (x[4] < edge and x[4] < x[1])
            if (sd > 0 and x[4] < lo) or (sd < 0 and x[4] > hi): break
            if touched and held:
                if k == len(K) - 1: return ("long" if sd > 0 else "short", x[4], edge - sd * (hi - lo), edge + sd * (hi - lo), x[0])
                break
    return None
t0 = time.time(); seen = set(); nb = 0
def tick():
    global nb
    calls = grade(load()); save(calls)
    if time.time() - nb > 900: print(time.strftime("%H:%M"), board(calls), flush=True); nb = time.time()
    P = get("https://daytrader.gardenbuddystore.workers.dev/predict")
    for c in P.get("calls", []):
        coin = c["coin"]
        if any(x["coin"] == coin and not x.get("result") and x.get("paper") for x in calls): continue
        # THE rule (Alex, 23 Nov): break of the range, retest, then enter. Plus the machine leaning the same way (confident).
        sig = retest(coin)
        if not sig or (coin, sig[4]) in seen: continue
        seen.add((coin, sig[4]))  # each retest candle is judged once (polled every minute now)
        if sig[0] != c["side"] or abs(c["up4h"] - 0.5) < 0.12: print(time.strftime("%H:%M"), coin, "break-retest", sig[0], "but the machine does not agree, skipped", flush=True); continue
        if not htf_ok(coin, c["side"]): print(time.strftime("%H:%M"), coin, c["side"], "against the 4h/daily trend, skipped (never-again 24 Nov)", flush=True); continue
        now = int(time.time() * 1000); K = hl({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h", "startTime": now - 20 * 3600000, "endTime": now}})
        tr = [max(float(k["h"]) - float(k["l"]), abs(float(k["h"]) - float(K[i - 1]["c"])), abs(float(k["l"]) - float(K[i - 1]["c"]))) for i, k in enumerate(K) if i]
        atr = sum(tr[-14:]) / len(tr[-14:]); e = float(hl({"type": "allMids"})[coin]); s = 1 if c["side"] == "long" else -1
        dec = 0 if e > 1000 else (2 if e > 10 else 4)
        sl, tp = round(sig[2], dec), round(sig[3], dec)  # stop on the far side of the range, target one range past the edge
        try: r = subprocess.run([sys.executable, os.path.join(HERE, "papertrade.py"), TV[coin], c["side"], "5", str(tp), str(sl)], capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired: print(time.strftime("%H:%M"), coin, "papertrade timed out (TradingView tab busy or stuck), not placed", flush=True); continue
        placed = "placed" in r.stdout
        print(time.strftime("%H:%M"), f"CALL {coin} {c['side']} @ {e} tp {tp} sl {sl} (machine up4h {c['up4h']})", "PAPER PLACED" if placed else "paper NOT placed: " + (r.stdout + r.stderr)[-200:], flush=True)
        if not placed: continue
        calls.append({"coin": coin, "side": c["side"], "at": now, "e": e, "tp": tp, "sl": sl, "up4h": c["up4h"], "paper": placed}); save(calls)
while True:
    try: tick()
    except Exception as e: print(time.strftime("%H:%M"), "tick failed, retrying in 60 s:", str(e)[:150], flush=True)
    if ONCE or time.time() - t0 > HOURS * 3600: break
    time.sleep(60)
