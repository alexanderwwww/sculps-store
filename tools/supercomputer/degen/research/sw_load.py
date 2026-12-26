# Smart-wallet study (25 Nov 2026): load a recording into a compact per-coin table. Format read from stream.py pack()/unpack():
# ["T", t, mint, buy, sol, tok, px, mc_sol, user, creator, amm, prog, mayhem, slot]; ["C", t, mint, ...]; "H"/"G"/"S"/"M"/"P" are
# not trades. Same cleaning as winners_load.py (trade > 100 SOL dropped; PumpSwap row whose own SOL/token price is > 50% off px).
# Output: {"coins": {mint: {"t","b","sol","tok","px","u","born","first","mayhem"}}, "t0", "t1"} with numpy arrays, user ids global.
#   python3 sw_load.py SRC OUT.pkl
import gzip, json, pickle, sys
from collections import defaultdict
import numpy as np

def load(src, users):
    op = gzip.open if src.endswith(".gz") else open
    rows = defaultdict(list); born = {}; may = defaultdict(int)
    with op(src, "rt") as f:
        while True:
            try: line = f.readline()
            except (EOFError, OSError): break
            if not line: break
            if not (line.startswith('["T"') or line.startswith('["C"')): continue
            try: a = json.loads(line)
            except Exception: continue
            if a[0] == "C": born.setdefault(a[2], a[1]); continue
            if not a[6] or a[6] <= 0: continue
            if a[4] > 100 or (a[10] == 1 and a[5] > 0 and abs(a[4] / a[5] / a[6] - 1) > 0.5): continue
            u = users.setdefault(a[8], len(users))
            rows[a[2]].append((a[1], a[3], a[4], a[5], a[6], u))
            if a[12]: may[a[2]] = 1
    coins = {}; t0 = 1e18; t1 = 0
    for m, R in rows.items():
        A = np.array(R, dtype=np.float64); A = A[np.argsort(A[:, 0], kind="stable")]
        coins[m] = {"t": A[:, 0], "b": A[:, 1] > 0, "sol": A[:, 2], "tok": A[:, 3], "px": A[:, 4], "u": A[:, 5].astype(np.int64),
                    "born": born.get(m, np.nan), "first": A[0, 0], "mayhem": may[m]}
        t0 = min(t0, A[0, 0]); t1 = max(t1, A[-1, 0])
    return {"coins": coins, "t0": t0, "t1": t1, "src": src}

if __name__ == "__main__":
    users = {}
    try: users = pickle.load(open(sys.argv[3], "rb"))
    except Exception: pass
    d = load(sys.argv[1], users)
    pickle.dump(d, open(sys.argv[2], "wb"), protocol=4)
    if len(sys.argv) > 3: pickle.dump(users, open(sys.argv[3], "wb"), protocol=4)
    print(sys.argv[1], "coins", len(d["coins"]), "trades", sum(len(c["t"]) for c in d["coins"].values()), "span", d["t0"], d["t1"], "users", len(users))
