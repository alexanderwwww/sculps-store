# x30 judge (rules fixed before the test part was read): per entry, trades in signal order. Pick = the variant with the best TRAIN net SOL
# (ties: train win %); kept only if it beats the base on train net. 60/40: train = first 60% of the entry's trades, test = last 40%.
# Walk-forward: 4 chronological blocks, pick on blocks < k, test block k (k = 1..3), pooled. PASS = test n >= 30, win >= 60%, net > 0
# AND net without the best 3 > 0, on the 60/40 test AND on the pooled walk-forward.        cd <tape dir> && python3 .../x30/eval.py
import pickle, collections, datetime
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens"); SIZE = 0.8
R = pickle.load(open("x30.pkl", "rb")); VK = ["base"] + ["%d/%s/%g" % v for v in R["vars"]]
by = collections.defaultdict(list)
for r in R["rows"]:
    if r.get("blind"): continue
    res = R["res"].get((r["system"], r["mint"]), {})
    if not all(k in res for k in VK): continue
    by[r["system"]].append((r["signal_utc"], {k: res[k]["net"] for k in VK}, R["feat"].get((r["system"], r["mint"]))))
def st(nets):
    n = len(nets)
    if not n: return dict(n=0, win=0, net=0, wo3=0)
    p = sorted(x * SIZE for x in nets)
    return dict(n=n, win=100 * sum(x > 0 for x in nets) / n, net=sum(p), wo3=sum(p[:-3]) if n > 3 else float("nan"))
def fmt(s): return f"n{s['n']} {s['win']:.0f}% {s['net']:+.2f} ({s['wo3']:+.2f})"
def pick(T):
    sc = {k: (st([x[1][k] for x in T])["net"], st([x[1][k] for x in T])["win"]) for k in VK}
    best = max(VK[1:], key=lambda k: sc[k]); return best if sc[best][0] > sc["base"][0] else "base"
def ok(s): return s["n"] >= 30 and s["win"] >= 60 and s["net"] > 0 and s["wo3"] > 0
out = []
ORDER = ["smart_pb_dev_wf", "smart_pb_wf", "crowd_dip_safe", "crowd_dip", "final_stretch", "older_dip"]
for name in ORDER:
    T = sorted(by.get(name, []), key=lambda x: x[0]); n = len(T)
    if n < 10: out.append(f"{name}: only {n} trades"); continue
    c = int(0.6 * n); tr, te = T[:c], T[c:]
    k = pick(tr)
    cut = datetime.datetime.fromtimestamp(T[c][0], ATH).strftime("%d %b %H:%M")
    wf = []; wfb = []; picks = []
    q = [T[i * n // 4:(i + 1) * n // 4] for i in range(4)]
    for j in range(1, 4):
        kk = pick([x for b in q[:j] for x in b]); picks.append(kk)
        wf += [x[1][kk] for x in q[j]]; wfb += [x[1]["base"] for x in q[j]]
    s_te, s_teb, s_wf = st([x[1][k] for x in te]), st([x[1]["base"] for x in te]), st(wf)
    verdict = "PASS" if (k != "base" and ok(s_te) and ok(s_wf)) else "fail"
    out.append(f"{name} (n{n}, test from {cut} Athens) pick {k} | ALL base {fmt(st([x[1]['base'] for x in T]))} pick {fmt(st([x[1][k] for x in T]))}\n"
               f"   TRAIN base {fmt(st([x[1]['base'] for x in tr]))} pick {fmt(st([x[1][k] for x in tr]))}\n"
               f"   TEST  base {fmt(s_teb)} pick {fmt(s_te)}\n"
               f"   WF3 picks {picks} base {fmt(st(wfb))} early {fmt(s_wf)}  -> {verdict}")
    # diagnostic (not used to pick): buy share 30 s after entry vs base result, all trades
    bk = collections.defaultdict(list)
    for x in T:
        if not x[2]: continue
        bs, ss = x[2][30]; sh = bs / (bs + ss) if bs + ss >= 0.01 else None
        b = "none" if sh is None else ("<40" if sh < 0.4 else ("40-55" if sh < 0.55 else ">=55"))
        bk[b].append(x[1]["base"])
    out.append("   share30 (base): " + " | ".join(f"{b} {fmt(st(v))}" for b, v in sorted(bk.items())))
    # every variant on test, for the record
    best_te = sorted(VK[1:], key=lambda kk: -st([x[1][kk] for x in te])["net"])[:3]
    out.append("   (hindsight, not a pick) best on TEST: " + " | ".join(f"{kk} {fmt(st([x[1][kk] for x in te]))}" for kk in best_te))
print("\n".join(out))
