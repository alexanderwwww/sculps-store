#!/usr/bin/env python3
"""Meme-perp study 2 (26 Nov 2026) data: the coin list is read LIVE from metaAndAssetCtxs (not delisted), then kept only if
it is a meme. Hyperliquid has no meme tag (perpCategories covers HIP-3 dexes only: stocks, indices, commodities, fx), so a
coin is a meme when its name starts with 'k' (the 1000x meme wrappers, minus kLUNC) or is in MEME_NAMES. Never DOGE, never TRUMP.
Then 1h candles (last 5000 bars, about 208 days), 15m candles (last 5000 bars), and hourly funding. Read-only public info API.
Cache: /home/user/degen-rec/perps2/*.json.gz (the first study's cache in perps/ is left untouched)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perp_fetch as F
F.OUT = "/home/user/degen-rec/perps2"
MEME_NAMES = set("WIF BOME POPCAT TURBO BRETT GOAT MOODENG PNUT PENGU FARTCOIN SPX MELANIA USELESS PEOPLE MEME "
                 "NOT HMSTR PURR GRIFFAIN MEW CHILLGUY AI16Z ZEREBRO MYRO VINE FWOG MOG".split())
NEVER = {"DOGE", "TRUMP", "kLUNC"}

def live_memes():
    meta, ctx = F.post({"type": "metaAndAssetCtxs"})
    out = []
    for a, x in zip(meta["universe"], ctx):
        n = a["name"]
        if a.get("isDelisted") or n in NEVER: continue
        if (n.startswith("k") and n[1:2].isupper()) or n in MEME_NAMES:
            out.append((n, float(x["dayNtlVlm"])))
    return out

if __name__ == "__main__":
    os.makedirs(F.OUT, exist_ok=True)
    memes = live_memes()
    json.dump(memes, open(f"{F.OUT}/coins.json", "w"))
    print("live memes:", memes, flush=True)
    for c in [m for m, _ in memes] + ["BTC"]:
        F.save(f"{c}_1h", F.candles(c, "1h", 215)); F.save(f"{c}_15m", F.candles(c, "15m", 60)); F.save(f"{c}_fund", F.funding(c, 215))
        print(c, len(F.load(f"{c}_1h")), len(F.load(f"{c}_15m")), len(F.load(f"{c}_fund")), flush=True)
