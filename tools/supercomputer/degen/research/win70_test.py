# win70 final test (25 Nov 2026). The picks below were fixed on rec1 (tune) + tourney/rec2 (validation) BEFORE the test file
# was read. Run once on the newest complete recording; coins seen in any earlier set are dropped.
#   python3 win70_test.py TEST.npz EARLIER1.npz,EARLIER2.npz,...
import sys
import numpy as np
from win70_lib import DS, pick, score, WORLDS, shape_name
from win70_search import mask

RULE = dict(dmin=0.15, dmax=0.30, hi_age=20, ub60=30, net60=None, mc_min=70, mc_max=1000, net300=None, top=None, g900=None)
PICKS = {"W1": "TP20/SLnone/240s", "W2": "TP20/SLnone/240s", "W3": "TP13/SLnone/240s"}
R4 = dict(dmin=0.15, dmax=0.30, hi_age=30, ub60=20, net60=0.0, mc_min=42, mc_max=None, net300=None, top=None, g900=None)


def report(ds, rule, W, shp, label):
    D, c = WORLDS[W]; j = [k for k, s in enumerate(ds.shapes) if shape_name(s) == shp][0]
    idx = np.flatnonzero(pick(ds.C, ds.T, mask(ds, rule), 300.0))
    net = ds.G[D][idx, j].astype(float) - c; ok = ~np.isnan(net); net = net[ok]; tt = ds.T[idx][ok]
    if not len(net): print(label, W, shp, "no trades"); return
    h1 = tt < ds.mid; s = np.sort(net)
    print(f"{label} {W} {shp}: n {len(net)}, win {100 * (net > 0).mean():.0f}%, avg {100 * net.mean():+.1f}%, median {100 * np.median(net):+.1f}%, "
          f"H1 n{h1.sum()} {100 * (net[h1] > 0).mean() if h1.any() else 0:.0f}% {100 * net[h1].mean() if h1.any() else 0:+.1f}%, "
          f"H2 n{(~h1).sum()} {100 * (net[~h1] > 0).mean() if (~h1).any() else 0:.0f}% {100 * net[~h1].mean() if (~h1).any() else 0:+.1f}%, "
          f"w/o best 3 {100 * s[:-3].mean() if len(s) > 3 else float('nan'):+.1f}%, worst {np.round(100 * s[:3], 1).tolist()}, {len(net) / ds.hours:.1f}/h")


if __name__ == "__main__":
    drop = set()
    for p in sys.argv[2].split(","): drop |= DS(p).coins
    ds = DS(sys.argv[1], drop_mints=drop)
    print(f"test {sys.argv[1]}: {ds.hours:.2f} h, {len(np.unique(ds.C))} coins after dropping {len(drop)} earlier coins")
    for W, shp in PICKS.items(): report(ds, RULE, W, shp, "WIN70")
    for W in WORLDS: report(ds, R4, W, "TP60/SL25/120s", "R4 (reference)")
