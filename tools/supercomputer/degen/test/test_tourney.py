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
for x in st["leaderboard"]: print(f"{x['system']:<12} {x['trades']:>4} trades  win {x['win_pct']}%  net {x['net_sol']:+.4f} SOL  mean {x['mean_net']}")
print("ends:", {w: sum(1 for c in X.coins.values() if (c.ended or "").startswith(w)) for w in ("rug", "stall", "time")})
if fail: print("FAIL:", *fail, sep="\n  "); sys.exit(1)
print(f"test_tourney: {len(rows)} trades on 300 coins, {len(fired)} systems fired, restart added 0 rows")
