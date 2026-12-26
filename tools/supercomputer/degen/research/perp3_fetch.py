#!/usr/bin/env python3
"""Perp study 3 (26 Nov 2026) data, for CONFIRMATION only (not to trade): 1h candles (last 5000 bars) + hourly funding for
non-meme majors and HIP-3 xyz assets (stocks, indices, metals, oil). Lists read live, top by 24h notional volume.
Majors: main dex, not delisted, not a meme by perp2_fetch's rule, not DOGE/TRUMP/PAXG. HIP-3: dex "xyz" (names "xyz:NVDA").
Read-only public info API. Cache: /home/user/degen-rec/perps3/*.json.gz (coin ':' -> '_')."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perp_fetch as F
import perp2_fetch as P2
F.OUT = "/home/user/degen-rec/perps3"
SKIP = {"DOGE", "TRUMP", "PAXG", "kLUNC"}

def top(dex=None, n=16):
    meta, ctx = F.post({"type": "metaAndAssetCtxs", **({"dex": dex} if dex else {})})
    rows = []
    for a, x in zip(meta["universe"], ctx):
        nm = a["name"]
        if a.get("isDelisted") or nm in SKIP: continue
        if not dex and ((nm.startswith("k") and nm[1:2].isupper()) or nm in P2.MEME_NAMES): continue
        rows.append((nm, float(x["dayNtlVlm"])))
    return sorted(rows, key=lambda r: -r[1])[:n]

if __name__ == "__main__":
    os.makedirs(F.OUT, exist_ok=True)
    groups = {"majors": top(None, 16), "hip3": top("xyz", 16)}
    json.dump(groups, open(f"{F.OUT}/coins.json", "w"))
    print(groups, flush=True)
    for g, rows in groups.items():
        for c, _ in rows:
            k = c.replace(":", "_")
            F.save(f"{k}_1h", F.candles(c, "1h", 215)); F.save(f"{k}_fund", F.funding(c, 215))
            print(g, c, len(F.load(f"{k}_1h")), len(F.load(f"{k}_fund")), flush=True)
