# EVERY-CANDLE PAPER SCALPER (Alex 24 Nov 01:35: "on these 24 markets you will scalp every 5-minute candle … you will open all these
# positions. This is your mission now."). TradingView PAPER only.
# Each market without an open paper position gets one: direction = the 1h trend (close vs its 20-bar average; with the 4h too when
# they agree), stop 1.0 x the 5m ATR(14), target 1.5 x ATR. TradingView's own TP/SL close it, and the next 5m candle reopens it.
# Positions are read from the TradingView Positions table (under /tmp/tv.lock). Every entry is journaled for grading.
#   python3 tvevery.py [--hours 24]
import fcntl, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
src = open(os.path.join(HERE, "tvscalp.py")).read().split("def backtest():")[0]
_argv = sys.argv; sys.argv = [sys.argv[0], "--backtest"]; exec(src); sys.argv = _argv   # MK, bars(), all_coins()
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line
A = sys.argv[1:]; HRS = float(A[A.index("--hours") + 1]) if "--hours" in A else 24
try:
    for c in all_coins(): MK.setdefault(c, ("hl", c, f"CRYPTO:{c}USD"))
except Exception as ex: print("coin list", ex, flush=True)
JOURNAL = os.path.join(HERE, "..", "..", ".claude", "skills", "trading-why", "every-journal.jsonl")
def open_symbols():
    L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX)
    try:
        js = "JSON.stringify([...document.querySelectorAll('tr')].map(r=>r.innerText.replace(/\\s+/g,' ')).filter(t=>/^[A-Z_]+:[A-Z0-9.]+ (Long|Short)/.test(t)).map(t=>t.split(' ')[0]))"
        return set(json.loads(line({"type": "eval", "host": "www.tradingview.com", "js": js}, 15).get("value") or "[]"))
    finally: L.close()
def plan(src_, sym):
    K = bars(src_, sym, "5m", 40)
    tr = [max(K[i][2] - K[i][3], abs(K[i][2] - K[i - 1][4]), abs(K[i][3] - K[i - 1][4])) for i in range(1, len(K))]
    atr = sum(tr[-14:]) / 14; e = K[-1][4]
    h1 = [x[4] for x in bars(src_, sym, "1h", 30)][-21:-1]; h4 = [x[4] for x in bars(src_, sym, "4h", 30)][-21:-1]
    up1 = h1[-1] > sum(h1) / len(h1); up4 = h4[-1] > sum(h4) / len(h4)
    side = "long" if up1 else "short"
    try: d1 = [x[4] for x in bars(src_, sym, "1d", 30) if True][-21:-1]; upd = d1[-1] > sum(d1) / len(d1)
    except Exception: upd = None
    s = 1 if side == "long" else -1
    return side, e, e - s * 1.0 * atr, e + s * 1.5 * atr, up1 == up4 == upd  # 1h, 4h AND daily all the same way
BAD = set(); STRIKES = {}  # a symbol is dropped after 2 'no such symbol' style failures, not 1 (one slow ticket read is not proof)
def tv_has(tv):  # ask TradingView's own symbol search before ever opening a symbol (24 Nov: SKY, ZRO, JUP showed "symbol doesn't exist")
    ex, sym = tv.split(":")
    try:
        import urllib.request as _u
        d = json.load(_u.urlopen(_u.Request(f"https://symbol-search.tradingview.com/symbol_search/v3/?text={sym}&exchange={ex}&search_type=undefined&domain=production", headers={"origin": "https://www.tradingview.com", "user-agent": "Mozilla/5.0"}), timeout=10))
        return any(x.get("symbol") == sym for x in d.get("symbols", []))
    except Exception: return True  # search down: let papertrade's own checks decide
for _n, (_s, _y, _tv) in list(MK.items()):
    if _tv.startswith("CRYPTO:") and not tv_has(_tv): BAD.add(_tv); print("no TradingView chart, dropped:", _n, flush=True)
def home_view(have):  # after each round the TV shows a real chart (Alex 24 Nov: "this coin is not showing any chart")
    sym = sorted(have)[0] if have else "CRYPTO:BTCUSD"
    L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX)
    try: line({"type": "eval", "host": "www.tradingview.com", "js": "(async()=>{const c=TradingViewApi.activeChart();c.setSymbol(%s);await new Promise(r=>setTimeout(r,3000));c.setResolution('5');return c.symbol()})()" % json.dumps(sym)}, 20)
    finally: L.close()
t0 = time.time()
print(time.strftime("%H:%M"), "tvevery on (paper),", len(MK), "markets:", ", ".join(MK), flush=True)
while time.time() - t0 < HRS * 3600:
    import schedule as _sch  # Alex 24 Nov: "you will follow them too": scalp only inside CRYPTO TIME / CRYPTO NIGHT
    if not _sch.now()["on"]: time.sleep(max(20, 300 - time.time() % 300 + 15)); continue
    try: have = open_symbols()
    except Exception as ex: print("positions read", ex, flush=True); have = None
    for name, (src_, sym, tv) in MK.items():
        if have is None: break
        if tv in have: continue
        if tv in BAD: continue
        try:
            side, e, stop, tgt, agree = plan(src_, sym)
            # Alex 24 Nov 01:55: "even if it's down, why would you enter long on the downtrend". Only when the 1h AND 4h agree.
            if not agree:
                print(time.strftime("%H:%M"), name, side, "skip: 1h and 4h disagree, no trade against the bigger trend", flush=True); continue
            dec = 1 if e > 1000 else (2 if e > 10 else (4 if e > 0.1 else 6))
            r = subprocess.run([sys.executable, os.path.join(HERE, "papertrade.py"), tv, side, "2", f"{tgt:.{dec}f}", f"{stop:.{dec}f}", f"{e}"], capture_output=True, text=True, timeout=240)
            ok = "placed" in r.stdout and "NOT" not in r.stdout
            open(JOURNAL, "a").write(json.dumps({"t": int(time.time()), "mkt": name, "tv": tv, "side": side, "e": e, "stop": stop, "tgt": tgt, "trend_agree": agree, "placed": ok}) + "\n")
            print(time.strftime("%H:%M"), name, side, "@", e, "tp", round(tgt, dec), "sl", round(stop, dec), "4h agrees" if agree else "4h disagrees", "-> PLACED" if ok else "-> not placed: " + (r.stdout + r.stderr)[-160:].replace("\n", " "), flush=True)
            if ok: have.add(tv)
            elif any(k in r.stdout + r.stderr for k in ("ticket not right", "doesn", "no TradingView price")):  # TradingView has no such symbol: never again
                STRIKES[tv] = STRIKES.get(tv, 0) + 1
                if STRIKES[tv] >= 2: BAD.add(tv); print(time.strftime("%H:%M"), name, "dropped after 2 failed tickets", flush=True)
        except Exception as ex:
            print(time.strftime("%H:%M"), name, "error", ex, flush=True)
    try: home_view(open_symbols())
    except Exception as ex: print('home view', ex, flush=True)
    time.sleep(max(20, 300 - time.time() % 300 + 15))  # every 5m close
