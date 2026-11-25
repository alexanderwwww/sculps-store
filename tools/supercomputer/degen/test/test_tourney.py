# The tournament's simulation: a real recording (rec2, 39 min of the chain) goes through the real Tourney code as if it were the
# live feed, every coin to its end; then the same feed again on the same journal (a restart) must add no row.
#   python3 degen/test/test_tourney.py [REC.jsonl.gz]
import json, os, sys, tempfile
T = tempfile.mkdtemp(prefix="tourney-test-")
REC = sys.argv[1] if len(sys.argv) > 1 else "/home/user/degen-rec/rec2-outside.jsonl.gz"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import stream as ST
first = next(o["t"] for k, o in ST.read_rec(REC) if k == "trade")
sys.argv = [sys.argv[0], "--journal", os.path.join(T, "j.jsonl"), "--status-file", os.path.join(T, "st.json"), "--start", str(first), "--coins", "300"]
import tourney as TY

def play():
    X = TY.Tourney(); last = 0
    for k, o in ST.read_rec(REC):
        X.on(k, o)
        if X.t - last > 30: last = X.t; X.sweep(X.t)
    X.sweep(X.t + 4 * 3600)  # the recording ends: every coin reaches its time cap
    return X
X = play()
st = X.status(True)
rows = X.rows
fail = []
if len(X.coins) != 300: fail.append(f"enrolled {len(X.coins)} coins, wanted 300")
if not all(c.ended for c in X.coins.values()) or X.open: fail.append("a coin or trade was not ended")
fired = {r["system"] for r in rows}
for r in rows:
    if abs(r["net"] - (r["gross"] - 0.07)) > 1e-3 or abs(r["pnl_sol"] - r["net"] * 0.1) > 1e-4: fail.append(f"cost math off: {r}"); break
    if r["age_s"] < 0: fail.append(f"signal before birth: {r}"); break
    if not (0 <= r["slip_in"] < 1.8 and 0 <= r["slip_out"] < 1.8): fail.append(f"slippage out of range: {r}"); break
if len(fired) < 5: fail.append(f"only {sorted(fired)} fired on 300 real coins")
n1 = len(open(os.path.join(T, "j.jsonl")).read().splitlines())
X2 = play()
n2 = len(open(os.path.join(T, "j.jsonl")).read().splitlines())
if n2 != n1: fail.append(f"a restart added {n2 - n1} journal rows")
# unit checks for the 25 Nov review fixes
class _C:  # a coin stand-in for Trade
    mint = "M"; imp = ()
    def slip(s, size=None): return 1.0
t = TY.Trade("x", _C(), 0.0, "u", {"half": 0.30, "trail": 0.25, "sl": -0.25, "hold": 10800})
for tt, px in ((9, 1.0), (10, 1.4), (12, 0.7), (19, 1.3), (21, 0.6)): t.on_price(tt, px, _C())  # half at +40% (t10), sl at t12, half fills t19
if not (t.done and t.done.get("half_ret") == 0.3 and abs(t.done["gross"] - (0.5 * 0.3 + 0.5 * -0.4)) < 1e-9):
    fail.append(f"half decided then a full exit inside its lag: the half must fill on its own (got {t.done})")
c = TY.Coin("S", 0.0, None, 0)
for tt, px in ((1, 1.0), (2, 2.5), (3, 2.0), (4, 3.0), (4, 2.4), (4, 2.9)): c.on_trade(tt, True, 1, px, "u")
if c.new_peak: fail.append("a later trade in the same second as the new high still counted as the new high (second_leg fired below it)")
X3 = TY.Tourney(); X3.coins["G"] = TY.Coin("G", 0.0, None, 0)
X3.on("play", {"t": 100.0, "mint": "G"}); X3.on("play", {"t": 900.0, "mint": "G"})
if X3.coins["G"].grok_t != 100.0: fail.append("a repeated Grok play line moved the play time later")
X3.coins["G"].on_trade(50.0, True, 1, 1.0, "u"); X3.outage(60.0, 1000.0); X3.sweep(1060.0 + 100)
if X3.coins["G"].ended: fail.append("a 1,000 s outage of our own feed ended a coin as stall")
# round 8: an open trade on a coin whose last print sat before a recorder restart is held to the next print, kept off the board
X4 = TY.Tourney(); X4.coins["H"] = c4 = TY.Coin("H", 0.0, None, 0); X4.coins["Q"] = q4 = TY.Coin("Q", 0.0, None, 1)
for cc in (c4, q4): X4.on("trade", {"t": 100.0, "mint": cc.mint, "buy": True, "sol": 1, "px": 1.0, "mc_sol": 1e9, "src": "curve", "user": "u", "sig": cc.mint + "1"})
for cc in (c4, q4): X4.open[("x", cc.mint)] = tr4 = TY.Trade("x", cc, 80.0, "u", {"hold": 10800}); tr4.on_price(100.0, 1.0, cc)
X4.came_back(500.0); q4.last_t = q4.idle_from = 600.0  # Q printed after the restart: its silence is the market's
X4.sweep(1600.0)
if c4.ended or q4.ended != "stall: no trade for 15 min": fail.append(f"stall after our restart: held {c4.ended!r}, quiet {q4.ended!r}")
X4.on("trade", {"t": 5000.0, "mint": "H", "buy": True, "sol": 1, "px": 30.0, "mc_sol": 3e10, "src": "amm", "user": "u", "sig": "H2"})
if not (c4.ended and ("x", "H") in X4.done_keys and X4.n_blind == 1 and all(r["mint"] != "H" for r in X4.rows)):
    fail.append(f"held trade not closed at the next print off the board: {c4.ended!r} {X4.n_blind}")
for x in st["leaderboard"]: print(f"{x['system']:<12} {x['trades']:>4} trades  win {x['win_pct']}%  net {x['net_sol']:+.4f} SOL  mean {x['mean_net']}")
print("ends:", {w: sum(1 for c in X.coins.values() if (c.ended or "").startswith(w)) for w in ("rug", "stall", "time")})
# round 10: a dev who sold everything is left on +0.01 tokens by the feed's 2-decimal rounding (D5q1tdd.. in tourney2-feed)
c5 = TY.Coin("D", 0.0, "dev", 0); c5.dev_bought = 39074132.04; c5.bal["dev"] = 0.009999997913837433
if TY.dump_flag(c5) != "dev sold out": fail.append(f"a dev left on 0.01 tokens after selling all was read as holding ({TY.dump_flag(c5)})")
c5.bal["dev"] = 5e6
if TY.dump_flag(c5) is not None: fail.append("a dev still holding 5M tokens was flagged")
if fail: print("FAIL:", *fail, sep="\n  "); sys.exit(1)
print(f"test_tourney: {len(rows)} trades on 300 coins, {len(fired)} systems fired, restart added 0 rows")
