# proven_copy research (25 Nov 2026): every recorded chain trade, all files merged and de-duplicated, as one pandas table.
# Row format read from stream.py pack()/unpack(): ["T", t, mint, buy, sol, tok, px, mc_sol, user, creator, amm, prog, mayhem, slot],
# ["C", t, mint, sym, name, creator, slot]. Overlapping recorders (rec-1125-* vs tourney2-feed*) write the same chain trade twice:
# key (mint, user, buy, sol, tok, slot) keeps one (earliest t). Cleaning as sw_load.py: trade > 100 SOL dropped; PumpSwap row whose
# own SOL/token price is > 50% off px dropped.   python3 load.py OUT_DIR
import gzip, json, sys, os, glob
from multiprocessing import Pool
import numpy as np, pandas as pd
REC = "/home/user/degen-rec"
FILES = ["rec1.jsonl.gz", "rec2-outside.jsonl.gz", "tourney-feed.jsonl.gz", "tourney-safety.jsonl.gz"] + sorted(os.path.basename(p) for p in glob.glob(REC + "/rec-1125-*.jsonl.gz")) + \
        ["tourney2-feed-1795599687.jsonl.gz", "tourney2-feed-1125-1600.jsonl.gz", "tourney2-feed.jsonl"]

def one(fn):
    p = os.path.join(REC, fn); op = gzip.open if p.endswith(".gz") else open
    T = []; C = []
    with op(p, "rt") as f:
        while True:
            try: line = f.readline()
            except (EOFError, OSError, Exception): break
            if not line: break
            if line.startswith('["T"'):
                try: a = json.loads(line)
                except Exception: continue
                if not a[6] or a[6] <= 0 or a[4] > 100: continue
                if a[10] == 1 and a[5] > 0 and abs(a[4] / a[5] / a[6] - 1) > 0.5: continue
                T.append((a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9] or "", a[10], a[12], a[13] if a[13] is not None else -1))
            elif line.startswith('["C"'):
                try: a = json.loads(line)
                except Exception: continue
                C.append((a[1], a[2], a[5] or "", a[6] if a[6] is not None else -1))
    return fn, T, C

if __name__ == "__main__":
    out = sys.argv[1]
    with Pool(4) as P: res = P.map(one, FILES)
    cols = ["t", "mint", "buy", "sol", "tok", "px", "mc", "user", "creator", "amm", "mayhem", "slot"]
    D = pd.concat([pd.DataFrame(T, columns=cols).assign(f=fn) for fn, T, C in res], ignore_index=True)
    n0 = len(D)
    D = D.sort_values("t", kind="stable").drop_duplicates(["mint", "user", "buy", "sol", "tok", "slot"], keep="first")
    C = pd.concat([pd.DataFrame(C, columns=["t", "mint", "creator", "slot"]) for fn, T, C in res], ignore_index=True)
    C = C.sort_values("t").drop_duplicates("mint", keep="first")
    for fn, T, Cc in res: print(fn, len(T), "trades", len(Cc), "creates", (min(x[0] for x in T), max(x[0] for x in T)) if T else "")
    print("trades", n0, "-> dedup", len(D), "creates", len(C))
    D.reset_index(drop=True).to_parquet(out + "/trades.parquet") if False else D.reset_index(drop=True).to_pickle(out + "/trades.pkl")
    C.reset_index(drop=True).to_pickle(out + "/creates.pkl")
