#!/usr/bin/env python3
"""perp paper runner (25 Nov 2026). PAPER ONLY: no wallet, no key, no order, no browser driving (only the toast).
The rule that passed research/perp-shorts-25nov.md, read from research/perp_pick.json:
  SHORT a Hyperliquid meme perp when a completed 1h bar pokes above the previous 24 h high and closes back below it
  (failed breakout). Entry at the open of the next 15m bar. TP 8%, SL 8%, time exit 24 h. One position per coin.
  Fill rules = backtest (perp_bt.sim): SL first when one bar touches both, a gap fills at the bar open,
  cost 0.19% round trip (taker 0.045% x2 + 0.05% slippage x2), funding received/paid from fundingHistory.
Paper size $100 notional per trade. Every 5 min: 15m candles per coin (1 public info call each, ~1 s apart) + BTC 1h.
Journal: /home/user/degen-rec/perp-paper.jsonl   State: /home/user/degen-rec/perp-paper-state.json
Each journal open carries btc_ok (BTC 1h EMA20 < EMA50): the study says the rule only made money in falling weeks.
  python3 -u perp_paper.py            # loop
  python3 -u perp_paper.py --once     # one poll and exit
  --quiet                             # no toasts (tests)
Stop: touch /tmp/perp-paper-off"""
import json, os, sys, time, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "research")); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
import perp_bt as B
from perp_fetch import MEMES

PICK = json.load(open(os.path.join(HERE, "research", "perp_pick.json")))
assert PICK["dir"] == "short" and PICK["tf"] == "1h" and PICK["sig"] == "failbo" and PICK["filt"] == "-", PICK
TP, SL, HOLD = PICK["tp"], PICK["sl"], PICK["hold"] * 4          # hold in 15m bars
SIZE = 100.0
API = "https://api.hyperliquid.xyz/info"
JOURNAL = "/home/user/degen-rec/perp-paper.jsonl"
STATE = "/home/user/degen-rec/perp-paper-state.json"
OFF = "/tmp/perp-paper-off"
M15 = 900000; H = B.H
QUIET = "--quiet" in sys.argv

def post(body):
    for k in range(4):
        try:
            r = urllib.request.Request(API, json.dumps(body).encode(), {"Content-Type": "application/json"})
            d = json.load(urllib.request.urlopen(r, timeout=30)); time.sleep(1.0); return d
        except Exception as e:
            time.sleep(5 * (k + 1)); err = e
    raise RuntimeError(f"info API failed: {err}")

def candles(coin, iv, n_ms):
    now = int(time.time() * 1000)
    d = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": now - n_ms, "endTime": now}})
    return np.array([[c["t"], float(c["o"]), float(c["h"]), float(c["l"]), float(c["c"]), float(c["v"])] for c in d])

def funding_sum(coin, t0, t1):
    d = post({"type": "fundingHistory", "coin": coin, "startTime": int(t0) + 1, "endTime": int(t1)})
    return sum(float(x["fundingRate"]) for x in d if t0 < x["time"] <= t1)

def toast(text, color, sub):
    if QUIET: return
    try:
        from toast import toast as T; T(text, color, sub)
    except Exception as e: print("toast failed", e)

def jlog(**k):
    k["t"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    with open(JOURNAL, "a") as f: f.write(json.dumps(k) + "\n")
def athens(ms): return dt.datetime.fromtimestamp(ms / 1000, B.ATH).strftime("%d %b %H:%M")
def load_state():
    try: return json.load(open(STATE))
    except Exception: return {"open": {}, "closed": 0, "wins": 0, "net_usd": 0.0, "last_hour": {}}
def save_state(s):
    tmp = STATE + ".tmp"; json.dump(s, open(tmp, "w")); os.replace(tmp, STATE)

def manage(coin, pos, a, now):
    """Walk completed 15m bars from the entry bar on; same order of checks as perp_bt.sim. Returns (exit_px, exit_ms, why) or None."""
    p = pos["px"]; tpp = p * (1 - TP); slp = p * (1 + SL)
    done = a[a[:, 0] + M15 <= now]
    bars = done[done[:, 0] >= pos["entry_t"]]
    for k, (t, o, h, l, c, v) in enumerate(bars[:HOLD]):
        if k > 0 and o >= slp: return o, t, "SL gap"
        if h >= slp: return slp, t + M15, "SL"
        if k > 0 and o <= tpp: return o, t, "TP gap"
        if l <= tpp: return tpp, t + M15, "TP"
    if len(bars) >= HOLD: return bars[HOLD - 1][4], bars[HOLD - 1][0] + M15, "24h"
    return None

def poll(s):
    now = int(time.time() * 1000)
    btc = candles("BTC", "1h", 260 * H); btc = btc[btc[:, 0] + H <= now]
    btc_ok = bool(B.ema(btc[:, 4], 20)[-1] < B.ema(btc[:, 4], 50)[-1])
    opened = closed = 0
    for coin in MEMES:
        a = candles(coin, "15m", 3 * 86400000)
        if len(a) < 120: continue
        # 1) exits
        pos = s["open"].get(coin)
        if pos:
            r = manage(coin, pos, a, now)
            if r:
                px, xt, why = r; fund = funding_sum(coin, pos["entry_t"], xt)
                net = (pos["px"] - px) / pos["px"] - B.COST + fund; usd = net * SIZE
                s["closed"] += 1; s["wins"] += int(net > 0); s["net_usd"] += usd; del s["open"][coin]; closed += 1
                jlog(ev="close", coin=coin, why=why, entry=pos["px"], exit=px, entry_athens=athens(pos["entry_t"]), exit_athens=athens(xt),
                     funding=fund, net_pct=round(100 * net, 3), usd=round(usd, 2), total_usd=round(s["net_usd"], 2), closed=s["closed"], wins=s["wins"])
                # inspector 25 Nov 23:59: the state was saved only at the end of a poll, so an info-API failure on a later coin (4 retries,
                # then RuntimeError) dropped this close from the state while the journal already had it: the next poll closed it again
                # (a second close row). Saved at once, like the journal line.
                save_state(s)
                toast(f"{'+' if usd >= 0 else '-'}${abs(usd):.2f}", "#5fd35f" if usd >= 0 else "#ff4d5e",
                      f"PAPER SHORT {coin} · {why} · total ${s['net_usd']:+.2f} · {s['wins']}/{s['closed']}")
        # 2) signal on the last completed 1h bar (built from 15m: identical OHLC to the native 1h bar)
        h1 = B.resample(a[a[:, 0] + M15 <= now], H)
        if len(h1) < 26: continue
        hc = int(h1[-1, 0] + H)                               # close time of the last completed hour
        if s["last_hour"].get(coin, 0) >= hc: continue
        s["last_hour"][coin] = hc
        prev_hi = h1[-25:-1, 2].max(); hi, cl = h1[-1, 2], h1[-1, 4]
        if not (hi > prev_hi and cl < prev_hi): continue
        if coin in s["open"]:
            jlog(ev="skip", coin=coin, why="position open", hour_close_athens=athens(hc)); continue
        eb = a[a[:, 0] == hc]
        if not len(eb) and now - hc <= M15:
            # inspector 25 Nov 23:59: kSHIB's 22:00 signal was polled 4 s after the hour, before Hyperliquid had the 22:00 15m bar,
            # and was journaled "seen late" and dropped for good (kFLOKI, 4 s later, got its bar). Not late: ask again next poll.
            del s["last_hour"][coin]; continue
        if not len(eb) or now - hc > M15:
            jlog(ev="skip", coin=coin, why="signal seen late (entry bar gone)", hour_close_athens=athens(hc)); continue
        px = float(eb[0, 1])
        s["open"][coin] = {"px": px, "entry_t": hc, "btc_ok": btc_ok}; opened += 1
        save_state(s)  # same reason: a journaled open must be in the state even if a later coin's call fails this poll
        jlog(ev="open", coin=coin, side="short", px=px, entry_athens=athens(hc), prev_24h_high=prev_hi, bar_high=hi, bar_close=cl,
             tp=round(px * (1 - TP), 8), sl=round(px * (1 + SL), 8), btc_ok=btc_ok, size_usd=SIZE)
        toast(f"SHORT {coin}", "#4da3ff", f"PAPER · failed breakout · TP -8% SL +8% · {'BTC down' if btc_ok else 'BTC up: off-regime'}")
    return {"opened": opened, "closed": closed, "open": list(s["open"]), "btc_ok": btc_ok}

def main():
    once = "--once" in sys.argv
    while True:
        if os.path.exists(OFF): print("off file present, exit"); return
        s = load_state()
        try:
            r = poll(s); save_state(s)
            r["athens"] = dt.datetime.now(B.ATH).strftime("%H:%M"); r["total_usd"] = round(s["net_usd"], 2); r["closed"] = s["closed"]
            jlog(ev="poll", **r); print(json.dumps(r), flush=True)
        except Exception as e:
            jlog(ev="error", err=str(e)); print("error", e, flush=True)
        if once: return
        time.sleep(max(5, 300 - (time.time() % 300)))

if __name__ == "__main__":
    main()
