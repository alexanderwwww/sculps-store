# Dumps bearshorts.py's own R1/R2 signals, BTC regime flags and Alex-window flags on the cached Binance 1m BTC candles, for the JS parity test.
import json, os, sys
import numpy as np
HL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "supercomputer", "hlscalp"); sys.path.insert(0, HL)
import bearshorts as bs, chartcanon as cc
B = cc.load("BTC"); R = bs.Regime(B)
K15 = cc.agg(B, 15); K5 = cc.agg(B, 5)
r1 = bs.f_breakdown(K15, 15, "wide"); r2 = bs.f_session(B, K5, 5, "first_low", "16:30")
def dump(S):
    F = R.flags(S["t"]); on, sz = bs.win_flags(S["t"])
    return [dict(t=int(S["t"][k]), e=float(S["e"][k]), stop=float(S["stop"][k]), edge=None if np.isnan(S["edge"][k]) else float(S["edge"][k]),
                 a=bool(F["a"][k]), b=bool(F["b"][k]), e_=bool(F["e"][k]), win=bool(on[k])) for k in range(len(S["t"]))]
json.dump(dict(first=int(B["t"][0]), last=int(B["t"][-1]), r1=dump(r1), r2=dump(r2)), open(sys.argv[1], "w"))
print("r1", len(r1["t"]), "r2", len(r2["t"]))
