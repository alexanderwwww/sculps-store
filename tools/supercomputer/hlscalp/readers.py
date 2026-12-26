# Live readers: every fact about an account or a market is read on the spot, right before a trade, never typed into code.
# Each reader returns a snapshot dict with "ts" (unix seconds of the read) and "source"; calc.plan refuses a trade if the snapshot is
# missing a field or older than settings.all.max_read_age_s. Public endpoints only (no signing, no order endpoint).
#   python3 readers.py hyperliquid BTC | kraken PF_ETHUSD | fundednext MNQ
import json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
# Alex's ONE settings file is tools/supercomputer/x/settings.json (X_SETTINGS overrides it in tests). calc and the readers see it
# flattened: {"all", "hyperliquid", "kraken", "tvpaper", "fundednext", "backtest_only"}.
SETTINGS = os.path.join(HERE, "..", "x", "settings.json")
BACKTEST_ONLY = {"_why": "History has no live account behind it. These stand in ONLY inside backtest.py; calc refuses a live trade without a fresh read.",
                 "kraken_equity": 4985, "fundednext_commission_rt_per_contract": 1.90, "fundednext_point_value": 2.0, "fundednext_tick": 0.25,
                 "fundednext_balance": 50000}

def settings(path=None):
    raw = json.load(open(path or os.environ.get("X_SETTINGS") or SETTINGS))
    if "accounts" not in raw: return raw  # already flat (old-style file)
    out = {k: v for k, v in raw["accounts"].items()}; out["all"] = raw["all"]; out["backtest_only"] = raw.get("backtest_only", BACKTEST_ONLY)
    k = out.get("kraken", {}); f = k.get("account_file")
    if f and not os.path.isabs(f): k["account_file"] = os.path.join(os.environ.get("X_TMP", "/tmp"), f)
    return out

def _post(url, body):
    r = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    for i in range(4):
        try: return json.load(urllib.request.urlopen(r, timeout=15))
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == 3: raise
            time.sleep(2 * (i + 1))

def _get(url): return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "hlscalp"}), timeout=15))

class ReadError(Exception): pass

class HyperliquidReader:
    """clearinghouseState + spotClearinghouseState (equity, margin), meta (szDecimals, maxLeverage), userFees (the account's own tier)."""
    venue = "hyperliquid"
    def __init__(s, address, info=None): s.addr = address; s.info = info or (lambda b: _post(os.environ.get("X_HL_INFO", "https://api.hyperliquid.xyz/info"), b)); s._meta = None
    def market(s, coin):
        if s._meta is None or time.time() - s._meta[0] > 3600: s._meta = (time.time(), {u["name"]: u for u in s.info({"type": "meta"})["universe"]})
        u = s._meta[1].get(coin)
        if not u or u.get("isDelisted"): raise ReadError(f"{coin} not listed on Hyperliquid")
        return dict(sz_decimals=int(u["szDecimals"]), venue_max_lev=float(u["maxLeverage"]))
    def snapshot(s, coin):
        c = s.info({"type": "clearinghouseState", "user": s.addr}); sp = s.info({"type": "spotClearinghouseState", "user": s.addr})
        f = s.info({"type": "userFees", "user": s.addr})
        usdc = sum(float(b["total"]) for b in sp.get("balances", []) if b["coin"] == "USDC")
        perps = float(c["marginSummary"]["accountValue"])
        mode = s.info({"type": "userAbstraction", "user": s.addr})  # "unifiedAccount" on 24 Nov 2026 (SDK info.query_user_abstraction_state)
        # unified: the spot USDC IS the margin (perps accountValue read 0.0 with $43.44 USDC in spot); otherwise only the perps value counts
        eq = usdc if mode == "unifiedAccount" else perps
        used = float(c["marginSummary"]["totalMarginUsed"])
        return dict(s.market(coin), venue="hyperliquid", market=coin, equity=eq, mode=mode, margin_used=used, maker=float(f["userAddRate"]),
                    taker=float(f["userCrossRate"]), min_notional=10.0, ts=time.time(), source="api.hyperliquid.xyz/info")
    # min_notional: Hyperliquid's $10 order minimum (its reject text "Order must have minimum value of $10"); not an account setting.

class KrakenReader:
    """Public /derivatives/api/v3/instruments (tick, contract size, size precision, fee schedule id) + /feeschedules (tier 0 maker/taker).
    Equity: pluggable; default the JSON file named in settings.kraken.account_file (Kraken Prop has no public account API here)."""
    venue = "kraken"
    def __init__(s, account_file=None, equity_fn=None, get=_get):
        s.get = get; s.file = account_file or settings()["kraken"]["account_file"]; s.equity_fn = equity_fn
    def market(s, sym):
        base = os.environ.get("X_KRAKEN_API", "https://futures.kraken.com")
        ins = {i["symbol"]: i for i in s.get(base + "/derivatives/api/v3/instruments")["instruments"]}.get(sym)
        if not ins or not ins.get("tradeable", True): raise ReadError(f"{sym} not tradeable on Kraken Futures")
        fs = {f["uid"]: f for f in s.get(base + "/derivatives/api/v3/feeschedules")["feeSchedules"]}[ins["feeScheduleUid"]]
        t0 = sorted(fs["tiers"], key=lambda t: t["usdVolume"])[0]
        return dict(sz_decimals=int(ins["contractValueTradePrecision"]), tick=float(ins["tickSize"]), contract_size=float(ins["contractSize"]),
                    venue_max_lev=1 / float(ins["marginLevels"][0]["initialMargin"]), maker=t0["makerFee"] / 100, taker=t0["takerFee"] / 100,
                    fee_schedule=fs["name"], min_notional=0.0)
    def equity(s):
        if s.equity_fn: return s.equity_fn()
        if not os.path.exists(s.file): raise ReadError(f"no Kraken account read: {s.file} missing")
        a = json.load(open(s.file)); return float(a["equity"]), float(a["ts"])
    def snapshot(s, sym):
        eq, ts = s.equity(); m = s.market(sym)
        return dict(m, venue="kraken", market=sym, equity=eq, ts=min(ts, time.time()), source="futures.kraken.com public + " + s.file)

class FundedReader:
    """FundedNext / day-trading account. Interface: snapshot(market) -> balance, day_pnl, drawdown_left, point_value, tick,
    commission_rt_per_contract, ts. Until Alex connects the platform this reads settings.fundednext.account_file; missing = refuse."""
    venue = "fundednext"
    def __init__(s, account_file=None): s.file = account_file or settings()["fundednext"]["account_file"]
    def snapshot(s, market):
        if not os.path.exists(s.file): raise ReadError(f"no FundedNext read: {s.file} missing (platform not connected yet)")
        a = json.load(open(s.file))
        need = ("balance", "day_pnl", "drawdown_left", "point_value", "tick", "commission_rt_per_contract", "ts")
        miss = [k for k in need if a.get(k) is None]
        if miss: raise ReadError(f"FundedNext read lacks {miss}")
        return dict(venue="fundednext", market=market, equity=float(a["balance"]), day_pnl=float(a["day_pnl"]), drawdown_left=float(a["drawdown_left"]),
                    point_value=float(a["point_value"]), tick=float(a["tick"]), commission_rt=float(a["commission_rt_per_contract"]), ts=float(a["ts"]), source=s.file)

def reader(venue, **kw):
    if venue == "hyperliquid":
        sys.path.insert(0, HERE); import keys
        return HyperliquidReader(kw.get("address") or settings()["hyperliquid"].get("address") or keys.MAIN)
    if venue == "kraken": return KrakenReader(**kw)
    if venue == "fundednext": return FundedReader(**kw)
    raise ValueError(venue)

if __name__ == "__main__":
    v, m = sys.argv[1], sys.argv[2]
    try: print(json.dumps(reader(v).snapshot(m), indent=1))
    except ReadError as e: print("CANNOT READ:", e)
