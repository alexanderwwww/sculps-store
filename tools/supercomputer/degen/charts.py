import json, sys, collections, datetime as dt
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
S = sys.argv[1]; J = [json.loads(l) for l in open("/tmp/sweep/fix-rug_gate+cool10m/j.jsonl") if '"trade"' in l]
J = [r for r in J if r.get("event") == "trade"]
J.sort(key=lambda r: r["net"]); pick = J[:4] + J[-4:]
def ts(a): return dt.datetime.strptime(a, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone(dt.timedelta(hours=2))).timestamp()
want = {r["mint"]: r for r in pick}; tr = collections.defaultdict(list)
for l in open(S + "/tf.jsonl"):
    if not l.startswith('["T"'): continue
    x = json.loads(l)
    if x[2] in want: tr[x[2]].append((x[1], x[3], x[4], x[6]))
fig, ax = plt.subplots(2, 4, figsize=(20, 9))
for a, r in zip(ax.flat, pick):
    t0, t1 = ts(r["entry_at"]), ts(r["at"]); T = [z for z in tr[r["mint"]] if t0 - 300 <= z[0] <= t1 + 180]
    if not T: a.set_title("no data"); continue
    k = collections.OrderedDict()
    for t, b, sol, px in T:
        i = int(t // 15) * 15; c = k.setdefault(i, [px, px, px, px, 0, 0]); c[1] = max(c[1], px); c[2] = min(c[2], px); c[3] = px; c[4 if b else 5] += sol
    for i, (o, h, l_, c, bv, sv) in k.items():
        x = (i - t0) / 60; col = "#2a2" if c >= o else "#d22"
        a.vlines(x, l_, h, color=col, lw=1); a.vlines(x, min(o, c), max(o, c), color=col, lw=4)
    a.axvline(0, color="b", ls="--"); a.axvline((t1 - t0) / 60, color="k", ls="--")
    a.axhline(r["entry_px"], color="b", lw=0.6); a.axhline(r["exit_px"], color="k", lw=0.6)
    a.set_title(f"{r['mint'][:6]} net {r['net']:+.0%} out: {r['out']}", fontsize=9); a.set_xlabel("min from entry")
plt.tight_layout(); plt.savefig(S + "/charts.png", dpi=70)
