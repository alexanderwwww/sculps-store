# Puts the path evaluations (memory/patheval-<N>.json, one per window length N) into ext/lens.js between /*PATHEVAL*/ and /*END*/.
#   python3 memory/inject.py ext/lens.js memory/patheval-30.json memory/patheval-60.json memory/patheval-100.json
import json, re, sys
p = sys.argv[1]; byN = {}
for f in sys.argv[2:]:
    ev = json.load(open(f))
    for c in ev["cells"].values():
        for v in c["h"].values():
            v.setdefault("pass", False); v.setdefault("holm", None)
            for k in list(v):
                if isinstance(v[k], float): v[k] = round(v[k], 4)
    byN[str(ev["N"])] = {"built": ev["built"], "cells": ev["cells"], "passed": ev["passed"]}
out = {"method": "chartread alignAll (Pearson>=0.9, causal), the median path's direction vs the test set's majority direction, newest 20% of each series (Dukascopy NAS100 / XAUUSD, Binance BTCUSDT), Holm per window length",
       "Ns": sorted(int(n) for n in byN), "byN": byN}
s = open(p).read(); new = "/*PATHEVAL*/const PATHEVAL = " + json.dumps(out, separators=(",", ":")) + ";/*END*/"
s2 = re.sub(r"/\*PATHEVAL\*/.*?/\*END\*/", lambda m: new, s, flags=re.S); open(p, "w").write(s2)
print("injected", len(new), "bytes; N", out["Ns"], "; passed:", {n: v["passed"] for n, v in byN.items()})
