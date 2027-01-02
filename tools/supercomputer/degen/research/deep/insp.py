import pickle
from grid import *
out = pickle.load(open("train.pkl", "rb"))
good = [o for o in out if o["all"]["n"] >= 30 and o["all"]["avg"] > 0 and (o["h24"].get("avg") or -1) > 0 and (o["h25"].get("avg") or -1) > 0 and (o["all"]["wo3"] or -1) > 0]
print("robust train cells:", len(good))
for o in sorted(good, key=lambda o: -o["all"]["wo3"])[:20]: print(o["e"], o["q"], o["ex"], o["all"], o["h24"]["avg"], o["h25"]["avg"], "jup", o["jup"]["avg"])
R = run(("mom", 0.05, 10), 500, EXITS[0], TRAIN)
for r in sorted(R, key=lambda r: -r["gross"])[:5]: print(r)
# wo3 distribution
import statistics as S
ok = [o for o in out if o["all"]["n"] >= 30]
print("median cell avg", S.median(o["all"]["avg"] for o in ok), "median wo3", S.median(o["all"]["wo3"] for o in ok), "cells wo3>0:", sum(o["all"]["wo3"] > 0 for o in ok))
