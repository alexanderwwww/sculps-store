# Brokers for hlscalp. One interface, two implementations:
#   CursorBroker - Hyperliquid through the CURSOR: the Supercomputer extension drives Alex's own app.hyperliquid.xyz page
#                  (tools/supercomputer/hltrade.py HLPage), and every result is read back from the public info API. There is NO
#                  exchange API order path here: no agent wallet, no SDK, no signing (Alex, 24 Nov 2026: "No API here. We have
#                  the cursor."). Used by Supercomputer X (tools/supercomputer/x/run.py).
#   PaperBroker  - the same interface simulated on the price feed (fills need a trade THROUGH the price, like the backtest). Used by
#                  engine.py (dry research) and by the tests, with knobs for every branch: reject, partial fill, missing TP/SL.
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules
API = "https://api.hyperliquid.xyz"  # the public websocket/info base (read-only market data in feed.py)
def info(body, timeout=15):
    for i in range(4):
        try:
            r = urllib.request.Request(os.environ.get("X_HL_INFO", "https://api.hyperliquid.xyz/info"), data=json.dumps(body).encode(), headers={"content-type": "application/json"})
            return json.load(urllib.request.urlopen(r, timeout=timeout))
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == 3: raise
            time.sleep(2 * (i + 1))

class PublicAccount:
    """Read-only view of an account through the public info API (no signing)."""
    def __init__(s, address):
        s.address = address; s._meta = {u["name"]: u for u in info({"type": "meta"})["universe"]}
    def meta(s, coin): return s._meta[coin]
    def position(s, coin):
        c = info({"type": "clearinghouseState", "user": s.address, **({"dex": coin.split(":")[0]} if ":" in coin else {})})
        for p in c.get("assetPositions", []):
            if p["position"]["coin"] == coin: return float(p["position"]["szi"]), float(p["position"].get("entryPx") or 0)
        return 0.0, 0.0
    def open_orders(s, coin=None):
        return [o for o in info({"type": "frontendOpenOrders", "user": s.address, **({"dex": coin.split(":")[0]} if coin and ":" in coin else {})}) if coin is None or o["coin"] == coin]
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

class CursorBroker(PublicAccount):
    """Orders through the page (the cursor), facts from the public info API. Reads are public; nothing is signed.
    press=False fills the ticket and stops before Place Order (a dry run on the real line)."""
    def __init__(s, address, page=None, press=True, out=print):
        super().__init__(address)
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, here)
        import hltrade; s.H = hltrade; s.pg = page or hltrade.HLPage(out=out); s.press = press; s.out = out; s.last_ticket = None
    def agent_approved(s): return True  # no agent wallet exists any more: the cursor is Alex's own signed-in page
    def set_leverage(s, coin, lev):
        if not s.press: return True, "dry: leverage not changed"
        try: s.pg.goto(coin); return True, s.pg.leverage(int(lev))
        except Exception as e: return False, str(e)
    def bracket(s, coin, side, sz, px, tp, sl):
        """Post-only LIMIT entry with TP and SL on the same ticket; then read back from the exchange that it rests or filled."""
        try:
            before, _ = s.position(coin)
            s.last_ticket = s.pg.ticket(coin, side, sz, tp, sl, kind="limit", price=px)
            if not s.press: return dict(ok=False, dry=True, error="dry: stopped before Place Order", ticket=s.last_ticket)
            msg = s.pg.submit()
            if msg: return dict(ok=False, error=msg)
            rb = s.H.readback(s.address, coin, side, sz, px, before)
            if rb["state"] == "none": return dict(ok=False, error="NOT CONFIRMED: no resting order and no position change on the exchange after Place Order")
            if rb["state"] == "resting": return dict(ok=True, oid=rb["oid"])
            return dict(ok=True, oid=None, filled_now=rb)
        except Exception as e: return dict(ok=False, error=str(e))
    def place_protection(s, coin, side, sz, tp, sl): return False, "no separate TP/SL path on the page: the caller flattens"
    def tp_alo(s, coin, side, sz, tp): return False, "the TP is on the order"
    def cancel(s, coin, oid):
        mine = [float(o["limitPx"]) for o in s.open_orders(coin) if o["oid"] == oid]
        if not mine: return True, "not on the book"
        try: s.pg.cancel_all(coin, prices=mine)
        except Exception as e: return False, str(e)
        left = [o for o in s.open_orders(coin) if o["oid"] == oid]
        return not left, "gone from the book" if not left else "still on the book"
    def close(s, coin):
        try: s.pg.close(coin)
        except Exception as e: return dict(status="err", error=str(e))
        for _ in range(12):  # the close fills on the exchange a moment after the click: read it back for up to 12 s
            p, _ = s.position(coin)
            if abs(p) < 1e-12: return dict(status="ok", position=0.0)
            time.sleep(1)
        return dict(status="err", position=p)
    def cleanup(s, coin, oids=None):
        """Only X's own leftover orders (by oid) are cancelled; with no oids nothing is touched (Hyperliquid drops a position's
        TP/SL by itself when the position closes)."""
        left = [float(o.get("triggerPx") if o.get("isTrigger") else o["limitPx"]) for o in s.open_orders(coin) if oids and o["oid"] in oids]
        if left:
            try: s.pg.cancel_all(coin, prices=left)
            except Exception: pass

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
