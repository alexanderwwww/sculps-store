# Pick (shape, model, threshold) on VALIDATION only, then print its test row. Also the honest ceilings.
#   python3 report.py RES.json
import sys, json
R = json.load(open(sys.argv[1])); info = R["info"]; res = R["results"]
print(json.dumps(info))
MINV = 20
def ok(r): return r["val"].get("n", 0) >= MINV
# rule 1: >= 70% win and avg net > 0 on validation
p70 = [r for r in res if ok(r) and r["val"]["win"] >= 0.70 and r["val"]["avg_net"] > 0]
print(f"\nvalidation rows with >= 70% win and avg > 0 (n >= {MINV}): {len(p70)}")
for r in sorted(p70, key=lambda r: -r["val"]["avg_net"])[:10]:
    print(r["shape"], r["model"], r["q"], "VAL", r["val"], "TEST", r["test"], "H1", r["test_h1"], "H2", r["test_h2"])
# rule 2 (the pick): best validation win rate among validation avg > 0
pos = [r for r in res if ok(r) and r["val"]["avg_net"] > 0]
print(f"\nvalidation rows with avg net > 0: {len(pos)}")
for r in sorted(pos, key=lambda r: (-r["val"]["win"], -r["val"]["avg_net"]))[:8]:
    print(r["shape"], r["model"], r["q"], "VAL", r["val"], "\n    TEST", r["test"], "H1", r["test_h1"], "H2", r["test_h2"])
# rule 3: best validation avg net (any win rate)
print("\nbest validation avg net:")
for r in sorted([r for r in res if ok(r)], key=lambda r: -r["val"]["avg_net"])[:8]:
    print(r["shape"], r["model"], r["q"], "VAL", r["val"], "\n    TEST", r["test"], "H1", r["test_h1"], "H2", r["test_h2"])
# context only (NOT a selectable result: chosen on test): the ceiling of test win rate among rows with test n >= 20
print("\n[context, chosen ON TEST, not a result] max test win with n>=20 and avg>0:")
tt = [r for r in res if r["test"].get("n", 0) >= 20 and r["test"]["avg_net"] > 0]
for r in sorted(tt, key=lambda r: -r["test"]["win"])[:5]:
    print(r["shape"], r["model"], r["q"], "VAL", r["val"], "TEST", r["test"])
print("[context] test rows n>=20 with avg>0:", len(tt), "of", sum(1 for r in res if r["test"].get("n", 0) >= 20))
