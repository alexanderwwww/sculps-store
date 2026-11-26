# merged, de-duplicated tape of EVERY recording (proven/load.py cleaning) -> tape.npz + creates.pkl + xm.json
import sys, os, glob, json, subprocess, pickle
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen/research/proven")
from multiprocessing import Pool
import numpy as np, pandas as pd
import load as PL
REC = PL.REC
FILES = ["rec1.jsonl.gz", "rec2-outside.jsonl.gz", "tourney-feed.jsonl.gz", "tourney-safety.jsonl.gz"] + \
        sorted(os.path.basename(p) for p in glob.glob(REC + "/rec-11*.jsonl.gz")) + \
        sorted(os.path.basename(p) for p in glob.glob(REC + "/tourney2-feed-*.jsonl.gz")) + ["tourney2-feed.jsonl"]
if __name__ == "__main__":
    out = sys.argv[1]
    with Pool(3) as P: res = P.map(PL.one, FILES)
    cols = ["t", "mint", "buy", "sol", "tok", "px", "mc", "user", "creator", "amm", "mayhem", "slot"]
    span = {}
    for fn, T, Cc in res:
        if T: span[fn] = (min(x[0] for x in T), max(x[0] for x in T), len(T), len(Cc))
        print(fn, span.get(fn), flush=True)
    D = pd.concat([pd.DataFrame(T, columns=cols) for fn, T, C in res], ignore_index=True)
    C = pd.concat([pd.DataFrame(Cc, columns=["t", "mint", "creator", "slot"]) for fn, T, Cc in res], ignore_index=True)
    del res
    C = C.sort_values("t").drop_duplicates("mint", keep="first").reset_index(drop=True)
    n0 = len(D)
    D = D.sort_values("t", kind="stable").drop_duplicates(["mint", "user", "buy", "sol", "tok", "slot"], keep="first").reset_index(drop=True)
    print("trades", n0, "-> dedup", len(D), "creates", len(C), flush=True)
    xs = {}
    for fn in FILES:
        p = os.path.join(REC, fn)
        cmd = ["zgrep", "-a", "-E", '^\\["(X|M)"', p] if p.endswith(".gz") else ["grep", "-a", "-E", '^\\["(X|M)"', p]
        for l in subprocess.run(cmd, capture_output=True, text=True).stdout.splitlines():
            try: a = json.loads(l)
            except ValueError: continue
            k = (a[0], a[2])
            if k not in xs or a[1] < xs[k][1]: xs[k] = a
    D.to_pickle(out + "/trades.pkl.gz", compression="gzip"); C.to_pickle(out + "/creates.pkl")
    json.dump({"xm": list(xs.values()), "span": span}, open(out + "/xm.json", "w"))
    print("saved", D.t.min(), D.t.max())
