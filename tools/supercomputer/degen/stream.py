# DEGEN · the trade stream. Every pump.fun trade (bonding curve) and every PumpSwap trade (fresh graduates), live, decoded
# from the chain itself, so candles are built locally with no polling API and no rate limit.
#
# Why the chain and not PumpPortal's subscribeTokenTrade: read live 24 Nov 2026 (pumpportal.fun/fees and the socket's own
# answer): "Effective May 1, 2026: Trading data is only available to users who subscribe with a PumpPortal API key" and it is
# metered at 0.01 SOL per 10,000 trades. Without a key the socket answers "'subscribeTokenTrade' ... only available when
# connecting with an API key funded with at least 0.02 SOL". The same trades are public on Solana: the public node's
# logsSubscribe on the pump program carries every trade's TradeEvent ("Program data:"), free (measured 24 Nov: ~600
# notifications/s on one socket). PumpPortal stays as an option: settings "source": "pumpportal" + "pumpportal_key".
#
# Layouts are from pump.fun's own published IDLs (github.com/pump-fun/pump-public-docs idl/pump.json, idl/pump_amm.json),
# read 24 Nov 2026, never guessed:
#   pump TradeEvent  bddb7fd34ee661ee: mint, sol_amount u64, token_amount u64, is_buy bool, user, timestamp i64,
#                    virtual_sol_reserves, virtual_token_reserves, real_sol_reserves, real_token_reserves, fee_recipient,
#                    fee_basis_points, fee, creator, creator_fee_basis_points, creator_fee, track_volume bool, total_unclaimed,
#                    total_claimed, current_sol_volume, last_update_timestamp i64, ix_name string, mayhem_mode bool, ...,
#                    shareholders vec<(pubkey,u16)>, quote_mint, ...
#   pump CreateEvent 1b72a94ddeeb6376: name, symbol, uri (strings), mint, bonding_curve, user, creator, timestamp, ...
#   pump CompleteEvent 5f72619cd42e9808: user, mint, bonding_curve, timestamp (the curve is full: graduation)
#   pump CompletePumpAmmMigrationEvent bde95db95c94ea94: user, mint, mint_amount, sol_amount, pool_migration_fee, bonding_curve,
#                    timestamp, pool, quote_mint (mint -> PumpSwap pool)
#   amm BuyEvent 67f4521f2cf57777 / SellEvent 3e2f370aa503dc2a: timestamp, base_amount_out|in, max|min quote, user reserves x2,
#                    pool_base_token_reserves, pool_quote_token_reserves, quote_amount_in|out, ... pool, user, ...
#   amm CreatePoolEvent b1310cd2a076a774: timestamp, index u16, creator, base_mint, quote_mint, ... (pool at a later offset)
#   amm Pool account: disc 8, pool_bump u8, index u16, creator, base_mint @43, quote_mint @75
#
# One normalized trade (the same keys whichever source):
#   {t, mint, buy, sol, tok, px, mc_sol, user, creator, src: "curve"|"amm", prog (0..1 curve fill, None on amm), mayhem, slot, sig}
#   px = SOL per whole token (6 decimals), mc_sol = px x supply (1e9 tokens on pump.fun, 2e9 on a mayhem coin)
#   sol = the event's sol_amount / quote amount: the SOL that moved through the curve or pool. Checked on chain 25 Nov (14 trades):
#   on the curve it is net of fees (a buyer pays ~1.25% more + priority, a seller gets ~1.3% less); PumpSwap: quote_amount_in/out.
#
#   python3 degen/stream.py --record FILE.jsonl.gz [--hours 3] [--min-mc 40]   record (compact, gzip) for the replay
#   ... --record /dir/rec-%m%d-%H%M.jsonl.gz --hours 3 --rotate                  never ends: a new file (UTC strftime name) every 3 h
#   python3 degen/stream.py --probe 20                                         20 s live check: rates and sample trades
import asyncio, threading, base64, gzip, json, os, struct, sys, time, urllib.request, zlib

PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
AMM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
WSOL = "So11111111111111111111111111111111111111112"
# RPC: env DEGEN_RPC_WSS / DEGEN_RPC_HTTP win, then the private node in /root/.solana_rpc ({"provider","http","wss"}, chmod 600,
# never in git: the URL carries the key), then the free public node (drops every 8-20 s and lost ~26% of trades, 24 Nov 2026).
def _rpc_file(path=os.environ.get("DEGEN_RPC_FILE", "/root/.solana_rpc")):
    try:
        with open(path) as f: c = json.load(f)
        return c.get("wss") or None, c.get("http") or None, c.get("provider") or "file"
    except Exception: return None, None, None
_FW, _FH, _FP = _rpc_file()
RPC_WSS = os.environ.get("DEGEN_RPC_WSS") or _FW or "wss://api.mainnet-beta.solana.com"
RPC_HTTP = os.environ.get("DEGEN_RPC_HTTP") or _FH or "https://api.mainnet-beta.solana.com"
RPC_NAME = "env" if os.environ.get("DEGEN_RPC_WSS") else (_FP if _FW else "public")  # logged instead of the URL (the key)
D_TRADE, D_CREATE, D_COMPLETE, D_MIGR = bytes.fromhex("bddb7fd34ee661ee"), bytes.fromhex("1b72a94ddeeb6376"), bytes.fromhex("5f72619cd42e9808"), bytes.fromhex("bde95db95c94ea94")
D_BUY, D_SELL, D_POOL = bytes.fromhex("67f4521f2cf57777"), bytes.fromhex("3e2f370aa503dc2a"), bytes.fromhex("b1310cd2a076a774")
SUPPLY = 1_000_000_000          # pump.fun mints 1e9 tokens (6 decimals): CreateEvent token_total_supply, checked in --probe
# inspector 25 Nov: a MAYHEM coin's mint holds 2e9 tokens (getTokenSupply on 3 mayhem mints: 2,000,000,000; normal: 1e9), though its
# CreateEvent says 1e9 (the extra 1e9 is the mayhem agent's). mc_sol was px x 1e9 for them: half the real cap on ~half of all launches.
MAYHEM_SUPPLY = 2_000_000_000
def supply(mayhem): return MAYHEM_SUPPLY if mayhem else SUPPLY
SOL_QUOTES = (WSOL, "11111111111111111111111111111111")  # curve quote_mint for a SOL coin (default pubkey = native SOL)
CURVE_TOKENS = 793_100_000      # real tokens a fresh curve sells before it completes: CreateEvent real_token_reserves, checked in --probe

try:
    import websockets
except ImportError:
    import subprocess; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "websockets"]); import websockets

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(b):
    n = int.from_bytes(b, "big"); s = ""
    while n: n, r = divmod(n, 58); s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s
def b58d(s):
    n = 0
    for ch in s: n = n * 58 + B58.index(ch)
    b = n.to_bytes((n.bit_length() + 7) // 8, "big"); return b"\0" * (len(s) - len(s.lstrip("1"))) + b

class R:  # little-endian Borsh reader
    def __init__(s, b, o=8): s.b, s.o = b, o
    def pk(s): v = s.b[s.o:s.o + 32]; s.o += 32; return b58(v)
    def u64(s): v = struct.unpack_from("<Q", s.b, s.o)[0]; s.o += 8; return v
    def i64(s): v = struct.unpack_from("<q", s.b, s.o)[0]; s.o += 8; return v
    def u16(s): v = struct.unpack_from("<H", s.b, s.o)[0]; s.o += 2; return v
    def u8(s): v = s.b[s.o]; s.o += 1; return v
    def str(s): n = struct.unpack_from("<I", s.b, s.o)[0]; s.o += 4; v = s.b[s.o:s.o + n].decode("utf8", "replace"); s.o += n; return v

def dec_trade(b):
    r = R(b); mint = r.pk(); sol = r.u64(); tok = r.u64(); buy = bool(r.u8()); user = r.pk(); ts = r.i64()
    vs, vt, rs, rt = r.u64(), r.u64(), r.u64(), r.u64(); r.pk(); r.u64(); r.u64(); creator = r.pk()
    out = {"mint": mint, "buy": buy, "sol": sol / 1e9, "tok": tok / 1e6, "user": user, "ts": ts, "creator": creator, "src": "curve",
           "vsol": vs / 1e9, "vtok": vt / 1e6, "rtok": rt / 1e6, "mayhem": False, "quote_ok": True}
    try:  # the tail (mayhem flag, quote mint) is optional: older events end earlier
        r.u64(); r.u64(); r.u8(); r.u64(); r.u64(); r.u64(); r.i64(); r.str(); out["mayhem"] = bool(r.u8())
        r.u64(); r.u64(); r.u64(); r.u64(); n = struct.unpack_from("<I", b, r.o)[0]; r.o += 4 + n * 34; q = r.pk()
        out["quote_ok"] = q in SOL_QUOTES
    except Exception: pass
    px = (vs / 1e9) / (vt / 1e6) if vt else 0  # the curve's price after this trade (virtual reserves)
    out["px"] = px; out["mc_sol"] = px * supply(out["mayhem"]); out["prog"] = max(0.0, min(1.0, 1 - (rt / 1e6) / CURVE_TOKENS))
    return out
def dec_create(b):
    r = R(b); name, sym, uri = r.str(), r.str(), r.str(); mint = r.pk(); r.pk(); user = r.pk(); creator = r.pk(); ts = r.i64()
    vt, vs, rt, sup = r.u64(), r.u64(), r.u64(), r.u64()
    o = {"mint": mint, "name": name, "sym": sym, "creator": creator, "user": user, "ts": ts, "vtok": vt / 1e6, "vsol": vs / 1e9, "rtok": rt / 1e6, "supply": sup / 1e6, "mayhem": False, "quote_ok": True}
    try:  # IDL tail: token_program, is_mayhem_mode, is_cashback_enabled, quote_mint (older events end earlier)
        r.pk(); o["mayhem"] = bool(r.u8()); r.u8(); o["quote_ok"] = r.pk() in SOL_QUOTES
    except Exception: pass
    return o
def dec_complete(b): r = R(b); r.pk(); return {"mint": r.pk()}
def dec_migr(b):
    r = R(b); r.pk(); mint = r.pk(); r.u64(); r.u64(); r.u64(); r.pk(); r.i64(); pool = r.pk(); return {"mint": mint, "pool": pool}
def dec_amm(b, buy):
    # Buy and Sell both carry 13 u64 after the timestamp (IDL), then 7 pubkeys, creator fee bps + fee; Buy adds track_volume,
    # 4 volume fields, min_base_amount_out and ix_name; then cashback x2, buyback x2, virtual_quote_reserves i128.
    r = R(b); ts = r.i64(); base = r.u64(); r.u64(); r.u64(); r.u64(); pb, pq = r.u64(), r.u64(); quote = r.u64()
    for _ in range(6): r.u64()
    pool = r.pk(); user = r.pk(); r.pk(); r.pk(); r.pk(); r.pk(); creator = r.pk(); r.u64(); r.u64()
    if buy: r.u8(); r.u64(); r.u64(); r.u64(); r.i64(); r.u64(); r.str()
    r.u64(); r.u64(); r.u64(); r.u64(); lo, hi = struct.unpack_from("<Qq", b, r.o); vq = hi * (1 << 64) + lo
    return {"pool": pool, "buy": buy, "base": base / 1e6, "quote": quote / 1e9, "pb": pb / 1e6, "pq": pq / 1e9, "vq": vq / 1e9, "user": user, "ts": ts, "creator": creator}
def dec_pool_create(b):
    r = R(b); r.i64(); r.u16(); r.pk(); base = r.pk(); quote = r.pk()
    # pool sits after: base_dec u8, quote_dec u8, 7 x u64, pool_bump u8
    r.u8(); r.u8(); [r.u64() for _ in range(7)]; r.u8(); pool = r.pk(); o = {"pool": pool, "base": base, "quote": quote, "mayhem": False}
    try: r.pk(); r.pk(); r.pk(); r.pk(); o["mayhem"] = bool(r.u8())  # lp_mint, 2 user accounts, coin_creator, is_mayhem_mode (IDL)
    except Exception: pass
    return o

def http_json(url, body=None, timeout=15):
    q = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={"content-type": "application/json", "user-agent": "degen"})
    return json.load(urllib.request.urlopen(q, timeout=timeout))
def sol_usd():
    try:
        p = http_json(f"https://api.dexscreener.com/latest/dex/tokens/{WSOL}").get("pairs") or []
        p = [x for x in p if (x.get("quoteToken") or {}).get("symbol") in ("USDC", "USDT") and (x.get("baseToken") or {}).get("address") == WSOL]
        if p: return float(max(p, key=lambda x: (x.get("liquidity") or {}).get("usd", 0))["priceUsd"])
    except Exception: pass
    try: return float(http_json("https://api.coinbase.com/v2/prices/SOL-USD/spot")["data"]["amount"])
    except Exception: return None

class ChainStream:
    """One socket to the public Solana node, two logsSubscribe (pump curve + PumpSwap). Calls emit(kind, obj) for
    'trade', 'create', 'complete'. AMM trades are emitted only for pools whose base mint is known (from the migration
    event, the pool-create event, or one getAccountInfo read), quoted in SOL."""
    def __init__(s, emit, log=lambda m: None):
        s.emit, s.log = emit, log; s.pool_mint = {}; s.pending = {}; s.seen = {}; s.mayhem = set(); s.badq = set(); s.n = {"notif": 0, "failed_tx": 0, "trade": 0, "amm": 0, "create": 0, "reconnects": 0, "pool_reads": 0}
    def on_logs(s, v, slot):
        if v.get("err") is not None: s.n["failed_tx"] += 1; return
        sig = v.get("signature")
        if sig in s.seen: return  # a swap that touches both programs is notified on both subscriptions
        s.seen[sig] = 1
        if len(s.seen) > 20000:
            for k in list(s.seen)[:10000]: del s.seen[k]
        for l in v.get("logs") or ():
            if not l.startswith("Program data: "): continue
            try: b = base64.b64decode(l[14:])
            except Exception: continue
            d = b[:8]
            try:
                if d == D_TRADE:
                    t = dec_trade(b)
                    if not t["quote_ok"]: s.badq.add(t["mint"]); continue
                    if t["mayhem"]: s.mayhem.add(t["mint"])
                    t.update(t=time.time(), slot=slot, sig=sig); s.n["trade"] += 1; s.emit("trade", t)
                elif d in (D_BUY, D_SELL):
                    a = dec_amm(b, d == D_BUY); m = s.pool_mint.get(a["pool"])
                    if m is None: s.pending[a["pool"]] = s.pending.get(a["pool"], 0) + 1; continue
                    if not m or not m.endswith("pump"): continue  # SOL-quoted pump.fun graduates only (6 decimals; other tokens differ)
                    if not a["base"]: continue
                    # PumpSwap prices on pool quote + virtual_quote_reserves (measured 24 Nov: exec / that mid = 0.99997 median over
                    # 518 trades; without the virtual part it was off by 16%). Reserves in the event are before the swap.
                    pb = a["pb"] - a["base"] if a["buy"] else a["pb"] + a["base"]; pq = (a["pq"] + a["quote"] if a["buy"] else a["pq"] - a["quote"]) + a["vq"]
                    px = pq / pb if pb > 0 else a["quote"] / a["base"]
                    s.n["amm"] += 1
                    may = m in s.mayhem  # a graduated mayhem coin keeps its 2e9 supply (known from its curve trades or its pool's create event)
                    s.emit("trade", {"t": time.time(), "slot": slot, "sig": sig, "mint": m, "buy": a["buy"], "sol": a["quote"], "tok": a["base"], "px": px, "mc_sol": px * supply(may),
                                     "user": a["user"], "creator": a["creator"], "src": "amm", "prog": None, "mayhem": may, "quote_ok": True})
                elif d == D_CREATE:
                    # inspector 25 Nov: USDC- and other-token-quoted launches were emitted as creates while their trades are dropped
                    # (quote_ok): 346 of tourney 2's 2,166 enrolled coins had not one trade line and took a slot of the 3,000
                    c = dec_create(b)
                    if not c["quote_ok"]: s.badq.add(c["mint"]); continue
                    if c["mayhem"]: s.mayhem.add(c["mint"])
                    c.update(t=time.time(), slot=slot); s.n["create"] += 1; s.emit("create", c)
                elif d == D_COMPLETE: s.emit("complete", {**dec_complete(b), "t": time.time()})
                elif d == D_MIGR:
                    # inspector 25 Nov (round 7): this line set pool -> mint unconditionally, overwriting the "" the pool's own
                    # CreatePoolEvent had set for a non-SOL quote (it comes first in the same transaction). NIO MAN (En9dFY..pump)
                    # quotes another pump token (pool 432vV3.. quote A6uZi8..pump, read on chain): its trades were emitted as SOL,
                    # 46,191 "SOL" in one buy, and the migration system booked +180% on it. Non-SOL graduates stay off now.
                    m = dec_migr(b); ok = s.pool_mint.get(m["pool"]) != "" and m["mint"] not in s.badq
                    s.pool_mint[m["pool"]] = m["mint"] if ok else ""
                    if not ok: s.badq.add(m["mint"])
                    s.emit("migrated", {**m, "t": time.time(), "ok": ok})
                elif d == D_POOL:
                    p = dec_pool_create(b); s.pool_mint[p["pool"]] = p["base"] if p["quote"] == WSOL else ""
                    if p["mayhem"] and p["quote"] == WSOL: s.mayhem.add(p["base"])
            except Exception: pass
    def resolve_pools(s, budget=3):
        """Unknown PumpSwap pools with the most trades first: read the Pool account once (base_mint @43, quote_mint @75)."""
        # list() first: this runs in a thread while the socket loop adds pools (inspector 25 Nov: "dictionary changed size during
        # iteration" killed the read 5 times in an hour, in the night book, the loose book and snipe)
        # inspector 25 Nov (round 6): list(dict.items()) still raised "changed size" in the recorder (12:13): copy under a retry
        for _ in range(5):
            try: P = sorted(s.pending.copy().items(), key=lambda x: -x[1])[:budget]; break
            except RuntimeError: P = []
        for pool, _ in P:
            s.pending.pop(pool, None)
            # inspector 25 Nov: the private node's HTTP answers 403 (key dead) and the recorder never falls back (only run() swaps
            # the URLs), so no pool was ever read there: try the configured node, then the public one
            for url in dict.fromkeys((RPC_HTTP, "https://api.mainnet-beta.solana.com")):
                try:
                    v = http_json(url, {"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo", "params": [pool, {"encoding": "base64"}]})["result"]["value"]
                    b = base64.b64decode(v["data"][0]); base, quote = b58(b[43:75]), b58(b[75:107]); s.n["pool_reads"] += 1
                    s.pool_mint[pool] = base if quote == WSOL else ""; break
                except Exception: s.pool_mint.setdefault(pool, None)
    async def run(s, stop=lambda: False):
        global RPC_WSS, RPC_HTTP, RPC_NAME
        dead = 0  # connects in a row that never delivered one notification (a free-tier node out of quota answers like this)
        while not stop():
            if dead >= 3 and RPC_NAME != "public":
                s.log(f"chain stream: {RPC_NAME} node gave nothing 3 times in a row (quota?), falling back to the public node")
                RPC_WSS, RPC_HTTP, RPC_NAME = "wss://api.mainnet-beta.solana.com", "https://api.mainnet-beta.solana.com", "public"
            n0 = s.n["notif"]
            try:
                async with websockets.connect(RPC_WSS, ping_interval=20, ping_timeout=30, max_size=2 ** 24, close_timeout=5) as ws:
                    for i, prog in enumerate((PUMP, AMM)):
                        await ws.send(json.dumps({"jsonrpc": "2.0", "id": i + 1, "method": "logsSubscribe", "params": [{"mentions": [prog]}, {"commitment": "processed"}]}))
                    s.log(f"chain stream: subscribed to pump + PumpSwap logs via {RPC_NAME} node")
                    last_res = time.time(); s._res_busy = False
                    while True:
                        raw = await asyncio.wait_for(ws.recv(), 20)  # audit 24 Nov: 20 s of silence = a dead subscription, reconnect
                        if stop(): return
                        j = json.loads(raw); p = j.get("params")
                        if not p: continue
                        s.n["notif"] += 1; res = p["result"]; s.on_logs(res["value"], res["context"]["slot"])
                        if time.time() - last_res > 1 and s.pending:
                            last_res = time.time()
                            if not s._res_busy:  # audit 24 Nov: awaiting the pool reads stopped the socket being read for up to 45 s
                                s._res_busy = True
                                def _res():
                                    try: s.resolve_pools()
                                    finally: s._res_busy = False
                                threading.Thread(target=_res, daemon=True).start()
            except Exception as e:
                dead = dead + 1 if s.n["notif"] == n0 else 0
                s.n["reconnects"] += 1; s.log(f"chain stream dropped ({str(e)[:90]}), reconnecting"); await asyncio.sleep(2)

class PumpPortalStream:
    """PumpPortal with an API key (metered 0.01 SOL / 10,000 trades): subscribeNewToken + subscribeTokenTrade for the coins the
    engine asks for. Field names from PumpPortal's create message (read live 24 Nov): mint, traderPublicKey, txType,
    solAmount, initialBuy/tokenAmount, vSolInBondingCurve, vTokensInBondingCurve, marketCapSol, pool. The trade message was NOT
    read live (no key here): the first run with a key must be checked with --probe before money depends on it."""
    def __init__(s, emit, key, log=lambda m: None): s.emit, s.key, s.log = emit, key, log; s.want = set(); s.sent = set(); s.n = {"trade": 0, "create": 0, "reconnects": 0}
    def watch(s, mints): s.want |= set(mints)
    async def run(s, stop=lambda: False):
        while not stop():
            try:
                async with websockets.connect(f"wss://pumpportal.fun/api/data?api-key={s.key}", ping_interval=None, max_size=2 ** 22) as ws:  # ONE socket (their FAQ)
                    await ws.send(json.dumps({"method": "subscribeNewToken"})); s.sent = set()
                    async def pump_subs():
                        while True:
                            new = list(s.want - s.sent)[:4000]
                            if new: await ws.send(json.dumps({"method": "subscribeTokenTrade", "keys": new})); s.sent |= set(new)
                            await asyncio.sleep(1)
                    task = asyncio.create_task(pump_subs())
                    try:
                        async for raw in ws:
                            j = json.loads(raw); tx = j.get("txType")
                            if tx == "create":
                                s.n["create"] += 1; s.want.add(j["mint"])
                                s.emit("create", {"mint": j["mint"], "name": j.get("name"), "sym": j.get("symbol"), "creator": j.get("traderPublicKey"), "t": time.time(), "slot": None})
                            if tx in ("create", "buy", "sell") and j.get("vTokensInBondingCurve"):
                                vs, vt = float(j["vSolInBondingCurve"]), float(j["vTokensInBondingCurve"]); px = vs / vt
                                s.n["trade"] += 1
                                s.emit("trade", {"t": time.time(), "slot": None, "sig": j.get("signature"), "mint": j["mint"], "buy": tx != "sell", "sol": float(j.get("solAmount") or 0),
                                                 "tok": float(j.get("tokenAmount") or j.get("initialBuy") or 0), "px": px, "mc_sol": float(j.get("marketCapSol") or px * SUPPLY), "user": j.get("traderPublicKey"),
                                                 "creator": None, "src": "curve" if j.get("pool") in (None, "pump") else "amm", "prog": None, "mayhem": bool(j.get("is_mayhem_mode")), "quote_ok": True})
                    finally: task.cancel()
            except Exception as e:
                s.n["reconnects"] += 1; s.log(f"pumpportal dropped ({str(e)[:80]})"); await asyncio.sleep(3)

# ---------- the chain clock: when did a slot happen, read from the feed itself ----------
# Forensic review 26 Nov 2026 (1,070 tournament-2 paper trades of 25-26 Nov, 3,976 slots read with getBlockTime on the public node):
# every line's t is the moment OUR process received it, and that is behind the chain by a median 0.9-4.3 s, p90 5-9 s, up to 12 s
# (worse as the day went on: feed of 21:54 UTC median 4.25 s). Paper fills at "the first print received >= signal + 9 s" were
# therefore priced at the chain state d seconds BEFORE a real order sent at the signal would land (signal + 9 s on the wall
# clock). A slot's chain time is learned here with no RPC call and no fixed rate: the slot rate is the slope of the least-delayed
# points of the last hour (measured 0.2152 s/slot on 25 Nov), the offset is the least-delayed point of the last 5 min. Checked
# against getBlockTime on the same feeds: see .claude/skills/scalp/SKILL.md ("Forensic review").
class SlotClock:
    # win 60 s: clock minus getBlockTime on three feeds of 25 Nov (59,873 prints) p1 -1.2, p50 +0.4..0.6 (block times are whole
    # seconds), p99 +1.7..3.7 s (a whole minute of backlog reads late, never early). win 300 s: p1 -4 s (the slot rate drifts).
    def __init__(s, bucket=2.0, win=60.0, rate_win=3600.0):
        s.bucket, s.win, s.rate_win = bucket, win, rate_win
        s.B = []        # [bucket key, t, slot]: the least-delayed (t, slot) received in each bucket of receive time
        s.rate = None; s.off = None; s._off_k = None; s._rate_k = None
    def see(s, t, slot):
        if not slot: return
        k = int(t // s.bucket)
        if s.B and s.B[-1][0] == k:
            b = s.B[-1]
            # least delayed = the latest slot for its receive time (with the rate once known; before that the higher slot)
            if (slot - b[2]) * (s.rate or 1e9) > t - b[1]: b[1], b[2] = t, slot
        elif not s.B or k > s.B[-1][0]: s.B.append([k, t, slot])
        else: return  # a line older than the last bucket (out of order): it is never the least delayed
        while s.B and s.B[0][1] < t - s.rate_win: s.B.pop(0)
        g = int(t // 60)
        if g != s._rate_k and len(s.B) >= 30:
            s._rate_k = g; s._fit(); s._off_k = None
    def _fit(s):
        # 30 s groups, the least-delayed point of each, then the slope between groups (twice, so the pick uses the new rate)
        r = s.rate
        if r is None:
            a, b = s.B[0], s.B[-1]
            if b[2] <= a[2]: return
            r = (b[1] - a[1]) / (b[2] - a[2])
        for _ in range(2):
            G = {}
            for k, t, sl in s.B:
                g = int(t // 30); v = t - r * sl
                if g not in G or v < G[g][0]: G[g] = (v, t, sl)
            P = [(sl, t) for _, t, sl in G.values()]
            if len(P) < 3: break
            ms = sum(p[0] for p in P) / len(P); mt = sum(p[1] for p in P) / len(P)
            den = sum((p[0] - ms) ** 2 for p in P)
            if den <= 0: break
            nr = sum((p[0] - ms) * (p[1] - mt) for p in P) / den
            if not 0 < nr < 10: break
            r = nr
        s.rate = r
    def at(s, slot, t=None):
        """Chain time of slot (unix s), or t (the receive time) while the clock has not learned enough yet."""
        if not slot or s.rate is None or not s.B: return t
        k = s.B[-1][0]
        if k != s._off_k:  # the offset once per bucket: the least-delayed point of the last win seconds
            t0 = s.B[-1][1] - s.win; s._off_k = k
            off = None
            for _, bt, sl in reversed(s.B):
                if bt < t0: break
                v = bt - s.rate * sl; off = v if off is None or v < off else off
            s.off = off
        c = s.off + s.rate * slot
        return min(c, t) if t is not None else c  # a print is never from the future

# ---------- record / replay format: one compact JSON array per line, gzip ----------
#   ["T", t, mint, buy(0/1), sol, tok, px, mc_sol, user, creator|"", src(0 curve/1 amm), prog|-1, mayhem(0/1), slot]
#   ["C", t, mint, sym, name, creator, slot]   ["G", t, mint] graduation   ["S", t, sol_usd]
def pack(kind, o):
    if kind == "trade": return ["T", round(o["t"], 3), o["mint"], int(o["buy"]), round(o["sol"], 6), round(o["tok"], 2), float("%.6g" % o["px"]), round(o["mc_sol"], 3), o["user"], o.get("creator") or "", 0 if o["src"] == "curve" else 1, -1 if o["prog"] is None else round(o["prog"], 4), int(o["mayhem"]), o.get("slot")]
    if kind == "create": return ["C", round(o["t"], 3), o["mint"], o.get("sym"), o.get("name"), o.get("creator"), o.get("slot")]
    if kind == "complete": return ["G", round(o["t"], 3), o["mint"]]
    if kind == "sol": return ["S", round(o["t"], 3), o["usd"]]
def unpack(a):
    k = a[0]
    if k == "T": return "trade", {"t": a[1], "mint": a[2], "buy": bool(a[3]), "sol": a[4], "tok": a[5], "px": a[6], "mc_sol": a[6] * MAYHEM_SUPPLY if a[12] else a[7], "user": a[8], "creator": a[9] or None, "src": "curve" if a[10] == 0 else "amm", "prog": None if a[11] < 0 else a[11], "mayhem": bool(a[12]), "slot": a[13]}
    if k == "C": return "create", {"t": a[1], "mint": a[2], "sym": a[3], "name": a[4], "creator": a[5], "slot": a[6]}
    if k == "G": return "complete", {"t": a[1], "mint": a[2]}
    if k == "S": return "sol", {"t": a[1], "usd": a[2]}
def read_rec(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        while True:
            try: line = f.readline()
            except (EOFError, OSError): return  # a recording that is still being written ends mid-block
            except zlib.error as e:  # inspector 25 Nov: rec-1125-0838 is damaged at byte 47.5 MB (a container restart): stop there, do not crash the study
                print(f"read_rec {os.path.basename(path)}: damaged gzip after this point ({e}), the rest is skipped", file=sys.stderr); return
            if not line: return
            # bug hunt 26 Nov: a tourney feed also carries H/M/P/X lines, which unpack() answers with None; every "for k, o in
            # read_rec(...)" (engine --replay, snipe --backtest) then crashed at the first heartbeat (tourney-feed.jsonl.gz: line 410)
            try: u = unpack(json.loads(line))
            except Exception: continue  # a cut last line
            if u: yield u

def log(m): print(time.strftime("%H:%M:%S"), m, file=sys.stderr, flush=True)

if __name__ == "__main__":
    A = sys.argv[1:]
    if "--probe" in A:
        secs = float(A[A.index("--probe") + 1]); seen = {"trade": [], "create": [], "complete": 0, "migrated": 0}
        def emit(k, o):
            if k in ("trade", "create"): seen[k].append(o)
            else: seen[k] = seen.get(k, 0) + 1
        st = ChainStream(emit, log); t0 = time.time()
        async def go():
            try: await asyncio.wait_for(st.run(lambda: time.time() - t0 > secs), secs + 5)
            except asyncio.TimeoutError: pass
        asyncio.run(go())
        tr = seen["trade"]; cu = [t for t in tr if t["src"] == "curve"]
        print(json.dumps({"seconds": secs, "counters": st.n, "trades_per_s": round(len(tr) / secs, 1), "curve": len(cu), "amm": len(tr) - len(cu), "creates": len(seen["create"]),
                          "distinct_mints": len({t["mint"] for t in tr}), "complete": seen["complete"], "migrated": seen["migrated"]}, indent=1))
        # checks: the exec price of a small curve trade vs the virtual-reserve price (post-trade reserves => exec is between pre and post)
        dev = [abs((t["sol"] / t["tok"]) / t["px"] - 1) for t in cu if t["tok"] and t["sol"] < 0.5]
        if dev: print("curve exec vs mark, median |diff|:", round(sorted(dev)[len(dev) // 2], 4))
        am = [t for t in tr if t["src"] == "amm" and t["tok"]]
        if am: print("amm exec vs mark, median |diff|:", round(sorted(abs((t["sol"] / t["tok"]) / t["px"] - 1) for t in am)[len(am) // 2], 4))
        for c in seen["create"][:3]: print("create", c["sym"], "supply", c["supply"], "real tokens", c["rtok"], "vsol", c["vsol"], "vtok", c["vtok"])
        for t in tr[:3]: print("trade", {k: t[k] for k in ("mint", "buy", "sol", "tok", "px", "mc_sol", "prog", "src")})
        sys.exit(0)
    if "--record" in A:
        path = A[A.index("--record") + 1]; hours = float(A[A.index("--hours") + 1]) if "--hours" in A else 3
        MIN_MC = float(A[A.index("--min-mc") + 1]) if "--min-mc" in A else 0.0  # SOL: skip trades of coins below this market cap
        # inspector 25 Nov 19:40: the 3-hour recorder ENDED at 18:59 UTC by design and nothing started the next file until
        # up.sh was run by hand at 19:40 (41 min of the day never recorded). --rotate: the same process (and the same socket)
        # closes the file after `hours` and opens the next one, named from the strftime pattern in the path, so a recording
        # gap can only come from a container restart. Under 2 GB free on disk (up.sh's guard) the recorder stops instead.
        ROT = "--rotate" in A; fn = lambda: time.strftime(path, time.gmtime()) if ROT else path
        cur = [fn()]; f = gzip.open(cur[0], "at", compresslevel=6); n = [0, 0]; t0 = [time.time()]; last_sol = [0.0]; last_sync = [time.time()]
        def emit(k, o):
            if k == "trade" and o["mc_sol"] < MIN_MC: n[1] += 1; return
            if k == "migrated": return
            f.write(json.dumps(pack(k, o), separators=(",", ":")) + "\n"); n[0] += 1
        def rotate():
            global f  # module level (__main__ block): emit and stop() read the global f
            f.close(); log(f"done: {n[0]:,} lines -> {cur[0]}")
            free = os.statvfs(os.path.dirname(os.path.abspath(cur[0]))); free = free.f_bavail * free.f_frsize
            if free < 2e9: log(f"rotate: only {free / 1e9:.1f} GB free on disk, recorder stops"); return False
            nxt = fn()
            if nxt == cur[0]: nxt = nxt.replace(".jsonl.gz", f"-{int(time.time())}.jsonl.gz")
            cur[0] = nxt; f = gzip.open(nxt, "at", compresslevel=6); n[0] = n[1] = 0; t0[0] = time.time(); last_sol[0] = 0.0
            log(f"rotate: recording -> {nxt}"); return True
        def stop():
            # inspector 25 Nov: the gzip was flushed every 10 min only, so each hourly container restart lost the last 0-10 min
            # (rec-1125-1118: 133k lines readable, killed 6 min after its flush). Every 30 s: a FULL flush (the compressor starts
            # clean, so a damaged block cannot spoil what follows it) and fsync (on the disk before a restart).
            if time.time() - last_sync[0] > 30:
                last_sync[0] = time.time()
                try: f.flush(); f.buffer.flush(zlib.Z_FULL_FLUSH); os.fsync(f.buffer.fileobj.fileno())
                except (OSError, ValueError, AttributeError) as e: log(f"sync: {e}")
            if time.time() - last_sol[0] > 600:
                u = sol_usd(); last_sol[0] = time.time() if u else time.time() - 570  # failed: no S line, a replay ran on the $140 default; again in 30 s
                if u: f.write(json.dumps(pack("sol", {"t": time.time(), "usd": u})) + "\n")
                f.flush(); log(f"recorded {n[0]:,} lines, skipped {n[1]:,} small, {st.n}")
            if time.time() - t0[0] > hours * 3600: return (not rotate()) if ROT else True
            return False
        st = ChainStream(emit, log); asyncio.run(st.run(stop))
        if not f.closed: f.close(); log(f"done: {n[0]:,} lines -> {cur[0]}")
