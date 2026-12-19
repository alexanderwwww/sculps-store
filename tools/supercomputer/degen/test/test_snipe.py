# The sniper's full simulation (Rule 1, never-again): one coin goes candidate -> dossier -> PICK -> ladder -> exit through the real
# Sniper code with stand-in sources (no network), plus a stop, the top-wallet "good call" shadow, Cupsey's shadow, a restart from
# the saved state, and the proof gate. Run: python3 degen/test/test_snipe.py
import json, os, sys, tempfile, time
T = tempfile.mkdtemp(prefix="snipe-test-")
os.environ.update(DEGEN_TMP=T, SNIPE_DATA=T, SNIPE_JOURNAL=os.path.join(T, "journal.jsonl"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import snipe, proof

ok = 0
def check(c, what):
    global ok
    if not c: print("FAIL:", what); sys.exit(1)
    ok += 1

S = snipe.load_settings(); S["grok_wait_s"] = 5; S["cand"]["research_every_s"] = 0
MINT, DEV, POOL = "SimMint1111111111111111111111111111111pump", "Dev11111111111111111111111111111111111111111", "Pool1111111111111111111111111111111111111111"
T0 = 1_800_000_000.0
clock = [T0]

class Stub:  # the outside world as the dossier sees it, shaped like the real answers (read live 25 Nov)
    def dexscreener(s, m):
        return [{"dexId": "pumpfun", "pairAddress": POOL, "baseToken": {"address": m, "symbol": "SIM"}, "quoteToken": {"address": snipe.ST.WSOL},
                 "priceNative": str(px_now[0]), "marketCap": 60000, "liquidity": {"usd": 30000}, "volume": {"h1": 90000, "m5": 9000},
                 "txns": {"m5": {"buys": 80, "sells": 40}}, "pairCreatedAt": (T0 - 2400) * 1000, "info": {"socials": [{"type": "twitter"}]}}]
    def rugcheck(s, m):
        return {"mintAuthority": None, "freezeAuthority": None, "rugged": False, "risks": [], "creator": DEV, "creatorBalance": 5e12,
                "totalHolders": 900, "token": {"supply": 1e15}, "insiderNetworks": [], "knownAccounts": {POOL: {"type": "AMM"}},
                "markets": [{"pubkey": POOL, "lp": {"lpLockedPct": 100}}],
                "topHolders": [{"owner": POOL, "pct": 20}] + [{"owner": f"H{i}", "pct": 1.0} for i in range(12)]}
    def dev_coins(s, c): return [{"mint": MINT, "ath_market_cap": 60000, "usd_market_cap": 60000}]
    def helius(s, method, params): return [{"signature": "x", "slot": 1, "blockTime": T0 - 86400 * 30}]
    def gt(s, path):
        if "ohlcv" in path:  # a 2.4x clean trend with higher lows, volume rising into the last minutes
            L = [[int(T0 - 60 * (60 - i)), 1 + i * 0.024, 1.03 + i * 0.024, 0.99 + i * 0.024, 1.01 + i * 0.024, 100 + 10 * i] for i in range(60)]
            return {"data": {"attributes": {"ohlcv_list": L[::-1]}}}
        return {"data": []}
px_now = [3e-7]

json.dump({MINT: {"verdict": "play", "at": time.time(), "why": "callers: @a @b @c\norganic or paid: organic\nVERDICT: play"}}, open(os.path.join(T, "degen-grok-veto.json"), "w"))
sn = snipe.Sniper(S, sources=Stub(), kols={"KolA111": "KolA", snipe.CUPSEY: "Cupsey"}, clock=lambda: clock[0])
sn.top = {"TopA": ("ban", 4000, 1), "TopB": ("xander", 3000, 3)}
sn.tape.sol_usd = 140.0

def trade(t, buy, sol, px, user, sig=None, slot=2000, mint=MINT):
    sn.on_event("trade", {"t": t, "mint": mint, "buy": buy, "sol": sol, "tok": sol / px, "px": px, "mc_sol": px * 1e9, "user": user, "src": "curve",
                          "slot": slot, "sig": sig or f"s{t}{user}{mint[:3]}"})

sn.on_event("create", {"t": T0 - 2400, "mint": MINT, "creator": DEV, "slot": 1000, "sym": "SIM"})
# 20 minutes of a live coin: 240 distinct buyers, 60 sellers, ~0.4 SOL per trade
t = T0 - 1200
for i in range(300):
    t += 4; trade(t, i % 5 != 0, 0.4, 3e-7 * (1 + i / 1000), f"w{i}")
clock[0] = t
check(MINT in sn.tape.candidates(t, {}), "a live coin with real buyers is a candidate")
sn.tick(t)
for _ in range(100):
    if not sn.busy: break
    time.sleep(0.1)
J = [json.loads(l) for l in open(os.environ["SNIPE_JOURNAL"])]
dos = [r for r in J if r["event"] == "dossier"]
check(dos and dos[0]["decision"] == "PICK", f"the clean, strong coin is picked: {dos and (dos[0]['score'], dos[0]['fails'], dos[0]['why_not'])}")
check(dos[0]["score"] >= S["min_score"] and not dos[0]["fails"], "score over the bar with zero failed checks")
check(all(x.startswith("+") for x in dos[0]["points"]) and dos[0]["thesis"], "every point carries its reason, and there is a thesis")
check(("tape", MINT) in sn.shadow, "the candidate also opened a tape shadow")
check(MINT in sn.open, "the pick is open")
P = sn.open[MINT]
# entry: the price in effect at decision + 9 s (bug hunt 26 Nov: the last print at or before that moment, as tourney.Trade fills;
# it was "the first print after it", someone else's later trade). A print exactly at decision + 9 s is that price.
p0 = 3.3e-7
trade(t + 5, True, 0.5, 3.25e-7, "x1"); check(P.entry is None, "no entry before decision + 9 s")
trade(t + 9, True, 0.5, p0, "x2"); check(P.entry == p0, "entry = the price at decision + 9 s")
q = snipe.Position("Eff", S, 0.0)
for tt, px in ((5, 1.0), (12, 2.0)): q.on_price(tt, px)
check(q.entry == 1.0 and q.t_in == 9, f"no print at decision + 9 s: the entry is the price in effect then (1.0), not the next print (2.0): {q.entry}")
q.on_price(20, 1.7); q.on_price(31, 1.5)
check(q.fills and q.fills[0][2] == 1.7 and q.fills[0][0] == 29, f"a sell decided at 20 fills at the price in effect at 29 (1.7), not the print at 31: {q.fills}")
# the run: +70% (rung 1 decided, fills 9 s later at +72%), +105% (rung 2), +170% (rung 3), peak +200%, then -30% off the peak (trail)
path = [(30, 1.70), (39, 1.72), (60, 2.05), (69, 2.06), (90, 2.70), (99, 2.72), (200, 3.0), (300, 2.25), (309, 2.20)]  # each fill print lands at decision + 9 s
for dt_, k in path: trade(t + 10 + dt_, True, 0.5, p0 * k, f"y{dt_}")
check(MINT not in sn.open, "the ladder sold everything")
J = [json.loads(l) for l in open(os.environ["SNIPE_JOURNAL"])]
cl = [r for r in J if r["event"] == "snipe_close"][0]
fr = [f["frac"] for f in cl["fills"]]
check(abs(sum(fr) - 1) < 1e-6 and len(fr) == 4, f"four sells that add up to 100%: {fr}")
check([f["why"][:6] for f in cl["fills"]] == ["rung 1", "rung 2", "rung 3", "trail "], f"rungs then trail: {[f['why'] for f in cl['fills']]}")
check(abs(cl["fills"][0]["ret"] - 0.72) < 1e-6, "rung 1 fills 9 s after the decision at the price then (+72%), not at the trigger")
g = 0.382 * 0.72 + 0.236 * 1.06 + 0.236 * 1.72 + 0.146 * 1.20
check(abs(cl["gross"] - round(g, 4)) < 1e-4 and abs(cl["net"] - round(g - 0.07, 4)) < 1e-4, f"gross {cl['gross']} = the weighted fills, net = gross - 7%")
check(abs(cl["pnl_sol"] - round((g - 0.07) * 0.1, 5)) < 1e-6, "P&L in SOL at 0.1 SOL")

# a stop: a new pick that dumps; -35% decided, filled 9 s later lower (the slip is real)
q = snipe.Position("StopCoin", S, 0.0)
for tt, px in ((9, 1.0), (20, 0.9), (30, 0.64), (39, 0.60)): q.on_price(tt, px)
r = q.result()
check(q.closed and r["fills"][0]["why"].startswith("stop") and abs(r["net"] - (-0.40 - 0.07)) < 1e-9, f"stop decided at -36%, filled at -40%, net -47%: {r}")
# break-even stop after rung 1
q = snipe.Position("BE", S, 0.0)
for tt, px in ((9, 1.0), (20, 1.65), (29, 1.65), (40, 1.2), (50, 0.99), (59, 0.97)): q.on_price(tt, px)
check(q.closed and [f["why"][:6] for f in q.result()["fills"]] == ["rung 1", "stop +"], "after rung 1 the stop is break-even")
# max hold
q = snipe.Position("Slow", S, 0.0)
for tt, px in ((9, 1.0), (5000, 1.1), (10809, 1.05), (10818, 1.04)): q.on_price(tt, px)
check(q.closed and "max hold" in q.result()["fills"][0]["why"], "max hold 3 h sells the rest")

# the good call: two top wallets buy the same coin within 15 min -> a kol2 shadow; Cupsey's buy -> a cupsey shadow
C2 = "GoodCall11111111111111111111111111111pump"
trade(t + 400, True, 2.0, 1e-7, "TopA", mint=C2); check(("kol2", C2) not in sn.shadow, "one top wallet is not a call")
trade(t + 500, True, 1.0, 1.1e-7, "TopB", mint=C2); check(("kol2", C2) in sn.shadow, "two top wallets within 15 min = the good call")
trade(t + 501, True, 1.3, 1.1e-7, snipe.CUPSEY, mint=C2); check(("cupsey", C2) in sn.shadow, "Cupsey's buy opens a cupsey shadow")
for dt_, k in ((510, 1.0), (520, 1.7), (530, 1.7), (540, 0.5), (550, 0.4)): trade(t + dt_, True, 0.3, 1.1e-7 * k, f"z{dt_}", mint=C2)
J = [json.loads(l) for l in open(os.environ["SNIPE_JOURNAL"])]
sc = [r for r in J if r["event"] == "shadow_close" and r["mint"] == C2]
check({r["src"] for r in sc} == {"kol2", "cupsey"}, f"both shadows closed through the same ladder: {[r['src'] for r in sc]}")
check(all(r["signal"].get("mc_usd") for r in sc), "each signal carries its features (cap, flow) for the filter study")
st = snipe.study(os.environ["SNIPE_JOURNAL"], S)["by_source"]
check(st["kol2"]["all"]["n"] == 1 and st["cupsey"]["all"]["n"] == 1, "the study counts each source")

# restart: an open shadow survives through the saved state
C3 = "Restart1111111111111111111111111111111pump"
trade(t + 600, True, 1.3, 2e-7, snipe.CUPSEY, mint=C3); trade(t + 610, True, 0.3, 2e-7, "r1", mint=C3)
sn.save_state()
sn2 = snipe.Sniper(S, sources=Stub(), kols={snipe.CUPSEY: "Cupsey"}, clock=lambda: clock[0]); n = sn2.restore()
check(("cupsey", C3) in sn2.shadow and sn2.shadow[("cupsey", C3)].entry == 2e-7, "a restart restores the open shadow with its entry")
check(MINT in sn2.cool, "a restart keeps the research cooldown from the journal")
# bug hunt 26 Nov: a shadow still waiting for its fill when the process went down, whose fill moment passed while down, is cancelled
# (it was filled at the first print after the restart, minutes late)
C4 = "Pending111111111111111111111111111111pump"
trade(t + 700, True, 1.3, 3e-7, snipe.CUPSEY, mint=C4); sn.save_state(); clock[0] = t + 800
sn3 = snipe.Sniper(S, sources=Stub(), kols={snipe.CUPSEY: "Cupsey"}, clock=lambda: clock[0]); sn3.restore()
check(("cupsey", C4) not in sn3.shadow and ("cupsey", C3) in sn3.shadow, "a restored shadow whose fill moment passed while down is cancelled, a filled one kept")

# the gate: one closed pick is not proof; 10 positive picks in both halves are
ok_, why = proof.check_paper(os.environ["SNIPE_JOURNAL"], S)
check(not ok_ and any("needs >= 10" in w for w in why), f"the live gate refuses on one pick: {why}")
fake = os.path.join(T, "fake.jsonl")
with open(fake, "w") as f:
    for i in range(10): f.write(json.dumps({"event": "snipe_close", "mode": "paper", "pnl_sol": 0.01, "cost": 0.07}) + "\n")
check(proof.check_paper(fake, S)[0], "10 net-positive picks in both halves open the gate")
with open(fake, "a") as f: f.write(json.dumps({"event": "snipe_close", "mode": "paper", "pnl_sol": 0.01, "cost": 0.03}) + "\n")
check(not proof.check_paper(fake, S)[0], "a pick costed under 7% fails the gate")

# a dirty coin never passes: mint authority, insiders, Grok avoid
D = {"mint": "D", "market": {"age_s": 3000, "src": "curve"}, "rugcheck": {"mint_authority": "X", "insider_pct": 0.3, "top10_pct": 0.1, "holders": 900, "dev_pct": 0.0},
     "chart": {"run_from_low": 2, "from_high": -0.05, "hl5": 5, "n5": 6, "vol5_rate_vs_60": 2}, "flow": {"buyers15": 200, "sellers15": 50, "kols": ["a", "b"]},
     "grok": {"verdict": "avoid"}, "dev": {"coins": 0}}
sc_, pts, fails = snipe.score(D, S)
check(len(fails) == 3 and "Grok: avoid" in fails, f"mint authority, insiders and Grok avoid each fail on their own: {fails}")
print(f"test_snipe: {ok} checks passed")
