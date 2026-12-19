import pickle, statistics as S, collections
from grid import *
out = pickle.load(open("train.pkl", "rb"))
ok = sorted([o for o in out if o["all"]["n"] >= 30], key=lambda o: -o["all"]["avg"])
for o in ok[:5]:
    R = run(o["e"], o["q"], o["ex"], TEST)
    print(o["e"], o["q"], o["ex"], "TRAIN", o["all"], "| TEST gmgn", summ(R), "jup", summ(R, "nj"), "gross", summ(R, "gross")["avg"])
# per depth floor: best train cell and median
for q in (50, 100, 200, 500):
    c = [o for o in ok if o["q"] == q]
    print("q>=", q, "cells", len(c), "best gmgn", c[0]["all"]["avg"], "median gmgn", round(S.median(x["all"]["avg"] for x in c), 4), "median gross", round(S.median(x["gross"]["avg"] for x in c), 4), "median jup", round(S.median(x["jup"]["avg"] for x in c), 4))
# exits: why_out mix of best cell on train
R = run(ok[0]["e"], ok[0]["q"], ok[0]["ex"], TRAIN); print(collections.Counter(r["why"].split(" ")[0] for r in R), "median loss of sl exits", S.median([r["gross"] for r in R if r["why"].startswith("sl")] or [0]))
