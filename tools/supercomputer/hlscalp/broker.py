# Brokers for hlscalp. One interface, two implementations:
#   LiveBroker  - Hyperliquid through the official hyperliquid-python-sdk (0.24.0, source read: exchange.py bulk_orders / update_leverage /
#                 cancel / market_close, utils/signing.py order wire + float_to_wire, examples/basic_tpsl.py normalTpsl grouping,
#                 examples/basic_agent.py agent wallet with account_address = the main account). Signs ONLY when the engine runs --live.
#   PaperBroker - the same interface simulated on the price feed (fills need a trade THROUGH the price, like the backtest). Used by --dry
#                 (the default) and by the tests, with knobs for every branch: reject, partial fill, missing TP/SL.
import json, time, urllib.request
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules
API = "https://api.hyperliquid.xyz"

def info(body, timeout=15):
    for i in range(4):
        try:
            r = urllib.request.Request(API + "/info", data=json.dumps(body).encode(), headers={"content-type": "application/json"})
            return json.load(urllib.request.urlopen(r, timeout=timeout))
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == 3: raise
            time.sleep(2 * (i + 1))

class PublicAccount:
    """Read-only view of an account through the public info API (no signing)."""
    def __init__(s, address):
        s.address = address; s._meta = {u["name"]: u for u in info({"type": "meta"})["universe"]}
    def meta(s, coin): return s._meta[coin]
    def equity(s):
        c = info({"type": "clearinghouseState", "user": s.address}); sp = info({"type": "spotClearinghouseState", "user": s.address})
        usdc = sum(float(b["total"]) for b in sp.get("balances", []) if b["coin"] == "USDC")
        # unified account (24 Nov: perps accountValue 0, USDC sits in spot and is the margin); otherwise the perps account value
        return usdc if usdc > 0 else float(c["marginSummary"]["accountValue"])
    def position(s, coin):
        c = info({"type": "clearinghouseState", "user": s.address})
        for p in c.get("assetPositions", []):
            if p["position"]["coin"] == coin: return float(p["position"]["szi"]), float(p["position"].get("entryPx") or 0)
        return 0.0, 0.0
    def open_orders(s, coin=None):
        return [o for o in info({"type": "frontendOpenOrders", "user": s.address}) if coin is None or o["coin"] == coin]
    def protections(s, coin, side, entry):
        """reborn check 7, read back from the exchange: reduce-only trigger orders on the closing side, split into TP and SL by price."""
        close_side = "A" if side == "long" else "B"; tp = []; sl = []
        for o in s.open_orders(coin):
            if not o.get("reduceOnly") or o.get("side") != close_side: continue
            px = float(o.get("triggerPx") or 0) if o.get("isTrigger") else float(o["limitPx"])
            above = px > entry
            (tp if above == (side == "long") else sl).append(dict(oid=o["oid"], px=px, sz=float(o["sz"]), trigger=bool(o.get("isTrigger"))))
        return dict(tp=tp, sl=sl)
    def status(s, oid):
        r = info({"type": "orderStatus", "user": s.address, "oid": oid})
        if r.get("status") != "order": return dict(state="unknown", filled=0.0)
        o = r["order"]; od = o["order"]
        return dict(state=o["status"], filled=float(od["origSz"]) - float(od["sz"]), orig=float(od["origSz"]))
    def fills_since(s, coin, t_ms):
        f = info({"type": "userFillsByTime", "user": s.address, "startTime": int(t_ms)})
        return [x for x in f if x["coin"] == coin]

def _statuses(resp):
    if not isinstance(resp, dict) or resp.get("status") != "ok": return None, str(resp)
    return resp["response"]["data"]["statuses"], None

class LiveBroker(PublicAccount):
    """Real orders. Built only by `engine.py --live`, from .keys.json (agent wallet). Never withdraws: the agent cannot."""
    def __init__(s, keys):
        super().__init__(keys["account_address"])
        import eth_account
        from hyperliquid.exchange import Exchange
        from hyperliquid.utils import constants
        s.ex = Exchange(eth_account.Account.from_key(keys["agent_private_key"]), constants.MAINNET_API_URL, account_address=keys["account_address"])
        s.agent = keys["agent_address"]
    def agent_approved(s):
        return any(a.get("address", "").lower() == s.agent.lower() for a in info({"type": "extraAgents", "user": s.address}))
    def set_leverage(s, coin, lev):
        r = s.ex.update_leverage(int(lev), coin, True)
        return isinstance(r, dict) and r.get("status") == "ok", r
    def bracket(s, coin, side, sz, px, tp, sl):
        """Entry ALO + TP + SL in ONE action (grouping normalTpsl, examples/basic_tpsl.py). Stop and TP are market triggers whose limit
        price is a 3% slippage bound; the children follow the parent's fill."""
        b = side == "long"; d = s.meta(coin)["szDecimals"]
        bound = lambda p, buy: rules.px_round(p * (1.03 if buy else 0.97), d)
        orders = [
            dict(coin=coin, is_buy=b, sz=sz, limit_px=px, order_type={"limit": {"tif": "Alo"}}, reduce_only=False),
            dict(coin=coin, is_buy=not b, sz=sz, limit_px=bound(tp, not b), order_type={"trigger": {"isMarket": True, "triggerPx": tp, "tpsl": "tp"}}, reduce_only=True),
            dict(coin=coin, is_buy=not b, sz=sz, limit_px=bound(sl, not b), order_type={"trigger": {"isMarket": True, "triggerPx": sl, "tpsl": "sl"}}, reduce_only=True),
        ]
        st_, err = _statuses(s.ex.bulk_orders(orders, grouping="normalTpsl"))
        if st_ is None: return dict(ok=False, error=err)
        first = st_[0]
        if isinstance(first, dict) and "error" in first: return dict(ok=False, error=first["error"])
        if isinstance(first, dict) and "resting" in first: return dict(ok=True, oid=first["resting"]["oid"], children=st_[1:])
        if isinstance(first, dict) and "filled" in first: return dict(ok=True, oid=first["filled"]["oid"], children=st_[1:])
        return dict(ok=False, error=f"unexpected status {first}")
    def place_protection(s, coin, side, sz, tp, sl):
        b = side == "long"; d = s.meta(coin)["szDecimals"]; out = []
        for kind, p in (("tp", tp), ("sl", sl)):
            lim = rules.px_round(p * (0.97 if b else 1.03), d)
            st_, err = _statuses(s.ex.order(coin, not b, sz, lim, {"trigger": {"isMarket": True, "triggerPx": p, "tpsl": kind}}, reduce_only=True))
            out.append(err or st_[0])
        return all(isinstance(x, dict) and "error" not in x for x in out), out
    def tp_alo(s, coin, side, sz, tp):
        st_, err = _statuses(s.ex.order(coin, side != "long", sz, tp, {"limit": {"tif": "Alo"}}, reduce_only=True))
        return st_ is not None and isinstance(st_[0], dict) and "resting" in st_[0], err or st_[0]
    def cancel(s, coin, oid):
        st_, err = _statuses(s.ex.cancel(coin, oid))
        return st_ is not None and st_[0] == "success", err or st_[0]
    def close(s, coin):
        r = s.ex.market_close(coin)
        return r
    def cleanup(s, coin):
        for o in s.open_orders(coin): s.cancel(coin, o["oid"])

class PaperBroker:
    """Simulated exchange on the feed. knobs: reject=n (first n ALO posts rejected as would-cross), partial=f (an ALO fills only f of
    its size), drop_protection=True (TP/SL missing after the fill, to drive the flatten branch), equity=x."""
    def __init__(s, equity=43.43, meta=None, reject=0, partial=None, drop_protection=False, log=None):
        s.eq = equity; s._meta = meta or {"BTC": dict(szDecimals=5, maxLeverage=40), "ETH": dict(szDecimals=4, maxLeverage=25), "SOL": dict(szDecimals=2, maxLeverage=20)}
        s.reject = reject; s.partial = partial; s.drop = drop_protection; s.orders = {}; s.pos = {}; s.next = 1; s.lev = {}; s.log = log or []
        s.realized = 0.0; s.fees = 0.0
    def meta(s, coin): return s._meta[coin]
    def equity(s): return s.eq
    def agent_approved(s): return True
    def position(s, coin): p = s.pos.get(coin); return (p["sz"], p["px"]) if p else (0.0, 0.0)
    def set_leverage(s, coin, lev): s.lev[coin] = lev; return True, "paper"
    def _new(s, **o): oid = s.next; s.next += 1; o.update(oid=oid, filled=0.0, state="open"); s.orders[oid] = o; return oid
    def bracket(s, coin, side, sz, px, tp, sl):
        if s.reject > 0: s.reject -= 1; return dict(ok=False, error="Post only order would have immediately matched")
        oid = s._new(coin=coin, kind="entry", side=side, sz=sz, px=px)
        s.orders[oid]["children"] = [s._new(coin=coin, kind="tp", side=side, sz=0.0, px=tp, wait=True), s._new(coin=coin, kind="sl", side=side, sz=0.0, px=sl, wait=True)]
        return dict(ok=True, oid=oid)
    def status(s, oid): o = s.orders[oid]; return dict(state=o["state"], filled=o["filled"], orig=o["sz"])
    def cancel(s, coin, oid):
        o = s.orders.get(oid)
        if o and o["state"] == "open":
            o["state"] = "canceled"
            if o["kind"] == "entry":
                for c in o["children"]:
                    if s.orders[c]["sz"] == 0: s.orders[c]["state"] = "canceled"
            return True, "success"
        return False, "not open"
    def open_orders(s, coin=None): return [o for o in s.orders.values() if o["state"] == "open" and not o.get("wait") and (coin is None or o["coin"] == coin)]
    def protections(s, coin, side, entry):
        if s.drop: return dict(tp=[], sl=[])
        oo = [o for o in s.open_orders(coin) if o["kind"] in ("tp", "sl", "tpl")]
        return dict(tp=[dict(oid=o["oid"], px=o["px"], sz=o["sz"], trigger=o["kind"] == "tp") for o in oo if o["kind"] in ("tp", "tpl")],
                    sl=[dict(oid=o["oid"], px=o["px"], sz=o["sz"], trigger=True) for o in oo if o["kind"] == "sl"])
    def place_protection(s, coin, side, sz, tp, sl):
        s.drop = False; s._new(coin=coin, kind="tp", side=side, sz=sz, px=tp); s._new(coin=coin, kind="sl", side=side, sz=sz, px=sl); return True, "paper"
    def tp_alo(s, coin, side, sz, tp): s._new(coin=coin, kind="tpl", side=side, sz=sz, px=tp); return True, "paper"
    def _fill_pos(s, coin, side, q, px, maker):
        sg = 1 if side == "long" else -1; p = s.pos.setdefault(coin, dict(sz=0.0, px=px))
        p["px"] = px if p["sz"] == 0 else p["px"]; p["sz"] = round(p["sz"] + sg * q, 10)
        s.fees += q * px * (0.00015 if maker else 0.00065)
    def _close_pos(s, coin, px, maker):
        p = s.pos.get(coin)
        if not p or p["sz"] == 0: return
        s.realized += (px - p["px"]) * p["sz"]; s.fees += abs(p["sz"]) * px * (0.00015 if maker else 0.00065)
        s.eq += (px - p["px"]) * p["sz"]; p["sz"] = 0.0
        for o in s.orders.values():
            if o["coin"] == coin and o["kind"] in ("tp", "sl", "tpl") and o["state"] == "open": o["state"] = "canceled"  # reduce-only, nothing left
    def close(s, coin, px=None):
        s._close_pos(coin, px if px is not None else s.last.get(coin), False); return dict(status="ok")
    def cleanup(s, coin):
        for o in s.open_orders(coin): o["state"] = "canceled"
    last = {}
    def on_bar(s, coin, bar):
        """A closed 1m bar: resting orders that the bar traded THROUGH fill (same model as rules.alo_fill / rules.walk1m)."""
        t, o_, h, l, c = bar[:5]; s.last[coin] = c
        for o in list(s.orders.values()):
            if o["coin"] != coin or o["state"] != "open" or o.get("wait"): continue
            L = o["side"] == "long"
            if o["kind"] == "entry":
                if (l < o["px"]) if L else (h > o["px"]):
                    q = round(o["sz"] * s.partial, 10) if (s.partial and o["filled"] == 0) else o["sz"] - o["filled"]
                    o["filled"] = round(o["filled"] + q, 10); s._fill_pos(coin, o["side"], q, o["px"], True)
                    if o["filled"] >= o["sz"] - 1e-12: o["state"] = "filled"
                    for cid in o["children"]:
                        ch = s.orders[cid]; ch["sz"] = o["filled"]; ch["wait"] = False
        p = s.pos.get(coin)
        if not p or p["sz"] == 0: return
        L = p["sz"] > 0
        sl = [o for o in s.open_orders(coin) if o["kind"] == "sl"]; tps = [o for o in s.open_orders(coin) if o["kind"] in ("tp", "tpl")]
        for o in sl:
            if (l <= o["px"]) if L else (h >= o["px"]): s._close_pos(coin, o["px"], False); s.log.append(("stop", coin, o["px"])); return
        for o in tps:
            if (h > o["px"]) if L else (l < o["px"]): s._close_pos(coin, o["px"], o["kind"] == "tpl"); s.log.append(("target", coin, o["px"])); return
    def fills_since(s, coin, t_ms): return []
