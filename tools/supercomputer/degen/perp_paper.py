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
Stop: touch /tmp/perp-paper-off

Extra paper rules (pre-registered 26 Nov 2026, frozen, research/perp2_picks.json, study research/perp2_study.py):
  us_open_short  SHORT when the 16:00-17:00 Athens 1h bar (the US open hour) closes >= 1% down; entry 17:00 open; TP 3% SL 8% 48 h
  utc0_dip_long  LONG  when the 00:00-01:00 UTC 1h bar closes >= 2% down; entry 01:00 UTC open; TP 3% SL 4% 12 h
  Exits on 1h bars (resampled from 15m), same fill order as perp_bt.sim; journal rows carry rule=<name>; state under "rules".
  python3 -u perp_paper.py --dry2     # print the extra rules' signals over the last 3 days of live candles; writes nothing"""
import json, os, sys, time, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "research")); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
import perp_bt as B
from perp_fetch import MEMES

PICK2 = json.load(open(os.path.join(HERE, "research", "perp2_picks.json")))
RULES2 = {r["name"]: r for r in PICK2["rules"]}
assert set(RULES2) == {"us_open_short", "utc0_dip_long"} and PICK2["frozen"], RULES2.keys()
assert (RULES2["us_open_short"]["tp"], RULES2["us_open_short"]["sl"], RULES2["us_open_short"]["hold"]) == (0.03, 0.08, 48)
assert (RULES2["utc0_dip_long"]["tp"], RULES2["utc0_dip_long"]["sl"], RULES2["utc0_dip_long"]["hold"]) == (0.03, 0.04, 12)
COINS = MEMES + [c for c in PICK2["coins"] if c not in MEMES]   # the failbo rule keeps its 20 coins; the extra rules use the 24 tested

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

def manage_1h(pos, h1, tp, sl, hold, side):
    """perp_bt.sim on completed 1h bars from the entry bar on (side +1 short, -1 long). Returns (exit_px, exit_ms, why) or None."""
    p = pos["px"]; tpp = p * (1 - side * tp); slp = p * (1 + side * sl)
    bars = h1[h1[:, 0] >= pos["entry_t"]]
    for k, (t, o, h, l, c, v) in enumerate(bars[:hold]):
        if side == 1:
            if k > 0 and o >= slp: return o, t, "SL gap"
            if h >= slp: return slp, t + H, "SL"
            if k > 0 and o <= tpp: return o, t, "TP gap"
            if l <= tpp: return tpp, t + H, "TP"
        else:
            if k > 0 and o <= slp: return o, t, "SL gap"
            if l <= slp: return slp, t + H, "SL"
            if k > 0 and o >= tpp: return o, t, "TP gap"
            if h >= tpp: return tpp, t + H, "TP"
    if len(bars) >= hold: return bars[hold - 1][4], bars[hold - 1][0] + H, f"{hold}h"
    return None

def signal2(name, bar):
    """bar = one completed 1h row [t_open, o, h, l, c, v]. True when the frozen rule fires on it."""
    t, o, c = bar[0], bar[1], bar[4]; r = c / o - 1
    if name == "us_open_short":
        return dt.datetime.fromtimestamp(t / 1000, B.ATH).hour == 16 and r <= -0.01
    if name == "utc0_dip_long":
        return dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).hour == 0 and r <= -0.02
    raise ValueError(name)

def rules2(s, coin, a, now):
    """Extra paper rules for one coin: exits, then a signal on the last completed hour. a = 15m candles."""
    opened = closed = 0
    h1 = B.resample(a[a[:, 0] + M15 <= now], H)
    if len(h1) < 2: return 0, 0
    for name, R in RULES2.items():
        if coin not in PICK2["coins"]: continue
        side = 1 if R["side"] == "short" else -1
        rs = s.setdefault("rules", {}).setdefault(name, {"open": {}, "closed": 0, "wins": 0, "net_usd": 0.0, "last_hour": {}})
        pos = rs["open"].get(coin)
        if pos:
            r = manage_1h(pos, h1, R["tp"], R["sl"], R["hold"], side)
            if r:
                px, xt, why = r; fund = funding_sum(coin, pos["entry_t"], xt)
                net = side * (pos["px"] - px) / pos["px"] - B.COST + side * fund; usd = net * SIZE
                rs["closed"] += 1; rs["wins"] += int(net > 0); rs["net_usd"] += usd; del rs["open"][coin]; closed += 1
                jlog(ev="close", rule=name, coin=coin, side=R["side"], why=why, entry=pos["px"], exit=px, entry_athens=athens(pos["entry_t"]),
                     exit_athens=athens(xt), funding=fund, net_pct=round(100 * net, 3), usd=round(usd, 2), total_usd=round(rs["net_usd"], 2),
                     closed=rs["closed"], wins=rs["wins"])
                save_state(s)
                toast(f"{'+' if usd >= 0 else '-'}${abs(usd):.2f}", "#5fd35f" if usd >= 0 else "#ff4d5e",
                      f"PAPER {name} {coin} · {why} · total ${rs['net_usd']:+.2f} · {rs['wins']}/{rs['closed']}")
        hc = int(h1[-1, 0] + H)
        if rs["last_hour"].get(coin, 0) >= hc: continue
        rs["last_hour"][coin] = hc
        if not signal2(name, h1[-1]): continue
        if coin in rs["open"]:
            jlog(ev="skip", rule=name, coin=coin, why="position open", hour_close_athens=athens(hc)); continue
        eb = a[a[:, 0] == hc]
        if not len(eb) and now - hc <= M15:
            del rs["last_hour"][coin]; continue                      # entry bar not served yet: ask again next poll
        if not len(eb) or now - hc > M15:
            jlog(ev="skip", rule=name, coin=coin, why="signal seen late (entry bar gone)", hour_close_athens=athens(hc)); continue
        px = float(eb[0, 1]); rs["open"][coin] = {"px": px, "entry_t": hc}; opened += 1
        save_state(s)
        bar_ret = h1[-1, 4] / h1[-1, 1] - 1
        jlog(ev="open", rule=name, coin=coin, side=R["side"], px=px, entry_athens=athens(hc), bar_ret_pct=round(100 * bar_ret, 2),
             tp=round(px * (1 - side * R["tp"]), 8), sl=round(px * (1 + side * R["sl"]), 8), hold_h=R["hold"], size_usd=SIZE)
        toast(f"{R['side'].upper()} {coin}", "#4da3ff", f"PAPER {name} · TP {100*R['tp']:.0f}% SL {100*R['sl']:.0f}% · {R['hold']}h")
    return opened, closed

def dry2():
    """Run the extra rules' signal code over the last 3 days of live candles. Writes nothing (no state, no journal, no toast)."""
    now = int(time.time() * 1000); hits = 0
    for coin in PICK2["coins"]:
        a = candles(coin, "15m", 3 * 86400000); h1 = B.resample(a[a[:, 0] + M15 <= now], H)
        for bar in h1:
            for name in RULES2:
                if signal2(name, bar):
                    hits += 1; print(f"{name:14s} {coin:9s} bar {athens(bar[0])} Athens  ret {100*(bar[4]/bar[1]-1):+.2f}%  entry {athens(bar[0] + H)}")
        print(f"{coin}: {len(h1)} completed 1h bars, last {athens(h1[-1, 0])}", flush=True)
    print("dry2 done, signals:", hits)

def poll(s):
    now = int(time.time() * 1000)
    btc = candles("BTC", "1h", 260 * H); btc = btc[btc[:, 0] + H <= now]
    btc_ok = bool(B.ema(btc[:, 4], 20)[-1] < B.ema(btc[:, 4], 50)[-1])
    opened = closed = 0
    for coin in COINS:
        a = candles(coin, "15m", 3 * 86400000)
        if len(a) < 120: continue
        o2, c2 = rules2(s, coin, a, now); opened += o2; closed += c2
        if coin not in MEMES: continue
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
    if "--dry2" in sys.argv: dry2(); return
    while True:
        if os.path.exists(OFF): print("off file present, exit"); return
        s = load_state()
        try:
            r = poll(s); save_state(s)
            r["athens"] = dt.datetime.now(B.ATH).strftime("%H:%M"); r["total_usd"] = round(s["net_usd"], 2); r["closed"] = s["closed"]
            r["rules"] = {k: {"open": list(v["open"]), "closed": v["closed"], "wins": v["wins"], "usd": round(v["net_usd"], 2)} for k, v in s.get("rules", {}).items()}
            jlog(ev="poll", **r); print(json.dumps(r), flush=True)
        except Exception as e:
            jlog(ev="error", err=str(e)); print("error", e, flush=True)
        if once: return
        time.sleep(max(5, 300 - (time.time() % 300)))

if __name__ == "__main__":
    main()
