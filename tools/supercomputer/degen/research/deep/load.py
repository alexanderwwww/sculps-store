# Deep-pool study 25 Nov (scalp SKILL "Deep pools"). Run in a scratch dir, in order: load.py -> depth.py -> feat.py -> bad.py -> grid.py (train) -> test.py (held-out).
# per file: {mint: [(t, buy, sol, tok, px, user, slot)]} of SOL-quoted PumpSwap (amm) prints, non-mayhem; sol_usd median
import sys, pickle, collections, statistics, rd
R = "/home/user/degen-rec/"
FILES = ["rec1.jsonl.gz", "rec2-outside.jsonl.gz", "rec-1125-0838.jsonl.gz", "rec-1125-1118.jsonl.gz", "rec-1125-1149.jsonl.gz", "rec-1125-1158.jsonl.gz",
         "rec-1125-1236.jsonl.gz", "rec-1125-1359.jsonl.gz", "rec-1125-1458.jsonl.gz", "rec-1125-1521.jsonl.gz", "rec-1125-1559.jsonl.gz", "rec-1125-1940.jsonl.gz", "rec-1125-2011.jsonl.gz"]
def one(fn):
    D = collections.defaultdict(list); may = set(); U = []; t0 = t1 = None
    for a in rd.lines(R + fn):
        if a[0] == "S": U.append(a[2])
        if a[0] != "T": continue
        t0 = t0 or a[1]; t1 = a[1]
        if a[12]: may.add(a[2])
        if a[10] != 1 or a[6] <= 0: continue
        D[a[2]].append((a[1], a[3], a[4], a[5], a[6], a[8], a[13] or 0))
    for m in may: D.pop(m, None)
    for m in D: D[m].sort(key=lambda r: (r[0], r[6]))
    return {"file": fn, "amm": dict(D), "usd": statistics.median(U) if U else 70.0, "t0": t0, "t1": t1}
if __name__ == "__main__":
    import concurrent.futures as cf
    with cf.ProcessPoolExecutor(6) as ex: out = list(ex.map(one, FILES))
    pickle.dump(out, open("amm.pkl", "wb"))
    for o in out: print(o["file"], len(o["amm"]), sum(map(len, o["amm"].values())), round(o["usd"], 1), round((o["t1"] - o["t0"]) / 3600, 2))
