#!/usr/bin/env python3
"""Rule sweep (Alex 25 Nov 06:40: "your rules are not perfect, test what rules work and then make assumptions").
Runs engine.py --replay on a recording once per variant of the tested dip rule, at the measured live numbers (8 s in, 8 s out,
7% round trip), 3 at a time. A variant only counts if both halves are positive; the best are then re-run on a second recording.
  python3 degen/sweep.py REC [REC2]   -> reports/sweep-<name>.json"""
import itertools, json, os, subprocess, sys, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__)); S = json.load(open(os.path.join(HERE, "settings.json")))
BASE = {"entry_latency_s": 8, "exit_latency_s": 8, "cost_round_trip": 0.07, "pick": 0.1, "max_concurrent": 5, "daily_loss_sol": 99}
GRID = {"td_depth_min": [0.10, 0.15, 0.20], "td_depth_max": [0.30, 0.45], "td_vol60": [2, 8], "tp": [0.15, 0.30], "sl": [-0.08, -0.15]}
def variant(v):
    e = dict(S["entry"]); x = dict(S["exit"])
    for k in ("td_depth_min", "td_depth_max", "td_vol60"): e[k] = v[k]
    x["tp"], x["sl"] = v["tp"], v["sl"]
    return {**BASE, "entry": e, "exit": x}
def run(rec, v, tag):
    d = f"/tmp/sweep/{tag}"; os.makedirs(d, exist_ok=True)
    subprocess.run([sys.executable, os.path.join(HERE, "engine.py"), "--replay", rec, "--journal", d + "/j.jsonl", "--report", d + "/r.json",
                    "--override", json.dumps(variant(v))], env={**os.environ, "DEGEN_TMP": d}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600)
    R = json.load(open(d + "/r.json"))
    return {"v": v, "n": R["all"].get("trades", 0), "avg": R["all"].get("avg_net"), "win": R["all"].get("win_rate"),
            "h1": R["first_half"].get("avg_net"), "h2": R["second_half"].get("avg_net"), "sol": R["all"].get("sum_sol_at_size")}
def sweep(rec, vs, name):
    with cf.ThreadPoolExecutor(3) as ex: out = list(ex.map(lambda iv: run(rec, iv[1], f"{name}-{iv[0]}"), enumerate(vs)))
    out.sort(key=lambda r: -(r["avg"] or -9)); json.dump(out, open(os.path.join(HERE, "reports", f"sweep-{name}.json"), "w"), indent=1); return out
if __name__ == "__main__":
    vs = [dict(zip(GRID, c)) for c in itertools.product(*GRID.values())]
    A = sweep(sys.argv[1], vs, "train")
    for r in A[:8]: print("train", r, flush=True)
    good = [r["v"] for r in A if r["n"] >= 8 and (r["h1"] or -1) > 0 and (r["h2"] or -1) > 0][:6] or [r["v"] for r in A[:4]]
    if len(sys.argv) > 2:
        for r in sweep(sys.argv[2], good, "test"): print("test", r, flush=True)
