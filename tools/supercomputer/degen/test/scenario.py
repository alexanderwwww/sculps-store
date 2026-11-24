# A recorded-stream file (degen/stream.py's format) with known coins, for the simulation:
#   GOOD1  quiet slide, X Scalper flips up on heavy buying, then runs +20%      -> buy, take profit
#   GOOD2  the same pattern 30 s later (two positions at once), then dumps -12%  -> buy, stop
#   RUGDEV the same pattern, but its creator sold 1.5 SOL before the move        -> refused by the stream (dev sold)
#   GATEBAD the same pattern; its GMGN page shows DEV 30%                       -> refused at the GMGN gate
#   LATE1  the same pattern after the daily stop was hit                        -> refused (daily stop)
#   python3 test/scenario.py OUT.jsonl.gz
import gzip, json, random, sys
SOL = 140.0; T0 = 1_795_500_000.0
def mint(name): return (name + "x" * 40)[:40] + "pump"
COINS = {"GOOD1": (0, "tp"), "GOOD2": (5, "sl"), "RUGDEV": (150, "tp"), "GATEBAD": (-10, "tp"), "LATE1": (900, "tp")}
def coin_rows(name, off, outcome, rnd):
    m = mint(name); creator = "dev" + name; rows = []; t = T0 + off; mc = 220.0  # SOL ($30.8K)
    wallets = [f"w{name}{i:02d}" for i in range(40)]
    def tr(buy, sol, k=0.0):
        nonlocal mc
        mc *= (1 + k + rnd.gauss(0, 0.012)); px = mc / 1e9
        rows.append(["T", round(t, 3), m, int(buy), round(sol, 4), round(sol / px / 1e0, 2), float("%.6g" % px), round(mc, 3), rnd.choice(wallets), creator, 0, 0.55, 0, None])
    # 11 minutes of a slow slide: balanced flow, the 15 s and 1 m X Scalper point down
    while t < T0 + off + 660:
        t += rnd.uniform(1.0, 2.5); b = rnd.random() < 0.47; tr(b, rnd.uniform(0.1, 0.9), -0.0012)
    if name == "RUGDEV":  # the creator takes 1.5 SOL out
        t += 1; mc *= 0.985; rows.append(["T", round(t, 3), m, 0, 1.5, 1.0e7, float("%.6g" % (mc / 1e9)), round(mc, 3), creator, creator, 0, 0.55, 0, None])
    # the move: 2 minutes of heavy buying, about +3% per 15 s
    end = t + (120 if outcome == "tp" else 60)  # the losing coin turns soon after the entry
    while t < end:
        t += rnd.uniform(0.8, 1.6); b = rnd.random() < 0.82; tr(b, rnd.uniform(0.3, 1.4), 0.0055 if b else -0.004)
    # what happens after: tp = +20% in a minute, sl = -12% in 30 s; then quiet trading
    if outcome == "tp":
        end = t + 70
        while t < end: t += rnd.uniform(0.8, 1.5); tr(True, rnd.uniform(0.3, 1.0), 0.004)
    else:
        end = t + 40
        while t < end: t += rnd.uniform(0.6, 1.2); tr(False, rnd.uniform(0.5, 1.5), -0.008)
    end = t + 240
    while t < end: t += rnd.uniform(2, 4); tr(rnd.random() < 0.5, rnd.uniform(0.1, 0.5), 0)
    return rows
def build(path, seed=7):
    rnd = random.Random(seed); rows = [["S", T0 - 1, SOL]]
    for n, (off, out) in COINS.items(): rows += coin_rows(n, off, out, rnd)
    rows.sort(key=lambda r: r[1])
    with gzip.open(path, "wt") as f:
        for r in rows: f.write(json.dumps(r, separators=(",", ":")) + "\n")
    return {n: mint(n) for n in COINS}
if __name__ == "__main__": print(json.dumps(build(sys.argv[1])))
