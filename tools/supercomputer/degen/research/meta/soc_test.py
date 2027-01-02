# (b) socials and (c) attention velocity, 25 Nov 2026. Entry = the first 5 s step (coin 60 s - 2 h old, non-mayhem) where unique buyers in
# the last 60 s >= U and >= g x the minute before, cap >= MC SOL, and the coin has ALREADY traded >= 30 SOL in >= 50 trades (so the
# socials fetch set, every coin that ever reached that, has no look-ahead). Split by what the launch metadata says (twitter profile /
# tweet link / telegram / website) and by meta membership (meta.py events W 60 min, K 4). Fills proven/sim.py, TRAIN first 60% of trades.
#   python3 -I soc_test.py DATA_DIR SOC.json OUT.json
import sys, json, itertools, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen/research/meta")
sys.argv, ARGS = sys.argv[:2] + ["x"], sys.argv
import meta as M
SOC = json.load(open(ARGS[2]))
def kind(s):
    if not s or not s.get("ok"): return None
    tw = (s.get("twitter") or "").strip(); tg = (s.get("telegram") or "").strip(); web = (s.get("website") or "").strip()
    st = "/status/" in tw; comm = "/communities/" in tw or "/i/" in tw
    return dict(any=bool(tw or tg or web), none=not (tw or tg or web), tw_prof=bool(tw) and not st and not comm, tw_status=st, tw_comm=comm,
                tg=bool(tg), web=bool(web), two=sum(map(bool, (tw, tg, web))) >= 2)
EV = M.events(3600, 4)
hotw = {}
for t, w in EV: hotw.setdefault(w, []).append(t)
WORDS = dict(zip(M.N.mint, M.N.w))
def in_meta(m, t): return any(any(0 <= t - te <= 3600 for te in hotw.get(w, [])) for w in WORDS.get(m, ()))
VAR = list(itertools.product([10, 20, 30], [1.5, 2.0], [60, 150]))
sig = {v: [] for v in VAR}
for m in SOC:
    if m not in M.G: continue
    tt, px, mc, buy, sol, user = M.G[m]; b0 = M.born[m]; cs = np.cumsum(sol); left = set(VAR)
    for t in np.arange(b0 + 60, min(tt[-1], b0 + 7200), 5.0):
        i = np.searchsorted(tt, t, "right")
        if i < 50 or cs[i - 1] < 30 or t - tt[i - 1] > 60: continue
        a1 = np.searchsorted(tt, t - 60); a2 = np.searchsorted(tt, t - 120)
        ub = len(set(user[a1:i][buy[a1:i]])); ubp = len(set(user[a2:a1][buy[a2:a1]]))
        for v in list(left):
            U, g, MC = v
            if ub >= U and ub >= g * max(ubp, 1) and mc[i - 1] >= MC: sig[v].append((t, m)); left.discard(v)
        if not left: break
print({v: len(s) for v, s in sig.items()}, flush=True)
FIL = ["all", "any", "none", "tw_prof", "tw_status", "tw_comm", "tg", "web", "two", "meta", "meta_any", "nometa_none"]
def keep(f, m, t):
    k = kind(SOC.get(m))
    if f == "all": return True
    if f == "meta": return in_meta(m, t)
    if k is None: return False
    if f == "meta_any": return k["any"] and in_meta(m, t)
    if f == "nometa_none": return k["none"] and not in_meta(m, t)
    return k[f]
rows = []
for v, S in sig.items():
    for e in M.EX:
        R = {(t, m): r for t, m in S for r in [M.sim.trade(M.Cs, m, t, e)] if r}
        for f in FIL:
            Rf = [r for (t, m), r in R.items() if keep(f, m, t)]
            tr = [r for r in Rf if r["t_sig"] < M.SPLIT]; te = [r for r in Rf if r["t_sig"] >= M.SPLIT]
            rows.append(dict(W=0, K=0, mode="vel_" + f, rank=0, MC=v[2], U=v[0], g=v[1], ex=M.ex_name(e), train=M.st(tr), test=M.st(te)))
json.dump(rows, open(ARGS[3], "w")); print("rows", len(rows))
