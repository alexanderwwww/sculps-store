# narrative_meta research (25 Nov 2026): proven/load.py's merge plus the launch NAMES (C rows keep sym + name) and the newest files.
#   python3 -I load.py OUT_DIR   -> OUT_DIR/trades.pkl, OUT_DIR/creates.pkl (t, mint, creator, slot, sym, name)
import sys, os, glob
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen/research/proven")
import gzip, json, pandas as pd
from multiprocessing import Pool
import load as L
REC = L.REC
FILES = list(dict.fromkeys(L.FILES + ["rec-1125-2058.jsonl.gz", "tourney2-feed-1125-2154.jsonl.gz"] +
                           sorted(os.path.basename(p) for p in glob.glob(REC + "/rec-1125-*.jsonl.gz"))))
FILES = [f for f in FILES if os.path.exists(os.path.join(REC, f))]

def names(fn):
    p = os.path.join(REC, fn); op = gzip.open if p.endswith(".gz") else open; C = []
    with op(p, "rt") as f:
        while True:
            try: line = f.readline()
            except Exception: break
            if not line: break
            if line.startswith('["C"'):
                try: a = json.loads(line)
                except Exception: continue
                C.append((a[1], a[2], a[5] or "", a[6] if a[6] is not None else -1, a[3] or "", a[4] or ""))
    return C

if __name__ == "__main__":
    out = sys.argv[1]
    with Pool(4) as P: res = P.map(L.one, FILES); cres = P.map(names, FILES)
    cols = ["t", "mint", "buy", "sol", "tok", "px", "mc", "user", "creator", "amm", "mayhem", "slot"]
    D = pd.concat([pd.DataFrame(T, columns=cols).assign(f=fn) for fn, T, C in res], ignore_index=True); n0 = len(D)
    D = D.sort_values("t", kind="stable").drop_duplicates(["mint", "user", "buy", "sol", "tok", "slot"], keep="first")
    C = pd.concat([pd.DataFrame(c, columns=["t", "mint", "creator", "slot", "sym", "name"]) for c in cres], ignore_index=True)
    C = C.sort_values("t").drop_duplicates("mint", keep="first")
    print("files", FILES); print("trades", n0, "-> dedup", len(D), "creates", len(C), "span", D.t.min(), D.t.max())
    D.reset_index(drop=True).to_pickle(out + "/trades.pkl"); C.reset_index(drop=True).to_pickle(out + "/creates.pkl")
