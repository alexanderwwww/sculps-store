# crowd_dip_safe study 25 Nov (research/cds): turn the merged, de-duplicated recordings (research/proven/load.py -> trades.pkl,
# creates.pkl, 3.31M trades) back into ONE recorder-format stream so the REAL tourney.py can replay every recorded hour once.
# X (pool not quoted in SOL) and M (migrated) lines are taken from the raw recordings. prog is not in the merge (-1; unused by crowd_dip).
#   python3 stream.py PKL_DIR OUT.jsonl
import gzip, json, os, sys, glob, subprocess
import pandas as pd
PK, OUT = sys.argv[1], sys.argv[2]
REC = "/home/user/degen-rec"
D = pd.read_pickle(PK + "/trades.pkl"); C = pd.read_pickle(PK + "/creates.pkl")
for k in ("user", "creator"): D[k] = D[k].fillna("")
C["creator"] = C["creator"].fillna("")
ev = []
for r in C.itertuples(index=False): ev.append((r.t, 0, ["C", r.t, r.mint, None, None, r.creator or None, int(r.slot) if r.slot >= 0 else None]))
xs = {}
for p in glob.glob(REC + "/*.jsonl.gz") + [REC + "/tourney2-feed.jsonl"]:
    cmd = ["zgrep", "-a", "-E", '^\\["(X|M)"', p] if p.endswith(".gz") else ["grep", "-a", "-E", '^\\["(X|M)"', p]
    for l in subprocess.run(cmd, capture_output=True, text=True).stdout.splitlines():
        try: a = json.loads(l)
        except ValueError: continue
        k = (a[0], a[2])
        if k not in xs or a[1] < xs[k][1]: xs[k] = a
for a in xs.values(): ev.append((a[1], 1, a))
ev.sort(key=lambda x: (x[0], x[1]))
cols = ["t", "mint", "buy", "sol", "tok", "px", "mc", "user", "creator", "amm", "mayhem", "slot"]
T = D[cols].values.tolist()
with open(OUT, "w") as f:
    i = 0
    for t, mint, buy, sol, tok, px, mc, user, cr, amm, may, slot in T:
        while i < len(ev) and ev[i][0] <= t: f.write(json.dumps(ev[i][2]) + "\n"); i += 1
        f.write(json.dumps(["T", t, mint, int(buy), sol, tok, px, mc, user, cr or "", int(amm), -1, int(may), int(slot)]) + "\n")
    for e in ev[i:]: f.write(json.dumps(e[2]) + "\n")
print("trades", len(T), "creates", len(C), "X/M", len(xs))
