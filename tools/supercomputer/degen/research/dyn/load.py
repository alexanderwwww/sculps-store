# Dynamic-exit study (26 Nov 2026), step 1: the merged tape, as research/proven/load.py (same cleaning, same de-duplication) plus
# every newer recording (rec-1125-2330, tourney2-feed-1125-2154, tourney2-feed.jsonl as it stands), then packed per coin into flat
# numpy arrays (sorted by mint, t) with wallet ids as ints, so the exit simulator can read prints, buyers, sellers and token
# amounts without pandas.      python3 load.py OUT_DIR
import sys, os, glob, json
from multiprocessing import Pool
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "proven"))
import load as PL
REC = PL.REC
FILES = ["rec1.jsonl.gz", "rec2-outside.jsonl.gz", "tourney-feed.jsonl.gz", "tourney-safety.jsonl.gz"] + \
        sorted(os.path.basename(p) for p in glob.glob(REC + "/rec-1125-*.jsonl.gz")) + \
        sorted(os.path.basename(p) for p in glob.glob(REC + "/tourney2-feed-*.jsonl.gz")) + ["tourney2-feed.jsonl"]

if __name__ == "__main__":
    out = sys.argv[1]
    with Pool(4) as P: res = P.map(PL.one, FILES)
    cols = ["t", "mint", "buy", "sol", "tok", "px", "mc", "user", "creator", "amm", "mayhem", "slot"]
    D = pd.concat([pd.DataFrame(T, columns=cols) for fn, T, C in res], ignore_index=True)
    for fn, T, Cc in res: print(fn, len(T), "trades", len(Cc), "creates", flush=True)
    C = pd.concat([pd.DataFrame(Cc, columns=["t", "mint", "creator", "slot"]) for fn, T, Cc in res], ignore_index=True)
    C = C.sort_values("t").drop_duplicates("mint", keep="first").reset_index(drop=True)
    C.to_pickle(out + "/creates.pkl")
    del res
    n0 = len(D)
    D = D.sort_values("t", kind="stable").drop_duplicates(["mint", "user", "buy", "sol", "tok", "slot"], keep="first")
    print("trades", n0, "-> dedup", len(D), flush=True)
    D = D.sort_values(["mint", "t"], kind="stable").reset_index(drop=True)
    uc, ui = np.unique(D.user.fillna("").values.astype(str), return_inverse=True)
    mc_, mi = np.unique(D.mint.values.astype(str), return_inverse=True)
    st = np.r_[0, np.flatnonzero(mi[1:] != mi[:-1]) + 1]
    np.savez(out + "/tape.npz", t=D.t.values.astype(np.float64), mi=mi.astype(np.int32), buy=D.buy.values.astype(np.int8),
             sol=D.sol.values.astype(np.float64), tok=D.tok.values.astype(np.float64), px=D.px.values.astype(np.float64),
             mc=D.mc.values.astype(np.float64), user=ui.astype(np.int32), amm=D.amm.values.astype(np.int8), mayhem=D.mayhem.values.astype(np.int8),
             start=st.astype(np.int64), mints=mc_, users=uc)
    print("saved", len(D), "coins", len(mc_), "users", len(uc), "t", D.t.min(), D.t.max(), flush=True)
