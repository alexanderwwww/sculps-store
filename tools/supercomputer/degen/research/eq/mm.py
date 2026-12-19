# MUSCLE MEMORY, honest version (26 Nov). memory.py's kNN (k 15, standardized, distance-weighted, its own vec() of the journal "in")
# rebuilt ONLY from honest-fill trades (replay.py through today's tourney.py fills), then used as a SKIP filter, walk-forward by
# Athens day: the memory holds earlier days only, the filter is judged on the later day (24 -> 25 Nov, 24+25 -> 26 Nov), pooled.
#   NET  memory of every system's trades, label = net; skip when the 15 nearest lost on average (expected net < 0)
#   SELF the same with only the system's own trades
#   RUG  label = rug crash (eq.kind), skip when the weighted share of rug neighbours >= thr; thr picked on the 25 Nov fold, read on 26 Nov
#   *_X  the same with extra features (log age, holder growth 60 s, 5-min volume / cap, dev's share, feed delay)
# PASS (step 4): out-of-sample EV > 0 on n >= 30 AND > 0 without the best 3.      python3 mm.py eq-9.pkl
import sys, os, math, pickle
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memory as MM
from eq import trades, eqrow, kind, pc
T = trades(pickle.load(open(sys.argv[1], "rb")))
def v(d, ext):
    x = MM.vec(d["inn"])
    if ext:
        e = d["x"]; x += [math.log1p(max(0, e["age"])), e["hold_g60"], math.log1p(max(0, e["vol5_cap"])), e["dev_frac"], min(30, max(0, e["delay"]))]
    return x
def recall(M, x, k=MM.K):
    if len(M.X) < k: return None
    z = M._z(x); dd = sorted((M._d2(z, r), i) for i, r in enumerate(M.Z))[:k]
    w = [1 / (1e-3 + math.sqrt(a)) for a, _ in dd]
    return sum(wi * M.y[i] for wi, (_, i) in zip(w, dd)) / sum(w)
DAYS = sorted({d["day"] for d in T})
def run(sysname, mode, ext, thr=None):
    kept, base = [], []
    for j, day in enumerate(DAYS[1:], 1):
        mem = [d for d in T if d["day"] in DAYS[:j] and (mode != "SELF" or d["sys"] == sysname)]
        lab = (lambda d: 1.0 if kind(d) == "loss: rug crash" else 0.0) if mode == "RUG" else (lambda d: d["net"])
        M = MM.Memory([(v(d, ext), lab(d)) for d in mem])
        for d in [d for d in T if d["sys"] == sysname and d["day"] == day]:
            base.append(d); g = recall(M, v(d, ext))
            skip = g is not None and ((g >= thr) if mode == "RUG" else (g < 0))
            if not skip: kept.append(d)
    return base, kept
def fmt(e): return "n0" if not e else f"n{e['n']} p {100 * e['p']:.0f}% W {pc(e['W'])} L {pc(-e['L'])} EV {pc(e['EV'])} (w/o best 3 {pc(e['wo3'])}) {e['sol']:+.2f} SOL"
if __name__ == "__main__":
    out = []
    for s in ("final_stretch", "older_dip", "crowd_dip_safe"):
        out.append(f"#### {s} (judged on {', '.join(DAYS[1:])} Nov, memory = earlier days only)")
        b, _ = run(s, "NET", False); out.append(f"- no filter: {fmt(eqrow(b))}")
        for mode in ("NET", "SELF"):
            for ext in (False, True):
                _, k = run(s, mode, ext); out.append(f"- {mode}{'_X' if ext else ''} skip if neighbours lost: {fmt(eqrow(k))}")
        for ext in (False, True):
            # rug threshold: picked on the first fold (25 Nov) by EV, then read on 26 Nov
            best = None
            for thr in (0.15, 0.25, 0.35, 0.5):
                b1, k1 = run(s, "RUG", ext, thr)
                k25 = [d for d in k1 if d["day"] == DAYS[1]]; e25 = eqrow(k25)
                if e25 and e25["n"] >= 5 and (best is None or e25["EV"] > best[1]): best = (thr, e25["EV"])
                out.append(f"- RUG{'_X' if ext else ''} thr {thr}: all OOS {fmt(eqrow(k1))}")
            if best:
                _, k1 = run(s, "RUG", ext, best[0]); k26 = [d for d in k1 if d["day"] == DAYS[-1]]
                b26 = [d for d in T if d["sys"] == s and d["day"] == DAYS[-1]]
                out.append(f"  - picked on {DAYS[1]} Nov: thr {best[0]} -> {DAYS[-1]} Nov {fmt(eqrow(k26))} vs no filter {fmt(eqrow(b26))}")
        # how well does the rug memory see rugs at all (all OOS trades, thr 0.25)
        b, k = run(s, "RUG", False, 0.25); kk = {id(d) for d in k}
        rug = [d for d in b if kind(d) == "loss: rug crash"]
        out.append(f"- rug sight (thr 0.25): skipped {sum(id(d) not in kk for d in rug)} of {len(rug)} rug crashes and {sum(id(d) not in kk for d in b if kind(d) != 'loss: rug crash')} of {len(b) - len(rug)} other trades")
        out.append("")
    print("\n".join(out))
