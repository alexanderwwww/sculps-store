"""Find one deep pool per established Solana meme (>=21 days old pool, fdv $1M-$3B, reserve >= $150k)."""
import swing_gt as g, time, datetime as dt, json, sys
SYMS = """BONK WIF POPCAT FARTCOIN PENGU TRUMP MEW BOME MOODENG GOAT PNUT CHILLGUY GIGA MICHI RETARDIO ZEREBRO AI16Z USELESS TROLL
ANSEM MUSK PONKE SLERF MYRO WEN SC FWOG BILLY MOTHER LOCKIN PIPPIN ACT GRIFFAIN ARC SWARMS DADDY BUTTCOIN HOUSE JELLYJELLY TITCOIN
KLED VINE LAUNCHCOIN NUB HOSICO AURA DUPE PUMP SPX MELANIA BAN ALCH FARTBOY CHEEMS MANEKI GME MOG NEIRO SIGMA WOJAK BRAINLET
PURPE MASK STONKS TOSHI NOBODY YZY BULLY CHAD KORI POKE PEP UFD GOR ZEUS BOOP BUCKY COCORO TRENCHES CHOG SOLDOG
NEET HARAMBE ROCKY MOODENG CAT SKBDI BOBO PFP KEYCAT VVAIFU ALON ZAZA NIGGA LUIGI URANUS MIGGLES WHALES LIBRA""".split()
now = time.time(); out = g.load("memes.json.gz") or {}
for s in SYMS:
    if out.get(s): continue
    try: d = g.get(f"/search/pools?query={s}&network=solana")
    except Exception as e: print(s, "ERR", e); continue
    best = None
    for p in d.get("data", []):
        a = p["attributes"]; name = a["name"].split(" / ")
        if len(name) < 2 or name[0].strip().lstrip("$").upper() != s.upper(): continue
        age = (now - dt.datetime.fromisoformat(a["pool_created_at"].replace("Z", "+00:00")).timestamp()) / 86400 if a.get("pool_created_at") else 0
        fdv = float(a.get("fdv_usd") or 0); res = float(a.get("reserve_in_usd") or 0); vol = float(a["volume_usd"]["h24"] or 0)
        if age < 21 or not (1e6 <= fdv <= 3e9) or res < 80e3 or vol < 30e3: continue
        k = vol + res
        if not best or k > best["k"]:
            best = dict(k=k, sym=s, pool=a["address"], token=p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1],
                        age=round(age), fdv=fdv, reserve=res, vol24=vol, dex=p["relationships"]["dex"]["data"]["id"], name=a["name"])
    out[s] = best; print(s, best and {k: best[k] for k in ("name", "age", "fdv", "reserve", "vol24", "dex")})
    g.save("memes.json.gz", out)
print(sum(1 for v in out.values() if v), "found")
