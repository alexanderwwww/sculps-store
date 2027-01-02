# Load a degen recording (tourney feed .jsonl, or a stream.py recording .jsonl.gz) into one time-sorted trade table.
# The line format is stream.py's pack()/unpack() (read 25 Nov 2026): ["T", t, mint, buy, sol, tok, px, mc_sol, user, creator,
# amm(0/1), prog, mayhem, slot]; ["C", t, mint, sym, name, creator, slot]; "G"/"S"/"H" lines are not trades. A recording still
# being written ends mid gzip block: read until the EOF error (same rule as stream.read_rec).
#   python3 winners_load.py SRC OUT.pkl
import gzip, json, pickle, sys
import numpy as np

def load(src):
    op = gzip.open if src.endswith(".gz") else open
    mints, users, born = {}, {}, {}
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
                # sanity (25 Nov: rec1 holds 2,933 PumpSwap rows over 100 SOL, one wallet "invested" 2M SOL): drop a trade over
                # 100 SOL, and a PumpSwap trade whose own SOL/token price is more than 50% off its recorded price (a bad decode)
                if a[4] > 100 or (a[10] == 1 and a[5] > 0 and abs(a[4] / a[5] / a[6] - 1) > 0.5): continue
                ci = mints.setdefault(a[2], len(mints)); ui = users.setdefault(a[8], len(users))
                rows.append((a[1], ci, a[3], a[4], a[5], a[6], a[7], ui, a[10]))
            elif k == "C":
                born[a[2]] = a[1]
    A = np.array(rows, dtype=np.float64); A = A[np.argsort(A[:, 0], kind="stable")]
    inv_m = [None] * len(mints)
    for m, i in mints.items(): inv_m[i] = m
    inv_u = [None] * len(users)
    for u, i in users.items(): inv_u[i] = u
    born_arr = np.array([born.get(m, np.nan) for m in inv_m])
    return {"T": A, "mints": inv_m, "users": inv_u, "born": born_arr, "src": src}

if __name__ == "__main__":
    d = load(sys.argv[1])
    A = d["T"]
    print(sys.argv[1], "trades", len(A), "coins", len(d["mints"]), "wallets", len(d["users"]), "births seen", int(np.isfinite(d["born"]).sum()),
          "span h %.2f" % ((A[-1, 0] - A[0, 0]) / 3600), "from", A[0, 0], "to", A[-1, 0])
    with open(sys.argv[2], "wb") as f: pickle.dump(d, f, protocol=4)
