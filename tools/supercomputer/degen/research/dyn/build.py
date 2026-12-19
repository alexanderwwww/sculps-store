# Dynamic-exit study (26 Nov 2026), step 2: the entry signals of the strongest systems on the whole tape, and every exit component
# for each entry (core.comps). Families: final_stretch, crowd_dip_safe, crowd_dip_morning, smart_pb_dev (tourney.py rules exactly).
# The brain's picks are added by brain.py. Saves OUT/sigs.pkl = {family: [comps dict]}.     python3 build.py TAPE_DIR
import sys, os, json, pickle, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core as K
D = sys.argv[1]
T = K.Tape(D); t0 = time.time()
print("tape", len(T.t), "coins", len(T.mints), "blind gaps", len(T.gap_s), "from", T.T0, "to", T.T1, flush=True)
SW = set(json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "smartwallets.json")))["wallets"])
pos = np.searchsorted(T.users, sorted(SW)); SMART = {int(p) for p, w in zip(pos, sorted(SW)) if p < len(T.users) and T.users[p] == w}
print("smart wallets on the tape", len(SMART), "of", len(SW), flush=True)
S = {"final_stretch": [], "crowd_dip_safe": [], "crowd_dip_morning": [], "smart_pb_dev": []}
mx = {m: 0.0 for m in T.mints}
pmax = np.maximum.reduceat(T.px, T.start)
for k, m in enumerate(T.mints):
    if m not in T.born: continue
    if pmax[k] >= K.FS_PX * 0.999 or pmax[k] * 1e9 >= 60:
        pass
    else: continue
    try:
        if pmax[k] >= K.FS_PX: S["final_stretch"] += [(m, x) for x in K.sig_final_stretch(T, m)]
        if pmax[k] * 1e9 >= 100:
            S["crowd_dip_safe"] += [(m, x) for x in K.sig_crowd_dip_safe(T, m)]
            S["crowd_dip_morning"] += [(m, x) for x in K.sig_crowd_dip_safe(T, m, morning=True)]
        S["smart_pb_dev"] += [(m, x) for x in K.sig_smart_pb_dev(T, m, SMART)]
    finally:
        T.cc.pop(m, None)
    if k % 2000 == 0: print(k, {a: len(b) for a, b in S.items()}, f"{time.time() - t0:.0f}s", flush=True)
print("signals", {a: len(b) for a, b in S.items()}, flush=True)
OUT = {}
for f, L in S.items():
    R = []
    for m, ts in sorted(L, key=lambda x: x[1]):
        r = K.comps(T, m, ts)
        if r is not None: R.append(r)
    OUT[f] = R
    print(f, "entries", len(L), "traded (entry print, not blind)", len(R), flush=True)
pickle.dump({"fam": OUT, "q": {f: T.q(f / 100) for f in range(0, 101)}, "T0": T.T0, "T1": T.T1}, open(D + "/sigs.pkl", "wb"))
print("done", f"{time.time() - t0:.0f}s")
