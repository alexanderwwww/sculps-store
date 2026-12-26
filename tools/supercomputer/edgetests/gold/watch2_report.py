import sys, json, os, datetime as dt, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gold_two_v2 as G, gold_watch2 as W
# DATA = folder of Dukascopy XAUUSD 1-min .npy days, OUT = folder for the results
a = G.load(os.environ.get("DATA", "duka1m")); C = G.thirty(a)
P = {"last6": (dt.date(2026, 6, 12), dt.date(2026, 12, 11)), "prev6": (dt.date(2025, 12, 12), dt.date(2026, 6, 11))}
def summ(R):
    L = [x for r in R for x in r["legs"]]
    if not L: return dict(legs=0)
    u = [x["usd"] for x in L]; days = {}
    for x in L: k = G.tday(x["t_out"]); days[k] = days.get(k, 0.0) + x["usd"]
    eq = pk = dd = 0.0
    for k in sorted(days): eq += days[k]; pk = max(pk, eq); dd = min(dd, eq - pk)
    return dict(legs=len(L), win=round(sum(v > 0 for v in u) / len(u), 3), total=round(sum(u)), worst_leg=round(min(u)), worst_day=round(min(days.values())), worst_stretch=round(dd))
def job(k):
    per, di, tm, act, dl = k
    R = W.run_watch2(a, *P[per], action=act, direction=di, tmode=tm, t1_delay=dl, C=C)
    return k, summ(R), R
if __name__ == "__main__":
    OUT = os.environ.get("OUT", "."); old = json.load(open(os.path.join(OUT, "watch_results.json")))
    for per in P:                                     # regression: the new function must equal the validated one
        for di in ("reverse_ny", "follow_close"):
            for act in ("close", "reverse"):
                R = W.run_watch2(a, *P[per], action=act, direction=di, tmode="pivot", t1_delay=0, C=C)
                assert R == old[f"{per} | {di} | {act} | trade 1 +0 min"]["records"], ("MISMATCH", per, di, act)
    print("regression ok: new code = validated code on all 8 old runs", flush=True)
    keys = [(p, di, tm, act, dl) for p in P for di in ("reverse_ny", "follow_close", "follow_session") for tm in ("pivot", "next", "ride")
            for act in ("close", "reverse") for dl in (0, 5)]
    with mp.get_context("fork").Pool(min(8, os.cpu_count() or 2)) as pool: res = pool.map(job, keys)
    out = {}
    for k, s, R in res:
        out[" | ".join(map(str, k))] = {"summary": s, "records": R}; print(" | ".join(map(str, k)), json.dumps(s))
    json.dump(out, open(os.path.join(OUT, "watch2_results.json"), "w"))
    for k in out:
        if k.endswith("| 0"):
            r = [r for r in out[k]["records"] if r["day"] == "2026-09-28"]
            if k.startswith("last6"): print("28 Sep", k, [(x["trade"], x["side"], x["e"], x["x"], x["how"], x["usd"]) for x in r[0]["legs"]] if r else "no trade")
