# GMGN SCALPER (Alex 24 Nov 2026: "I want you to scalp all the time, with safety, you have Pro Scalper X, so do it safely. That's
# why I built you for GMGN. Only that has value for me."). Not waiting for crazy calls: every minute it takes the established,
# liquid Solana coins that are trending (GeckoTerminal), runs X Scalper (tools/supercomputer/pine/xscalper.js, the calibrated
# Pro Scalper logic) on their 1-minute candles, and buys a fresh BUY whose 5-minute trend agrees, through memetrade.py (the cursor
# on GMGN: safety gate, live preset amount, background clicks, sells by itself). Exits for big coins: +5% / -3.5%, trail, 15 min.
#   python3 memescalp.py [--hours 12] [--dry]
import json, os, subprocess, sys, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); A = sys.argv[1:]
HOURS = float(A[A.index("--hours") + 1]) if "--hours" in A else 12; DRY = "--dry" in A; LOW = "--low" in A
LIQ, MC_MIN, MC_MAX, AGE_H = 100_000, 500_000, 80_000_000, 24
def get(u):
    for k in range(4):  # GeckoTerminal free tier: ~30 calls a minute; back off on 429
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"accept": "application/json", "user-agent": "memescalp"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == 3: raise
            time.sleep(15 * (k + 1))
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
JS = os.path.join(HERE, "pine", "xscalper.js")
def xs(bars):  # run the shared X Scalper on candles with node
    code = f"import {{xscalper}} from '{JS}'; const b=JSON.parse(require('fs').readFileSync(0,'utf8')); const r=xscalper(b); console.log(JSON.stringify({{dir:r.rows.at(-1).dir, sig:r.signals.at(-1)||null, n:b.length}}))"
    code = code.replace("require('fs')", "(await import('fs')).default")
    p = subprocess.run(["node", "--input-type=module", "-e", code], input=json.dumps(bars), capture_output=True, text=True, timeout=30)
    return json.loads(p.stdout.strip().splitlines()[-1])
def ohlcv(pool, tf, agg, n=200):
    d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/{tf}?aggregate={agg}&limit={n}&currency=usd")["data"]["attributes"]["ohlcv_list"]
    return [{"t": r[0] * 1000, "o": r[1], "h": r[2], "l": r[3], "c": r[4], "v": r[5]} for r in reversed(d)]
traded = {}; t0 = time.time()
log("memescalp on", "(dry)" if DRY else "LIVE")
while time.time() - t0 < HOURS * 3600:
    if os.path.exists("/tmp/gmgn-trade.lock"): time.sleep(20); continue
    if LOW:  # Alex 24 Nov: "be a scalper, go on the lower caps: 20K, 30K, 50K, 100K, ready to bond"
        try:
            L = json.load(open("/tmp/symbiote-live.json"))
            if time.time() - L["at"] > 180: log("symbiote list stale"); time.sleep(30); continue
            # degen scalper: coins people are trading right now, buyers ahead, real 5m volume, best first
            picks = [(c["sym"], c["pair"], c["ca"], c["liq"], c["mc"]) for c in L["coins"] if 20_000 <= c["mc"] <= 100_000 and c["bu"] > c["se"] and c["vol5"] >= 1_500 and c["pair"]]
            picks = sorted(picks, key=lambda x: -next(c["vol5"] for c in L["coins"] if c["ca"] == x[2]))[:8]
        except Exception as e: log("symbiote list", e); time.sleep(30); continue
        log("low caps:", ", ".join(f"{n} ${m/1e3:.0f}K" for n, _, _, _, m in picks) or "none in $20-100K")
    else:
      try: pools = get("https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?page=1")["data"]
      except Exception as e: log("trending", e); time.sleep(30); continue
      picks = []
      for p in pools:
        a = p["attributes"]; q = p["relationships"]["quote_token"]["data"]["id"].split("_")[1]
        if q != "So11111111111111111111111111111111111111112": continue  # SOL-quoted only (GMGN buys with SOL)
        liq = float(a.get("reserve_in_usd") or 0); mc = float(a.get("market_cap_usd") or a.get("fdv_usd") or 0)
        age_h = (time.time() - time.mktime(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600
        if liq >= LIQ and MC_MIN <= mc <= MC_MAX and age_h >= AGE_H: picks.append((a["name"], a["address"], p["relationships"]["base_token"]["data"]["id"].split("_")[1], liq, mc))
    for name, pool, ca, liq, mc in picks:
        if time.time() - traded.get(ca, 0) < 1800: continue  # one scalp per coin per 30 min
        try:
            if pool is None: pool = get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{ca}/pools?page=1")["data"][0]["attributes"]["address"]; time.sleep(2.5)
            m1 = xs(ohlcv(pool, "minute", 1)); time.sleep(2.5)
            if not (m1.get("sig") and m1["sig"]["side"] == "BUY" and (time.time() * 1000 - m1["sig"]["t"]) <= 3 * 60_000): continue
            m5 = xs(ohlcv(pool, "minute", 5)); time.sleep(2.5)
        except Exception as e: log(name, "candles", e); continue
        s = m1.get("sig")
        fresh = s and s["side"] == "BUY" and (time.time() * 1000 - s["t"]) <= 3 * 60_000
        if not fresh: continue
        if m5["dir"] != 1: log(name, "1m BUY but the 5m trend is down: skip"); continue
        log(f"X SCALPER BUY {name} mc ${mc:,.0f} liq ${liq:,.0f} (1m flip at {s['entry']}, 5m up)")
        traded[ca] = time.time()
        args = [sys.executable, os.path.join(HERE, "memetrade.py"), ca] + (["--low", "--tp", "0.12", "--sl", "-0.08", "--trail-arm", "0.06", "--trail", "0.04", "--max-min", "10"] if LOW else ["--big", "--tp", "0.05", "--sl", "-0.035", "--trail-arm", "0.03", "--trail", "0.02", "--max-min", "15"]) + (["--dry"] if DRY else [])
        open("/tmp/gmgn-trade.lock", "w").close()
        try: r = subprocess.run(args, capture_output=True, text=True, timeout=1500); out = (r.stdout + r.stderr).strip().splitlines()
        except subprocess.TimeoutExpired: out = ["timed out"]
        finally:
            try: os.remove("/tmp/gmgn-trade.lock")
            except OSError: pass
        log(name, "->", " / ".join(out[-3:])[:300])
        import re
        mv = re.search(r"move ([+-][\d.]+)%", "\n".join(out))
        if mv and not DRY:
            try:
                from gtapop import pop
                solp = float(next((x["priceUsd"] for x in (get("https://api.dexscreener.com/latest/dex/tokens/So11111111111111111111111111111111111111112").get("pairs") or []) if (x.get("quoteToken") or {}).get("symbol") in ("USDC", "USDT")), 0))
                usd = 0.1 * float(mv.group(1)) / 100 * solp
                pop(("+" if usd >= 0 else "−") + f"${abs(usd):,.2f}", "#5fd35f" if usd >= 0 else "#ff4d5e", ("PAID · " if usd >= 0 else "STOPPED OUT · ") + name.split(" /")[0])
            except Exception as e: log("popup", e)
        open(os.path.join(HERE, "..", "..", ".claude", "skills", "drifting", "scalp-log.md"), "a").write(f"- {time.strftime('%Y-%m-%d %H:%M')} UTC · memescalp {name} · " + " / ".join(out[-3:])[:300] + "\n")
    time.sleep(60)
