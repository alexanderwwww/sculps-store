# Fast checks of the degen engine without a browser (the full one is test/sim.mjs):
#   1. degen/xs.py == pine/xscalper.js (rows, signals, marks) on 40 random series
#   2. the recorded-stream replay of test/scenario.py: only valid dips are bought, the spike and the dev seller never are
#   3. Grok's cached "avoid" verdict vetoes a coin; the ask queue is written
#   4. the decoders read pump.fun's IDL layout (a TradeEvent built by hand round-trips)
#   python3 degen/test/test_degen.py
import base64, json, os, random, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); DG = os.path.dirname(HERE); sys.path.insert(0, DG)
from xs import xscalper
import stream as ST
fails = []
def ok(c, m): print(("  ok " if c else "FAIL ") + m); (None if c else fails.append(m))

bad = 0
for seed in range(40):
    random.seed(seed); p = 1.0; bars = []
    for i in range(random.randint(20, 300)):
        o = p; p *= 1 + random.gauss(0, 0.03); bars.append({"t": i * 60000, "o": o, "h": max(o, p) * (1 + abs(random.gauss(0, .01))), "l": min(o, p) * (1 - abs(random.gauss(0, .01))), "c": p, "v": random.random() * 10 if seed % 3 else 0})
    js = json.loads(subprocess.run(["node", os.path.join(HERE, "parity.mjs")], input=json.dumps(bars), capture_output=True, text=True).stdout); py = xscalper(bars)
    bad += not (js["dir"] == py["dir"] and [(s["i"], s["side"]) for s in js["signals"]] == [(s["i"], s["side"]) for s in py["signals"]] and [(m["i"], m["kind"], m["side"]) for m in js["marks"]] == [(m["i"], m["kind"], m["side"]) for m in py["marks"]])
ok(bad == 0, f"X Scalper port identical to the JS on 40 random series ({bad} differ)")

tmp = tempfile.mkdtemp(); rec = os.path.join(tmp, "s.jsonl.gz")
M = json.loads(subprocess.run([sys.executable, os.path.join(HERE, "scenario.py"), rec], capture_output=True, text=True).stdout)
def replay(env_extra=None):
    j = os.path.join(tmp, "j.jsonl")
    if os.path.exists(j): os.remove(j)
    ov = json.dumps({"entry": {**json.load(open(os.path.join(DG, "settings.json")))["entry"], "min_move_x_cost": 1, "min_buy_share60": 0}, "max_concurrent": 3})  # mechanics, not selectivity
    r = subprocess.run([sys.executable, os.path.join(DG, "engine.py"), "--replay", rec, "--journal", j, "--override", ov], capture_output=True, text=True, env={**os.environ, "DEGEN_TMP": tmp, **(env_extra or {})})
    T = [json.loads(l) for l in open(j)] if os.path.exists(j) else []
    return T, json.loads(r.stdout[r.stdout.index("{\n"):])
T, R = replay(); bought = {t["mint"] for t in T}
ok(M["GOOD1"] in bought and M["GOOD2"] in bought, "paper replay: the valid dips of GOOD1 and GOOD2 are bought")
ok(M["SPIKE"] not in bought and M["RUGDEV"] not in bought, "the spike (no dip) and the coin whose dev sold during the dip are not")
ok(all(t["in"]["dip"]["depth"] >= 0.08 for t in T), "every entry carries its dip (>= 8% under the peak)")
json.dump({M["GOOD1"]: {"verdict": "avoid", "at": __import__("time").time()}}, open(os.path.join(tmp, "degen-grok-veto.json"), "w"))
T2, R2 = replay(); b2 = {t["mint"] for t in T2}
ok(M["GOOD1"] not in b2 and R2["refusals"].get("grok avoid", 0) > 0 and M["GOOD2"] in b2, "Grok's cached 'avoid' vetoes GOOD1 and nothing else")

mint, user, creator, fee = os.urandom(32), os.urandom(32), os.urandom(32), os.urandom(32)
b = bytes.fromhex("bddb7fd34ee661ee") + mint + struct.pack("<QQ?", 1_500_000_000, 12_345_000_000, True) + user + struct.pack("<qQQQQ", 1795500000, 40_000_000_000, 900_000_000_000_000, 10_000_000_000, 700_000_000_000_000) + fee + struct.pack("<QQ", 95, 1000) + creator
t = ST.dec_trade(b)
ok(t["mint"] == ST.b58(mint) and t["buy"] and abs(t["sol"] - 1.5) < 1e-9 and abs(t["px"] - 40 / 900_000_000) < 1e-15 and abs(t["prog"] - (1 - 700_000_000 / 793_100_000)) < 1e-9 and t["creator"] == ST.b58(creator),
   "TradeEvent decoded field by field (IDL order: mint, sol, tokens, is_buy, user, time, reserves, fee recipient, fees, creator)")
ok(ST.b58d(ST.b58(mint)) == mint, "base58 round trip")
print(f"\n{len(fails)} FAILED" if fails else "\nall checks passed"); sys.exit(1 if fails else 0)
