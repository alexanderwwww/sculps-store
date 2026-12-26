# mint -> creator wallet from the "C" lines (stream.py pack: ["C", t, mint, sym, name, creator, slot])
import gzip, json, sys, pickle
src, out = sys.argv[1], sys.argv[2]; op = gzip.open if src.endswith(".gz") else open; C = {}
with op(src, "rt") as f:
    while True:
        try: line = f.readline()
        except (EOFError, OSError): break
        if not line: break
        if line.startswith('["C"'):
            try: a = json.loads(line); C[a[2]] = a[5]
            except Exception: pass
pickle.dump(C, open(out, "wb")); print(src, len(C))
