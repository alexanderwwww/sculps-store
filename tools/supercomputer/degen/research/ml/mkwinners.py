# Profitable wallets from TRAINING data only (winners.py rules: >= 15 round trips, net > 0, net > 0 in both halves, 2% cost).
#   python3 mkwinners.py REC.pkl FRACTION OUT.json      FRACTION = share of the recording (by time) that is training data
import sys, json, pickle
sys.path.insert(0, __file__.rsplit("/", 2)[0])
import numpy as np, winners as W
d = pickle.load(open(sys.argv[1], "rb")); fr = float(sys.argv[2]); A = d["T"]
cut = A[0, 0] + fr * (A[-1, 0] - A[0, 0]); d = dict(d); d["T"] = A[A[:, 0] <= cut]
R, mid = W.trips(d); rows = W.wallet_table(d, R, mid)
good = [r["wallet"] for r in rows if r["net_sol"] > 0 and r["h1_net"] > 0 and r["h2_net"] > 0]
json.dump(good, open(sys.argv[3], "w")); print(sys.argv[1], "trips", len(R), "wallets>=15", len(rows), "winners", len(good))
