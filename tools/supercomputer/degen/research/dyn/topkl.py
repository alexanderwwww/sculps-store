# tape.npz -> trades.pkl / creates.pkl in the proven/ format, so research/brain/build.py runs unchanged on the newer tape.
import sys, numpy as np, pandas as pd, shutil
D, OUT = sys.argv[1], sys.argv[2]
Z = np.load(D + "/tape.npz", allow_pickle=True); C = pd.read_pickle(D + "/creates.pkl")
mint = Z["mints"][Z["mi"]]; cre = C.set_index("mint").creator.to_dict()
df = pd.DataFrame({"t": Z["t"], "mint": mint, "buy": Z["buy"], "sol": Z["sol"], "tok": Z["tok"], "px": Z["px"], "mc": Z["mc"], "user": Z["users"][Z["user"]],
                   "creator": [cre.get(m, "") or "" for m in mint], "amm": Z["amm"], "mayhem": Z["mayhem"]})
df.sort_values("t", kind="stable").reset_index(drop=True).to_pickle(OUT + "/trades.pkl"); shutil.copy(D + "/creates.pkl", OUT + "/creates.pkl")
print(len(df))
