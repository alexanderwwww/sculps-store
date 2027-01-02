# Proven wallets, measured by us (25 Nov 2026). TRAIN window only: per (wallet, coin) realized PnL from the chain amounts.
# A coin is "closed" for a wallet when its first seen action is a buy and it sold >= 90% of the tokens it bought (tokens sold beyond what
# it bought, e.g. from a transfer, are scaled away). pnl = sell SOL x min(1, bought/sold) - buy SOL - 2% of buy SOL (fees).
# Bots out: any buy in the coin's creation slot; >= 20% of its coins sold within 3 s of the first buy; > 200 coins per recorded day.
# A creator's trades on its own coin are dropped.   import: proven(D, C, t_lo, t_hi) -> DataFrame of wallet stats + flags
import numpy as np, pandas as pd

def proven(D, C, t_lo, t_hi, min_closed=10, min_win=0.6, fast_s=3.0, fast_frac=0.2, max_day=200):
    X = D[(D.t >= t_lo) & (D.t < t_hi)]
    X = X[X.user != X.creator]
    hours = X.t.floordiv(60).nunique() / 60.0  # recorded hours with trades in the window
    cs = C.set_index("mint").slot
    X = X.assign(cslot=X.mint.map(cs).fillna(-1).astype(np.int64))
    sniper = set(X[(X.buy == 1) & (X.slot >= 0) & (X.cslot >= 0) & (X.slot <= X.cslot + 0)].user)
    b = X[X.buy == 1].groupby(["user", "mint"]).agg(bsol=("sol", "sum"), btok=("tok", "sum"), tb=("t", "min"))
    s = X[X.buy == 0].groupby(["user", "mint"]).agg(ssol=("sol", "sum"), stok=("tok", "sum"), ts=("t", "min"))
    P = b.join(s, how="outer").fillna({"bsol": 0, "btok": 0, "ssol": 0, "stok": 0})
    coins_per_user = P.reset_index().groupby("user").mint.nunique()
    P = P[(P.btok > 0) & (P.tb <= P.ts.fillna(np.inf))]
    P = P.assign(fast=(P.ts - P.tb) <= fast_s)
    closed = P[P.stok >= 0.9 * P.btok].copy()
    closed["pnl"] = closed.ssol * np.minimum(1.0, closed.btok / closed.stok) - closed.bsol * 1.02
    closed["win"] = closed.pnl > 0
    W = closed.groupby("user").agg(n=("pnl", "size"), wins=("win", "mean"), net=("pnl", "sum"), bsol=("bsol", "median"),
                                    hold=("ts", lambda x: 0))
    W["hold"] = (closed.ts - closed.tb).groupby("user").median()
    W["fast_frac"] = P.groupby("user").fast.mean()
    W["coins"] = coins_per_user
    W["coins_day"] = W.coins / max(hours, 1e-9) * 24
    W["sniper"] = W.index.isin(sniper)
    W["bot"] = W.sniper | (W.fast_frac >= fast_frac) | (W.coins_day > max_day)
    W["proven"] = (~W.bot) & (W.n >= min_closed) & (W.wins >= min_win) & (W.net > 0)
    W.attrs["hours"] = hours
    return W, closed
