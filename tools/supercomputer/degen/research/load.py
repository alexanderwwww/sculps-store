# Load a degen recording into per-coin numpy arrays (time-ordered trades) and pickle it.
#   python3 load.py REC.jsonl.gz OUT.pkl
import gzip, json, pickle, sys, collections
import numpy as np
src, out = sys.argv[1], sys.argv[2]
T = collections.defaultdict(list); born = {}; creator = {}; grad = {}; sol = []
users = {}; uid = lambda u: users.setdefault(u, len(users))
n = 0
with gzip.open(src, "rt") as f:
    while True:
        try: line = f.readline()
        except (EOFError, OSError): break
        if not line: break
        try: a = json.loads(line)
        except Exception: continue
        k = a[0]
        if k == "T":
            # t, buy, sol, tok, px, mc_sol, user, creator_flag, amm, prog
            T[a[2]].append((a[1], a[3], a[4], a[5], a[6], a[7], uid(a[8]), 1 if (a[9] and a[8] == a[9]) else 0, a[10], a[11] if a[11] is not None else -1))
            if a[9]: creator.setdefault(a[2], a[9])
            n += 1
        elif k == "C": born[a[2]] = a[1]; creator[a[2]] = a[5]
        elif k == "G": grad[a[2]] = a[1]
        elif k == "S": sol.append((a[1], a[2]))
coins = {}
for m, L in T.items():
    if len(L) < 20: continue
    A = np.array(L, dtype=np.float64); A = A[np.argsort(A[:, 0], kind="stable")]
    coins[m] = A
inv = {v: k for k, v in users.items()}
pickle.dump({"coins": coins, "born": born, "grad": grad, "sol": sol, "users": inv, "creator": creator}, open(out, "wb"), protocol=4)
ts = [a[0, 0] for a in coins.values()]; te = [a[-1, 0] for a in coins.values()]
print(f"trades {n:,}, coins kept {len(coins):,} of {len(T):,}, creates {len(born):,}, span {min(ts):.0f}..{max(te):.0f} = {(max(te) - min(ts)) / 3600:.2f} h")
