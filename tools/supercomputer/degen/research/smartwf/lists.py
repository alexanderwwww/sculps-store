# fol4 lists (sw_run.lists rule: >= 4 copies, mean net > +5% at 6%, >= 50% wins, both halves of its own history > 0), each built ONLY
# from copies whose exit filled before the cut.
import pickle, json, numpy as np, collections, datetime
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens")
def ath(s): return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=ATH).timestamp()
F = pickle.load(open("follow.pkl", "rb"))
def fol4(cut):
    by = collections.defaultdict(list)
    for w, ts, td, g in F:
        if td < cut: by[w].append((ts, g))
    o = []
    for w, v in by.items():
        if len(v) < 4: continue
        v.sort(); g = np.array([x[1] for x in v]) - 0.06; h = len(g) // 2
        if g.mean() > 0.05 and (g > 0).mean() >= 0.5 and g[:h].mean() > 0 and g[h:].mean() > 0: o.append(w)
    return sorted(o)
ORIG = 1795599579.2
CUTS = {"orig": ORIG, "d25": ath("2026-11-25 00:00"), "c1600": ath("2026-11-25 16:00"), "c2000": ath("2026-11-25 20:00"),
        "d26": ath("2026-11-26 00:00"), "c0400": ath("2026-11-26 04:00")}
L = {k: fol4(v) for k, v in CUTS.items()}
S = set(json.load(open("/home/user/sculps-store/tools/supercomputer/degen/smartwallets.json"))["wallets"])
for k, v in L.items(): print(k, datetime.datetime.fromtimestamp(CUTS[k], ATH), len(v), "overlap with smartwallets.json", len(S & set(v)))
json.dump({"cuts": CUTS, "lists": L}, open("lists.json", "w"))
