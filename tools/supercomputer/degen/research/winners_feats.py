# Features of the coin in the 5 minutes before: (a) buys of wallets profitable in BOTH recordings, (b) buys of wallets that lost,
# (c) our bot's tourney_dip entries, (d) random moments. Plus a copy-the-wallet baseline (our sim, 8 s late).
#   python3 winners_feats.py REC.pkl TRIPS.json WINNERS.txt OUT.pkl
import sys, json, pickle, random
from collections import defaultdict
import numpy as np, pandas as pd
import winners as W

def main(rec, tripsf, winf, out):
    d = pickle.load(open(rec, "rb")); J = json.load(open(tripsf)); V = W.coin_views(d)
    win = set(open(winf).read().split()); uidx = {u: i for i, u in enumerate(d["users"])}
    win_u = {uidx[w] for w in win if w in uidx}
    lose_u = {r["uid"] for r in J["all15"] if r["net_sol"] < 0}
    rng = random.Random(7)
    pts = []  # (kind, coin, t, extra)
    lose_pts = []
    for (u, c, tb, ts, bsol, ssol, nb, ns) in J["trips"]:
        u, c = int(u), int(c)
        net = ssol - bsol - W.COST_W * bsol
        x = {"wallet": d["users"][u][:8], "trip_ret": ssol / bsol - 1 if bsol else np.nan, "trip_net": net, "hold": ts - tb, "size": bsol}
        if u in win_u: pts.append(("win", c, tb, x))
        elif u in lose_u: lose_pts.append(("lose", c, tb, x))
    rng.shuffle(lose_pts); pts += lose_pts[:4000]
    nbot = 0
    for c, v in V.items():
        for t in W.bot_signals(v): pts.append(("bot", c, t, {})); nbot += 1
    A = d["T"]; ok = np.flatnonzero(A[:, W.M_] >= 1.5 * W.LAUNCH_MC)
    for k in rng.sample(list(ok), 4000): pts.append(("rand42", int(A[k, W.C_]), A[k, W.T_] + 1e-6, {}))
    for k in rng.sample(range(len(A)), 3000): pts.append(("rand", int(A[k, W.C_]), A[k, W.T_] + 1e-6, {}))
    # holders top-10 per coin in time order
    byc = defaultdict(list)
    for p in pts: byc[p[1]].append(p)
    rows = []
    for c, L in byc.items():
        v = V.get(c)
        if v is None: continue
        L.sort(key=lambda p: p[2]); top = W.holders_top10(v, [p[2] for p in L])
        for p, h in zip(L, top):
            f = W.feat_at(v, p[2])
            if f is None: continue
            f.update(p[3]); f["kind"] = p[0]; f["coin"] = c; f["t"] = p[2]; f["top10"] = h
            f.update(W.fwd(v, p[2], f["px"]))
            s = W.sim(v, p[2], tp=0.25, sl=0.15, tmax=120)  # the copy-late baseline: same exits for every kind
            f["sim_net"] = s["net"] if s else np.nan; f["sim_ret"] = s["ret"] if s else np.nan
            rows.append(f)
    df = pd.DataFrame(rows); df.to_pickle(out)
    print(rec, df.kind.value_counts().to_dict())

if __name__ == "__main__":
    main(*sys.argv[1:5])
