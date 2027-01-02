# Structures study, step 3: one line per idea. For each idea (a universe), the structure is chosen on the tune day (best avg net,
# n >= 20), then tested once on the other day. Both directions.  python3 struct_ideas.py rec1.npz tf.npz rec2.npz
import sys, json
import numpy as np
from struct_search import load, pick, stats, nz, COST

def base(D): return D["mayhem"] == 0
IDEAS = {
    "all non-mayhem (baseline)": lambda D: base(D),
    "mayhem only": lambda D: D["mayhem"] == 1,
    "PumpSwap only": lambda D: base(D) & (D["amm"] == 1),
    "PumpSwap $100K-3M": lambda D: base(D) & (D["amm"] == 1) & (D["mc_usd"] >= 1e5) & (D["mc_usd"] < 3e6),
    "PumpSwap $300K-3M (deeper pool)": lambda D: base(D) & (D["amm"] == 1) & (D["mc_usd"] >= 3e5) & (D["mc_usd"] < 3e6),
    "age >= 10 min": lambda D: base(D) & (D["age"] >= 600),
    "age >= 30 min": lambda D: base(D) & (D["age"] >= 1800),
    "age >= 60 min": lambda D: base(D) & (D["age"] >= 3600),
    ">= 50 unique buyers / 10 min": lambda D: base(D) & (D["ubuy600"] >= 50),
    ">= 100 unique buyers / 10 min": lambda D: base(D) & (D["ubuy600"] >= 100),
    "top 5 by 5-min volume": lambda D: base(D) & (D["rank300"] <= 5),
    "top 20 by 5-min volume": lambda D: base(D) & (D["rank300"] <= 20),
    "rug-proof: dev sold >= 10 min ago, still alive": lambda D: base(D) & (nz(D["since_dev_sell"]) >= 600) & (nz(D["since_dev_trade"]) >= 600) & (D["vol300"] >= 5),
    "rug-proof: graduated >= 10 min ago": lambda D: base(D) & (nz(D["since_grad"]) >= 600),
    "flush after a held 25-min base": lambda D: base(D) & (D["ret60"] <= -0.15) & (D["base_rng"] <= 1.0) & (D["vs_base_lo"] >= -0.10),
    "dip 20-45% under the 30-min high, 100+ buyers": lambda D: base(D) & (D["dd30"] <= -0.2) & (D["dd30"] >= -0.45) & (D["ubuy600"] >= 100),
    "re-entry: coin already gave a winner": lambda D: base(D) & (D["prior_win"] == 1),
    "regime: pump.fun net flow 15 min > 0": lambda D: base(D) & (D["reg_net15"] > 0),
    "regime > 0 + PumpSwap + age >= 10 min": lambda D: base(D) & (D["reg_net15"] > 0) & (D["amm"] == 1) & (D["age"] >= 600),
}

def row(D, idx, s):
    st = stats(D, idx, s)
    if st["n"] == 0: return "n0"
    return f"n{st['n']} win {st['win']:.0%} avg {st['avg']:+.1%} | H1 n{st['n1']} {st['h1'] if st['h1'] is None else format(st['h1'], '+.1%')} / H2 n{st['n2']} {st['h2'] if st['h2'] is None else format(st['h2'], '+.1%')}"

def main():
    rec1, tf, rec2 = (load(p) for p in sys.argv[1:4])
    for tn, T, on, O in (("24 Nov rec1", rec1, "25 Nov tf", tf), ("25 Nov tf", tf, "24 Nov rec1", rec1)):
        print(f"\n### tune {tn} -> test {on}")
        print("| idea | structure (chosen on tune) | tune | out of sample | rec2 (24 Nov eve) |\n|---|---|---|---|---|")
        for name, f in IDEAS.items():
            it = pick(T, f(T)); io = pick(O, f(O)); i2 = pick(rec2, f(rec2))
            if len(it) < 20: print(f"| {name} | - | n{len(it)} | | |"); continue
            x = T["G"][it].astype(float) - COST; n = np.isfinite(x).sum(0); avg = np.where(n >= 20, np.nansum(x, 0) / np.maximum(n, 1), -9)
            s = int(np.argmax(avg))
            print(f"| {name} | {T['structs'][s]} | {row(T, it, s)} | {row(O, io, s)} | {row(rec2, i2, s)} |")
        # hours (Athens), fixed structure tp .15 / no stop / 1800 s, on all non-mayhem coins
    for nm, D in (("rec1", rec1), ("tf", tf), ("rec2", rec2)):
        s = D["structs"].index("tp0.15_sl0.99_t1800"); idx = pick(D, base(D))
        hs = {}
        for h in sorted(set(D["hour"][idx].tolist())):
            st = stats(D, idx[D["hour"][idx] == h], s)
            if st["n"]: hs[h] = f"n{st['n']} w{st['win']:.0%} {st['avg']:+.1%}"
        print(f"\nby Athens hour, {nm}, tp0.15/no stop/1800 s: {hs}")

main()
