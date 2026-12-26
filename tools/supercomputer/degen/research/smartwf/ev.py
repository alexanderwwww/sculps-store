import pickle, json, datetime, collections, numpy as np
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens")
R = pickle.load(open("replay.pkl", "rb")); rows = [r for r in R["rows"] if not r.get("blind")]; CUT = R["cuts"]
def S(rs, lab=""):
    n = len(rs)
    if not n: return f"{lab} n0"
    p = sorted(r["pnl_sol"] for r in rs); w = sum(r["net"] > 0 for r in rs)
    return f"{lab} n{n} win {100*w/n:.0f}% net {sum(p):+.2f} SOL mean {100*np.mean([r['net'] for r in rs]):+.1f}% wo-best3 {sum(p[:-3]) if n>3 else float('nan'):+.2f}"
by = collections.defaultdict(list)
for r in rows: by[r["system"]].append(r)
a = {(r["mint"]): (r["net"], r["signal_utc"]) for r in by["smart_pb_dev"]}; b = {(r["mint"]): (r["net"], r["signal_utc"]) for r in by["cp_orig"]}
print("cp_orig == smart_pb_dev:", a == b)
# live check
L = [json.loads(l) for l in open("/home/user/sculps-store/.claude/skills/trading-why/tourney2-journal.jsonl")]
L = {r["mint"]: r for r in L if r["system"] == "smart_pb_dev" and r.get("size_sol") == 0.8 and r.get("signal_utc", 0) >= 1795643670 and not r.get("blind")}
m = [(k, L[k]["net"], a[k][0]) for k in L if k in a]
print("live rows", len(L), "found in replay", len(m), "median |net diff|", np.median([abs(x - y) for _, x, y in m]) if m else None, "same sign", sum((x > 0) == (y > 0) for _, x, y in m))
print("live 19 as journaled:", S(list(L.values())))
ORIG = CUT["orig"]
sp = by["smart_pb_dev"]
print(S([r for r in sp if r["signal_utc"] < ORIG], "FROZEN in-list-build (before 25 Nov 11:39:39)"))
aft = [r for r in sp if r["signal_utc"] >= ORIG]
print(S(aft, "FROZEN AFTER list"))
def day(r): return datetime.datetime.fromtimestamp(r["signal_utc"], ATH).strftime("%d %b")
def hr(r): return datetime.datetime.fromtimestamp(r["signal_utc"], ATH).hour
for d in sorted({day(r) for r in sp}): print("  day", S([r for r in sp if day(r) == d], d), "(in-sample)" if d == "24 Nov" else "")
print("  AFTER by day:"); [print("   ", S([r for r in aft if day(r) == d], d)) for d in sorted({day(r) for r in aft})]
print("  AFTER by Athens hour block:")
for h0 in range(0, 24, 4): print("   ", S([r for r in aft if h0 <= hr(r) < h0 + 4], f"{h0:02d}-{h0+4:02d}"))
# 4-hour after windows
ks = ["orig", "c1600", "c2000", "d26", "c0400"]; ends = [CUT[k] for k in ks[1:]] + [2e9]
print("  FROZEN after, by window:"); [print("   ", S([r for r in sp if CUT[k] <= r["signal_utc"] < e], k)) for k, e in zip(ks, ends)]
# walk-forward
print("WALK-FORWARD (list rebuilt from copies finished before each cut, tested on the next window):")
WF = []
for k, e in zip(["d25"] + ks, [CUT["orig"]] + ends):
    rs = [r for r in by[f"wf_{k}"] if CUT[k] <= r["signal_utc"] < e]; WF += [r for r in rs if CUT[k] >= CUT["orig"]] if False else rs
    print("   ", S(rs, f"list@{k} -> next window"))
print(S(WF, "WF pooled (25 Nov 00:00 on)"))
print(S([r for r in WF if r["signal_utc"] >= ORIG], "WF pooled after 25 Nov 11:39"))
print("DAILY WF:", S([r for r in by["wf_d25"] if CUT["d25"] <= r["signal_utc"] < CUT["d26"]], "list@24Nov->25Nov"), "|", S([r for r in by["wf_d26"] if r["signal_utc"] >= CUT["d26"]], "list@25Nov->26Nov"))
print("list decay (each list on everything after its cut):"); [print("   ", S([r for r in by[f"wf_{k}"] if r["signal_utc"] >= CUT[k]], k)) for k in ["d25"] + ks]
pickle.dump({"WF": WF, "aft": aft}, open("ev.pkl", "wb"))
