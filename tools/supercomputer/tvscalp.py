# TradingView PAPER scalper (Alex 24 Nov 01:20: "Trade all now … BTC, ETH, Nasdaq, gold, silver, you will constantly scalp them.
# This is the command until you learn how to scalp"). Paper only. Nasdaq is traded by nq15.py (its live TradingView bars).
# Rule, the proven one shrunk to scalping speed: 5m break of the last 4h range + a retest that holds, ONLY with the 1h AND 4h trend
# (close on our side of the 20-bar average; never-again 24 Nov). Stop half a range back, target one range out (2R).
# Every signal is journaled and graded by what price did first, so it learns.
#   python3 tvscalp.py [--backtest] [--hours 12]
import json, os, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[1:]; BT = "--backtest" in A; HRS = float(A[A.index("--hours") + 1]) if "--hours" in A else 12
MK = {"BTC": ("hl", "BTC", "CRYPTO:BTCUSD"), "ETH": ("hl", "ETH", "CRYPTO:ETHUSD"),
      "GOLD": ("kr", "PF_XAUUSD", "OANDA:XAUUSD"), "SILVER": ("kr", "PF_XAGUSD", "OANDA:XAGUSD")}
# Alex 24 Nov 01:30: "why don't you trade all the coins … you can scalp them, this is your superpower". Every busy Hyperliquid perp
# goes in too (read live by volume, never a fixed list), traded on TradingView paper as BINANCE:<COIN>USDT. BTC/ETH/gold/silver stay.
def all_coins(n=20):
    m, ctx = get("https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"})
    v = sorted(((float(c["dayNtlVlm"]), u["name"]) for u, c in zip(m["universe"], ctx) if not u.get("isDelisted")), reverse=True)
    return [c for _, c in v if c.isalpha() and c.isupper() and c not in ("BTC", "ETH", "DOGE", "PAXG", "TRUMP", "MON", "VVV", "LIT", "PUMP")][:n]
JOURNAL = os.path.join(HERE, "..", "..", ".claude", "skills", "trading-why", "scalp-journal.jsonl")
def get(u, body=None):
    for i in range(5):
        try:
            rq = urllib.request.Request(u, data=json.dumps(body).encode() if body else None, headers={"content-type": "application/json", "user-agent": "tvscalp"})
            return json.load(urllib.request.urlopen(rq, timeout=20))
        except Exception:
            time.sleep(2 * (i + 1))
    raise RuntimeError("fetch failed " + u)
IV = {"5m": 300, "1h": 3600, "4h": 14400, "1d": 86400}
def bars(src, sym, iv, n):
    now = int(time.time())
    if src == "hl":
        out = []; st = (now - n * IV[iv]) * 1000
        while True:
            c = get("https://api.hyperliquid.xyz/info", {"type": "candleSnapshot", "req": {"coin": sym, "interval": iv, "startTime": st, "endTime": now * 1000}})
            out += [(x["t"] // 1000, float(x["o"]), float(x["h"]), float(x["l"]), float(x["c"])) for x in c if x["T"] < now * 1000 and (not out or x["t"] // 1000 > out[-1][0])]
            if len(c) < 5000: break
            st = c[-1]["T"] + 1
        return out
    c = get(f"https://futures.kraken.com/api/charts/v1/trade/{sym}/{iv}?from={now - n * IV[iv]}")["candles"]
    return [(x["time"] // 1000, float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])) for x in c if x["time"] // 1000 + IV[iv] <= now]
def retest(K):  # same as krakenscan.retest: 48-bar range, break, a retest candle that holds, entry not already past target
    for i in range(max(48, len(K) - 25), len(K) - 1):
        w = K[i - 48:i]; hi, lo = max(x[2] for x in w), min(x[3] for x in w)
        if (hi - lo) / lo > 0.04 or not (K[i][4] > hi or K[i][4] < lo): continue
        s = 1 if K[i][4] > hi else -1; edge = hi if s > 0 else lo
        for k in range(i + 1, len(K)):
            x = K[k]
            if (s > 0 and x[4] < lo) or (s < 0 and x[4] > hi): break
            if ((x[3] <= edge * 1.0015) if s > 0 else (x[2] >= edge * 0.9985)) and ((x[4] > edge and x[4] > x[1]) if s > 0 else (x[4] < edge and x[4] < x[1])):
                tgt = edge + s * (hi - lo)
                if k == len(K) - 1 and s * (tgt - x[4]) > 0: return ("long" if s > 0 else "short", x[4], edge - s * 0.5 * (hi - lo), tgt)
                break
    return None
def trend_ok(side, closes_by_tf, t):
    for cl in closes_by_tf:
        past = [c for tt, c in cl if tt < t][-21:]
        if len(past) < 21: return False
        if (side == "long") != (past[-1] > sum(past[-21:-1]) / 20): return False
    return True
def backtest():
    tot = []
    for name, (src, sym, tv) in MK.items():
        K = bars(src, sym, "5m", 2000 if src == "kr" else 4000)
        H1 = [(x[0] + 3600, x[4]) for x in bars(src, sym, "1h", 400)]; H4 = [(x[0] + 14400, x[4]) for x in bars(src, sym, "4h", 200)]
        cost = 0.0011 if src == "hl" else 0.0006
        res = {"with": [], "against": []}
        for n in range(60, len(K) - 1):
            sig = retest(K[:n + 1])
            if not sig: continue
            side, e, stop, tgt = sig; L = side == "long"
            r = None
            for x in K[n + 1:n + 1 + 96]:
                hs = x[3] <= stop if L else x[2] >= stop; ht = x[2] >= tgt if L else x[3] <= tgt
                if hs or ht: r = -1.0 if hs else abs(tgt - e) / abs(e - stop); break
            if r is None: continue
            r -= cost * e / abs(e - stop)
            res["with" if trend_ok(side, (H1, H4), K[n][0] + 300) else "against"].append(r)
        for k, v in res.items():
            if v: print(f"{name:6s} {k:7s} n={len(v):3d} win={sum(x > 0 for x in v) / len(v):.0%} avgR={sum(v) / len(v):+.3f}  halves {sum(v[:len(v)*2//3]) / max(1, len(v)*2//3):+.3f} / {sum(v[len(v)*2//3:]) / max(1, len(v) - len(v)*2//3):+.3f}")
        tot += res["with"]
    if tot: print(f"ALL with-trend n={len(tot)} avgR={sum(tot) / len(tot):+.3f}")
if BT: backtest(); sys.exit()
if not BT:
    try:
        for c in all_coins(): MK.setdefault(c, ("hl", c, f"CRYPTO:{c}USD"))
    except Exception as ex: print("coin list", ex, flush=True)
seen = set(); t0 = time.time()
print(time.strftime("%H:%M"), "tvscalp on (paper):", ", ".join(MK), flush=True)
while time.time() - t0 < HRS * 3600:
    for name, (src, sym, tv) in MK.items():
        try:
            K = bars(src, sym, "5m", 80); sig = retest(K)
            if not sig or (name, K[-1][0]) in seen: continue
            seen.add((name, K[-1][0])); side, e, stop, tgt = sig
            H1 = [(x[0] + 3600, x[4]) for x in bars(src, sym, "1h", 30)]; H4 = [(x[0] + 14400, x[4]) for x in bars(src, sym, "4h", 30)]
            ok = trend_ok(side, (H1, H4), int(time.time()))
            rec = {"t": int(time.time()), "mkt": name, "side": side, "e": e, "stop": stop, "tgt": tgt, "trend_ok": ok}
            open(JOURNAL, "a").write(json.dumps(rec) + "\n")
            print(time.strftime("%H:%M"), name, side, "at", e, "stop", round(stop, 4), "target", round(tgt, 4), "TRADE" if ok else "skip: against 1h/4h trend", flush=True)
            if not ok: continue
            dec = 1 if e > 1000 else (2 if e > 10 else 4)
            r = subprocess.run([sys.executable, os.path.join(HERE, "papertrade.py"), tv, side, "5", f"{tgt:.{dec}f}", f"{stop:.{dec}f}"], capture_output=True, text=True, timeout=300)
            print("  ->", "PAPER PLACED" if "placed" in r.stdout else "not placed: " + (r.stdout + r.stderr)[-200:].replace("\n", " "), flush=True)
        except Exception as ex:
            print(time.strftime("%H:%M"), name, "error", ex, flush=True)
    time.sleep(300 - time.time() % 300 + 15)  # 15 s after every 5m close
