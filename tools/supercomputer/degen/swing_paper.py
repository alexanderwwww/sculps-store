#!/usr/bin/env python3
"""swing paper runner (25 Nov 2026). PAPER ONLY: no wallet, no browser, no order. Established Solana memes on GeckoTerminal
5m candles, the rule that passed research/swing-25nov.md, traded on paper at 0.5 SOL.
Every 5 min: pull the last 1000 5m candles per pool (1 call each, ~2.6 s apart), close open positions on TP / SL / time
(same fill rules as the backtest: SL first when one bar touches both), then open new ones on a fresh signal.
Journal: /home/user/degen-rec/swing-paper.jsonl   State: /home/user/degen-rec/swing-paper-state.json   Toast on every close.
  python3 -u swing_paper.py          # loop
  python3 -u swing_paper.py --once   # one poll and exit
Stop: touch /tmp/swing-paper-off
NOT FOR up.sh: no rule passed out of sample on 25 Nov (research/swing-25nov.md), so swing_pick.json does not exist and this exits at import."""
import json, os, sys, time, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "research")); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
import swing_gt as g
from swing_bt import features, signals, athens_hour, btc_ok, resample
from toast import toast
import stream as ST

CFG = json.load(open(os.path.join(HERE, "research", "swing_pick.json")))   # written by the study: the rule that passed
SIZE = 0.5
JOURNAL = "/home/user/degen-rec/swing-paper.jsonl"
STATE = "/home/user/degen-rec/swing-paper-state.json"
OFF = "/tmp/swing-paper-off"
TF = {"5m": 1, "15m": 3, "1h": 12}[CFG["tf"]]

def jlog(**k):
    k["t"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    with open(JOURNAL, "a") as f: f.write(json.dumps(k) + "\n")
def load_state():
    try: return json.load(open(STATE))
    except Exception: return {"open": {}, "closed": 0, "net_sol": 0.0, "last_bar": {}}
def save_state(s):
    tmp = STATE + ".tmp"; json.dump(s, open(tmp, "w")); os.replace(tmp, STATE)

def candles(pool, token):
    rows = g.ohlcv(pool, "minute", 5, 1000, None, token)
    a = np.array(sorted([[int(r[0])] + [float(x) for x in r[1:6]] for r in rows]))
    now = time.time()
    return a[a[:, 0] + 300 <= now]           # completed 5m bars only

def check_exit(pos, a):
    tp, sl, hold = CFG["ex"]; px = pos["px"]; tpx, spx = px * (1 + tp), px * (1 - sl)
    deadline = pos["t_in"] + hold * 3600
    for row in a[a[:, 0] >= pos["t_in"]]:
        t, o, h, l, c = row[:5]; first = t == pos["t_in"]
        if l <= spx: return t, (spx if first else min(o, spx)), "SL"
        if h >= tpx: return t, (tpx if first else max(o, tpx)), "TP"
        if t + 300 >= deadline: return t, c, "TIME"
    return None

def poll(st):
    m = g.load("memes.json.gz"); pools = {s: m[s] for s in CFG["tokens"] if m.get(s)}
    btc = candles(*CFG["btc"]) if CFG["filt"][1] else None
    cost = CFG["cost"]
    for sym, info in pools.items():
        try: a = candles(info["pool"], info["token"])
        except Exception as e: print(sym, "fetch failed", e, flush=True); continue
        if len(a) < 300: continue
        pos = st["open"].get(sym)
        if pos:
            hit = check_exit(pos, a)
            if hit:
                t, px_out, why = hit; r = px_out / pos["px"] - 1 - cost
                # inspector 25 Nov (round 8): candles are USD (currency=usd; BONK's pool is Bonk/USDC), so r is a USD return; r x 0.5
                # was booked as SOL. The stake is 0.5 SOL: back to SOL at the SOL price of the open and of the close.
                su_in, su_out = pos.get("sol_usd"), ST.sol_usd()
                pnl = SIZE * ((1 + r) * su_in / su_out - 1) if su_in and su_out else r * SIZE
                st["closed"] += 1; st["net_sol"] += pnl; del st["open"][sym]
                jlog(ev="close", sym=sym, why=why, px_in=pos["px"], px_out=px_out, ret_net=round(r, 4), pnl_sol=round(pnl, 4),
                     total_sol=round(st["net_sol"], 4), t_in=pos["t_in"], t_out=int(t), sol_usd_in=su_in, sol_usd_out=su_out)
                col = "#5fd35f" if pnl > 0 else "#ff4d5e"
                print(toast(f"{pnl:+.3f} SOL", col, f"SWING PAPER · {sym} · {why} · total {st['net_sol']:+.3f}"), flush=True)
            continue
        F = features(a, TF)
        if len(F["c"]) < 2: continue
        last = len(F["c"]) - 1
        if st["last_bar"].get(sym) == int(F["t"][last]): continue        # this bar was already judged
        st["last_bar"][sym] = int(F["t"][last])
        idx = signals(F, CFG["system"], CFG["p"])
        if not len(idx) or idx[-1] != last: continue
        close_t = F["t"][last] + 300 * TF
        # inspector 25 Nov (round 8): GeckoTerminal skips bars with no trade (BONK/USDC's newest 5m bar was 54 min old when read), and
        # the first poll after a start judges whatever bar is last: a signal on an old bar was opened now at that old close.
        if time.time() - close_t > 600: continue
        if CFG["filt"][0] and not (15 <= athens_hour(np.array([close_t]))[0] < 19): continue
        if CFG["filt"][1] and not btc_ok(btc, np.array([close_t]))[0]: continue
        px = float(a[-1, 4]); t_in = int(a[-1, 0]) + 300                  # paper fill: next 5m bar, at the last close
        su = ST.sol_usd(); st["open"][sym] = {"px": px, "t_in": t_in, "sol_usd": su}
        jlog(ev="open", sym=sym, px=px, t_in=t_in, size_sol=SIZE, rule=CFG["name"], sol_usd=su)
        print("open", sym, px, flush=True)

def main():
    once = "--once" in sys.argv
    print("swing paper:", CFG["name"], "tokens", len(CFG["tokens"]), flush=True)
    while True:
        if os.path.exists(OFF): print("off by request"); return
        st = load_state(); t0 = time.time()
        poll(st); save_state(st)
        print(dt.datetime.now(g_ath()).strftime("%H:%M"), "Athens · open", len(st["open"]), "· closed", st["closed"],
              f"· net {st['net_sol']:+.3f} SOL", flush=True)
        if once: return
        time.sleep(max(10, 300 - (time.time() - t0)))
def g_ath():
    from zoneinfo import ZoneInfo; return ZoneInfo("Europe/Athens")

if __name__ == "__main__": main()
