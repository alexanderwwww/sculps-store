"""Writes the fitted call model (fit.py output) into ext/engine.js between the /*MODEL*/ markers.
  python3 -I inject_model.py MODEL.json ../ext/engine.js"""
import json, re, sys
m, p = sys.argv[1], sys.argv[2]
model = json.load(open(m)); s = open(p).read()
new, n = re.subn(r"/\*MODEL\*/.*?/\*/MODEL\*/", lambda _: "/*MODEL*/const MODEL = " + json.dumps(model, separators=(",", ":")) + ";/*/MODEL*/", s, flags=re.S)
assert n == 1, "MODEL marker not found exactly once"
open(p, "w").write(new); print("model written:", len(model["weights"]), "factors, gate", model["gate"])
