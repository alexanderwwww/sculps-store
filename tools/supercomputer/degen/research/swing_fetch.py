"""Pull 5m candles (USD, priced in the meme token) back N weeks for every pool in memes.json.gz + BTC/SOL refs.
Saved per pool as c5_<SYM>.json.gz : list [ts,o,h,l,c,v] ascending. Resumable."""
import swing_gt as g, sys, time
WEEKS = float(sys.argv[1]) if len(sys.argv) > 1 else 8
EXCL = {"DOGE", "SHIB", "PEPE"}  # wrapped clones on Solana, not the meme
BTC_POOL = "HxA6SKW5qA4o12fjVgTpXdq2YnZ5Zv1s7SB4FFomsyLM"  # cbBTC/USDC orca, deepest BTC pool on Solana (top-pools listing 25 Nov)
def pull(sym, pool, token):
    have = g.load(f"c5_{sym}.json.gz") or []
    start = time.time() - WEEKS * 7 * 86400
    rows = {r[0]: r for r in have}
    before = min(rows) if rows and min(rows) > start + 3600 else None
    if rows and min(rows) <= start + 3600: return len(rows)
    while True:
        lst = g.ohlcv(pool, "minute", 5, 1000, before, token)
        if not lst: break
        for r in lst: rows[int(r[0])] = [int(r[0])] + [float(x) for x in r[1:6]]
        oldest = min(int(r[0]) for r in lst)
        if oldest <= start or len(lst) < 1000: break
        before = oldest
    out = sorted(rows.values()); g.save(f"c5_{sym}.json.gz", out); return len(out)
if __name__ == "__main__":
    m = g.load("memes.json.gz")
    todo = [(k, v["pool"], v["token"]) for k, v in m.items() if v and k not in EXCL]
    todo = [("_BTC", "", "")] + todo
    for sym, pool, tok in todo:
        if sym == "_BTC": pool, tok = BTC_POOL, None
        try: print(sym, pull(sym, pool, tok), flush=True)
        except Exception as e: print(sym, "ERR", e, flush=True)
