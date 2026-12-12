"""Writes judge.py's verdicts into ext/engine.js between the /*EVAL*/ markers (only what the panel shows: per market and timeframe
the feed, chart counts, test base rates, every rule's old/test numbers, the verdict line, and the rules switched on).
  python3 -I inject_eval.py EVAL.json ../ext/engine.js"""
import json, re, sys
ev = json.load(open(sys.argv[1])); p = sys.argv[2]
keep = dict(fees=ev["fees"], enabled=ev["enabled"], tested=ev["tested"], built=ev.get("built") or __import__("time").strftime("%Y-%m-%d"), cells={})
r4 = lambda d: {k: (float(f'{v:.5g}') if isinstance(v, float) else v) for k, v in d.items()}
for k, c in ev["cells"].items():
    keep["cells"][k] = dict(feed=c["feed"], charts=c["charts"], from_=c["from_"], test_from=c["test_from"], to=c["to"], verdict=c["verdict"], best=c["best"],
        base={s: r4(c["base"]["test"][s]) for s in ("LONG", "SHORT")}, base_old={s: r4(c["base"]["old"][s]) for s in ("LONG", "SHORT")},
        rules={n: dict(old=r4(v["old"]), test=r4(v["test"]), passed_old=v["passed_old"], hit_old=v.get("hit_old", False), adj=round(v.get("test_adj_p", 1), 4), on=v.get("passed_test", False)) for n, v in c["rules"].items()})
s = open(p).read()
new, n = re.subn(r"/\*EVAL\*/.*?/\*/EVAL\*/", lambda _: "/*EVAL*/const EVAL = " + json.dumps(keep, separators=(",", ":")) + ";/*/EVAL*/", s, flags=re.S)
assert n == 1, "EVAL marker not found exactly once"
open(p, "w").write(new); print("eval written:", len(keep["cells"]), "cells,", len(keep["enabled"]), "calls switched on")
