def take(D, hold=100, global1=True):
    """Signals -> trades: one coin at a time, no re-entry into a coin that lost, (optionally) one position at a time overall."""
    busy_until = 0; coin_until = {}; lost = set(); keep = []
    for i, r in D.iterrows():
        if r.mint in lost or r.t < coin_until.get(r.mint, 0) or (global1 and r.t < busy_until): continue
        keep.append(i); coin_until[r.mint] = r.t + hold; busy_until = r.t + hold
        if r.net < 0: lost.add(r.mint)
    return D.loc[keep]
