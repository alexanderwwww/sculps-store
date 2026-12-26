# Smart-wallet study: score every variant (+ filters) on fold 1 (selection) and fold 2 (confirmation).
#   python3 sw_eval.py DIR
import sys, os, pickle, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]
if os.path.exists(f"{D}/rows.pkl"): out = pickle.load(open(f"{D}/rows.pkl", "rb"))
else:  # disk was near full on 25 Nov: run the grid in memory instead of writing a 0.5 GB pickle
    sys.argv = [sys.argv[0], "grid", D]; import sw_run; out = sw_run.grid(save=False)
COLS = ["list", "smin", "k", "win", "age", "entry", "tp", "sl", "hold", "wx", "mint", "te", "g", "capped", "mc", "b60", "top10", "dd5", "may"]
F = []
for (fold, f), (R, t0, t1) in out.items():
    df = pd.DataFrame(R, columns=COLS); df["fold"] = fold; df["file"] = f"{fold}{f}"; df["half"] = np.where(df.te < (t0 + t1) / 2, 1, 2)
    if (fold, f) == ("f2", "r3"): df["file"] = np.where(df.half == 1, "f2r3a", "f2r3b")  # r3 halves: a = selection, b = same time as fold 3
    F.append(df)
df = pd.concat(F, ignore_index=True)
df["n6"] = df.g - 0.06; df["n3"] = df.g - 0.03; df["p6"] = (df.n6 > 0).astype(float); df["p3"] = (df.n3 > 0).astype(float)
FILT = {
    "none": lambda x: np.ones(len(x), bool),
    "mc<60": lambda x: x.mc < 60, "mc60-200": lambda x: (x.mc >= 60) & (x.mc < 200), "mc>=200": lambda x: x.mc >= 200, "mc>=60": lambda x: x.mc >= 60,
    "top10<.25": lambda x: x.top10 < 0.25, "top10<.35": lambda x: x.top10 < 0.35, "top10>=.35": lambda x: x.top10 >= 0.35,
    "b60>=20": lambda x: x.b60 >= 20, "b60>=30": lambda x: x.b60 >= 30, "nomayhem": lambda x: x.may == 0, "mayhem": lambda x: x.may == 1,
    "dd5<=-.1": lambda x: x.dd5 <= -0.10, "dd5>-.1": lambda x: x.dd5 > -0.10,
}
KEY = ["list", "smin", "k", "win", "age", "entry", "tp", "sl", "hold", "wx"]
res = []
for fn, fl in FILT.items():
    x = df[fl(df)]
    g = x.groupby(KEY + ["fold", "file"]).agg(n=("n6", "size"), w6=("p6", "mean"), m6=("n6", "mean"), m3=("n3", "mean"),
                                               w3=("p3", "mean"), cap=("capped", "sum"), med=("n6", "median"))
    h = x.groupby(KEY + ["fold", "file", "half"])["n6"].mean().unstack("half")
    g["h1"] = h.get(1); g["h2"] = h.get(2)
    g = g.reset_index(); g["filt"] = fn; res.append(g)
R = pd.concat(res, ignore_index=True)
R.to_pickle(f"{D}/eval.pkl")
print("rows", len(R))
