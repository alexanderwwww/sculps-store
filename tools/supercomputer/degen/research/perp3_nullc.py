#!/usr/bin/env python3
"""Null C for perp3_study's hour scan (keeps the day clustering that nulls A/B lose): take a random scan family's signal mask and
roll it, per coin, by the SAME random shift of 3-60 days plus 1-23 hours (never a whole number of days), so all coins still fire
together on the same bars but the hour and the market moves are decoupled. Same pick/test/walk-forward pipeline. Prints the strict
pass rate, the expected chance passes among 192, and per real passer the expected number of chance families as good on BOTH WF and
test net. Writes study3.json["null"]["C"]."""
import sys, os, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perp3_study as S
coins = [c for c, _ in json.load(open(f"{S.M2}/coins.json"))]
kept, X, F = S.build(S.M2, coins); sp = S.Split(X)
out = json.load(open(S.OUT)); fams = list(S.scan_families()); rng = np.random.default_rng(2611)
K = int(os.environ.get("NULLK", "2000")); seg = np.r_[0, np.nonzero(np.diff(F["coin"]))[0] + 1, len(F["coin"])]
npass = n2 = 0; samples = []
for k in range(K):
    h, sign, x, mode, d = fams[rng.integers(len(fams))]
    m = S.fam_mask(F, h, sign, x); sh = int(rng.integers(3, 61) * 24 + rng.integers(1, 24)); mm = np.zeros_like(m)
    for a, b in zip(seg[:-1], seg[1:]): mm[a:b] = np.roll(m[a:b], sh)
    ev = S.evaluate(X, S.entries(F, mm), d, sp); npass += ev["passed"]; n2 += ev.get("pass_2of3", False)
    if ev["passed"]: samples.append((ev["wf_pool"]["net"], ev["test"]["net"]))
res = {"families": K, "pass_3of3": npass, "pass_2of3": n2, "expected_chance_passes_in_192_3of3": 192 * npass / K,
       "expected_chance_passes_in_192_2of3": 192 * n2 / K, "passer_wf_test_net": samples}
out.setdefault("null", {})["C"] = res
print({k: v for k, v in res.items() if k != "passer_wf_test_net"})
for row in [r for r in out["scan"]["rows"] if r["passed"]]:
    w, t = row["wf_pool"]["net"], row["test"]["net"]; e = 192 * sum(1 for a, b in samples if a >= w and b >= t) / K
    row.setdefault("chance_expected", {})["C"] = e
    print(f"  {row['hour_ath']:02d}h {row['bar']} {100*row['x']:.0f}% {row['mode']} {row['side']}: WF ${w:+.0f} test ${t:+.0f} -> chance C {e:.2f}")
json.dump(out, open(S.OUT, "w"), indent=1)
