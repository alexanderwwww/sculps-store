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
    ov = json.dumps({"entry": {**json.load(open(os.path.join(DG, "settings.json")))["entry"], "min_move_x_cost": 1, "min_buy_share60": 0, "filters": "full"}, "max_concurrent": 3})  # mechanics, not selectivity
    r = subprocess.run([sys.executable, os.path.join(DG, "engine.py"), "--replay", rec, "--journal", j, "--override", ov], capture_output=True, text=True, env={**os.environ, "DEGEN_TMP": tmp, **(env_extra or {})})
    T = [r for r in (json.loads(l) for l in open(j)) if r.get("event") == "trade"] if os.path.exists(j) else []  # paper writes "refused" rows too (max_chase)
    return T, json.loads(r.stdout[r.stdout.index("{\n"):])
T, R = replay(); bought = {t["mint"] for t in T}
ok(M["GOOD1"] in bought and M["GOOD2"] in bought, "paper replay: the valid dips of GOOD1 and GOOD2 are bought")
ok(M["SPIKE"] not in bought and M["RUGDEV"] not in bought, "the spike (no dip) and the coin whose dev sold during the dip are not")
ok(all(t["in"]["dip"]["depth"] >= 0.08 for t in T), "every entry carries its dip (>= 8% under the peak)")
# the verdict is dated at the recording's start (scenario.T0): a replay only knows verdicts given before its recorded moment
json.dump({M["GOOD1"]: {"verdict": "avoid", "at": 1_795_500_000.0}}, open(os.path.join(tmp, "degen-grok-veto.json"), "w"))
T2, R2 = replay(); b2 = {t["mint"] for t in T2}
ok(M["GOOD1"] not in b2 and R2["refusals"].get("grok avoid", 0) > 0 and M["GOOD2"] in b2, "Grok's cached 'avoid' vetoes GOOD1 and nothing else")
# bug hunt 26 Nov: a verdict given AFTER the recorded moment (today's live file) is look-ahead in a replay and must not veto
json.dump({M["GOOD1"]: {"verdict": "avoid", "at": __import__("time").time()}}, open(os.path.join(tmp, "degen-grok-veto.json"), "w"))
T3, R3 = replay(); b3 = {t["mint"] for t in T3}
ok(M["GOOD1"] in b3 and not R3["refusals"].get("grok avoid"), "a verdict dated after the recorded moment does not veto a replay (no look-ahead)")

# restart memory (audit 24 Nov 14:10: the day P&L and the coins lost on reset on every start): a second run on the same journal
# (the same Athens day) starts with yesterday-run's loss and never buys the coin it lost on
j2 = os.path.join(tmp, "j2.jsonl")
def run_keep():
    ov = json.dumps({"entry": {**json.load(open(os.path.join(DG, "settings.json")))["entry"], "min_move_x_cost": 1, "min_buy_share60": 0, "filters": "full"}, "max_concurrent": 3})
    r = subprocess.run([sys.executable, os.path.join(DG, "engine.py"), "--replay", rec, "--journal", j2, "--keep-journal", "--override", ov], capture_output=True, text=True, env={**os.environ, "DEGEN_TMP": tmp})
    return [json.loads(l) for l in open(j2)], json.loads(r.stdout[r.stdout.index("{\n"):])
os.path.exists(j2) and os.remove(j2); os.remove(os.path.join(tmp, "degen-grok-veto.json"))
A1, R1 = run_keep(); n1 = len([t for t in A1 if t["event"] == "trade"]); lost1 = {t["mint"] for t in A1 if t["event"] == "trade" and t["net"] < 0}
A2, R2 = run_keep(); new = [t for t in A2[len(A1):] if t["event"] == "trade"]
ok(lost1 and not ({t["mint"] for t in new} & lost1) and R2["refusals"].get("lost on it today", 0) > 0 and new and abs(new[0]["day_pnl_sol"] - (A1[[i for i, t in enumerate(A1) if t["event"] == "trade"][-1]]["day_pnl_sol"] + new[0]["pnl_sol"])) < 1e-4,
   f"after a restart the day P&L carries on ({A1[[i for i, t in enumerate(A1) if t['event'] == 'trade'][-1]]['day_pnl_sol'] if n1 else None} SOL) and the coin lost on is not bought again ({R2['refusals'].get('lost on it today', 0)} refusals)")

# review 25 Nov: a replay of the live rule (tourney_dip) waited on a chain holder read that never comes in a replay: 0 trades
r = subprocess.run([sys.executable, os.path.join(DG, "engine.py"), "--replay", rec, "--journal", os.path.join(tmp, "j3.jsonl"), "--override", json.dumps({"max_concurrent": 3})], capture_output=True, text=True, env={**os.environ, "DEGEN_TMP": tmp})
R3 = json.loads(r.stdout[r.stdout.index("{\n"):])
ok("td: holders pending" not in R3["refusals"], f"a tourney_dip replay never waits on a holder read ({R3['refusals'].get('td: holders pending', 0)} pending)")

import gmgn
sl = gmgn.Slot(None, lambda m: None)
ok(sl.balance([{"text": "0.1 SOL", "rect": [1600, 300, 60, 20]}, {"text": "1.234 SOL", "rect": [1600, 235, 100, 20]}]) == 1.234 and sl.sol_lines == [0.1, 1.234],
   "the wallet is the largest SOL line on the panel, not the 0.1 SOL put into a coin before (7 false 'wallet 0.1 SOL' refusals 24 Nov)")
ok(gmgn.tokens("355.0K") == 355000 and gmgn.tokens("1.25M") == 1250000 and gmgn.tokens("12,345") == 12345 and gmgn.tokens("x") == 0, "token amounts read as GMGN prints them (K / M / commas)")
E_ = [{"text": t, "rect": [1620, 600, 80, 20]} for t in ("Holders 1.78K 8.63%", "Top 10 31.86%", "DEV 0%", "Phishing 13.4%", "Snipers \ue230 23.14%", "Insiders 0.14% 2")]
ok(sl.metric(E_, "Holders") == 1780 and sl.metric(E_, "Top 10") == 31.86 and sl.metric(E_, "DEV") == 0 and sl.metric(E_, "Snipers") == 23.14 and sl.metric(E_, "Insiders") == 0.14 and sl.metric(E_, "Bundlers") is None,
   "holder stats read as the real page prints them ('Holders 1.78K 8.63%' = 1,780 holders, was read as 9)")
b = {"text": "Sell 355.0K ($4.42)", "rect": [1400, 320, 400, 36]}
ok(sl.sell_button([b], 355000) is b and sl.sell_button([b], 710000) is None, "the one-click exit presses Sell only when its amount is the whole holding")

mint, user, creator, fee = os.urandom(32), os.urandom(32), os.urandom(32), os.urandom(32)
b = bytes.fromhex("bddb7fd34ee661ee") + mint + struct.pack("<QQ?", 1_500_000_000, 12_345_000_000, True) + user + struct.pack("<qQQQQ", 1795500000, 40_000_000_000, 900_000_000_000_000, 10_000_000_000, 700_000_000_000_000) + fee + struct.pack("<QQ", 95, 1000) + creator
t = ST.dec_trade(b)
ok(t["mint"] == ST.b58(mint) and t["buy"] and abs(t["sol"] - 1.5) < 1e-9 and abs(t["px"] - 40 / 900_000_000) < 1e-15 and abs(t["prog"] - (1 - 700_000_000 / 793_100_000)) < 1e-9 and t["creator"] == ST.b58(creator),
   "TradeEvent decoded field by field (IDL order: mint, sol, tokens, is_buy, user, time, reserves, fee recipient, fees, creator)")
ok(ST.b58d(ST.b58(mint)) == mint, "base58 round trip")
# round 7: a migration must not map a pool whose own CreatePoolEvent named a non-SOL quote (NIO MAN: 46,191 "SOL" buys)
import base64 as _b64
def _migr(mint_b, pool_b): return ST.D_MIGR + os.urandom(32) + mint_b + struct.pack("<QQQ", 1, 2, 3) + os.urandom(32) + struct.pack("<q", 1795500000) + pool_b
pool = os.urandom(32); got = []
cs = ST.ChainStream(lambda k, o: got.append((k, o))); cs.pool_mint[ST.b58(pool)] = ""  # what the CreatePoolEvent sets for a non-SOL quote
cs.on_logs({"err": None, "signature": "s1", "logs": ["Program data: " + _b64.b64encode(_migr(mint, pool)).decode()]}, 1)
ok(cs.pool_mint[ST.b58(pool)] == "" and got and got[-1][1]["ok"] is False, "a migration keeps a non-SOL pool off (its trades are never emitted as SOL)")
pool2 = os.urandom(32); cs.on_logs({"err": None, "signature": "s2", "logs": ["Program data: " + _b64.b64encode(_migr(user, pool2)).decode()]}, 2)
ok(cs.pool_mint[ST.b58(pool2)] == ST.b58(user) and got[-1][1]["ok"] is True, "a normal migration still maps its pool")
# inspector round 9: a paper position restored after a restart closed on the 30 s fallback at the price from BEFORE the restart
# (wide book 3vL8VT, G9UUj2). It now waits for a print after the restart; with none in 10 min it closes at the old price, "blind".
import time as _t
t4 = tempfile.mkdtemp(); os.environ["DEGEN_TMP"] = t4
# round 10: these "dry" closes were learned into the REAL memory.jsonl (6 fake rows from 3 runs, read by the loose book's gate)
os.environ["DEGEN_MEMORY"] = os.path.join(t4, "memory.jsonl")
import engine as EN
def restored(print_px):
    S4 = json.load(open(os.path.join(DG, "settings.json"))); m = "RESTORED" + "r" * 36; J = os.path.join(t4, "j4.jsonl")
    os.path.exists(J) and os.remove(J); now = _t.time()
    json.dump([{"mint": m, "sym": "OLD", "t": now - 300, "px": 1e-7, "size": 0.5, "why": {}, "best": 1e-7, "state": "open", "last_px": 1e-7, "mc_sol": 0}], open(EN.OPEN, "w"))
    E = EN.Engine(S4, None, J, "dry"); E.restore_open(now); E.book.now = now + 1; E.tick(now + 1)
    q = E.pos.get(m); due = q.exit_due if q else now
    E.settle_paper(due + 31); early = q.state if q else None
    if print_px:
        E.book.now = due + 40; E.on_event("trade", {"t": due + 40, "mint": m, "buy": True, "sol": 1.0, "tok": 1.0, "px": print_px, "mc_sol": 50, "user": "u", "creator": None, "src": "curve", "prog": 0.5})
        E.settle_paper(due + 40)
    else: E.settle_paper(due + 601)
    rows = [json.loads(l) for l in open(J)] if os.path.exists(J) else []
    restored.E = E
    return early, rows
mem_n = lambda: len(open(os.environ["DEGEN_MEMORY"]).read().splitlines()) if os.path.exists(os.environ["DEGEN_MEMORY"]) else 0
e1, r1 = restored(2e-7); m1 = mem_n(); e2, r2 = restored(None); E2 = restored.E
ok(m1 == 1 and mem_n() == 1 and E2.day_pnl == 0 and not E2.lost_today,
   f"a blind close stays off the day P&L, the coins-lost list and the memory (memory rows {m1} -> {mem_n()}, day {E2.day_pnl}, lost {E2.lost_today})")
ok(e1 == "closing" and len(r1) == 1 and abs(r1[0]["gross"] - 1.0) < 1e-6 and not r1[0].get("blind"),
   f"a restored paper position waits past 30 s for a print after the restart and fills at it ({e1}, {[(r['gross'], r.get('blind')) for r in r1]})")
ok(e2 == "closing" and len(r2) == 1 and r2[0].get("blind") is True and abs(r2[0]["gross"]) < 1e-6,
   f"with no print in 10 min it closes at the old price, journaled blind ({e2}, {[(r['gross'], r.get('blind')) for r in r2]})")

print(f"\n{len(fails)} FAILED" if fails else "\nall checks passed"); sys.exit(1 if fails else 0)
