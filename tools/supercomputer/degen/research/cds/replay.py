# crowd_dip_safe study 25 Nov, step 2: the merged stream (stream.py) through the REAL tourney.py once (0.5 SOL, 6%, 9 s, --dumpgate,
# only crowd_dip + crowd_dip_safe), never touching the live journal/status (temp dir). Saves:
#   rows   = the real Trade results of crowd_dip and crowd_dip_safe (blind ones flagged)
#   cands  = every moment (age >= 60 s, the same loop the systems run in) a LOOSE crowd dip holds: not mayhem, cap >= 50 SOL,
#            5-20..70% under the 5-min high, 5-min vol >= 0.3x cap, +3 holders in 60 s, with its features
#   series = per coin (t, px, slip) after every print, and its end (t, px, why, held) -> sim.py re-plays any variant's exits
#   python3 replay.py STREAM.jsonl OUT.pkl
import json, os, pickle, sys, tempfile, time, collections
STREAM, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import stream as ST
TMP = tempfile.mkdtemp(prefix="cds-")
first = None
with open(STREAM) as f:
    for l in f:
        a = json.loads(l)
        if a[0] in ("T", "C"): first = a[1]; break
sys.argv = [sys.argv[0], "--journal", os.path.join(TMP, "j"), "--status-file", os.path.join(TMP, "s"), "--coins", "10000000", "--start", str(first - 1),
            "--size", "0.5", "--cost", "0.06", "--only", "crowd_dip,crowd_dip_safe,cdcap", "--dumpgate"]
import tourney as TY
pin = "/home/user/sculps-store/.claude/skills/trading-why/tourney2-journal.jsonl.lists-1795603586.json"
import shutil; shutil.copy(pin, f"{TY.JOURNAL}.lists-{int(TY.START)}.json")
CANDS = []; SER = collections.defaultdict(list); ENDS = {}
@TY.system("cdcap", "capture only")
def cdcap(c, t, U, bar):
    if c.mayhem: return None
    mc = c.px * ST.supply(c.mayhem)
    if mc < 50: return None
    hi = c.hi(t, 300); dd = c.px / hi - 1
    if not -0.70 <= dd <= -0.10: return None
    w = c.w(t, 300); g = c.holders - c.holders_at(t - 60)
    if w["vol"] < 0.3 * mc or g < 3: return None
    CANDS.append({"mint": c.mint, "t": t, "age": t - c.born, "mc": mc, "dd": dd, "vr": w["vol"] / mc, "g": g, "buyers": w["buyers"],
                  "sr": w["sell_sol"] / w["vol"] if w["vol"] else .5, "holders": c.holders, "amm": int(c.grad_t is not None),
                  "dev_out": int(c.dev_bought > 0 and c.bal.get(c.creator, 0.0) <= 1), "dev_prev": c.dev_prev, "runup": c.px / c.base if c.base else 1})
    return None
o_tr = TY.Coin.on_trade
def on_trade(s, t, buy, sol, px, user):
    r = o_tr(s, t, buy, sol, px, user)
    if px > 0: SER[s.mint].append((t, px, s.slip()))
    return r
TY.Coin.on_trade = on_trade
o_end = TY.Tourney.end
def end(s, c, t, why):
    ENDS[c.mint] = (t, c.px or 0, why, c.hold is not None); return o_end(s, c, t, why)
TY.Tourney.end = end
X = TY.Tourney(); last = 0; prev = None; n = 0; t0 = time.time()
with open(STREAM) as f:
    for l in f:
        a = json.loads(l); t = a[1]
        if prev is not None and t - prev > TY.OUTAGE_S: X.outage(prev, t - prev)
        prev = t if prev is None else max(prev, t)
        if a[0] == "M": X.on("migrated", {"t": t, "mint": a[2]})
        elif a[0] == "X": X.on("bad", {"t": t, "mint": a[2]})
        else:
            u = ST.unpack(a)
            if u: X.on(*u)
        X.t = max(X.t, t)
        if X.t - last > 30: last = X.t; X.sweep(X.t)
        n += 1
        if n % 500000 == 0: print(n, time.strftime("%d %H:%M", time.gmtime(t)), len(X.coins), len(CANDS), f"{time.time() - t0:.0f}s", flush=True)
X.sweep(X.t + 4 * 3600)
rows = [json.loads(l) for l in open(TY.JOURNAL)]
keep = {c["mint"] for c in CANDS}
pickle.dump({"rows": rows, "cands": CANDS, "series": {m: SER[m] for m in keep}, "ends": ENDS, "outages": X.outages,
             "born": {m: c.born for m, c in X.coins.items()}, "mayhem": {m: c.mayhem for m, c in X.coins.items()}}, open(OUT, "wb"))
print("done", len(X.coins), "coins", collections.Counter((r["system"], bool(r.get("blind"))) for r in rows), "cands", len(CANDS), "outages", len(X.outages))
shutil.rmtree(TMP, ignore_errors=True)
