# Loader for the structures study (25 Nov 2026). Same line format and cleaning as winners_load.py (stream.py pack()/unpack():
# ["T", t, mint, buy, sol, tok, px, mc_sol, user, creator, amm, prog, mayhem, slot]; "C" create; "G" complete; "S" SOL/USD;
# "H" skipped; a recording still being written ends mid gzip block -> read to the EOF error), but it also keeps the mayhem flag,
# whether the trader is the coin's creator (dev), the graduation lines and the SOL price.
#   python3 struct_load.py SRC OUT.pkl
import gzip, json, pickle, sys
import numpy as np

# columns
T_, C_, B_, S_, K_, P_, M_, U_, A_, Y_, D_ = range(11)

def load(src):
    op = gzip.open if src.endswith(".gz") else open
    mints, users, born, grad, solusd = {}, {}, {}, {}, []
    rows = []
    with op(src, "rt") as f:
        while True:
            try: line = f.readline()
            except (EOFError, OSError): break
            if not line: break
            if line.startswith('["H"'): continue
            try: a = json.loads(line)
            except Exception: continue
            k = a[0]
            if k == "T":
                if not a[6] or a[6] <= 0: continue
                if a[4] > 100 or (a[10] == 1 and a[5] > 0 and abs(a[4] / a[5] / a[6] - 1) > 0.5): continue
                ci = mints.setdefault(a[2], len(mints)); ui = users.setdefault(a[8], len(users))
                dev = 1 if (a[9] and a[8] == a[9]) else 0
                rows.append((a[1], ci, a[3], a[4], a[5], a[6], a[7], ui, a[10], a[12] if len(a) > 12 else 0, dev))
            elif k == "C": born[a[2]] = a[1]
            elif k == "G": grad.setdefault(a[2], a[1])
            elif k == "S": solusd.append((a[1], a[2]))
    A = np.array(rows, dtype=np.float64); A = A[np.argsort(A[:, 0], kind="stable")]
    inv_m = [None] * len(mints)
    for m, i in mints.items(): inv_m[i] = m
    return {"T": A, "mints": inv_m, "nusers": len(users), "born": np.array([born.get(m, np.nan) for m in inv_m]),
            "grad": np.array([grad.get(m, np.nan) for m in inv_m]), "solusd": solusd, "src": src}

if __name__ == "__main__":
    d = load(sys.argv[1]); A = d["T"]
    su = [x[1] for x in d["solusd"]]
    print(sys.argv[1], "trades", len(A), "coins", len(d["mints"]), "span h %.2f" % ((A[-1, 0] - A[0, 0]) / 3600),
          "amm trades", int(A[:, A_].sum()), "mayhem trades", int(A[:, Y_].sum()), "dev trades", int(A[:, D_].sum()),
          "sol usd", (min(su), max(su)) if su else None, "from", A[0, 0], "to", A[-1, 0])
    with open(sys.argv[2], "wb") as f: pickle.dump(d, f, protocol=4)
