import json, sys
rows = []
for f in sys.argv[1:]: rows += json.load(open(f))
print("cells", len(rows))
def g(s, k, d=0): return s.get(k, d) if s.get("n", 0) else d
for p in sorted({r["pattern"] for r in rows}):
    R = [r for r in rows if r["pattern"] == p]
    both = [r for r in R if g(r["train"], "n") >= 30 and g(r["test"], "n") >= 30 and r["train"]["win"] >= 0.6 and r["test"]["win"] >= 0.6]
    both_flat = [r for r in both if r["train"]["sol"] >= 0 and r["test"]["sol"] >= 0]
    te60 = [r for r in R if g(r["test"], "n") >= 30 and r["test"]["win"] >= 0.6]
    te60f = [r for r in te60 if r["test"]["sol"] >= 0]
    best_te_win = max((r["test"]["win"] for r in R if g(r["test"], "n") >= 30), default=None)
    print(f"{p}: cells {len(R)} | test win>=60% (n>=30): {len(te60)}, of them net>=0: {len(te60f)} | win>=60% in BOTH periods: {len(both)}, net>=0 in both: {len(both_flat)} | best test win {best_te_win}")
    for r in sorted(te60f, key=lambda r: -r["test"]["sol"])[:3]:
        print("   test60+flat:", r["prm"], r["exit"], "TEST", r["test"], "TRAIN", r["train"])
