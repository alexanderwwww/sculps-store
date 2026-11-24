# ΑΠΟΛΛΩΝ
# THE GENERIC CURSOR from Python (Alex, 24 Nov 2026: "you hardcoded Kraken and made it suck"): one page driver for every
# venue. It knows no site: the words of the page come from settings.json page_words (shared, with an account's own
# page_words over them), the market's address pattern from the account (market_path), every number from the page or the
# venue's public API, read live.
#   Transport: the page agent the daytrader worker serves (cursor/src/page/generic.js -> window.__scxRun) is called through
#   the extension's background (DevTools Runtime.evaluate on the tab, found by host), so it answers in a BACKGROUND tab,
#   needs no content script and never fronts anything. A line timeout, a hung tab, an error: never success (core.must).
#   Ticket: side -> order type -> limit price -> quantity -> TP/SL -> every box read back -> the page's own estimated loss
#   checked against ours -> submit -> the confirmation is read (market and side) before its confirm is pressed.
import json, re, time
import core
from core import CursorError

def words(S, account):
    """The page's words for one account: settings.page_words, with accounts.<name>.page_words over them."""
    w = {k: v for k, v in S.get("page_words", {}).items() if not k.startswith("_")}
    w.update({k: v for k, v in S["accounts"].get(account, {}).get("page_words", {}).items() if not k.startswith("_")})
    return w

def numbers(s): return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", str(s).replace("−", "-")) if re.search(r"\d", x)]

class Page:
    def __init__(s, host, out=None): s.host = host; s.out = out or (lambda *a: None)
    def raw(s, c, wait=25):
        js = f"(window.__scxRun ? window.__scxRun({json.dumps(c)}) : {{error: 'no generic cursor on this page (page agent not injected yet)', noagent: true}})"
        r = core.must(core.line({"type": "eval", "tab": s.host, "js": js, "timeout": (wait - 3) * 1000}, wait), f"{c.get('type')} on {s.host}")
        if r.get("exception"): raise CursorError(f"{c.get('type')} on {s.host}: page exception {r['exception']}")
        v = r.get("value")
        if not isinstance(v, dict): raise CursorError(f"{c.get('type')} on {s.host}: no answer from the page")
        return v
    def do(s, c, what, wait=25):
        v = s.raw(c, wait)
        if v.get("error"): raise CursorError(f"{what}: {v['error']}")
        return v
    def ready(s, secs=25):
        """The generic cursor answers on this tab (after a load the background injects the page agent again)."""
        end = time.time() + secs; last = None
        while time.time() < end:
            try:
                v = s.raw({"type": "ping"}, 12)
                if v.get("ok"): return v
                last = v.get("error")
            except CursorError as e: last = str(e)
            time.sleep(1)
        raise CursorError(f"the generic cursor does not answer on {s.host}: {last}")
    def click(s, what, **c): return s.do({"type": "click", **c}, what)
    def fill(s, what, value, **c): return s.do({"type": "fill", "value": str(value), **c}, what)
    def values(s): return s.do({"type": "values"}, "read the page's numbers")
    def tables(s): return s.do({"type": "tables"}, "read the page's tables")
    def inputs(s, within=None): return s.do({"type": "inputs", **({"within": within} if within else {})}, "read the boxes").get("inputs", [])
    def read(s, selector, **c): return s.do({"type": "read", "selector": selector, **c}, f"read {selector}").get("text", "")
    def has(s, match, **c):
        """True when exactly one control reads `match` (False when none; ambiguity is an error)."""
        v = s.raw({"type": "controls", **c})
        return any(re.search(match, (x.get("text") or ""), re.I) for x in v.get("controls", []))

    # ---------------- reading ----------------
    def account(s, W):
        """Equity / available / balance by their captions; the balance printed as a money control at the top of the page
        (outside the order form) when no caption names it (Kraken Prop, read live 22 Nov)."""
        v = s.values(); out = {}
        for k in ("equity", "available", "balance"):
            if not W.get(k): continue
            hit = next((x for x in v["values"] if re.search(W[k], x["label"], re.I)), None)
            out[k] = hit["value"] if hit else None
        top = next((m for m in v["money"] if not m.get("inForm")), None)  # a control OR plain text ("Portfolio 4,984.84 USD", 24 Nov)
        if out.get("equity") is None and top: out["equity"] = top["value"]; out["equity_from"] = f'the balance at the top of the page "{top["text"]}"'
        if out.get("balance") is None and top: out["balance"] = top["value"]
        return out
    def table(s, W, kind):
        """The positions / open orders table, by its header words. None = not on screen (cannot tell), [] = the page says none."""
        t = s.tables(); hw = W[f"{kind}_headers"]
        for tb in t["tables"]:
            h = " ".join(tb["headers"])
            if all(re.search(x, h, re.I) for x in hw): return [dict(zip([x.lower() for x in tb["headers"]], r)) | {"_cells": r} for r in tb["rows"]]
        if any(re.search(W[f"{kind}_none"], n, re.I) for n in t["notes"]): return []
        return None
    def show_tab(s, W, kind):
        """Bring the bottom tab (Positions / Orders) up, only when its table is not already on screen."""
        if s.table(W, kind) is not None: return
        s.click(f"{kind} tab", match=W[f"{kind}_tab"], pointer=True, allowRow=True); time.sleep(0.6)

class Ticket:
    """An order ticket filled by words. Venue-neutral: every word is a pattern from page_words."""
    def __init__(s, page, W, out=None): s.p = page; s.W = W; s.out = out or (lambda *a: None)
    def _on(s, match):
        """Select a tab/toggle by its words unless it already reads as selected."""
        c = s.p.raw({"type": "controls"}).get("controls", [])
        mine = [x for x in c if re.search(match, x.get("text") or "", re.I) and x.get("role") in ("tab", "switch", "checkbox", "radio")]
        if mine and all(x.get("selected") == "true" or x.get("checked") for x in mine): return
        s.p.click(f"select {match}", match=match)
    def fill(s, side, kind, price, size, tp, sl, coin, est_check=True):
        W = s.W
        s._on(W["long"] if side == "long" else W["short"])
        s._on(W["limit"] if kind == "limit" else W["market"])
        if kind == "limit": s.p.fill("limit price", price, labelMatch=W["price"])
        s.p.fill("quantity", size, labelMatch=W["quantity"])
        if tp is not None or sl is not None:
            if not s._box(W["take_profit"]):
                s.p.click("TP/SL", match=W["tpsl"]); time.sleep(0.6)
            if not s._box(W["take_profit"]) and W.get("tpsl_simple"):
                s.p.click("TP/SL price mode", match=W["tpsl_simple"]); time.sleep(0.6)
            s.p.fill("take profit", tp, labelMatch=W["take_profit"])
            s.p.fill("stop loss", sl, labelMatch=W["stop_loss"])
        time.sleep(0.8)
        return s.verify(side, kind, price, size, tp, sl, coin, est_check)
    def _box(s, match): return any(re.search(match, i.get("label") or "", re.I) for i in s.p.inputs())
    def verify(s, side, kind, price, size, tp, sl, coin, est_check=True):
        """Every box read back off the page right before the submit (a page can recompute a box after it was typed)."""
        got = {}
        for key, val in (("price", price if kind == "limit" else None), ("quantity", size), ("take_profit", tp), ("stop_loss", sl)):
            if val is None: continue
            box = [i for i in s.p.inputs() if re.search(s.W[key], i.get("label") or "", re.I)]
            if len(box) != 1: raise CursorError(f"{key}: {len(box)} boxes on the ticket")
            n = numbers(box[0].get("value"))
            if not n or abs(n[0] - float(val)) > abs(float(val)) * 1e-6 + 1e-9: raise CursorError(f"{key}: the box shows {box[0].get('value')!r}, meant {val}")
            got[key] = n[0]
        # the page's own estimate at the stop, when it prints one, must agree with ours (wrong box mode, a stale quantity)
        if est_check and s.W.get("estimate") and sl is not None:
            t = s.p.read("form") if s.p.raw({"type": "query", "selector": "form", "max": 1}).get("els") else s.p.read("body", max=20000)
            m = re.search(s.W["estimate"], t, re.I | re.S)
            if m:
                shown = [abs(x) for x in numbers(m.group(1))]
                ours = abs(float(size) * (float(price) - float(sl)))
                tol = s.W.get("estimate_tolerance", 0.25)
                if shown and not any(abs(v - ours) <= ours * tol for v in shown):
                    raise CursorError(f"the page estimates ${min(shown):.2f}/${max(shown):.2f} at the stop, ours is ${ours:.2f}: refusing")
                got["page_estimate"] = shown
        return got
    def submit(s, side, aliases):
        """The submit button (its words must not name the other side), then the confirmation: it must name the market and
        not the other side before its confirm is pressed; anything else is cancelled."""
        W = s.W; other = W["short_word"] if side == "long" else W["long_word"]
        c = [x for x in s.p.raw({"type": "controls"}).get("controls", []) if re.search(W["submit"], x.get("text") or "", re.I)]
        if len(c) != 1: raise CursorError(f"submit: {len(c)} buttons read as {W['submit']}")
        if re.search(other, c[0]["text"], re.I): raise CursorError(f'submit reads "{c[0]["text"]}": the other side')
        s.p.click("place the order", match=W["submit"]); time.sleep(1.2)
        try: d = s.p.read(W["dialog"], last=True)
        except CursorError: d = ""
        if d:
            if not any(re.search(rf"(^|[^A-Za-z]){re.escape(a)}([^A-Za-z]|$)", d, re.I) for a in aliases) or re.search(other, d, re.I):
                try: s.p.click("cancel the confirmation", match=W["cancel"], within=W["dialog"])
                except CursorError: pass
                raise CursorError(f"the confirmation does not name this order ({' / '.join(aliases)}, {side}): cancelled: {d[:160]!r}")
            s.p.click("confirm", match=W["confirm_order"], within=W["dialog"]); time.sleep(1.2)
        t = s.p.read("body", max=20000)
        m = re.search(W["reject"], t, re.I) if W.get("reject") else None
        return m.group(0) if m else None
