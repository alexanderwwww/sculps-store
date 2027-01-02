# Nasdaq on the 15-minute chart (Alex 23 Nov ~07:06: "zoom in the chart and trade the 15 minutes"). Paper on TradingView.
# Rule: 4h range (last 16 bars, inside 1%) -> a 15m close outside it -> price comes back to that edge and a 15m candle closes back
# on the break side = enter. Stop on the far side of the retest (half the range back inside), target one range height.
# Bars: Yahoo NQ=F 2m (near real time); prices converted to TradingView's OANDA:NAS100USD by the live offset.
import os as _o, sys as _s  # RETIRED 24 Nov 2026 (council): Supercomputer X (tools/supercomputer/x/run.py) trades this account now;
if _o.environ.get("X_OLD_BOT") != "1": _s.exit("retired: Supercomputer X trades this account (python3 tools/supercomputer/x/run.py). X_OLD_BOT=1 runs the old bot.")  # one bot per account
import json, re, subprocess, sys, time, urllib.request, fcntl
sys.path.insert(0, "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
from ln import line
H = "www.tradingview.com"
def bars():
    j = json.load(urllib.request.urlopen(urllib.request.Request("https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval=15m&range=5d", headers={"user-agent": "Mozilla/5.0"}), timeout=20))["chart"]["result"][0]
    q = j["indicators"]["quote"][0]; t = j["timestamp"]
    B = [(t[i], q["open"][i], q["high"][i], q["low"][i], q["close"][i]) for i in range(len(t)) if q["close"][i]]
    return B[:-1]  # closed bars
def tvpx():
    L = open("/tmp/tv.lock", "w"); fcntl.flock(L, fcntl.LOCK_EX)
    try: return _tvpx()
    finally: L.close()  # released even when a read raises (the caller's except sleeps 30 s while its traceback would keep it held)
def _tvpx():
    s = line({"type": "read", "host": H, "selector": "body", "max": 800}, 20).get("text", "")
    # The live price is the SELL/BUY pair (bid/ask) under the symbol, NOT the legend's "C": the legend shows whatever candle the
    # mouse is over (23 Nov 06:00 UTC it read 25,200 / 26,204 while NAS100 traded 25,890, and that fake close became a 15m bar).
    m = re.search(r"NAS100USD[\s\S]{0,400}?\n([\d,]+\.\d+)\nSELL\n[\d.,]*\n?([\d,]+\.\d+)\nBUY", s)
    if not m: line({"type": "go", "host": H, "url": "/chart/GBourfmU/?symbol=OANDA%3ANAS100USD&interval=15"}); time.sleep(14); return None
    p = (float(m.group(1).replace(",", "")) + float(m.group(2).replace(",", ""))) / 2
    last = LIVE[max(LIVE)][3] if LIVE and time.time() - max(LIVE) < 1800 else None  # only against a fresh bar (reopen gaps are real)
    if last and abs(p / last - 1) > 0.01: print("tvpx: rejected", p, "vs last", last, flush=True); return None  # a 1% jump in 20 s is a misread
    return round(p, 1)
def nq_htf_ok(side):  # 4h AND daily close of NQ futures on the trade's side of their 20-bar average
    def closes(iv, rng):
        j = json.load(urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval={iv}&range={rng}", headers={"user-agent": "Mozilla/5.0"}), timeout=20))["chart"]["result"][0]
        return [c for c in j["indicators"]["quote"][0]["close"] if c is not None]
    try:
        h = closes("1h", "30d"); h4 = [h[i + 3] for i in range(0, len(h) - 3, 4)]; d = closes("1d", "3mo")
    except Exception: return False
    for cl in (h4[-21:-1], d[-21:-1]):
        if len(cl) < 20 or (side == "long") != (cl[-1] > sum(cl) / len(cl)): return False
    return True
import schedule as _sch  # Alex 24 Nov: "you will follow them too": Nasdaq only in its window (16:30-18:30 Athens, Mon-Fri)
if not _sch.now(market="NASDAQ")["on"]: print(time.strftime("%H:%M"), "outside NASDAQ TIME, waiting", flush=True); time.sleep(60); sys.exit()
L0 = open("/tmp/tv.lock", "w"); fcntl.flock(L0, fcntl.LOCK_EX)
line({"type": "go", "host": H, "url": "/chart/GBourfmU/?symbol=OANDA%3ANAS100USD&interval=15"}); time.sleep(14); line({"type": "front", "host": H}); L0.close()
# Yahoo's NQ feed goes stale for long stretches (23 Nov 05:00-06:55 Athens it returned the same bar), so the live candles are
# built here from TradingView's own price (read every ~20 s under the lock); Yahoo only seeds the older history.
LIVE = {}  # 15m bucket start (s) -> [o, h, l, c]
def live_bars(hist):
    p = tvpx(); now = time.time()
    if p:
        b = int(now // 900 * 900); x = LIVE.setdefault(b, [p, p, p, p]); x[1] = max(x[1], p); x[2] = min(x[2], p); x[3] = p
    if not LIVE: return hist
    first = min(LIVE); old = [h for h in hist if h[0] < first]
    # Yahoo is NQ futures, TradingView is the OANDA CFD: shift the history by the offset seen at the join
    off = (LIVE[first][0] - old[-1][4]) if old else 0
    merged = [(t, o + off, h + off, l + off, c + off) for t, o, h, l, c in old] + [(b, *LIVE[b]) for b in sorted(LIVE)]
    cur = int(now // 900 * 900); return [m for m in merged if m[0] < cur]  # closed bars only
done = None; t0 = time.time()
while time.time() - t0 < 4 * 3600:
    try: B = live_bars(bars())
    except Exception as e: print("bars", e, flush=True); time.sleep(30); continue
    sig = None
    for i in range(len(B) - 12, len(B) - 1):
        if i < 16: continue
        w = B[i - 16:i]; hi, lo = max(x[2] for x in w), min(x[3] for x in w)
        if (hi - lo) / lo > 0.01 or not (B[i][4] > hi or B[i][4] < lo): continue
        s = 1 if B[i][4] > hi else -1; edge = hi if s > 0 else lo
        for k in range(i + 1, len(B)):
            x = B[k]
            if (s > 0 and x[4] < lo) or (s < 0 and x[4] > hi): break
            if ((x[3] <= edge * 1.001) if s > 0 else (x[2] >= edge * 0.999)) and ((x[4] > edge and x[4] > x[1]) if s > 0 else (x[4] < edge and x[4] < x[1])):
                if k == len(B) - 1: sig = (s, edge, hi, lo, x[0])
                break
    # SWEEP (Alex 23 Nov ~07:08: "start trading every sweep validation entry so I can see"): the last closed 15m candle pokes past
    # the 4h range edge and CLOSES back inside = the stops were taken, trade back the other way. Stop past the wick, target the
    # far half of the range. Encoded as a break+retest-like tuple so the same order code places it.
    if not sig and len(B) > 17:
        w = B[-17:-1]; hi, lo = max(x[2] for x in w), min(x[3] for x in w); x = B[-1]
        if x[2] > hi and lo < x[4] < hi and x[4] < x[1]: sig = (-1, hi, x[2] + (x[2] - hi) * 0.2, lo, x[0], "sweep")  # swept the high -> short
        elif x[3] < lo and lo < x[4] < hi and x[4] > x[1]: sig = (1, lo, hi, x[3] - (lo - x[3]) * 0.2, x[0], "sweep")  # swept the low -> long
    last = B[-1]; print(time.strftime("%H:%M"), "NQ", last[4], "signal" if sig else "", flush=True)
    if sig and sig[4] != done:
      try:
        s, edge, hi, lo, ts = sig[:5]; p = tvpx()
        off = 0
        if p:
            if len(sig) > 5:  # sweep: stop beyond the wick (hi/lo carry it), target the opposite side of the range
                stop = (hi if s < 0 else lo) + off; tgt = (lo if s < 0 else hi) + off
            else: off = off; stop = edge - s * 0.5 * (hi - lo) + off; tgt = edge + s * (hi - lo) + off
            side = "long" if s > 0 else "short"; print(f"BREAK+RETEST {side}: NQ edge {edge}, TV price {p}, stop {stop:.1f}, target {tgt:.1f}", flush=True)
            # stop/target come from the range edge, the entry is the live price: 23 Nov 09:16 it tried a long at 26040.7 with the
            # target 4.8 points away and the stop 199 below (0.02R). Skip when the price already ran most of the way, or past a side.
            if s * (p - stop) <= 0 or s * (tgt - p) < 0.5 * s * (p - stop):
                print(f"  skip: price {p} already ran toward the target ({s * (tgt - p):.1f} left vs {s * (p - stop):.1f} risk)", flush=True); done = ts; raise StopIteration
            if not nq_htf_ok(side): print(f"  skip: {side} is against the NQ 4h/daily trend (never-again 24 Nov)", flush=True); done = ts; raise StopIteration
            r = subprocess.run([sys.executable, "/home/user/sculps-store/tools/supercomputer/papertrade.py", "OANDA:NAS100USD", side, "5", f"{tgt:.1f}", f"{stop:.1f}"], capture_output=True, text=True, timeout=300)
            print(r.stdout[-300:], r.stderr[-200:], flush=True); done = ts
            open("/home/user/sculps-store/.claude/skills/crt-945/nq-paper.log", "a").write(f"{time.strftime('%Y-%m-%d %H:%M')} UTC {side} TV {p} stop {stop:.1f} target {tgt:.1f} -> {'placed' if 'placed' in r.stdout else 'NOT placed'}\n")
      except StopIteration: pass  # skipped on purpose above, already logged
      except Exception as e: print("order step failed, loop goes on:", str(e)[:150], flush=True); done = sig[4]
    time.sleep(20)
