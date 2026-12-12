# A recorded-stream file (degen/stream.py's format) with known coins, for the simulation. Every coin draws the same chart:
# 11 minutes of a flat base, a real move (+~45% in 90 s on heavy buying, a green spike: the law says never buy it), a
# pullback of ~15% that slows (sellers fade, buyers come back) and holds above the base and the 61.8% retrace, a 15 s candle
# closing back up (the VALID DIP: the only place the engine may buy), and then:
#   GOOD1   runs +25%                                                        -> buy on the dip, take profit
#   GOOD2   5 s later (two positions at once), then dumps                    -> buy on the dip, stop
#   RUGDEV  its creator sells 1.5 SOL during the pullback                    -> refused on the stream (dev sold)
#   GATEBAD its GMGN page shows DEV 30%                                      -> refused at the GMGN gate
#   SPIKE   the move never pulls back (straight up, then flat)               -> never bought (no valid dip)
#   LATE1   the same good chart after the daily stop was hit                 -> refused (daily stop)
#   python3 test/scenario.py OUT.jsonl.gz
import gzip, json, random, sys
SOL = 140.0; T0 = 1_795_500_000.0
def mint(name): return (name + "x" * 40)[:40] + "pump"
COINS = {"GATEBAD": (-10, "tp"), "GOOD1": (0, "tp"), "GOOD2": (5, "sl"), "RUGDEV": (150, "tp"), "SPIKE": (200, "spike"), "LATE1": (900, "tp")}
def coin_rows(name, off, outcome, rnd):
    m = mint(name); creator = "dev" + name; rows = []; t = T0 + off; mc = 220.0  # SOL ($30.8K)
    wallets = [f"w{name}{i:02d}" for i in range(40)]
    def tr(buy, sol, k=0.0, noise=0.006):
        nonlocal mc
        mc *= (1 + k + rnd.gauss(0, noise)); px = mc / 1e9
        rows.append(["T", round(t, 3), m, int(buy), round(sol, 4), round(sol / px, 2), float("%.6g" % px), round(mc, 3), rnd.choice(wallets), creator, 0, 0.55, 0, None])
    def phase(secs, dt, p_buy, k_buy, k_sell, size=(0.2, 1.2), noise=0.006):
        nonlocal t
        end = t + secs
        while t < end:
            t += rnd.uniform(*dt); b = rnd.random() < p_buy; tr(b, rnd.uniform(*size), k_buy if b else k_sell, noise)
    phase(660, (1.0, 2.5), 0.5, 0.002, -0.002, (0.1, 0.8), 0.004)          # the base: flat, choppy, balanced
    phase(90, (0.7, 1.3), 0.85, 0.009, -0.004)                            # the move: +~45%, heavy buying
    if outcome == "spike": phase(300, (1.0, 2.0), 0.5, 0.002, -0.002, (0.1, 0.5), 0.003); return rows
    phase(30, (0.6, 1.0), 0.15, 0.003, -0.008, (0.5, 1.5))                # the drop, hard sells
    if name == "RUGDEV": t += 1; rows.append(["T", round(t, 3), m, 0, 1.5, 1.0e7, float("%.6g" % (mc / 1e9)), round(mc, 3), creator, creator, 0, 0.55, 0, None])
    phase(30, (1.2, 2.0), 0.45, 0.002, -0.002, (0.1, 0.4), 0.002)         # the drop slows: small sells, buyers back
    phase(16, (0.8, 1.2), 0.9, 0.006, -0.002, (0.3, 0.8), 0.002)          # the turn: a 15 s candle closes back up
    if outcome == "tp": phase(70, (0.8, 1.5), 0.85, 0.006, -0.002, (0.3, 1.0), 0.003)
    else: phase(40, (0.6, 1.2), 0.1, 0.002, -0.009, (0.5, 1.5), 0.003)
    phase(240, (2, 4), 0.5, 0.001, -0.001, (0.1, 0.5), 0.003)
    return rows
def build(path, seed=7):
    rnd = random.Random(seed); rows = [["S", T0 - 1, SOL]]
    for n, (off, out) in COINS.items(): rows += coin_rows(n, off, out, rnd)
    rows.sort(key=lambda r: r[1])
    with gzip.open(path, "wt") as f:
        for r in rows: f.write(json.dumps(r, separators=(",", ":")) + "\n")
    return {n: mint(n) for n in COINS}
if __name__ == "__main__": print(json.dumps(build(sys.argv[1])))
